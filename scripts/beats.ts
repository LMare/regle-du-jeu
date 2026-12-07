// Tableau des temps : pour chaque temps de chaque étape, la phrase que dit la voix et ce que montre le plateau
// (mises en valeur, bulles, flèches, pièces qui bougent), avec des noms lisibles. Sert à relire, en texte, que
// la mise en valeur désigne bien ce dont parle la phrase, au plus précis, et rien de plus.
//   npm run beats -- <slug> [--lang fr|en] [--steps a,b,c]
import { readFileSync } from 'node:fs';
import { join, resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { type Scenario, type Placement, type Step, resolveSteps, beatView, beatOffsets, parseTarget, sentenceEnd, t } from '../player/src/scenario.ts';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const args = process.argv.slice(2);
const opt = (name: string) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : undefined; };
const slug = args.find((a, i) => !a.startsWith('--') && !args[i - 1]?.startsWith('--'));
if (!slug) { console.error('Usage : npm run beats -- <slug> [--lang fr|en] [--steps a,b,c]'); process.exit(1); }
const sc: Scenario = JSON.parse(readFileSync(join(ROOT, 'games', slug, 'scenario.json'), 'utf8'));
const lang = opt('--lang') ?? sc.game.languages[0];
const only = opt('--steps')?.split(',');
const fb = sc.game.languages[0];

const zones = new Map(sc.zones.map((z) => [z.id, z]));
const comps = new Map(sc.components.map((c) => [c.id, c]));
/** Nom lisible d'une zone : son libellé, précisé par celui de son groupe (« Jetons (Plateau de Bruno) »). */
const zoneName = (id: string): string => {
  const z = zones.get(id);
  if (!z) return id;
  const g = z.group ? zones.get(z.group) : undefined;
  const own = z.label ? t(z.label, lang, fb) : '';
  const group = g?.label ? t(g.label, lang, fb) : '';
  return own && group ? `${own} (${group})` : own || group || id;
};

/** Nom lisible d'un composant : son libellé (ou valeur, ou premier texte), et où il est. */
function compName(id: string, pl?: Placement): string {
  const c = comps.get(id);
  if (!c) return id;
  const text = c.fields?.map((f) => (typeof f.text === 'string' ? f.text : f.text ? t(f.text, lang, fb) : '')).find((x) => x.trim());
  const what = c.label ? t(c.label, lang, fb) : c.value !== undefined ? String(c.value) : text ?? '';
  const where = pl ? ` dans « ${zoneName(pl.zone)} »${pl.cell ? ` case ${pl.cell.join(',')}` : pl.index !== undefined ? ` place ${pl.index}` : ''}` : '';
  return `${id}${what ? ` « ${what} »` : ''}${where}`;
}

/** Nom lisible d'une cible : zone, composant, partie de carte (« :n »), intersection ou case. */
function targetName(target: string, placements: Record<string, Placement>): string {
  if (zones.has(target)) return `zone « ${zoneName(target)} »`;
  const [id, part] = parseTarget(target);
  if (target.includes('@')) return `${target} (dans « ${zoneName(target.split('@')[0])} »)`;
  const base = compName(id, placements[id]);
  return part ? `${base}, côté ${part}` : base;
}

const resolved = resolveSteps(sc);
const out: string[] = [];
sc.steps.forEach((st, i) => {
  if (only && !only.includes(st.id)) return;
  const text = t(st.narration, lang, fb);
  const offsets = beatOffsets(st, lang, fb) ?? [];
  const cuts = [0, ...offsets, text.length];
  const states = resolved[i].beats ?? [resolved[i]];
  out.push(`\n## ${i + 1}. ${st.id}${st.title ? ` — ${t(st.title, lang, fb)}` : ''}`);
  states.forEach((rs, k) => {
    const v: Step = beatView(st, k);
    const prev = k > 0 ? states[k - 1] : i > 0 ? resolved[i - 1] : null;
    // Moment du temps : début de l'étape, début d'une phrase, ou fin d'une phrase (geste « end »).
    const b = k > 0 ? st.beats![k - 1] : null;
    const at = b ? text.indexOf(t(b.at, lang, fb)) : 0;
    const sentence = text.slice(at, b ? sentenceEnd(text, at) : cuts[1]).trim();
    out.push(`- temps ${k} — ${!b ? 'début de l\'étape, pendant' : b.end ? 'à la fin de' : 'au début de'} « ${sentence} »`);
    const inherited = k > 0 && !(st.beats![k - 1].highlight || st.beats![k - 1].arrows || st.beats![k - 1].callouts);
    const hl = (v.highlight ?? []).map((h) => targetName(h.target, rs.placements));
    if (hl.length) out.push(`  allumé${inherited ? ' (comme au temps précédent)' : ''} : ${hl.join(' ; ')}`);
    for (const c of v.callouts ?? []) out.push(`  bulle sur ${targetName(c.target, rs.placements)} : « ${t(c.text, lang, fb)} »`);
    for (const a of v.arrows ?? []) out.push(`  flèche ${targetName(a.from, rs.placements)} → ${targetName(a.to, rs.placements)}`);
    if (v.camera?.length && JSON.stringify(v.camera) !== JSON.stringify(k > 0 ? beatView(st, k - 1).camera : undefined)) {
      out.push(`  caméra : ${v.camera.map((id) => targetName(id, rs.placements)).join(' ; ')}`);
    }
    if (prev) {
      const moves: string[] = [];
      for (const id of new Set([...Object.keys(prev.placements), ...Object.keys(rs.placements)])) {
        const a = prev.placements[id], b = rs.placements[id];
        if (JSON.stringify(a ?? null) === JSON.stringify(b ?? null)) continue;
        if (!a) moves.push(`${compName(id, b)} apparaît`);
        else if (!b) moves.push(`${compName(id)} disparaît (était dans « ${zoneName(a.zone)} »)`);
        else if (a.zone !== b.zone) moves.push(`${compName(id)} : « ${zoneName(a.zone)} » → « ${zoneName(b.zone)} »`);
        else {
          const what = [a.rotate !== b.rotate && 'pivote', a.faceUp !== b.faceUp && (b.faceUp === false ? 'face cachée' : 'face visible'),
            (JSON.stringify(a.cell) !== JSON.stringify(b.cell) || a.index !== b.index || a.x !== b.x || a.y !== b.y) && 'change de place'].filter(Boolean);
          moves.push(`${compName(id, b)} ${what.join(', ') || 'change'}`);
        }
      }
      // Changement de scène (plateau reposé) : on résume.
      if (moves.length > 6) out.push(`  bouge : ${moves.length} pièces (plateau réarrangé)`);
      else if (moves.length) out.push(`  bouge : ${moves.join(' ; ')}`);
    }
  });
});
console.log(`# Tableau des temps — ${t(sc.game.title, lang, fb)} (${lang})`);
console.log(out.join('\n'));
