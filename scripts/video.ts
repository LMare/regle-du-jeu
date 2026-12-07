// Enregistre le tutoriel d'un jeu en vidéo mp4 (image du lecteur + narration Piper), prête pour YouTube.
//   RDJ_IMAGE=video bin/rdj npm run video -- <slug> [--lang fr|en|all] [--portrait] [--from <stepId>] [--to <stepId>]
// Le lecteur joue le tutoriel en temps réel (?video=1 : plein écran, sans contrôles) ; Chromium headless
// capture l'écran (CDP screencast) et note l'instant où chaque mp3 démarre ; ffmpeg assemble les images
// et pose chaque mp3 à son instant. Il faut l'audio du jeu (npm run tts) dans la langue demandée.
// --portrait : 1080×1920 (Shorts) au lieu de 1920×1080.  --from/--to : extrait (pour tester vite).
// Sortie : videos/<slug>-<lang>[-portrait][-extrait].mp4 et .txt (titre + chapitres YouTube).
import { mkdirSync, rmSync, existsSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';
import { createServer } from 'vite';
import { chromium } from 'playwright';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const args = process.argv.slice(2);
const VALUED = /^--(lang|from|to)$/;
const slug = args.find((a, i) => !a.startsWith('--') && !VALUED.test(args[i - 1] ?? ''));
const opt = (name: string) => { const i = args.indexOf(`--${name}`); return i >= 0 ? args[i + 1] : undefined; };
const portrait = args.includes('--portrait');
// Visuels en test privé : masqués, sauf --test-art (vidéo pour soi, à ne pas publier).
const testArt = args.includes('--test-art');
// Viewport CSS × facteur d'échelle = taille de la vidéo. 1280×720 garde la mise en page du lecteur sur ordinateur.
const fmt = portrait
  ? { width: 432, height: 768, scale: 2.5, out: [1080, 1920] }
  : { width: 1280, height: 720, scale: 1.5, out: [1920, 1080] };
const FPS = 30;
const HOLD_START_MS = 1200; // première image tenue avant la voix
const HOLD_END_MS = 2500;   // dernière image tenue après la voix

const scPath = slug ? join(ROOT, 'games', slug, 'scenario.json') : '';
if (!slug || !existsSync(scPath)) {
  console.error('Usage : npm run video -- <slug> [--lang fr|en|all] [--portrait] [--from <stepId>] [--to <stepId>]');
  process.exit(1);
}
if (spawnSync('ffmpeg', ['-version']).status !== 0) {
  console.error('ffmpeg introuvable : lancer avec RDJ_IMAGE=video bin/rdj npm run video -- …');
  process.exit(1);
}

type Txt = Record<string, string>;
const sc = JSON.parse(readFileSync(scPath, 'utf8')) as {
  game: { title: Txt; tagline?: Txt; languages: string[]; artRights?: string };
  chapters: { id: string; title: Txt }[];
  steps: { id: string; chapter: string }[];
};
const tr = (x: Txt | undefined, l: string) => x?.[l] ?? x?.[sc.game.languages[0]] ?? '';
const manifestPath = join(ROOT, 'games', slug, 'audio', 'manifest.json');
const manifest = existsSync(manifestPath) ? JSON.parse(readFileSync(manifestPath, 'utf8')) as Record<string, Record<string, { file: string }>> : {};

const noArt = sc.game.artRights === 'test' && !testArt;
if (noArt) console.warn('visuels en test privé : vidéo sans visuels officiels (--test-art pour les garder, vidéo à ne pas publier)');
const langOpt = opt('lang') ?? 'fr';
const langs = langOpt === 'all' ? sc.game.languages : [langOpt];
const stepIndex = (id: string | undefined, dflt: number) => {
  if (id === undefined) return dflt;
  const i = sc.steps.findIndex((s) => s.id === id);
  if (i < 0) { console.error(`Étape inconnue : ${id}`); process.exit(1); }
  return i;
};
const from = stepIndex(opt('from'), 0);
const to = stepIndex(opt('to'), sc.steps.length - 1);
const excerpt = from > 0 || to < sc.steps.length - 1;

for (const l of langs) {
  if (!sc.game.languages.includes(l)) { console.error(`Langue absente du scénario : ${l}`); process.exit(1); }
  const missing = sc.steps.slice(from, to + 1).filter((s) => !manifest[l]?.[s.id]).map((s) => s.id);
  if (missing.length) {
    console.error(`Audio ${l} manquant pour ${missing.length} étape(s) (${missing.slice(0, 5).join(', ')}…) : lancer d'abord RDJ_IMAGE=tts bin/rdj npm run tts -- ${slug}`);
    process.exit(1);
  }
}

const PORT = 5198;
const server = await createServer({ configFile: join(ROOT, 'vite.config.ts'), server: { port: PORT, host: '127.0.0.1' }, logLevel: 'error' });
await server.listen();
const browser = await chromium.launch({ args: ['--autoplay-policy=no-user-gesture-required'] });

/** Mp3 lancés par le lecteur : instant de départ (ms, horloge murale) et durée réellement jouée. */
interface Played { src: string; t: number; played?: number }

try {
  for (const lang of langs) await record(lang);
} finally {
  await browser.close();
  await server.close();
}

async function record(lang: string) {
  const name = `${slug}-${lang}${portrait ? '-portrait' : ''}${excerpt ? '-extrait' : ''}`;
  const work = join(ROOT, '.cache', 'video', name);
  rmSync(work, { recursive: true, force: true });
  mkdirSync(work, { recursive: true });
  mkdirSync(join(ROOT, 'videos'), { recursive: true });
  const problems: string[] = [];

  const page = await browser.newPage({ viewport: { width: fmt.width, height: fmt.height }, deviceScaleFactor: fmt.scale });
  page.on('console', (m) => { if (m.type() === 'error') problems.push(`[console] ${m.text()}`); });
  page.on('pageerror', (e) => problems.push(`[page] ${e.message}`));
  // En chaîne : tsx ajouterait des appels __name() inconnus de la page dans une fonction.
  await page.addInitScript(`(() => {
    const log = window.__rdjAudio = [];
    const play = HTMLMediaElement.prototype.play;
    HTMLMediaElement.prototype.play = function () {
      const el = this;
      el.addEventListener('playing', () => {
        const e = { src: el.currentSrc || el.src, t: Date.now() };
        log.push(e);
        const stop = () => { if (e.played === undefined) e.played = el.currentTime; };
        el.addEventListener('pause', stop, { once: true });
        el.addEventListener('ended', stop, { once: true });
      }, { once: true });
      return play.call(el);
    };
  })();`);

  await page.goto(`http://127.0.0.1:${PORT}/?game=${slug}&lang=${lang}&video=1${noArt ? '&art=0' : ''}`);
  await page.waitForFunction(() => window.__rdj?.ready || window.__rdj?.error, null, { timeout: 15000 });
  const err = await page.evaluate(() => window.__rdj?.error);
  if (err) throw new Error(`Le lecteur n'a pas chargé le jeu : ${err}`);
  await page.evaluate((i) => window.__rdj!.go(i), from);
  await page.waitForTimeout(300);

  // Capture : une image à chaque changement d'écran, avec son instant.
  const frames: { file: string; t: number }[] = [];
  const cdp = await page.context().newCDPSession(page);
  cdp.on('Page.screencastFrame', (f: { data: string; sessionId: number; metadata: { timestamp?: number } }) => {
    cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {});
    const now = Date.now() / 1000;
    const ts = f.metadata.timestamp;
    const file = `f${String(frames.length).padStart(6, '0')}.jpg`;
    writeFileSync(join(work, file), Buffer.from(f.data, 'base64'));
    frames.push({ file, t: ts && Math.abs(ts - now) < 2 ? ts : now });
  });
  await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 92, maxWidth: fmt.out[0], maxHeight: fmt.out[1], everyNthFrame: 1 });
  const t0 = Date.now() / 1000;
  const total = to - from + 1;
  console.log(`▶ ${name} : ${total} étape(s), enregistrement en temps réel…`);

  await page.waitForTimeout(HOLD_START_MS);
  await page.evaluate(([a, b]) => window.__rdj!.play!(a, b), [from, to]);
  let lastCount = -1;
  while (await page.evaluate(() => window.__rdj!.playing!())) {
    const n = await page.evaluate(() => (window as unknown as { __rdjAudio: unknown[] }).__rdjAudio.length);
    if (n !== lastCount) { lastCount = n; process.stdout.write(`\r  étape ${Math.min(n, total)}/${total}`); }
    await page.waitForTimeout(500);
  }
  process.stdout.write('\n  montage ffmpeg…\n');
  await page.waitForTimeout(HOLD_END_MS);
  const t1 = Date.now() / 1000;
  await cdp.send('Page.stopScreencast');
  const audio = await page.evaluate(() => (window as unknown as { __rdjAudio: Played[] }).__rdjAudio);
  await page.close();

  if (!frames.length) throw new Error('Aucune image capturée.');
  if (audio.length < total) {
    problems.push(`${audio.length} mp3 joué(s) pour ${total} étape(s) : la voix a peut-être échoué (voir les erreurs ci-dessus).`);
  }

  // Images → liste ffmpeg (concat) : chaque image dure jusqu'à la suivante ; t0 = début de la vidéo.
  const start = Math.min(t0, frames[0].t);
  frames[0].t = start;
  const list = frames.map((f, i) => `file '${f.file}'\nduration ${(((frames[i + 1]?.t ?? t1) - f.t)).toFixed(4)}`);
  list.push(`file '${frames.at(-1)!.file}'`);
  writeFileSync(join(work, 'frames.txt'), list.join('\n') + '\n');

  // Voix : chaque mp3 posé à son instant de départ, coupé là où le lecteur l'a arrêté.
  const inputs: string[] = [];
  const chains: string[] = [];
  audio.forEach((a, k) => {
    const rel = decodeURIComponent(new URL(a.src).pathname).replace(/^\//, '');
    const file = join(ROOT, rel);
    if (!existsSync(file)) { problems.push(`mp3 introuvable : ${rel}`); return; }
    const ms = Math.max(0, Math.round((a.t / 1000 - start) * 1000));
    const trim = a.played ? `atrim=0:${a.played.toFixed(3)},asetpts=PTS-STARTPTS,` : '';
    inputs.push('-i', file);
    chains.push(`[${inputs.length / 2}:a]${trim}aresample=48000,aformat=channel_layouts=stereo,adelay=delays=${ms}:all=1[a${k}]`);
  });
  const nA = chains.length;
  const filter = nA
    ? `${chains.join(';')};${chains.map((_, k) => `[a${k}]`).join('')}amix=inputs=${nA}:normalize=0:dropout_transition=0,apad[aout]`
    : 'anullsrc=r=48000:cl=stereo[aout]';
  const [W, H] = fmt.out;
  const out = join(ROOT, 'videos', `${name}.mp4`);
  const ff = spawnSync('ffmpeg', [
    '-y', '-loglevel', 'error',
    '-f', 'concat', '-safe', '0', '-i', join(work, 'frames.txt'),
    ...inputs,
    '-filter_complex', `[0:v]fps=${FPS},scale=${W}:${H}:force_original_aspect_ratio=decrease,pad=${W}:${H}:(ow-iw)/2:(oh-ih)/2,format=yuv420p[vout];${filter}`,
    '-map', '[vout]', '-map', '[aout]',
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-tune', 'animation',
    '-c:a', 'aac', '-b:a', '192k',
    '-t', (t1 - start).toFixed(3), '-movflags', '+faststart',
    out,
  ], { stdio: ['ignore', 'inherit', 'inherit'] });
  if (ff.status !== 0) throw new Error(`ffmpeg a échoué (code ${ff.status}). Images conservées dans ${work}`);

  // Description YouTube : titre, accroche, chapitres (premier à 0:00 ; la voix d'une étape démarre ~0,7 s après elle).
  const stepStart = new Map<string, number>();
  for (const a of audio) {
    const id = /\/audio\/[^/]+\/(.+)\.mp3$/.exec(new URL(a.src).pathname)?.[1];
    if (id && !stepStart.has(decodeURIComponent(id))) stepStart.set(decodeURIComponent(id), Math.max(0, a.t / 1000 - start - 0.7));
  }
  const chapters: string[] = [];
  let prevChapter = '';
  for (const s of sc.steps.slice(from, to + 1)) {
    if (s.chapter === prevChapter) continue;
    prevChapter = s.chapter;
    const at = chapters.length ? stepStart.get(s.id) : 0;
    if (at === undefined) continue;
    chapters.push(`${clock(at)} ${tr(sc.chapters.find((c) => c.id === s.chapter)?.title, lang)}`);
  }
  const title = lang === 'fr' ? `${tr(sc.game.title, lang)} : les règles du jeu` : `How to play ${tr(sc.game.title, lang)}`;
  writeFileSync(out.replace(/\.mp4$/, '.txt'), [title, '', tr(sc.game.tagline, lang), '', ...chapters, ''].join('\n'));

  rmSync(work, { recursive: true, force: true });
  console.log(`✔ ${out.replace(ROOT + '/', '')} (${clock(t1 - start)}, ${frames.length} images) + .txt (titre et chapitres)`);
  if (problems.length) {
    console.log('Problèmes détectés :');
    for (const p of problems) console.log('  ' + p);
    process.exitCode = 1;
  }
}

function clock(sec: number) {
  const s = Math.floor(sec);
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = s % 60;
  return (h ? `${h}:${String(m).padStart(2, '0')}` : String(m)) + ':' + String(r).padStart(2, '0');
}
