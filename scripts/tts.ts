// Génère l'audio des narrations : games/<slug>/audio/<lang>/<stepId>.mp3 + audio/manifest.json.
// Incrémental : une étape n'est régénérée que si son texte (ou la voix) a changé.
//
//   RDJ_IMAGE=tts bin/rdj npm run tts -- <slug> [--lang fr] [--force]          (Piper, local, défaut)
//   TTS_PROVIDER=openai OPENAI_API_KEY=… bin/rdj npm run tts -- <slug>
//   RDJ_IMAGE=tts bin/rdj npm run tts -- --sample fr "Texte à essayer"      (→ .cache/tts-samples/)
//
// Vitesse : Piper tourne dans des processus Python persistants (scripts/piper-server.py) qui gardent les voix
// chargées ; plusieurs étapes sont synthétisées en parallèle. TTS_WORKERS (défaut 2) processus Piper,
// PIPER_THREADS threads ONNX chacun (défaut : cœurs / processus).
//
// Voix : TTS_VOICE_FR / TTS_VOICE_EN. Pour Piper : nom de voix, avec « #<n° de locuteur> »
// pour les voix multi-locuteurs (ex. fr_FR-upmc-medium#1). Vitesse : TTS_SPEED (défaut 1).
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

const PROVIDERS: Record<string, () => TtsProvider> = { piper, openai };

type Manifest = Record<string, Record<string, { file: string; hash: string; marks?: number[] }>>;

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
  const providerId = process.env.TTS_PROVIDER ?? 'piper';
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

async function generate(provider: TtsProvider, args: string[]) {
  // Échantillon : --sample <lang> "<texte>" → .cache/tts-samples/<voix>.mp3
  if (args[0] === '--sample') {
    const [, lang, text] = args;
    if (!lang || !text) { console.error('Usage : npm run tts -- --sample <lang> "<texte>"'); process.exit(1); }
    const out = join(ROOT, '.cache/tts-samples');
    mkdirSync(out, { recursive: true });
    const file = join(out, `${provider.voiceFor(lang).replace(/[^\w.-]+/g, '_')}.mp3`);
    await writeMp3(await provider.synthesize(text, lang), file);
    console.log(file.replace(ROOT + '/', ''));
    return;
  }

  const slug = args.find((a, i) => !a.startsWith('--') && args[i - 1] !== '--lang');
  const langOpt = args.includes('--lang') ? args[args.indexOf('--lang') + 1] : undefined;
  const force = args.includes('--force');
  if (!slug) { console.error('Usage : npm run tts -- <slug> [--lang fr] [--force]'); process.exit(1); }

  const dir = join(ROOT, 'games', slug);
  const sc: Scenario = JSON.parse(readFileSync(join(dir, 'scenario.json'), 'utf8'));
  const manifestPath = join(dir, 'audio', 'manifest.json');
  const manifest: Manifest = existsSync(manifestPath) ? JSON.parse(readFileSync(manifestPath, 'utf8')) : {};
  const langs = langOpt ? [langOpt] : sc.game.languages;
  const started = Date.now();
  let kept = 0;

  // Toutes les étapes à (re)générer, toutes langues confondues : elles tournent en parallèle.
  type Job = { lang: string; id: string; text: string; chunks: string[]; hash: string; file: string };
  const jobs: Job[] = [];
  const next: Manifest = {};
  for (const lang of langs) {
    mkdirSync(join(dir, 'audio', lang), { recursive: true });
    const current = manifest[lang] ?? {};
    next[lang] = {};
    for (const [i, step] of sc.steps.entries()) {
      if (!step.narration[lang]) continue;
      // Ce que dit la voix : titre du chapitre en tête de sa première étape, puis la narration.
      const { text, shift } = spokenText(sc, i, lang);
      // Temps : la narration est coupée au début de chaque temps (début de phrase).
      const offsets = (beatOffsets(step, lang) ?? []).map((o) => o + shift);
      const cuts = [0, ...offsets, text.length];
      const chunks = offsets.length ? cuts.slice(0, -1).map((c, j) => text.slice(c, cuts[j + 1]).trim()) : [];
      const key = chunks.length ? `${chunks.join('␞')}|beats` : text;
      const hash = createHash('sha1').update(`${provider.id}|${provider.voiceFor(lang)}|${key}`).digest('hex').slice(0, 12);
      const file = `${lang}/${step.id}.mp3`;
      next[lang][step.id] = current[step.id];                 // ordre des étapes ; remplacé si régénéré
      if (!force && current[step.id]?.hash === hash && existsSync(join(dir, 'audio', file))) { kept++; continue; }
      jobs.push({ lang, id: step.id, text, chunks, hash, file });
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
      next[j.lang][j.id] = { file: j.file, hash: j.hash, marks };
    } else {
      await writeMp3(await provider.synthesize(j.text, j.lang), path);
      next[j.lang][j.id] = { file: j.file, hash: j.hash };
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
}

main().catch((e) => { console.error(e instanceof Error ? e.message : e); process.exit(1); });
