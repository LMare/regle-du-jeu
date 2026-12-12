#!/usr/bin/env python3
"""Retrouve dans un audio d'un seul tenant l'instant où commence chaque morceau de texte (scripts/tts.ts --whole).

Entrée (JSON sur stdin) :
  {"audio": "/…/bloc.wav", "lang": "fr", "text": "…texte lu…",
   "anchors": [{"char": 152, "end": false}, …],          # débuts d'étapes et de temps ; end : fin de la voix à cet endroit
   "steps": [{"start": 0, "end": 140, "anchor": 0}, …]}   # étapes (caractères) et leur repère de début
Sortie (JSON sur stdout) :
  {"duration": 214.2,
   "anchors": [{"speech": 9.84, "cut": 9.61, "sure": true, "word": "Chaque"}, …],
   "steps": [{"similarity": 0.97, "heard": "chaque joueur recoit…"}, …],
   "words": [["chaque", 9.84, 10.1], …]}
  speech : début de la voix au repère (fin de la voix si end) ; cut : où couper l'audio, au milieu du blanc
  qui précède ; sure : le mot attendu et ses voisins ont été reconnus ; similarity : part du texte de l'étape
  reconnue entre ses deux coupes (mot sauté, répété ou inventé par la voix → plus bas) ; voice : début et fin
  de la voix dans l'étape, pour recadrer le fichier au plus près.

Méthode : Whisper (faster-whisper, local) transcrit l'audio avec l'instant de chaque mot ; on aligne cette
transcription sur le texte attendu (nombres écrits en lettres des deux côtés) ; puis on recale chaque instant
sur le blanc réel le plus proche (ffmpeg silencedetect), plus précis que Whisper au dixième de seconde près.
Modèle : WHISPER_MODEL (défaut small), téléchargé une fois dans le cache Hugging Face.
"""
import difflib, json, os, re, subprocess, sys, unicodedata

from num2words import num2words

SILENCE_DB = float(os.environ.get('ALIGN_SILENCE', '-40'))   # dB


def words_of(text, lang):
    """Mots normalisés d'un texte, avec la position de chacun : [(mot, début, fin)]."""
    out = []
    for m in re.finditer(r"\d+(?:[.,]\d+)?|[^\W\d_]+", text):
        w = m.group(0)
        if w[0].isdigit():
            try:
                spoken = num2words(float(w.replace(',', '.')) if re.search('[.,]', w) else int(w), lang=lang)
            except Exception:
                spoken = w
            for p in re.findall(r"[^\W\d_]+|\d+", spoken):
                out.append((norm(p), m.start(), m.end()))
        else:
            out.append((norm(w), m.start(), m.end()))
    return out


def norm(w):
    w = unicodedata.normalize('NFD', w.lower().replace('œ', 'oe').replace('æ', 'ae'))
    return ''.join(c for c in w if unicodedata.category(c) != 'Mn')


VOICE_DB = -30          # au-dessus : la voix (une respiration reste dessous)
ENERGY = {}


def silences(audio):
    """Blancs de l'audio [(début, fin)] : énergie par tranche de 10 ms sous le seuil. Un court bruit très faible
    (souffle, clic : moins de 0,3 s et en moyenne sous -36 dB) ne coupe pas un blanc en deux."""
    import numpy as np
    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', audio, '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, dtype=np.float32)
    n = len(x) // 160
    db = 10 * np.log10(np.mean(x[:n * 160].reshape(n, 160) ** 2, axis=1) + 1e-12)
    ENERGY['db'] = db
    quiet = db < SILENCE_DB
    runs, k = [], 0                                     # [(silencieux, début, fin)] en tranches
    while k < n:
        j = k
        while j < n and quiet[j] == quiet[k]:
            j += 1
        runs.append([bool(quiet[k]), k, j])
        k = j
    for r in runs[1:-1]:
        if not r[0] and r[2] - r[1] < 30 and 10 * np.log10(np.mean(10 ** (db[r[1]:r[2]] / 10))) < -36:
            r[0] = True
    out = []
    for q, a, b in runs:
        if not q:
            continue
        if out and out[-1][1] == a / 100:
            out[-1] = (out[-1][0], b / 100)
        else:
            out.append((a / 100, b / 100))
    return [(a, b) for a, b in out if b - a >= 0.06]


MODEL = {}


def transcribe(audio, lang, prompt):
    from faster_whisper import WhisperModel
    if 'model' not in MODEL:                         # chargé une fois pour toutes les requêtes
        MODEL['model'] = WhisperModel(os.environ.get('WHISPER_MODEL', 'small'), device='cpu', compute_type='int8')
    model = MODEL['model']
    segs, info = model.transcribe(audio, language=lang, word_timestamps=True, beam_size=5,
                                  condition_on_previous_text=False)
    heard = []
    for s in segs:
        for w in s.words:
            for p in words_of(w.word, lang):
                heard.append((p[0], w.start, w.end))
    return heard, info.duration


def main():
    req = json.load(sys.stdin)
    # Une liste de requêtes (un fichier par étape, npm run tts -- --recaler) : une réponse par requête.
    if isinstance(req, list):
        json.dump([align(r) for r in req], sys.stdout, ensure_ascii=False)
    else:
        json.dump(align(req), sys.stdout, ensure_ascii=False)


def align(req):
    text, lang = req['text'], req['lang']
    expected = words_of(text, lang)
    heard, duration = transcribe(req['audio'], lang, text)
    sil = silences(req['audio'])

    # Mot attendu i → mot entendu j.
    sm = difflib.SequenceMatcher(None, [w for w, *_ in expected], [w for w, *_ in heard], autojunk=False)
    match = {}
    for a, b, n in sm.get_matching_blocks():
        for k in range(n):
            match[a + k] = b + k

    def time_of(i):
        """Instant (début) du mot attendu i, et s'il est sûr. Reconnu : direct. Sinon, dans le trou entre ses voisins
        reconnus, on répartit les mots attendus sur les mots entendus (« Au tour » entendu « autour », « Reste »
        entendu « restent ») ; sans mot entendu dans le trou, on interpole entre les voisins."""
        if i in match:
            return heard[match[i]][1], True
        prev = max((k for k in match if k < i), default=None)
        nxt = min((k for k in match if k > i), default=None)
        e0 = prev + 1 if prev is not None else 0
        e1 = nxt if nxt is not None else len(expected)
        h0 = match[prev] + 1 if prev is not None else 0
        h1 = match[nxt] if nxt is not None else len(heard)
        if h1 > h0:
            h = h0 + (i - e0) * (h1 - h0) // max(1, e1 - e0)
            return heard[h][1], (e1 - e0) <= 3 and (h1 - h0) <= 4
        if prev is None and nxt is None:
            return 0.0, False
        if prev is None:
            return heard[match[nxt]][1], False
        if nxt is None:
            return heard[match[prev]][2], False
        t0, t1 = heard[match[prev]][2], heard[match[nxt]][1]
        return t0 + (t1 - t0) * (i - prev - 1 + 0.5) / max(1, nxt - prev - 1), False

    def word_end_before(c):
        """Fin de la voix avant la position c : fin du dernier mot attendu qui commence avant c, recalée sur le blanc."""
        i = max((k for k, w in enumerate(expected) if w[1] < c), default=0)
        k = max((m for m in match if m <= i), default=None)
        t = heard[match[k]][2] if k is not None else duration
        s = next((a for a, b in sil if a - 0.3 <= t <= b + 0.05), None)
        return (s if s is not None else t), k == i

    out = []
    for an in req['anchors']:
        c = an['char']
        if an['end']:
            end, sure = word_end_before(c)
            out.append({'speech': round(end, 3), 'cut': round(end, 3), 'sure': sure, 'word': ''})
            continue
        i = next((k for k, w in enumerate(expected) if w[1] >= c), len(expected) - 1)
        t, sure = time_of(i)
        # Whisper situe un mot à quelques dixièmes près (jusqu'à près d'une seconde) ; un repère est toujours un
        # début de phrase, précédé d'une pause : celle où Whisper le place s'il tombe dans un blanc, sinon la plus
        # longue entre le mot d'avant et le mot d'après.
        # Mot non reconnu (sure faux) : l'instant t n'est qu'une estimation, et le blanc qui le contient peut être
        # une respiration au milieu de la phrase (« Voici | le Changement… » : la coupe tombait après « Voici »).
        # On prend alors la pause la plus longue de la fenêtre ; si elle domine nettement les autres (deux fois
        # plus longue, au moins 0,3 s), c'est sans ambiguïté le blanc entre les deux phrases : repère résolu.
        # Whisper peut aussi fusionner plusieurs mots en un seul, très long (« choisit » de 3,9 s couvrant « choisit le
        # Bijou… Personnage. Voici ») : ses voisins ne bornent plus rien. On cherche alors depuis le dernier repère sûr.
        lo = time_of(i - 1)[0] + 0.05 if i > 0 else 0.0
        hi = time_of(i + 1)[0] if i + 1 < len(expected) else duration
        if not sure:
            lo = min(lo, next((o['speech'] + 0.05 for o in reversed(out) if o['sure']), 0.0))
        window = [(a, b) for a, b in sil if b > lo and a < hi and b - a >= 0.12]
        span = lambda s: min(s[1], hi) - max(s[0], lo)
        cands = ([(a, b) for a, b in sil if a <= t <= b and b - a >= 0.12] if sure else []) or window
        snapped = False
        if cands:
            a, b = max(cands, key=span)
            speech, cut = b, (a + b) / 2
            if not sure:
                others = sorted((span(s) for s in window if s != (a, b)), reverse=True)
                snapped = bool(span((a, b)) >= 0.3 and (not others or span((a, b)) >= 2 * others[0]))
        else:
            speech, cut = t, max(0.0, t - 0.05)
        out.append({'speech': round(speech, 3), 'cut': round(cut, 3), 'sure': sure or snapped,
                    'word': text[expected[i][1]:expected[i][2]], **({'snapped': True} if snapped else {})})

    # Contrôle : ce qui est entendu entre les coupes d'une étape correspond-il à son texte ?
    steps = []
    st = req.get('steps', [])
    for k, s in enumerate(st):
        t0 = out[s['anchor']]['cut'] if k else 0.0
        t1 = out[st[k + 1]['anchor']]['cut'] if k + 1 < len(st) else duration + 1
        exp = [w for w, a, b in expected if s['start'] <= a < s['end']]
        got = [w for w, a, b in heard if t0 <= (a + b) / 2 < t1]
        # Début et fin de la voix dans l'étape (par l'énergie : une respiration ou un souffle n'en fait pas partie).
        db = ENERGY['db']
        i0, i1 = int(t0 * 100), min(len(db), int(t1 * 100))
        loud = [i for i in range(i0, i1) if db[i] > VOICE_DB]
        steps.append({'similarity': round(difflib.SequenceMatcher(None, exp, got, autojunk=False).ratio(), 3),
                      'heard': ' '.join(got),
                      'voice': [loud[0] / 100, (loud[-1] + 1) / 100] if loud else [t0, min(t1, duration)]})

    # Repère de fin d'étape (end, toujours à la fin du texte d'une étape) : la fin réelle de la voix, mesurée à
    # l'énergie entre les coupes, plutôt que la fin du dernier mot selon Whisper (qui l'étire souvent sur le blanc,
    # ou l'attribue au premier mot de l'étape suivante quand celui-ci n'est pas reconnu).
    for an, o in zip(req['anchors'], out):
        if an['end']:
            k = next((k for k, s in enumerate(st) if s['start'] < an['char'] <= s['end']), None)
            if k is not None:
                v = steps[k]['voice'][1]
                o.update(speech=round(v, 3), cut=round(v, 3), sure=bool(steps[k]['similarity'] >= 0.8))

    return {'duration': duration, 'anchors': out, 'steps': steps, 'words': [[w, round(a, 2), round(b, 2)] for w, a, b in heard]}


if __name__ == '__main__':
    main()
