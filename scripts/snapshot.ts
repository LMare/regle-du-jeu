// Capture chaque étape d'un jeu pour relecture visuelle (humaine ou par Claude).
//   RDJ_IMAGE=playwright bin/rdj npm run snapshot -- <slug> [--lang en] [--mobile] [--steps a,b,c] [--beats]
// --beats : capture aussi chaque temps des étapes qui en ont (…-<NN>-<stepId>-t<k>.png ; t0 = début de l'étape).
// Sortie : games/<slug>/.snapshots/<viewport>-<lang>-<NN>-<stepId>.png
import { mkdirSync, rmSync, existsSync } from 'node:fs';
import { join, resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createServer } from 'vite';
import { chromium } from 'playwright';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const args = process.argv.slice(2);
const slug = args.find((a) => !a.startsWith('--') && !args[args.indexOf(a) - 1]?.match(/^--(lang|steps)$/));
const opt = (name: string) => { const i = args.indexOf(`--${name}`); return i >= 0 ? args[i + 1] : undefined; };
const lang = opt('lang') ?? 'fr';
const only = opt('steps')?.split(',');
const withBeats = args.includes('--beats');
const viewports = [
  { name: 'desktop', width: 1280, height: 800, full: false },
  ...(args.includes('--mobile') ? [{ name: 'mobile', width: 390, height: 844, full: true }] : []),
];

if (!slug || !existsSync(join(ROOT, 'games', slug, 'scenario.json'))) {
  console.error(`Usage : npm run snapshot -- <slug> [--lang fr|en] [--mobile] [--steps id1,id2]`);
  process.exit(1);
}

const out = join(ROOT, 'games', slug, '.snapshots');
rmSync(out, { recursive: true, force: true });
mkdirSync(out, { recursive: true });

const server = await createServer({ configFile: join(ROOT, 'vite.config.ts'), server: { port: 5199, host: '127.0.0.1' }, logLevel: 'error' });
await server.listen();
const browser = await chromium.launch();
const problems: string[] = [];
let count = 0;

try {
  for (const vp of viewports) {
    const page = await browser.newPage({ viewport: { width: vp.width, height: vp.height }, deviceScaleFactor: 1 });
    page.on('console', (m) => { if (m.type() === 'error') problems.push(`[console] ${m.text()}`); });
    page.on('pageerror', (e) => problems.push(`[page] ${e.message}`));
    await page.goto(`http://127.0.0.1:5199/?game=${slug}&lang=${lang}&snap=1`);
    await page.waitForFunction(() => window.__rdj?.ready || window.__rdj?.error, null, { timeout: 15000 });
    const err = await page.evaluate(() => window.__rdj?.error);
    if (err) throw new Error(`Le lecteur n'a pas chargé le jeu : ${err}`);
    const steps = await page.evaluate(() => window.__rdj!.steps);
    const beats = await page.evaluate(() => window.__rdj!.beats ?? []);
    for (let i = 0; i < steps.length; i++) {
      if (only && !only.includes(steps[i])) continue;
      const n = withBeats ? beats[i] : 0;
      for (let k = 0; k < n; k++) {
        await page.evaluate(([s, b]) => window.__rdj!.go(s, b), [i, k]);
        await page.waitForTimeout(60);
        await page.screenshot({ path: join(out, `${vp.name}-${lang}-${String(i + 1).padStart(2, '0')}-${steps[i]}-t${k}.png`), fullPage: vp.full });
        count++;
      }
      await page.evaluate((n) => window.__rdj!.go(n), i);
      await page.waitForTimeout(60);
      const file = join(out, `${vp.name}-${lang}-${String(i + 1).padStart(2, '0')}-${steps[i]}.png`);
      await page.screenshot({ path: file, fullPage: vp.full });
      count++;
    }
    await page.close();
  }
} finally {
  await browser.close();
  await server.close();
}

console.log(`${count} capture(s) dans ${out.replace(ROOT + '/', '')}`);
if (problems.length) {
  console.log('Problèmes détectés :');
  for (const p of problems) console.log('  ' + p);
  process.exit(1);
}
