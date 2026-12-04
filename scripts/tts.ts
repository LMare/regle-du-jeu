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
import { readFileSync, writeFileSync, mkdirSync, existsSync, rmSync, mkdtempSync } from 'node:fs';
import { join, resolve, dirname } from 'node:path';
import { tmpdir } from 'node:os';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import type { Scenario } from '../player/src/scenario.ts';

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

type Manifest = Record<string, Record<string, { file: string; hash: string }>>;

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
    for (const step of sc.steps) {
      const text = step.narration[lang];
      if (!text) continue;
      const hash = createHash('sha1').update(`${provider.id}|${provider.voiceFor(lang)}|${text}`).digest('hex').slice(0, 12);
      const file = `${lang}/${step.id}.mp3`;
      if (!force && current[step.id]?.hash === hash && existsSync(join(dir, 'audio', file))) {
        next[step.id] = current[step.id];
        kept++;
        continue;
      }
      process.stdout.write(`  ${lang} ${step.id}… `);
      const bytes = await provider.synthesize(text, lang);
      writeFileSync(join(dir, 'audio', file), bytes);
      next[step.id] = { file, hash };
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
