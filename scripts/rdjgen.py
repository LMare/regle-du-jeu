"""Briques communes des générateurs de scénario (games/<slug>/gen.py).

Un gen.py garde ce qui est propre au jeu : la mécanique (et ses vérifications), le plateau, les composants, la partie
d'exemple et les textes. Ce module fournit l'écriture du scénario et les conventions de mise en scène, pour qu'elles
soient les mêmes partout :

    import os, sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
    from rdjgen import Builder, T, nz, H, D, CO, diff

    B = Builder(__file__, default_refs=['s1#p3'])
    Z, C, step = B.Z, B.C, B.step
    ...
    B.write(game={...}, board={...}, players=[...], chapters=[...])

Les états passés à step() sont des états **complets** (id → placement) ; le module en déduit les deltas.
Toute modification ici change le scenario.json des jeux qui l'utilisent : après un changement, relancer leurs gen.py
et comparer leurs JSON (git diff games/*/scenario.json) avant de commiter.
"""
import copy, json, os, re

__all__ = ['Builder', 'T', 'nz', 'H', 'D', 'CO', 'diff']


def T(fr, en):
    """Texte bilingue."""
    return {'fr': fr, 'en': en}


def nz(t):
    """Champ de carte vide dans une langue : le schéma refuse un texte vide."""
    return {k: v or ' ' for k, v in t.items()}


def H(items):
    """Mises en valeur : id seul ou dict complet."""
    return [h if isinstance(h, dict) else {'target': h} for h in items]


def D(t):
    """Mise en valeur « danger » (cible interdite, pièce perdue)."""
    return {'target': t, 'style': 'danger'}


def CO(target, fr, en, position='bottom', offset=None):
    """Bulle."""
    c = {'target': target, 'text': T(fr, en), 'position': position}
    if offset: c['offset'] = offset
    return c


def diff(before, after):
    """Delta d'un état complet à l'autre (None : la pièce disparaît)."""
    d = {}
    for k, v in after.items():
        if before.get(k) != v: d[k] = copy.deepcopy(v)
    for k in before:
        if k not in after: d[k] = None
    return d


_SENT = re.compile(r'[.!?…]["»”]?\s+')


def _sent_end(text, i):
    """Fin de la phrase qui contient la position i (début de la suivante)."""
    m = _SENT.search(text, i)
    return m.end() if m else len(text)


def _key(h):
    return h['target'] if isinstance(h, dict) else h


class Builder:
    """Accumule zones, composants et étapes, puis écrit scenario.json à côté du gen.py.

    default_refs : sources des étapes qui n'en donnent pas ; no_refs : chapitres sans source (but du jeu).
    max_len : longueur maximale d'une narration (au-delà, la voix est trop longue pour une étape).
    """

    def __init__(self, gen_file, default_refs=('s1#p1',), no_refs=('goal',), max_len=320):
        self.out = os.path.join(os.path.dirname(os.path.abspath(gen_file)), 'scenario.json')
        self.zones, self.components, self.steps = [], [], []
        self.cur = {}                      # état complet après la dernière étape (ou le dernier temps)
        self.default_refs, self.no_refs, self.max_len = list(default_refs), set(no_refs), max_len

    # ---------------------------------------------------------------- plateau
    def Z(self, id, kind, rect, label=None, **kw):
        z = {'id': id, 'kind': kind, 'rect': rect}
        if label: z['label'] = label
        z.update(kw)
        self.zones.append(z)
        return z

    def C(self, c):
        c.setdefault('image', None)
        self.components.append(c)
        return c

    def zone_ids(self):
        return {z['id'] for z in self.zones}

    def dedupe(self, hl, state):
        """Pas deux contours au même endroit : une pièce dont la zone est déjà allumée ne l'est pas en plus."""
        keys = [_key(h) for h in hl]
        zid = self.zone_ids()
        lit = {k for k in keys if k in zid}
        return [h for h, k in zip(hl, keys) if not (k in state and state[k].get('zone') in lit)]

    # ---------------------------------------------------------------- étapes
    def step(self, id, chapter, fr, en, refs=None, section=None, title=None, state=None, beats=(), hl=(), camera=None,
             callouts=(), arrows=(), sequence=None, **extra):
        """Une étape.

        state : état complet au temps 0 (None : inchangé). extra : autres champs d'étape (motion, views, zoneText…).
        beats : [(phrase fr, phrase en, état complet ou None, mises en valeur, end=True, sequence=None, bulles=None)] ;
        la phrase est un extrait du début d'une phrase de la narration.

        Conventions appliquées d'office (voir skills/regle-du-jeu/SKILL.md) :
        - un geste en fin de phrase s'annonce au début de la même phrase (pièce, origine, destination) ;
        - si la phrase précédente finit par un geste, ces mises en valeur passent dans le temps de ce geste (même instant) ;
        - une mise en valeur sans geste qui tombe au même instant qu'un geste précédent y est fusionnée ;
        - pas deux contours au même endroit (dedupe).
        """
        s = {'id': id, 'chapter': chapter}
        if section: s['section'] = section
        if title: s['title'] = title
        s['narration'] = T(fr, en)
        before = self.cur
        if state is not None:
            self.cur = copy.deepcopy(state)
            if not self.steps: s['state'] = copy.deepcopy(state)
            else:
                d = diff(before, self.cur)
                if d: s['delta'] = d
        if sequence: s['sequence'] = sequence
        s.update(extra)
        if hl: s['highlight'] = H(hl)
        if camera: s['camera'] = camera
        if callouts: s['callouts'] = list(callouts)
        if arrows: s['arrows'] = list(arrows)
        bs = []
        same_instant = lambda lead, bfr, ben: lead and lead.get('end') and all(
            _sent_end(tx, tx.index(lead['at'][l])) == tx.index(x) for tx, x, l in ((fr, bfr, 'fr'), (en, ben, 'en')))
        for b in beats:
            bfr, ben, ch, bhl = b[:4]
            end = b[4] if len(b) > 4 else True
            seq = b[5] if len(b) > 5 else None
            bco = b[6] if len(b) > 6 else None
            assert bfr in fr and ben in en, (id, bfr, ben)
            prev = self.cur
            if ch is not None: self.cur = copy.deepcopy(ch)
            cur = self.cur
            moved = list(diff(prev, cur))
            lead = bs[-1] if bs else None
            # Geste en fin de phrase : on allume d'abord, au début de la même phrase, la pièce, son origine et sa destination.
            if end and moved and fr.index(bfr) > 0 and en.index(ben) > 0 and not (lead and lead['at'] == T(bfr, ben) and not lead.get('end')):
                changed_zone = [k for k in moved if (prev.get(k) or {}).get('zone') != (cur.get(k) or {}).get('zone')]
                lit = [k for k in (moved if len(moved) <= 4 else []) if k in prev]
                origins = {prev[k]['zone'] for k in lit if prev[k].get('zone')}
                dests = [cur[k]['zone'] for k in changed_zone if k in cur]
                pre = [h for h in (bhl or []) if _key(h) not in origins - set(dests)]
                pre += lit
                pre += dests if lit else [z for k in changed_zone for z in
                                          [z for z in {(prev.get(k) or {}).get('zone'), (cur.get(k) or {}).get('zone')} if z]]
                seen = []
                for h in pre:
                    if _key(h) not in [_key(x) for x in seen]: seen.append(h)
                pre_hl = H(seen)
                if same_instant(lead, bfr, ben):
                    lead['highlight'] = self.dedupe(pre_hl, prev)
                    lead.pop('callouts', None)
                else:
                    bs.append({'at': T(bfr, ben), 'highlight': self.dedupe(pre_hl, prev)})
            # Mise en valeur au début d'une phrase qui commence quand le geste précédent finit : même instant, on la met dans ce geste.
            if not (end and moved) and same_instant(lead, bfr, ben):
                if bhl is not None: lead['highlight'] = self.dedupe(H(bhl), cur)
                if bco: lead['callouts'] = bco
                continue
            bb = {'at': T(bfr, ben)}
            if end and moved: bb['end'] = True
            d = diff(prev, cur)
            if d: bb['delta'] = d
            if seq: bb['sequence'] = seq
            if bhl is not None: bb['highlight'] = self.dedupe(H(bhl), cur)
            if bco: bb['callouts'] = bco
            bs.append(bb)
        if bs: s['beats'] = bs
        if chapter not in self.no_refs: s['sourceRefs'] = refs or self.default_refs
        # Règles d'écriture pour la voix de synthèse.
        assert len(fr) < self.max_len and len(en) < self.max_len, (id, len(fr), len(en))
        assert ':' not in fr and ':' not in en, (id, 'deux-points dans la narration')
        self.steps.append(s)
        return s

    # ---------------------------------------------------------------- écriture
    def write(self, game, board, players, chapters, **extra):
        """Écrit scenario.json (extra : terrains…, placés après les composants)."""
        sc = {'$schema': '../../schema/scenario.schema.json', 'schemaVersion': '0.1',
              'game': game, 'board': board, 'players': players, 'zones': self.zones, 'components': self.components}
        sc.update(extra)
        sc['chapters'] = chapters
        sc['steps'] = self.steps
        with open(self.out, 'w', encoding='utf-8') as f:
            json.dump(sc, f, ensure_ascii=False, indent=1)
            f.write('\n')
        print(f'{self.out} : {len(self.steps)} étapes, {len(self.components)} composants')
        return sc
