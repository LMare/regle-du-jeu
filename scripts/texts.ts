// Tous les textes d'un tutoriel, en FR et en EN, dans l'ordre du lecteur : pour la relecture de la langue
// (sous-agent relecteur-langue). Narrations, titres, bulles, flèches, étiquettes de zones et de composants.
//   npm run -s texts -- <slug> > fichier.txt
import { readFileSync } from 'node:fs';
import { join, resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { type Scenario, type Text, t } from '../player/src/scenario.ts';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const slug = process.argv[2];
if (!slug) { console.error('Usage : npm run -s texts -- <slug>'); process.exit(1); }
const sc: Scenario = JSON.parse(readFileSync(join(ROOT, 'games', slug, 'scenario.json'), 'utf8'));
const langs = sc.game.languages;
const fb = langs[0];
const out: string[] = [];
const both = (label: string, x: Text | undefined) => {
  if (!x) return;
  for (const l of langs) { const v = t(x, l, fb); if (v.trim()) out.push(`  ${label} [${l}] ${v}`); }
};

out.push(`# Textes — ${t(sc.game.title, fb, fb)}`);
out.push('\n## Jeu');
both('titre', sc.game.title);
both('accroche', (sc.game as { tagline?: Text }).tagline);
out.push('\n## Chapitres et sections');
for (const c of sc.chapters) {
  both(`chapitre ${c.id} (lu par la voix)`, c.title);
  for (const x of c.sections ?? []) both(`  section ${x.id}`, x.title);
}
out.push('\n## Étiquettes de zones');
for (const z of sc.zones) both(`zone ${z.id}`, z.label);
out.push('\n## Textes des composants');
for (const c of sc.components) {
  both(`composant ${c.id}`, c.label);
  for (const f of c.fields ?? []) if (f.text && typeof f.text !== 'string') both(`composant ${c.id}:${f.id}`, f.text);
}
out.push('\n## Étapes (la narration est lue par la voix ; titres, bulles et flèches sont seulement affichés)');
sc.steps.forEach((s, i) => {
  out.push(`\n### ${i + 1}. ${s.id} (chapitre ${s.chapter})`);
  both('titre', s.title);
  both('narration', s.narration);
  const callouts = [...(s.callouts ?? []), ...(s.beats ?? []).flatMap((b) => b.callouts ?? [])];
  const arrows = [...(s.arrows ?? []), ...(s.beats ?? []).flatMap((b) => b.arrows ?? [])];
  const seen = new Set<string>();
  for (const c of callouts) { const k = JSON.stringify(c.text); if (!seen.has(k)) { seen.add(k); both('bulle', c.text); } }
  for (const a of arrows) if (a.label) both('flèche', a.label);
  for (const [zid, txt] of Object.entries(s.zoneText ?? {})) both(`texte de zone ${zid}`, txt as Text);
});
console.log(out.join('\n'));
