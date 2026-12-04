// Valide un ou plusieurs scénarios : schéma JSON + contrôles sémantiques.
//   npm run validate                       → tous les jeux de games/
//   npm run validate -- games/6-qui-prend  → un jeu (dossier ou scenario.json)
//   npm run validate -- --json …           → sortie JSON (pour le skill)
import { readFileSync, readdirSync, existsSync, statSync } from 'node:fs';
import { join, resolve, dirname, basename } from 'node:path';
import { fileURLToPath } from 'node:url';
import Ajv2020 from 'ajv/dist/2020.js';
import addFormats from 'ajv-formats';
import {
  type Scenario, type Text, resolveSteps, layoutPositions, componentSize,
} from '../player/src/scenario.ts';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const MAX_NARRATION = 320; // caractères ; au-delà, ça devient long à l'oral

interface Report { file: string; errors: string[]; warnings: string[] }

function findScenarios(args: string[]): string[] {
  if (args.length === 0) {
    const dir = join(ROOT, 'games');
    if (!existsSync(dir)) return [];
    return readdirSync(dir)
      .map((d) => join(dir, d, 'scenario.json'))
      .filter((f) => existsSync(f));
  }
  return args.map((a) => {
    const p = resolve(a);
    return existsSync(p) && statSync(p).isDirectory() ? join(p, 'scenario.json') : p;
  });
}

const schema = JSON.parse(readFileSync(join(ROOT, 'schema/scenario.schema.json'), 'utf8'));
// Interop CJS/ESM : selon le chargeur, l'export par défaut est imbriqué ou non.
const interop = <T>(m: T): T => ((m as { default?: T }).default ?? m);
const ajv = new (interop(Ajv2020))({ allErrors: true, strict: false });
interop(addFormats)(ajv);
const validateSchema = ajv.compile(schema);

function check(file: string): Report {
  const r: Report = { file, errors: [], warnings: [] };
  let sc: Scenario;
  try {
    sc = JSON.parse(readFileSync(file, 'utf8'));
  } catch (e) {
    r.errors.push(`JSON illisible : ${(e as Error).message}`);
    return r;
  }

  if (!validateSchema(sc)) {
    for (const e of validateSchema.errors ?? []) {
      r.errors.push(`schéma ${e.instancePath || '/'} : ${e.message}${e.params ? ' ' + JSON.stringify(e.params) : ''}`);
    }
    return r; // la suite suppose une structure valide
  }

  const err = (m: string) => r.errors.push(m);
  const warn = (m: string) => r.warnings.push(m);
  const langs = sc.game.languages;

  // Unicité des ids, par catégorie et globalement (zones + composants partagent les cibles).
  const seen = new Map<string, string>();
  const reg = (id: string, what: string) => {
    if (seen.has(id)) err(`id dupliqué « ${id} » (${seen.get(id)} et ${what})`);
    else seen.set(id, what);
  };
  sc.players.forEach((p) => reg(p.id, 'joueur'));
  sc.zones.forEach((z) => reg(z.id, 'zone'));
  sc.components.forEach((c) => reg(c.id, 'composant'));
  const stepIds = new Set<string>();
  for (const s of sc.steps) {
    if (stepIds.has(s.id)) err(`étape dupliquée « ${s.id} »`);
    stepIds.add(s.id);
  }
  const chapterIds = new Set<string>();
  for (const c of sc.chapters) {
    if (chapterIds.has(c.id)) err(`chapitre dupliqué « ${c.id} »`);
    chapterIds.add(c.id);
  }

  const zoneIds = new Set(sc.zones.map((z) => z.id));
  const compIds = new Set(sc.components.map((c) => c.id));
  const playerIds = new Set(sc.players.map((p) => p.id));
  const targetIds = new Set([...zoneIds, ...compIds]);
  const sourceIds = new Set(sc.game.sources.map((s) => s.id));

  // Tous les textes doivent exister dans toutes les langues déclarées.
  const texts = (where: string, tx: Text | undefined) => {
    if (!tx) return;
    for (const l of langs) if (!tx[l]?.trim()) err(`${where} : traduction « ${l} » manquante`);
  };
  texts('game.title', sc.game.title);
  texts('game.tagline', sc.game.tagline);
  sc.players.forEach((p) => texts(`joueur ${p.id}.name`, p.name));
  sc.chapters.forEach((c) => texts(`chapitre ${c.id}.title`, c.title));
  sc.components.forEach((c) => {
    texts(`composant ${c.id}.label`, c.label);
    if (c.owner && !playerIds.has(c.owner)) err(`composant ${c.id} : owner « ${c.owner} » inconnu`);
  });

  // Zones dans le plateau.
  const { width: W, height: H } = sc.board;
  for (const z of sc.zones) {
    texts(`zone ${z.id}.label`, z.label);
    texts(`zone ${z.id}.text`, z.text);
    const [x, y, w, h] = z.rect;
    if (x < 0 || y < 0 || x + w > W || y + h > H) err(`zone ${z.id} : rect [${z.rect}] sort du plateau ${W}×${H}`);
    if (z.owner && !playerIds.has(z.owner)) err(`zone ${z.id} : owner « ${z.owner} » inconnu`);
  }
  // Chevauchement de zones visibles (souvent une erreur de mise en page).
  const vis = sc.zones.filter((z) => !z.hidden);
  for (let i = 0; i < vis.length; i++) for (let j = i + 1; j < vis.length; j++) {
    const [ax, ay, aw, ah] = vis[i].rect, [bx, by, bw, bh] = vis[j].rect;
    if (ax < bx + bw && bx < ax + aw && ay < by + bh && by < ay + ah) {
      warn(`zones ${vis[i].id} et ${vis[j].id} se chevauchent`);
    }
  }

  // Étapes.
  if (!sc.steps[0].state) err(`la première étape (${sc.steps[0].id}) doit avoir un "state" complet`);
  const usedChapters = new Set<string>();
  sc.steps.forEach((s, i) => {
    const where = `étape ${s.id}`;
    if (!chapterIds.has(s.chapter)) err(`${where} : chapitre « ${s.chapter} » inconnu`);
    usedChapters.add(s.chapter);
    texts(`${where}.title`, s.title);
    texts(`${where}.narration`, s.narration);
    for (const l of langs) {
      const n = s.narration[l] ?? '';
      if (n.length > MAX_NARRATION) warn(`${where} : narration ${l} longue (${n.length} car.), viser < ${MAX_NARRATION}`);
    }
    const placements = { ...(s.state ?? {}), ...(s.delta ?? {}) };
    for (const [cid, p] of Object.entries(placements)) {
      if (!compIds.has(cid)) err(`${where} : composant « ${cid} » inconnu`);
      if (p && !zoneIds.has(p.zone)) err(`${where} : zone « ${p.zone} » inconnue (pour ${cid})`);
    }
    for (const zid of Object.keys(s.zoneText ?? {})) {
      if (!zoneIds.has(zid)) err(`${where} : zoneText vers zone inconnue « ${zid} »`);
      texts(`${where}.zoneText.${zid}`, s.zoneText![zid]);
    }
    for (const h of s.highlight ?? []) if (!targetIds.has(h.target)) err(`${where} : highlight cible inconnue « ${h.target} »`);
    for (const a of s.arrows ?? []) {
      if (!targetIds.has(a.from)) err(`${where} : flèche from inconnu « ${a.from} »`);
      if (!targetIds.has(a.to)) err(`${where} : flèche to inconnu « ${a.to} »`);
      texts(`${where}.arrow.label`, a.label);
    }
    for (const c of s.callouts ?? []) {
      if (!targetIds.has(c.target)) err(`${where} : callout cible inconnue « ${c.target} »`);
      texts(`${where}.callout`, c.text);
    }
    for (const ref of s.sourceRefs ?? []) {
      const sid = ref.split('#')[0];
      if (!sourceIds.has(sid)) err(`${where} : source « ${sid} » inconnue`);
    }
    if (!s.sourceRefs?.length && s.chapter !== 'goal') warn(`${where} : aucune sourceRefs`);
    if (i > 0 && !s.highlight?.length && !s.arrows?.length && !s.callouts?.length && !s.state && !s.delta) {
      warn(`${where} : rien ne change ni n'est mis en valeur sur le plateau`);
    }
  });
  for (const c of sc.chapters) if (!usedChapters.has(c.id)) err(`chapitre « ${c.id} » sans étape`);
  // Les étapes d'un chapitre doivent être contiguës (menu de navigation).
  let prev = '';
  const closed = new Set<string>();
  for (const s of sc.steps) {
    if (s.chapter !== prev) {
      if (closed.has(s.chapter)) err(`étape ${s.id} : chapitre « ${s.chapter} » non contigu`);
      if (prev) closed.add(prev);
      prev = s.chapter;
    }
  }

  // Débordements : composant hors de sa zone après mise en page.
  const resolved = resolveSteps(sc);
  const comps = new Map(sc.components.map((c) => [c.id, c]));
  const zones = new Map(sc.zones.map((z) => [z.id, z]));
  resolved.forEach((rs, i) => {
    const pos = layoutPositions(sc, rs.placements);
    for (const [cid, p] of pos) {
      const c = comps.get(cid)!;
      const [w, h] = componentSize(c, sc.board);
      const [zx, zy, zw, zh] = zones.get(rs.placements[cid].zone)!.rect;
      if (p.x < zx - 1 || p.y < zy - 1 || p.x + w > zx + zw + 1 || p.y + h > zy + zh + 1) {
        warn(`étape ${sc.steps[i].id} : ${cid} déborde de la zone ${rs.placements[cid].zone}`);
      }
    }
  });

  if (sc.game.slug !== basename(dirname(file))) {
    warn(`game.slug « ${sc.game.slug} » ≠ nom du dossier « ${basename(dirname(file))} »`);
  }
  return r;
}

const args = process.argv.slice(2);
const asJson = args.includes('--json');
const files = findScenarios(args.filter((a) => a !== '--json'));
if (files.length === 0) {
  console.error('Aucun scénario trouvé.');
  process.exit(1);
}
const reports = files.map(check);
if (asJson) {
  console.log(JSON.stringify(reports, null, 2));
} else {
  for (const r of reports) {
    const status = r.errors.length ? '✗' : '✓';
    console.log(`${status} ${r.file.replace(ROOT + '/', '')} — ${r.errors.length} erreur(s), ${r.warnings.length} avertissement(s)`);
    for (const e of r.errors) console.log(`   ERREUR  ${e}`);
    for (const w of r.warnings) console.log(`   avert.  ${w}`);
  }
}
process.exit(reports.some((r) => r.errors.length) ? 1 : 0);
