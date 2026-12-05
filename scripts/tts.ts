// Génère l'audio des narrations : games/<slug>/audio/<lang>/<stepId>.mp3 + audio/manifest.json.
// Incrémental : une étape n'est régénérée que si son texte (ou la voix) a changé.
//
//   RDJ_IMAGE=tts bin/rdj npm run tts -- <slug> [--lang fr] [--force]          (Piper, local, défaut)
//   TTS_PROVIDER=openai OPENAI_API_KEY=… bin/rdj npm run tts -- <slug>
//   RDJ_IMAGE=tts bin/rdj npm run tts -- --sample fr "Texte à essayer"      (→ .cache/tts-samples/)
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
import { spawnSync } from 'node:child_process';
import { type Scenario, beatOffsets, spokenText } from '../player/src/scenario.ts';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');

function run(cmd: string, args: string[], input?: string) {
  const r = spawnSync(cmd, args, { input, encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });
  if (r.error) throw new Error(`${cmd} introuvable (${r.error.message}). Lancer avec RDJ_IMAGE=tts.`);
  if (r.status !== 0) throw new Error(`${cmd} a échoué :\n${r.stderr}`);
  return r;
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
  const ensure = (name: string) => {
    if (existsSync(join(dir, `${name}.onnx`))) return;
    mkdirSync(dir, { recursive: true });
    console.log(`  téléchargement de la voix ${name}…`);
    run('python3', ['-m', 'piper.download_voices', '--download-dir', dir, name]);
  };
  return {
    id: `piper:${lengthScale}`,
    voiceFor: (lang) => voices[lang] ?? voices.en,
    async synthesize(text, lang) {
      const [name, speaker] = (voices[lang] ?? voices.en).split('#');
      ensure(name);
      const wav = join(tmp, 'out.wav'), mp3 = join(tmp, 'out.mp3');
      run('piper', ['-m', join(dir, `${name}.onnx`), '-f', wav, '--length-scale', lengthScale, '--sentence-silence', '0.25',
        ...(speaker ? ['-s', speaker] : [])], text);
      run('ffmpeg', ['-y', '-loglevel', 'error', '-i', wav, '-ac', '1', '-codec:a', 'libmp3lame', '-b:a', '64k', mp3]);
      return new Uint8Array(readFileSync(mp3));
    },
  };
}

/** Un fournisseur TTS : texte → octets mp3. */
interface TtsProvider {
  id: string;
  /** Identifiant de voix (entre dans le hash : changer de voix régénère tout). */
  voiceFor(lang: string): string;
  synthesize(text: string, lang: string): Promise<Uint8Array>;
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
    voiceFor: (lang) => voices[lang] ?? 'nova',
    async synthesize(text, lang) {
      const res = await fetch('https://api.openai.com/v1/audio/speech', {
        method: 'POST',
        headers: { Authorization: `Bearer ${key}`, 'Content-Type': 'application/json' },
        body: JSON.stringify({ model, voice: voices[lang] ?? 'nova', input: text, instructions: instructions[lang], response_format: 'mp3' }),
      });
      if (!res.ok) throw new Error(`OpenAI TTS ${res.status} : ${await res.text()}`);
      return new Uint8Array(await res.arrayBuffer());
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

const probe = (f: string) => {
  const r = run('ffprobe', ['-v', 'error', '-show_entries', 'stream=sample_rate:format=duration', '-of', 'json', f]);
  const j = JSON.parse(r.stdout);
  return { duration: Number(j.format.duration), rate: Number(j.streams[0].sample_rate) };
};

/** Silences d'un fichier audio : [début, fin] en secondes. */
function silences(f: string): [number, number][] {
  const r = spawnSync('ffmpeg', ['-hide_banner', '-i', f, '-af', `silencedetect=n=${SILENCE}:d=0.08`, '-f', 'null', '-'], { encoding: 'utf8' });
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
async function sentencePause(provider: TtsProvider, lang: string): Promise<number> {
  if (process.env.TTS_JOIN_GAP) return Number(process.env.TTS_JOIN_GAP);
  const cacheFile = join(ROOT, '.cache', 'tts-pauses.json');
  const cache: Record<string, number> = existsSync(cacheFile) ? JSON.parse(readFileSync(cacheFile, 'utf8')) : {};
  const key = `${provider.id}|${provider.voiceFor(lang)}|${lang}`;
  if (cache[key] !== undefined) return cache[key];
  const tmp = mkdtempSync(join(tmpdir(), 'rdj-calib-'));
  const f = join(tmp, 'calib.mp3');
  writeFileSync(f, await provider.synthesize(CALIB_TEXT[lang] ?? CALIB_TEXT.en, lang));
  const { duration } = probe(f);
  // La plus longue pause intérieure (ni au début ni à la fin) = la pause entre les deux phrases.
  const inner = silences(f).filter(([a, b]) => a > 0.05 && b < duration - 0.05).map(([a, b]) => b - a);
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
  const parts: string[] = [];
  for (const [i, c] of chunks.entries()) {
    const raw = join(tmp, `c${i}.mp3`), wav = join(tmp, `c${i}.wav`);
    writeFileSync(raw, await provider.synthesize(c, lang));
    // On garde le silence du tout début et de la toute fin ; on coupe ceux des jonctions.
    const filters = [
      ...(i > 0 ? [trim] : []),
      ...(i < chunks.length - 1 ? ['areverse', trim, 'areverse'] : []),
    ];
    run('ffmpeg', ['-y', '-loglevel', 'error', '-i', raw, ...(filters.length ? ['-af', filters.join(',')] : []), '-ac', '1', wav]);
    parts.push(wav);
  }
  const info = parts.map(probe);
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
  run('ffmpeg', ['-y', '-loglevel', 'error', ...inputs, '-filter_complex', `${labels.join('')}concat=n=${labels.length}:v=0:a=1`,
    '-ac', '1', '-codec:a', 'libmp3lame', '-b:a', '64k', out]);
  if (tailMark) marks.push(Math.round(probe(out).duration * 1000) / 1000);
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

  // Échantillon : --sample <lang> "<texte>" → .cache/tts-samples/<voix>.mp3
  if (args[0] === '--sample') {
    const [, lang, text] = args;
    if (!lang || !text) { console.error('Usage : npm run tts -- --sample <lang> "<texte>"'); process.exit(1); }
    const out = join(ROOT, '.cache/tts-samples');
    mkdirSync(out, { recursive: true });
    const file = join(out, `${provider.voiceFor(lang).replace(/[^\w.-]+/g, '_')}.mp3`);
    writeFileSync(file, await provider.synthesize(text, lang));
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
  let made = 0, kept = 0;

  for (const lang of langs) {
    mkdirSync(join(dir, 'audio', lang), { recursive: true });
    const current = manifest[lang] ?? {};
    const next: Manifest[string] = {};
    for (const [i, step] of sc.steps.entries()) {
      if (!step.narration[lang]) continue;
      // Ce que dit la voix : titre du chapitre en tête de sa première étape, puis la narration.
      const { text, shift } = spokenText(sc, i, lang);
      // Temps : la narration est coupée au début de chaque temps (début de phrase).
      const offsets = (beatOffsets(step, lang) ?? []).map((o) => o + shift);
      const cuts = [0, ...offsets, text.length];
      const chunks = offsets.length ? cuts.slice(0, -1).map((c, j) => text.slice(c, cuts[j + 1]).trim()) : [];
      const key = chunks.length ? `${chunks.join('\u241e')}|beats` : text;
      const hash = createHash('sha1').update(`${provider.id}|${provider.voiceFor(lang)}|${key}`).digest('hex').slice(0, 12);
      const file = `${lang}/${step.id}.mp3`;
      if (!force && current[step.id]?.hash === hash && existsSync(join(dir, 'audio', file))) {
        next[step.id] = current[step.id];
        kept++;
        continue;
      }
      process.stdout.write(`  ${lang} ${step.id}… `);
      if (chunks.length) {
        const { bytes, marks } = await synthesizeBeats(provider, chunks, lang, await sentencePause(provider, lang));
        writeFileSync(join(dir, 'audio', file), bytes);
        next[step.id] = { file, hash, marks };
      } else {
        const bytes = await provider.synthesize(text, lang);
        writeFileSync(join(dir, 'audio', file), bytes);
        next[step.id] = { file, hash };
      }
      made++;
      console.log('ok');
    }
    // Fichiers d'étapes disparues.
    for (const [id, e] of Object.entries(current)) {
      if (!next[id]) rmSync(join(dir, 'audio', e.file), { force: true });
    }
    manifest[lang] = next;
    writeFileSync(manifestPath, JSON.stringify(manifest, null, 2) + '\n');
  }
  console.log(`Audio : ${made} généré(s), ${kept} inchangé(s) → games/${slug}/audio/`);
}

main().catch((e) => { console.error(e instanceof Error ? e.message : e); process.exit(1); });
