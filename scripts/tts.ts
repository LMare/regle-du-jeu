// Génère l'audio des narrations : games/<slug>/audio/<lang>/<stepId>.mp3 + audio/manifest.json.
// Incrémental : une étape n'est régénérée que si son texte (ou la voix) a changé.
//
//   RDJ_IMAGE=tts bin/rdj npm run tts -- <slug> [--lang fr] [--force]          (Piper, local, défaut)
//   TTS_PROVIDER=openai OPENAI_API_KEY=… bin/rdj npm run tts -- <slug>
//   bin/rdj npm run tts -- <slug> --gemini [--lang fr]     (GEMINI_API_KEY dans l'environnement ; voix et ton :
//                                                          scripts/voix-gemini.json ; un seul audio par langue)
//   … npm run tts -- <slug> --whole [--lang fr] [--audio bloc.wav]    (un seul audio pour tout le jeu, recoupé par étape)
//   RDJ_IMAGE=tts bin/rdj npm run tts -- --sample fr "Texte à essayer"      (→ .cache/tts-samples/)
//
// Vitesse : Piper tourne dans des processus Python persistants (scripts/piper-server.py) qui gardent les voix
// chargées ; plusieurs étapes sont synthétisées en parallèle. TTS_WORKERS (défaut 2) processus Piper,
// PIPER_THREADS threads ONNX chacun (défaut : cœurs / processus).
//
// Voix : TTS_VOICE_FR / TTS_VOICE_EN. Pour Piper : nom de voix, avec « #<n° de locuteur> »
// pour les voix multi-locuteurs (ex. fr_FR-upmc-medium#1). Vitesse : TTS_SPEED (défaut 1).
//
// Gemini : voix et ton dans scripts/voix-gemini.json (TTS_SPEED ignoré : le rythme se demande dans le style).
//
// TTS_PROVIDER=none : pas d'audio pré-généré, le lecteur utilise la voix du navigateur.
//
// Étapes à temps (beats) : un morceau par temps, recollés en un mp3 ; le manifest note le début de chaque
// temps (marks). La pause aux jonctions est celle que la voix fait entre deux phrases, mesurée une fois par
// voix (.cache/tts-pauses.json) : rien à régler en changeant de fournisseur. Forcer : TTS_JOIN_GAP=0.6.
import { readFileSync, writeFileSync, mkdirSync, existsSync, rmSync, mkdtempSync } from 'node:fs';
import { join, resolve, dirname } from 'node:path';
import { tmpdir } from 'node:os';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
import { spawn, type ChildProcessWithoutNullStreams } from 'node:child_process';
import { cpus } from 'node:os';
import { type Scenario, beatOffsets, spokenText } from '../player/src/scenario.ts';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');

/** Lance une commande sans bloquer (plusieurs ffmpeg tournent en même temps). */
function run(cmd: string, args: string[], { input, check = true }: { input?: string; check?: boolean } = {}): Promise<{ stdout: string; stderr: string }> {
  return new Promise((resolve, reject) => {
    const p = spawn(cmd, args);
    let stdout = '', stderr = '';
    p.stdout.on('data', (d) => (stdout += d));
    p.stderr.on('data', (d) => (stderr += d));
    p.on('error', (e) => reject(new Error(`${cmd} introuvable (${e.message}). Lancer avec RDJ_IMAGE=tts.`)));
    p.on('close', (code) => (code === 0 || !check ? resolve({ stdout, stderr }) : reject(new Error(`${cmd} a échoué :\n${stderr}`))));
    if (input !== undefined) p.stdin.end(input); else p.stdin.end();
  });
}

const toMp3 = (src: string, dst: string) =>
  run('ffmpeg', ['-y', '-loglevel', 'error', '-i', src, '-ac', '1', '-codec:a', 'libmp3lame', '-b:a', '64k', dst]);

/** Processus Piper persistant : une requête JSON par ligne, voix gardées en mémoire. */
class PiperWorker {
  private proc: ChildProcessWithoutNullStreams;
  private pending = new Map<number, { resolve: () => void; reject: (e: Error) => void }>();
  private buf = '';
  private seq = 0;
  load = 0;
  constructor(threads: number) {
    this.proc = spawn('python3', [join(ROOT, 'scripts/piper-server.py')], { env: { ...process.env, PIPER_THREADS: String(threads) } });
    this.proc.stdout.on('data', (d) => {
      this.buf += d;
      let i;
      while ((i = this.buf.indexOf('\n')) >= 0) {
        const res = JSON.parse(this.buf.slice(0, i));
        this.buf = this.buf.slice(i + 1);
        const p = this.pending.get(res.id);
        this.pending.delete(res.id);
        this.load--;
        if (res.ok) p?.resolve(); else p?.reject(new Error(`piper : ${res.error}`));
      }
    });
    let err = '';
    this.proc.stderr.on('data', (d) => (err = (err + d).slice(-4000)));
    this.proc.on('error', (e) => this.fail(new Error(`python3 introuvable (${e.message}). Lancer avec RDJ_IMAGE=tts.`)));
    this.proc.on('close', (code) => this.fail(new Error(`serveur Piper arrêté (code ${code}) :\n${err}`)));
  }
  private fail(e: Error) {
    for (const p of this.pending.values()) p.reject(e);
    this.pending.clear();
  }
  request(req: Record<string, unknown>): Promise<void> {
    const id = ++this.seq;
    this.load++;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.proc.stdin.write(JSON.stringify({ ...req, id }) + '\n');
    });
  }
  close() { this.proc.stdin.end(); }
}

/** Piper : synthèse neuronale locale (gratuite). Voix téléchargées dans .cache/piper-voices. */
function piper(): TtsProvider {
  const dir = process.env.PIPER_VOICES_DIR ?? join(ROOT, '.cache/piper-voices');
  const voices: Record<string, string> = {
    fr: process.env.TTS_VOICE_FR ?? 'fr_FR-siwis-medium',
    en: process.env.TTS_VOICE_EN ?? 'en_US-lessac-medium',
  };
  // length-scale > 1 = plus lent. Un poil plus posé que le défaut pour un tutoriel.
  const lengthScale = String(1.08 / Number(process.env.TTS_SPEED ?? 1));
  const tmp = mkdtempSync(join(tmpdir(), 'rdj-tts-'));
  const downloads = new Map<string, Promise<unknown>>();
  const ensure = (name: string) => {
    if (existsSync(join(dir, `${name}.onnx`))) return Promise.resolve();
    if (!downloads.has(name)) {
      mkdirSync(dir, { recursive: true });
      console.log(`  téléchargement de la voix ${name}…`);
      downloads.set(name, run('python3', ['-m', 'piper.download_voices', '--download-dir', dir, name]));
    }
    return downloads.get(name)!;
  };
  const n = Math.max(1, Number(process.env.TTS_WORKERS ?? 2));
  const threads = Math.max(1, Number(process.env.PIPER_THREADS ?? Math.floor(cpus().length / n)));
  let workers: PiperWorker[] | null = null;
  let k = 0;
  return {
    id: `piper:${lengthScale}`,
    parallel: n,
    voiceFor: (lang) => voices[lang] ?? voices.en,
    async synthesize(text, lang) {
      const [name, speaker] = (voices[lang] ?? voices.en).split('#');
      await ensure(name);
      workers ??= Array.from({ length: n }, () => new PiperWorker(threads));
      const w = workers.reduce((a, b) => (b.load < a.load ? b : a));
      const out = join(tmp, `p${++k}.wav`);
      await w.request({ model: join(dir, `${name}.onnx`), text, out, length_scale: Number(lengthScale), sentence_silence: 0.25,
        speaker: speaker ? Number(speaker) : null });
      const bytes = new Uint8Array(readFileSync(out));
      rmSync(out, { force: true });
      return { bytes, ext: 'wav' };
    },
    close() { workers?.forEach((w) => w.close()); rmSync(tmp, { recursive: true, force: true }); },
  };
}

class VoiceMissing extends Error {}

/** Un fournisseur TTS : texte → audio (wav ou mp3). */
interface TtsProvider {
  id: string;
  /** Nombre de synthèses à lancer en même temps. */
  parallel: number;
  /** Identifiant de voix (entre dans le hash : changer de voix régénère tout). */
  voiceFor(lang: string): string;
  synthesize(text: string, lang: string): Promise<{ bytes: Uint8Array; ext: 'wav' | 'mp3' }>;
  close?(): void;
}

/** OpenAI Audio API (POST /v1/audio/speech). Modèle et voix configurables par env. */
function openai(): TtsProvider {
  const key = process.env.OPENAI_API_KEY;
  if (!key) throw new Error('OPENAI_API_KEY manquant');
  const model = process.env.TTS_MODEL ?? 'gpt-4o-mini-tts';
  const voices: Record<string, string> = { fr: process.env.TTS_VOICE_FR ?? 'nova', en: process.env.TTS_VOICE_EN ?? 'nova' };
  const instructions: Record<string, string> = {
    fr: 'Voix chaleureuse et claire, rythme posé, comme un ami qui explique un jeu de société autour d’une table.',
    en: 'Warm, clear voice at a relaxed pace, like a friend explaining a board game at the table.',
  };
  return {
    id: `openai:${model}`,
    parallel: Number(process.env.TTS_WORKERS ?? 4),
    voiceFor: (lang) => voices[lang] ?? 'nova',
    async synthesize(text, lang) {
      const res = await fetch('https://api.openai.com/v1/audio/speech', {
        method: 'POST',
        headers: { Authorization: `Bearer ${key}`, 'Content-Type': 'application/json' },
        body: JSON.stringify({ model, voice: voices[lang] ?? 'nova', input: text, instructions: instructions[lang], response_format: 'mp3' }),
      });
      if (!res.ok) throw new Error(`OpenAI TTS ${res.status} : ${await res.text()}`);
      return { bytes: new Uint8Array(await res.arrayBuffer()), ext: 'mp3' };
    },
  };
}

/** Gemini API (POST /v1beta/interactions). Le texte est lu mot pour mot ; voix et ton : scripts/voix-gemini.json.
 *  La voix décrite y est créée (POST /v1beta/voices) sur le projet de la clé au premier usage, et son identifiant
 *  gardé dans .cache/gemini-voices.json (par empreinte de clé : un autre compte a ses propres voix).
 *  TTS_VOICE_FR / TTS_VOICE_EN : voix toute faite (Charon, Sulafat…) ou identifiant voice_… à la place. */
function gemini(): TtsProvider {
  const key = process.env.GEMINI_API_KEY;
  if (!key) throw new Error('GEMINI_API_KEY manquant');
  type LangConf = { voice: { gender?: string; language_code: string; description: string }; style: string };
  const conf = JSON.parse(readFileSync(join(ROOT, 'scripts/voix-gemini.json'), 'utf8')) as { model: string } & Record<string, LangConf>;
  const model = process.env.TTS_MODEL ?? conf.model;
  const lc = (lang: string): LangConf => conf[lang] ?? conf.en;
  const style = (lang: string) => process.env[`TTS_STYLE_${lang.toUpperCase()}`] ?? lc(lang).style;
  const fixed = (lang: string) => process.env[`TTS_VOICE_${lang.toUpperCase()}`];
  const sha = (x: string) => createHash('sha1').update(x).digest('hex').slice(0, 8);
  // Clé de cache d'une voix décrite : compte (empreinte de la clé) + description.
  const cacheFile = join(ROOT, '.cache', 'gemini-voices.json');
  const voiceKey = (lang: string) => `${createHash('sha256').update(key).digest('hex').slice(0, 12)}|${sha(JSON.stringify(lc(lang).voice))}`;
  const readCache = (): Record<string, string> => (existsSync(cacheFile) ? JSON.parse(readFileSync(cacheFile, 'utf8')) : {});
  const created = new Map<string, Promise<string>>();
  const designed = (lang: string, fresh = false): Promise<string> => {
    const k = voiceKey(lang);
    if (fresh) created.delete(k);
    if (!created.has(k)) created.set(k, (async () => {
      const known = readCache()[k];
      if (known && !fresh) return known;
      const v = lc(lang).voice;
      console.log(`  Gemini : création de la voix ${lang} (« ${v.description.slice(0, 60)}… »)`);
      const res = await fetch('https://generativelanguage.googleapis.com/v1beta/voices', {
        method: 'POST',
        headers: { 'x-goog-api-key': key, 'Content-Type': 'application/json' },
        body: JSON.stringify({ store: true, voice: { type: 'prompted', display_name: `Regle du jeu ${lang}`,
          ...(v.gender ? { gender: v.gender } : {}), language_code: v.language_code, prompted: { input: v.description } } }),
      });
      if (!res.ok) throw new Error(`Gemini, création de voix ${res.status} : ${await res.text()}`);
      const id = ((await res.json()) as { id: string }).id;
      mkdirSync(dirname(cacheFile), { recursive: true });
      writeFileSync(cacheFile, JSON.stringify({ ...readCache(), [k]: id }, null, 2) + '\n');
      console.log(`  → ${id}`);
      return id;
    })());
    return created.get(k)!;
  };
  const voiceOf = async (lang: string, fresh = false) => fixed(lang) ?? designed(lang, fresh);
  const parallel = Math.max(1, Number(process.env.TTS_WORKERS ?? 2));
  const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));

  async function call(text: string, lang: string, voice: string): Promise<Uint8Array> {
    const body = JSON.stringify({
      model,
      input: [{ type: 'user_input', content: [{ type: 'text', text, annotations: [{ type: 'speech_metadata', style: style(lang) }] }] }],
      response_format: { type: 'audio', mime_type: 'audio/wav' },
      generation_config: { speech_config: [{ voice }] },
    });
    // Quota à la minute dépassé, panne passagère ou réponse sans audio : on attend et on recommence.
    const tries = 6;
    for (let i = 1; ; i++) {
      let error: string, retryAfter = 0;
      try {
        const res = await fetch('https://generativelanguage.googleapis.com/v1beta/interactions', {
          method: 'POST',
          headers: { 'x-goog-api-key': key!, 'Content-Type': 'application/json' },
          body,
          signal: AbortSignal.timeout(Math.max(120_000, text.length * 150)),   // jeu entier d'un bloc : plusieurs minutes
        });
        if (res.ok) {
          const json = await res.json() as { steps?: { type: string; content?: { type: string; data?: string }[] }[] };
          const data = (json.steps ?? []).filter((s) => s.type === 'model_output').flatMap((s) => s.content ?? [])
            .filter((c) => c.type === 'audio' && c.data).at(-1)?.data;
          if (data) return new Uint8Array(Buffer.from(data, 'base64'));
          error = 'réponse sans audio';
        } else {
          error = `${res.status} : ${await res.text()}`;
          // Voix créée sur un autre projet, ou effacée : on la recrée (voir synthesize).
          if ((res.status === 404 || res.status === 400 || res.status === 403) && /voice/i.test(error) && voice.startsWith('voice_') && !fixed(lang))
            throw new VoiceMissing(error);
          if (res.status !== 429 && res.status < 500) i = tries;   // clé, voix ou requête refusée : inutile d'insister
          retryAfter = Number(res.headers.get('retry-after')) || 0;
        }
      } catch (e) {
        if (e instanceof VoiceMissing) throw e;
        error = e instanceof Error ? e.message : String(e);
      }
      if (i >= tries) throw new Error(`Gemini TTS ${error}`);
      const secs = Math.min(60, Math.max(retryAfter, 2 ** i));
      console.log(`  Gemini : ${error.slice(0, 120).replace(/\s+/g, ' ')}… nouvel essai dans ${secs} s`);
      await wait(secs * 1000);
    }
  }

  // Les temps d'une étape partent tous ensemble : on limite ici le nombre d'appels simultanés.
  let active = 0;
  const queue: (() => void)[] = [];
  return {
    id: `gemini:${model}`,
    parallel,
    // Ce qui définit le son (pas l'identifiant, propre à chaque compte) : voix ou sa description, et le style.
    voiceFor: (lang) => `${fixed(lang) ?? `voix-${sha(JSON.stringify(lc(lang).voice)).slice(0, 6)}`}-${lang}-${sha(style(lang)).slice(0, 6)}`,
    async synthesize(text, lang) {
      if (active >= parallel) await new Promise<void>((r) => queue.push(r)); else active++;
      try {
        try {
          return { bytes: await call(text, lang, await voiceOf(lang)), ext: 'wav' };
        } catch (e) {
          if (!(e instanceof VoiceMissing)) throw e;
          console.log('  Gemini : voix inconnue de ce compte, nouvelle création');
          return { bytes: await call(text, lang, await voiceOf(lang, true)), ext: 'wav' };
        }
      } finally {
        const next = queue.shift();
        if (next) next(); else active--;
      }
    },
  };
}

const PROVIDERS: Record<string, () => TtsProvider> = { piper, openai, gemini };

/** by : fournisseur qui a produit le fichier ; text : empreinte du texte seul (sans la voix), pour savoir si un
 *  audio d'un autre fournisseur est encore à jour. */
type Manifest = Record<string, Record<string, { file: string; hash: string; by?: string; text?: string; marks?: number[]; pause?: number; cues?: string }>>;

// ---- Étapes à temps (beats) : un morceau par temps, recollés en un seul mp3, sans blanc audible.
// Indépendant du fournisseur : on coupe les silences au bord des morceaux, puis on remet entre deux morceaux
// la pause que CETTE voix fait naturellement entre deux phrases (mesurée une fois, en cache).

const SILENCE = '-45dB';
const CALIB_TEXT: Record<string, string> = {
  fr: 'Voici une première phrase pour mesurer la voix. Et voici la seconde, juste après.',
  en: 'Here is a first sentence to measure the voice. And here is the second one, right after.',
};

const probe = async (f: string) => {
  const r = await run('ffprobe', ['-v', 'error', '-show_entries', 'stream=sample_rate:format=duration', '-of', 'json', f]);
  const j = JSON.parse(r.stdout);
  return { duration: Number(j.format.duration), rate: Number(j.streams[0].sample_rate) };
};

/** Silences d'un fichier audio : [début, fin] en secondes. */
async function silences(f: string): Promise<[number, number][]> {
  const r = await run('ffmpeg', ['-hide_banner', '-i', f, '-af', `silencedetect=n=${SILENCE}:d=0.08`, '-f', 'null', '-'], { check: false });
  const out: [number, number][] = [];
  let start = 0;
  for (const line of (r.stderr ?? '').split('\n')) {
    const a = /silence_start: ([\d.]+)/.exec(line), b = /silence_end: ([\d.]+)/.exec(line);
    if (a) start = Number(a[1]);
    if (b) out.push([start, Number(b[1])]);
  }
  return out;
}

/** Pause naturelle de la voix entre deux phrases (secondes), mesurée une fois par voix et mise en cache. */
const pauses = new Map<string, Promise<number>>();
function sentencePause(provider: TtsProvider, lang: string): Promise<number> {
  if (!pauses.has(lang)) pauses.set(lang, measurePause(provider, lang));
  return pauses.get(lang)!;
}
async function measurePause(provider: TtsProvider, lang: string): Promise<number> {
  if (process.env.TTS_JOIN_GAP) return Number(process.env.TTS_JOIN_GAP);
  const cacheFile = join(ROOT, '.cache', 'tts-pauses.json');
  const cache: Record<string, number> = existsSync(cacheFile) ? JSON.parse(readFileSync(cacheFile, 'utf8')) : {};
  const key = `${provider.id}|${provider.voiceFor(lang)}|${lang}`;
  if (cache[key] !== undefined) return cache[key];
  const tmp = mkdtempSync(join(tmpdir(), 'rdj-calib-'));
  const a = await provider.synthesize(CALIB_TEXT[lang] ?? CALIB_TEXT.en, lang);
  const f = join(tmp, `calib.${a.ext}`);
  writeFileSync(f, a.bytes);
  const { duration } = await probe(f);
  // La plus longue pause intérieure (ni au début ni à la fin) = la pause entre les deux phrases.
  const inner = (await silences(f)).filter(([a, b]) => a > 0.05 && b < duration - 0.05).map(([a, b]) => b - a);
  const pause = inner.length ? Math.round(Math.max(...inner) * 1000) / 1000 : 0.5;
  rmSync(tmp, { recursive: true, force: true });
  cache[key] = pause;
  mkdirSync(dirname(cacheFile), { recursive: true });
  writeFileSync(cacheFile, JSON.stringify(cache, null, 2) + '\n');
  console.log(`  pause entre deux phrases (${key}) : ${pause} s`);
  return pause;
}

/** Étape à temps : un morceau par temps, bords nettoyés, recollés avec la pause naturelle ; renvoie le début de chaque temps. */
async function synthesizeBeats(provider: TtsProvider, chunks: string[], lang: string, pause: number): Promise<{ bytes: Uint8Array; marks: number[] }> {
  const tmp = mkdtempSync(join(tmpdir(), 'rdj-beats-'));
  const trim = `silenceremove=start_periods=1:start_threshold=${SILENCE}`;
  // Un temps calé sur la fin de la dernière phrase laisse un dernier morceau vide : sa marque = fin de la voix.
  const tailMark = chunks[chunks.length - 1] === '';
  if (tailMark) chunks = chunks.slice(0, -1);
  // Les morceaux sont synthétisés en même temps (les processus Piper se les partagent).
  const parts = await Promise.all(chunks.map(async (c, i) => {
    const a = await provider.synthesize(c, lang);
    const raw = join(tmp, `c${i}-raw.${a.ext}`), wav = join(tmp, `c${i}.wav`);
    writeFileSync(raw, a.bytes);
    // On garde le silence du tout début et de la toute fin ; on coupe ceux des jonctions.
    const filters = [
      ...(i > 0 ? [trim] : []),
      ...(i < chunks.length - 1 ? ['areverse', trim, 'areverse'] : []),
    ];
    await run('ffmpeg', ['-y', '-loglevel', 'error', '-i', raw, ...(filters.length ? ['-af', filters.join(',')] : []), '-ac', '1', wav]);
    return wav;
  }));
  const info = await Promise.all(parts.map(probe));
  const marks: number[] = [];
  const inputs: string[] = [];
  let n = 0, t = 0;
  const labels: string[] = [];
  parts.forEach((f, i) => {
    if (i > 0) {
      inputs.push('-f', 'lavfi', '-t', String(pause), '-i', `anullsrc=r=${info[0].rate}:cl=mono`);
      labels.push(`[${n++}:a]`);
      t += pause;
      marks.push(Math.round(t * 1000) / 1000);
    }
    inputs.push('-i', f);
    labels.push(`[${n++}:a]`);
    t += info[i].duration;
  });
  const out = join(tmp, 'out.mp3');
  await run('ffmpeg', ['-y', '-loglevel', 'error', ...inputs, '-filter_complex', `${labels.join('')}concat=n=${labels.length}:v=0:a=1`,
    '-ac', '1', '-codec:a', 'libmp3lame', '-b:a', '64k', out]);
  if (tailMark) marks.push(Math.round((await probe(out)).duration * 1000) / 1000);
  const bytes = new Uint8Array(readFileSync(out));
  rmSync(tmp, { recursive: true, force: true });
  return { bytes, marks };
}

async function main() {
  const args = process.argv.slice(2);
  // --gemini : texte validé, voix Gemini (scripts/voix-gemini.json), un seul audio par langue (--whole) sauf --sample.
  // Payant : seulement si demandé en toutes lettres, jamais par une variable d'environnement oubliée.
  if (process.env.TTS_PROVIDER === 'gemini' && !args.includes('--gemini')) {
    throw new Error('TTS_PROVIDER=gemini ignoré : Gemini (payant) se demande avec --gemini. Retirer la variable (unset TTS_PROVIDER) pour Piper.');
  }
  const providerId = args.includes('--gemini') ? 'gemini' : (process.env.TTS_PROVIDER ?? 'piper');
  if (providerId === 'none') {
    console.log('TTS_PROVIDER=none : pas d’audio pré-généré, le lecteur utilisera la voix du navigateur.');
    return;
  }
  const make = PROVIDERS[providerId];
  if (!make) throw new Error(`Fournisseur inconnu « ${providerId} » (${Object.keys(PROVIDERS).join(', ')}, none)`);
  const provider = make();

  try {
    await generate(provider, args);
  } finally {
    provider.close?.();
  }
}

/** Écrit l'audio d'un fournisseur en mp3 (encodage si besoin). */
async function writeMp3(a: { bytes: Uint8Array; ext: string }, file: string) {
  if (a.ext === 'mp3') return writeFileSync(file, a.bytes);
  const src = `${file}.${a.ext}`;
  writeFileSync(src, a.bytes);
  try { await toMp3(src, file); } finally { rmSync(src, { force: true }); }
}

/** Exécute les tâches avec au plus `n` en cours à la fois. */
async function pool<T>(items: T[], n: number, fn: (x: T) => Promise<void>) {
  let i = 0;
  await Promise.all(Array.from({ length: Math.min(n, items.length) }, async () => {
    while (i < items.length) await fn(items[i++]);
  }));
}

/** Ce que dit la voix pour une étape : titre du chapitre en tête de sa première étape, puis la narration ;
 *  offsets = début de chaque temps dans ce texte ; chunks = morceaux à synthétiser séparément (étape à temps) ;
 *  hash = empreinte de l'audio attendu (texte, découpage, voix). */
function stepPlan(provider: TtsProvider, sc: Scenario, i: number, lang: string) {
  const { text, shift } = spokenText(sc, i, lang);
  // Temps : la narration est coupée au début de chaque temps (début de phrase).
  const offsets = (beatOffsets(sc.steps[i], lang) ?? []).map((o) => o + shift);
  const cuts = [0, ...offsets, text.length];
  const chunks = offsets.length ? cuts.slice(0, -1).map((c, j) => text.slice(c, cuts[j + 1]).trim()) : [];
  const key = chunks.length ? `${chunks.join('␞')}|beats` : text;
  const hash = createHash('sha1').update(`${provider.id}|${provider.voiceFor(lang)}|${key}`).digest('hex').slice(0, 12);
  const textHash = createHash('sha1').update(text).digest('hex').slice(0, 12);
  return { text, offsets, chunks, hash, textHash };
}

/** Un seul audio pour tout le jeu (par langue), puis recoupé en un mp3 par étape avec ses temps.
 *  L'audio brut est gardé dans .cache/tts-whole/ : relancer ne rappelle pas le fournisseur si le texte n'a pas
 *  changé. --audio <wav> : recouper un audio fourni (essais). Les empreintes du manifest sont celles du mode
 *  par étape : une retouche de texte ne régénère ensuite que l'étape touchée. */
async function generateWhole(provider: TtsProvider, sc: Scenario, slug: string, langs: string[], audioOpt?: string) {
  const dir = join(ROOT, 'games', slug);
  const manifestPath = join(dir, 'audio', 'manifest.json');
  const manifest: Manifest = existsSync(manifestPath) ? JSON.parse(readFileSync(manifestPath, 'utf8')) : {};
  const report: string[] = [];
  for (const lang of langs) {
    // Texte complet : étapes séparées par un saut de paragraphe (la voix y marque une vraie pause).
    const SEP = process.env.TTS_STEP_BREAK ?? '\n\n';
    const steps: { id: string; start: number; end: number; offsets: number[]; hash: string; textHash: string; first: string }[] = [];
    let full = '';
    for (const [i, step] of sc.steps.entries()) {
      if (!step.narration[lang]) continue;
      const p = stepPlan(provider, sc, i, lang);
      if (full) full += SEP;
      steps.push({ id: step.id, start: full.length, end: full.length + p.text.length, offsets: p.offsets, hash: p.hash, textHash: p.textHash,
        first: p.text.split(/\s+/).slice(0, 5).join(' ') });
      full += p.text;
    }
    // Repères : début de chaque étape, puis début (ou fin de la voix) de chaque temps.
    const anchors: { char: number; end: boolean }[] = [];
    const stepAnchor: number[] = [], beatAnchors: number[][] = [];
    for (const s of steps) {
      stepAnchor.push(anchors.push({ char: s.start, end: false }) - 1);
      beatAnchors.push(s.offsets.map((o) => anchors.push({ char: s.start + o, end: s.start + o >= s.end }) - 1));
    }

    let audio = audioOpt;
    if (!audio) {
      const key = createHash('sha1').update(`${provider.id}|${provider.voiceFor(lang)}|${full}`).digest('hex').slice(0, 12);
      audio = join(ROOT, '.cache', 'tts-whole', `${slug}-${lang}-${key}.wav`);
      if (existsSync(audio)) console.log(`${lang} : audio déjà généré pour ce texte (${audio.replace(ROOT + '/', '')})`);
      else {
        console.log(`${lang} : un seul appel pour ${steps.length} étapes (${full.length} caractères)…`);
        const t0 = Date.now();
        const a = await provider.synthesize(full, lang);
        mkdirSync(dirname(audio), { recursive: true });
        if (a.ext === 'wav') writeFileSync(audio, a.bytes);
        else { writeFileSync(`${audio}.${a.ext}`, a.bytes); await run('ffmpeg', ['-y', '-loglevel', 'error', '-i', `${audio}.${a.ext}`, audio]); rmSync(`${audio}.${a.ext}`); }
        console.log(`  reçu en ${((Date.now() - t0) / 1000).toFixed(0)} s → ${audio.replace(ROOT + '/', '')}`);
      }
    }

    console.log(`${lang} : repérage des mots (Whisper)…`);
    const r = await run('python3', [join(ROOT, 'scripts/align.py')], { input: JSON.stringify({
      audio, lang, text: full, anchors, steps: steps.map((s, k) => ({ start: s.start, end: s.end, anchor: stepAnchor[k] })) }) });
    writeFileSync(audio.replace(/\.wav$/, '') + '.align.json', r.stdout);   // détail du repérage, pour enquêter
    const al = JSON.parse(r.stdout) as { duration: number; anchors: { speech: number; cut: number; sure: boolean; word: string; snapped?: boolean }[];
      steps: { similarity: number; heard: string; voice: [number, number] }[] };

    mkdirSync(join(dir, 'audio', lang), { recursive: true });
    const entries: Manifest[string] = {};
    const doubts: { k: number; line: string; start: boolean; beats: { mark: number; end: boolean; char: number }[]; text: boolean }[] = [];
    const bounds: [number, number][] = [];
    await pool(steps.map((s, k) => ({ s, k })), 4, async ({ s, k }) => {
      // Au plus près de la voix, avec les marges d'une étape synthétisée seule (le lecteur ajoute son propre temps
      // entre deux étapes) ; jamais au-delà des coupes voisines ; court fondu pour ne pas trancher un souffle.
      const [v0, v1] = al.steps[k].voice;
      const from = Math.max(k === 0 ? 0 : al.anchors[stepAnchor[k]].cut, v0 - 0.2);
      const to = Math.min(k === steps.length - 1 ? al.duration : al.anchors[stepAnchor[k + 1]].cut, v1 + 0.25);
      bounds[k] = [from, to];
      const file = `${lang}/${s.id}.mp3`;
      await run('ffmpeg', ['-y', '-loglevel', 'error', '-i', audio!, '-ss', String(from), '-to', String(to),
        '-af', 'afade=t=in:d=0.02,areverse,afade=t=in:d=0.04,areverse',
        '-ac', '1', '-codec:a', 'libmp3lame', '-b:a', '64k', join(dir, 'audio', file)]);
      const marks = beatAnchors[k].map((a) => Math.round((al.anchors[a].speech - from) * 1000) / 1000);
      entries[s.id] = { file, hash: s.hash, by: provider.id, text: s.textHash, ...(marks.length ? { marks, cues: s.offsets.join(',') } : {}) };
      // Le début de la toute première étape n'est pas une coupe (le fichier commence au début de l'audio).
      const unsure = [...(k ? [stepAnchor[k]] : []), ...beatAnchors[k]].filter((a) => !al.anchors[a].sure).map((a) => `« ${al.anchors[a].word || 'fin de la voix'} »`);
      const sim = al.steps[k].similarity;
      if (sim < 0.8 || unsure.length) doubts.push({ k, start: k > 0 && !al.anchors[stepAnchor[k]].sure, text: sim < 0.8,
        beats: beatAnchors[k].map((a, j) => ({ a, mark: marks[j] })).filter((b) => !al.anchors[b.a].sure)
          .map((b) => ({ mark: b.mark, end: anchors[b.a].end, char: anchors[b.a].char })),
        line: `  ${s.id} : ${sim < 0.8 ? `texte reconnu à ${Math.round(sim * 100)} % (entendu : « ${al.steps[k].heard.slice(0, 90)}… ») ` : ''}${unsure.length ? `repère incertain ${unsure.join(', ')}` : ''}` });
    });
    // Pause d'origine entre deux étapes, retirée des fichiers : le lecteur la respecte à l'enchaînement.
    steps.forEach((s, k) => { if (k + 1 < steps.length) entries[s.id].pause = Math.round(Math.max(0, bounds[k + 1][0] - bounds[k][1]) * 1000) / 1000; });
    // Ordre des étapes, et étapes disparues supprimées.
    for (const [id, e] of Object.entries(manifest[lang] ?? {})) if (!(id in entries)) rmSync(join(dir, 'audio', e.file), { force: true });
    manifest[lang] = Object.fromEntries(steps.map((s) => [s.id, entries[s.id]]));
    writeFileSync(manifestPath, JSON.stringify(manifest, null, 2) + '\n');

    report.push(`${lang} : ${steps.length} étapes recoupées dans ${Math.round(al.duration)} s d'audio, ${doubts.length} à vérifier`);
    const resolved = al.anchors.filter((a) => a.snapped).length;
    if (resolved) report.push(`  (${resolved} repère(s) non reconnu(s) par Whisper, recalé(s) sans ambiguïté sur la pause entre deux phrases)`);
    // Chaque alerte avec de quoi l'écouter : la transition (fin de l'étape d'avant puis début de celle-ci), le temps
    // incertain dans son contexte, ou toute l'étape si son texte n'est pas reconnu.
    const play = `ffplay -v error -nodisp -autoexit`;
    const mp3 = (k: number) => `games/${slug}/audio/${lang}/${steps[k].id}.mp3`;
    const sec = (x: number) => Math.max(0, Math.round(x * 100) / 100);
    // Chaque extrait est annoncé dans le terminal (printf) avec le texte attendu, pour savoir quoi écouter et où
    // passe la séparation entre deux fichiers.
    const shq = (x: string) => `'${x.replace(/'/g, `'\\''`)}'`;
    const say = (label: string, text: string) => `printf '%s\\n' ${shq(`▶ ${label} — attendu : « ${text} »`)}`;
    const words = (a: number, b: number) => full.slice(a, b).trim().split(/\s+/);
    const head = (c: number, end: number, n = 8) => { const w = words(c, end); return w.slice(0, n).join(' ') + (w.length > n ? '…' : ''); };
    const tail = (k: number, n = 8) => { const w = words(steps[k].start, steps[k].end); return (w.length > n ? '…' : '') + w.slice(-n).join(' '); };
    for (const d of doubts.sort((x, y) => x.k - y.k)) {
      report.push(d.line);
      const cmds: string[] = [];
      const s = steps[d.k];
      if (d.start) {
        const prevLen = bounds[d.k - 1][1] - bounds[d.k - 1][0];
        cmds.push(`${say(`fin de ${steps[d.k - 1].id}`, tail(d.k - 1))}; ${play} -ss ${sec(prevLen - 3)} ${mp3(d.k - 1)}; `
          + `${say(`début de ${s.id}`, head(s.start, s.end))}; ${play} -t 4 ${mp3(d.k)}`);
      }
      for (const b of d.beats) {
        cmds.push(b.end
          ? `${say(`fin de la voix de ${s.id} (repère à ${b.mark} s, la voix s'arrête juste avant la fin de l'extrait)`, tail(d.k))}; ${play} -ss ${sec(b.mark - 2.5)} ${mp3(d.k)}`
          : `${say(`temps de ${s.id} à ${b.mark} s (doit tomber 1,5 s après le début de l'extrait)`, head(b.char, s.end))}; ${play} -ss ${sec(b.mark - 1.5)} -t 4 ${mp3(d.k)}`);
      }
      if (d.text) cmds.push(`${say(`toute l'étape ${s.id} (mot sauté, répété ou en trop ?)`, full.slice(s.start, s.end))}; ${play} ${mp3(d.k)}`);
      report.push(...cmds.map((c) => `    ${c}`));
    }
    if (doubts.length) continue;
    // Rien à signaler : quelques repères à écouter pour l'étalonnage (les temps d'abord, puis des débuts d'étapes répartis).
    const picks = [...steps.flatMap((s, k) => beatAnchors[k].map((a, j) => ({ s, k, a, mark: entries[s.id].marks![j] })))
      .filter((p) => al.anchors[p.a].word).slice(0, 2),
      ...[1, 2, 3].map((q) => Math.floor((q * steps.length) / 4)).map((k) => ({ s: steps[k], k, a: stepAnchor[k], mark: 0 }))];
    report.push(`  À écouter pour vérifier le calage (chaque extrait doit commencer pile sur les mots indiqués) :`);
    for (const p of picks) {
      report.push(`    ffplay -v error -nodisp -autoexit ${p.mark ? `-ss ${p.mark} ` : ''}games/${slug}/audio/${lang}/${p.s.id}.mp3   # « ${p.mark ? al.anchors[p.a].word : p.s.first}… »`);
    }
  }
  console.log(report.join('\n'));
}

/** --recaler : temps (beats) ajoutés ou déplacés sans toucher à l'audio. Whisper retrouve le début de chaque
 *  phrase dans le mp3 existant de l'étape et le manifest reçoit les nouveaux repères. Aucun appel externe, aucun
 *  mp3 réécrit. Une étape sans fichier, ou dont le texte a changé depuis, est laissée de côté (à régénérer). */
async function realign(provider: TtsProvider, sc: Scenario, slug: string, langs: string[], args: string[]) {
  const dir = join(ROOT, 'games', slug);
  const manifestPath = join(dir, 'audio', 'manifest.json');
  if (!existsSync(manifestPath)) throw new Error('pas d’audio à recaler');
  const manifest: Manifest = JSON.parse(readFileSync(manifestPath, 'utf8'));
  for (const lang of langs) {
    const jobs: { id: string; text: string; offsets: number[]; hash: string; textHash: string }[] = [];
    const skipped: string[] = [];
    for (const [i, step] of sc.steps.entries()) {
      const e = manifest[lang]?.[step.id];
      if (!e || !step.narration[lang]) continue;
      const p = stepPlan(provider, sc, i, lang);
      if (!p.offsets.length) { if (e.marks) { delete e.marks; } continue; }
      if (!existsSync(join(dir, 'audio', e.file)) || (e.text && e.text !== p.textHash)) { skipped.push(step.id); continue; }
      // Déjà recalée pour ces mêmes temps : rien à refaire (sauf --force).
      if (!args.includes('--force') && e.cues === p.offsets.join(',') && e.marks?.length === p.offsets.length) continue;
      jobs.push({ id: step.id, text: p.text, offsets: p.offsets, hash: p.hash, textHash: p.textHash });
    }
    if (!jobs.length) { console.log(`${lang} : temps déjà à jour${skipped.length ? `, ${skipped.length} laissée(s) de côté : ${skipped.join(', ')}` : ''}`); continue; }
    console.log(`${lang} : repérage des temps dans ${jobs.length} étape(s) (Whisper)…`);
    const r = await run('python3', [join(ROOT, 'scripts/align.py')], { input: JSON.stringify(jobs.map((j) => {
      const e = manifest[lang][j.id];
      return { audio: join(dir, 'audio', e.file), lang, text: j.text,
        anchors: j.offsets.map((o) => ({ char: o, end: o >= j.text.length })) };
    })) });
    const res = JSON.parse(r.stdout) as { anchors: { speech: number; sure: boolean; word: string }[] }[];
    const doubts: string[] = [];
    jobs.forEach((j, k) => {
      const e = manifest[lang][j.id];
      e.marks = res[k].anchors.map((a) => Math.round(a.speech * 1000) / 1000);
      e.cues = j.offsets.join(',');
      // Audio Piper : l'empreinte suit le nouveau découpage, pour qu'une prochaine génération ne refasse pas l'étape.
      if (!e.by?.startsWith('gemini')) { e.hash = j.hash; e.text = j.textHash; e.by ??= provider.id; }
      const unsure = res[k].anchors.filter((a) => !a.sure).map((a) => `« ${a.word || 'fin'} »`);
      if (unsure.length) doubts.push(`  ${j.id} : repère incertain ${unsure.join(', ')}`);
    });
    writeFileSync(manifestPath, JSON.stringify(manifest, null, 2) + '\n');
    console.log(`${lang} : ${jobs.length} étape(s) recalée(s), ${doubts.length} à vérifier${skipped.length ? `, ${skipped.length} laissée(s) de côté (fichier absent ou texte modifié : ${skipped.join(', ')})` : ''}`);
    if (doubts.length) console.log(doubts.join('\n'));
  }
}

async function generate(provider: TtsProvider, args: string[]) {
  // Échantillon : --sample <lang> "<texte>" → .cache/tts-samples/<voix>.mp3
  if (args.includes('--sample')) {
    const [lang, text] = args.slice(args.indexOf('--sample') + 1);
    if (!lang || !text) { console.error('Usage : npm run tts -- --sample <lang> "<texte>"'); process.exit(1); }
    const out = join(ROOT, '.cache/tts-samples');
    mkdirSync(out, { recursive: true });
    const file = join(out, `${provider.voiceFor(lang).replace(/[^\w.-]+/g, '_')}.mp3`);
    await writeMp3(await provider.synthesize(text, lang), file);
    console.log(file.replace(ROOT + '/', ''));
    return;
  }

  const slug = args.find((a, i) => !a.startsWith('--') && args[i - 1] !== '--lang' && args[i - 1] !== '--audio');
  const langOpt = args.includes('--lang') ? args[args.indexOf('--lang') + 1] : undefined;
  const force = args.includes('--force');
  if (!slug) { console.error('Usage : npm run tts -- <slug> [--lang fr] [--force] [--whole [--audio bloc.wav]]'); process.exit(1); }

  const dir = join(ROOT, 'games', slug);
  const sc: Scenario = JSON.parse(readFileSync(join(dir, 'scenario.json'), 'utf8'));
  if (args.includes('--recaler')) return realign(provider, sc, slug, langOpt ? [langOpt] : sc.game.languages, args);
  if (args.includes('--whole') || (provider.id.startsWith('gemini') && !args.includes('--par-etape'))) {
    const audioOpt = args.includes('--audio') ? resolve(args[args.indexOf('--audio') + 1]) : undefined;
    return generateWhole(provider, sc, slug, langOpt ? [langOpt] : sc.game.languages, audioOpt);
  }
  const manifestPath = join(dir, 'audio', 'manifest.json');
  const manifest: Manifest = existsSync(manifestPath) ? JSON.parse(readFileSync(manifestPath, 'utf8')) : {};
  const langs = langOpt ? [langOpt] : sc.game.languages;
  const started = Date.now();
  let kept = 0;

  // Toutes les étapes à (re)générer, toutes langues confondues : elles tournent en parallèle.
  type Job = { lang: string; id: string; text: string; chunks: string[]; hash: string; textHash: string; file: string };
  // Audio Gemini (texte validé, payant) : un brouillon Piper ne l'écrase pas, sauf --remplacer. Les étapes dont le
  // texte a changé depuis sont signalées.
  const keepGemini = !provider.id.startsWith('gemini') && !args.includes('--remplacer');
  const stale: string[] = [];
  const jobs: Job[] = [];
  const next: Manifest = {};
  for (const lang of langs) {
    mkdirSync(join(dir, 'audio', lang), { recursive: true });
    const current = manifest[lang] ?? {};
    next[lang] = {};
    for (const [i, step] of sc.steps.entries()) {
      if (!step.narration[lang]) continue;
      const { text, chunks, hash, textHash } = stepPlan(provider, sc, i, lang);
      const file = `${lang}/${step.id}.mp3`;
      next[lang][step.id] = current[step.id];                 // ordre des étapes ; remplacé si régénéré
      if (keepGemini && current[step.id]?.by?.startsWith('gemini') && existsSync(join(dir, 'audio', file))) {
        kept++;
        if (current[step.id].text !== textHash) stale.push(`${lang} ${step.id}`);
        continue;
      }
      if (!force && current[step.id]?.hash === hash && existsSync(join(dir, 'audio', file))) { kept++; continue; }
      jobs.push({ lang, id: step.id, text, chunks, hash, textHash, file });
    }
  }

  let done = 0;
  const save = () => {
    const out: Manifest = { ...manifest };
    for (const lang of langs) out[lang] = Object.fromEntries(Object.entries(next[lang]).filter(([, e]) => e));
    writeFileSync(manifestPath, JSON.stringify(out, null, 2) + '\n');
  };
  // Deux étapes par processus de synthèse : l'encodage ffmpeg de l'une recouvre la synthèse de l'autre.
  await pool(jobs, provider.parallel * 2, async (j) => {
    const path = join(dir, 'audio', j.file);
    if (j.chunks.length) {
      const { bytes, marks } = await synthesizeBeats(provider, j.chunks, j.lang, await sentencePause(provider, j.lang));
      writeFileSync(path, bytes);
      next[j.lang][j.id] = { file: j.file, hash: j.hash, by: provider.id, text: j.textHash, marks };
    } else {
      await writeMp3(await provider.synthesize(j.text, j.lang), path);
      next[j.lang][j.id] = { file: j.file, hash: j.hash, by: provider.id, text: j.textHash };
    }
    console.log(`  [${++done}/${jobs.length}] ${j.lang} ${j.id}`);
    save();                                                   // un arrêt en cours de route garde ce qui est fait
  });

  // Fichiers d'étapes disparues.
  for (const lang of langs) {
    for (const [id, e] of Object.entries(manifest[lang] ?? {})) {
      if (!(id in next[lang])) rmSync(join(dir, 'audio', e.file), { force: true });
    }
  }
  save();
  const secs = ((Date.now() - started) / 1000).toFixed(1);
  console.log(`Audio : ${jobs.length} généré(s), ${kept} inchangé(s) en ${secs} s → games/${slug}/audio/`);
  if (stale.length) console.log(`⚠ Audio Gemini gardé mais texte modifié depuis (${stale.length}) : ${stale.join(', ')}.\n` +
    `  Refaire la voix Gemini (sur demande, payant) : npm run tts -- ${slug} --gemini ; tout repasser en Piper : --remplacer.`);
}

main().catch((e) => { console.error(e instanceof Error ? e.message : e); process.exit(1); });
