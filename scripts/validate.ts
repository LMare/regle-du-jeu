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
  type Scenario, type Text, type Side, type Part, type Placement, resolveSteps, layoutPositions, componentSize,
  DIVIDERS, SIDES, parseTarget, partAt, partsMatch, unrotateSide, parseHexTarget, hexGeometry,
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
  const comps = new Map(sc.components.map((c) => [c.id, c]));
  const zones = new Map(sc.zones.map((z) => [z.id, z]));
  const targetIds = {
    has(target: string) {
      if (target.includes('@')) {
        const ht = parseHexTarget(target);
        const z = ht && zones.get(ht.zone);
        return !!z && z.layout === 'hex' && hexGeometry(z).has(ht!.col, ht!.row);
      }
      const [id, side] = parseTarget(target);
      if (!side) return zoneIds.has(id) || compIds.has(id);
      return !!comps.get(id)?.design; // une partie n'existe que sur une carte dessinée
    },
  };

  // Terrains et dessins de cartes.
  const terrainIds = new Set<string>();
  for (const tr of sc.terrains ?? []) {
    if (terrainIds.has(tr.id)) err(`terrain dupliqué « ${tr.id} »`);
    terrainIds.add(tr.id);
  }
  for (const c of sc.components) {
    if (c.source && !compIds.has(c.source)) err(`composant ${c.id}.source : composant « ${c.source} » inconnu`);
    if (c.source === c.id) err(`composant ${c.id}.source : pointe sur lui-même`);
  }
  for (const c of sc.components) {
    const d = c.design;
    if (!d) continue;
    const where = `composant ${c.id}.design`;
    if (c.kind !== 'card' && c.kind !== 'tile') err(`${where} : réservé aux cartes et tuiles (kind ${c.kind})`);
    if (d.split === 'none' && !d.fill) err(`${where} : split "none" demande "fill"`);
    if (d.split === 'diagonals' && !d.quarters) err(`${where} : split "diagonals" demande "quarters" (n, e, s, w)`);
    if (d.split === 'diagonals' && d.fill) warn(`${where} : "fill" ignoré avec split "diagonals"`);
    const parts = d.split === 'none' ? (d.fill ? [d.fill] : []) : SIDES.map((s) => d.quarters?.[s]).filter((p) => !!p);
    for (const p of parts) if (!terrainIds.has(p!.terrain)) err(`${where} : terrain « ${p!.terrain} » non déclaré dans "terrains"`);
    if (d.split === 'diagonals' && d.quarters) {
      for (const [hd, a, b] of DIVIDERS) {
        if (d.open?.includes(hd) && d.quarters[a].terrain !== d.quarters[b].terrain) {
          err(`${where} : demi-diagonale ${hd} ouverte entre deux terrains différents (${a}=${d.quarters[a].terrain}, ${b}=${d.quarters[b].terrain})`);
        } else if (d.open?.includes(hd) && !partsMatch(d.quarters[a], d.quarters[b], 'parts')) {
          warn(`${where} : région fusionnée (${hd}) avec des couleurs différentes (${a} et ${b})`);
        }
      }
    }
    const [w, h] = componentSize(c, sc.board);
    if (Math.abs(w - h) > 0.5 && d.split === 'diagonals') warn(`${where} : carte non carrée (${w}×${h}), les diagonales seront obliques`);
  }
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
      if (p && zones.get(p.zone)?.layout === 'cells' && !p.cell) err(`${where} : ${cid} posé dans la zone « ${p.zone} » (cells) sans "cell"`);
      const zl = p && zones.get(p.zone)?.layout;
      if (p && zl === 'hex') {
        const n = [p.cell, p.vertex, p.edge].filter(Boolean).length;
        if (n !== 1) err(`${where} : ${cid} posé dans la zone hexagonale « ${p.zone} » avec ${n === 0 ? 'ni' : 'plusieurs de'} "cell", "vertex", "edge"`);
        const at = p.cell ?? p.vertex ?? p.edge;
        if (at && !hexGeometry(zones.get(p.zone)!).has(at[0] as number, at[1] as number)) err(`${where} : ${cid} sur une case [${at[0]},${at[1]}] absente du plateau « ${p.zone} »`);
      } else if (p && (p.vertex || p.edge)) warn(`${where} : "vertex"/"edge" ignoré pour ${cid} (zone « ${p.zone} » n'est pas en layout hex)`);
      if (p?.cell && zones.get(p.zone) && zl !== 'cells' && zl !== 'hex') warn(`${where} : "cell" ignoré pour ${cid} (zone « ${p.zone} » n'est pas en layout cells)`);
      if (p?.rotate !== undefined && p.rotate % 90 !== 0 && zones.get(p.zone)?.layout === 'cells') warn(`${where} : ${cid} tourné de ${p.rotate}° dans un quadrillage`);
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
  const OPP: Record<Side, Side> = { n: 's', s: 'n', e: 'w', w: 'e' };
  const DIR: Record<Side, [number, number]> = { n: [0, -1], s: [0, 1], e: [1, 0], w: [-1, 0] };
  const reportedEdges = new Set<string>();
  const describe = (pt?: Part) => (pt ? [pt.terrain, pt.color && `${pt.icon ?? ''} ${pt.color}`].filter(Boolean).join(' ') : 'rien');
  /** Case → carte du dessus, pour les zones en quadrillage. */
  const cellsOf = (pl: Record<string, Placement>) => {
    const m = new Map<string, string>();
    for (const [cid, p] of Object.entries(pl)) {
      if (zones.get(p.zone)?.layout !== 'cells' || !p.cell) continue;
      const key = `${p.zone}@${p.cell.join(',')}`;
      if (!m.has(key) || p.cover) m.set(key, cid);
    }
    return m;
  };
  resolved.forEach((rs, i) => {
    const sid = sc.steps[i].id;
    // Quadrillages : une seule carte par case ; côtés raccordés si la zone le demande.
    const byCell = new Map<string, string>();
    for (const [cid, p] of Object.entries(rs.placements)) {
      const z = zones.get(p.zone);
      if (z?.layout !== 'cells' || !p.cell) continue;
      const key = `${p.zone}@${p.cell.join(',')}`;
      const there = byCell.get(key);
      if (!there) { byCell.set(key, cid); continue; }
      const thereCovers = !!rs.placements[there].cover;
      if (!!p.cover === thereCovers) err(`étape ${sid} : ${cid} et ${there} sur la même case [${p.cell}] de « ${p.zone} » (mettre "cover": true sur celle du dessus)`);
      else if (p.cover) byCell.set(key, cid); // la carte du dessus compte pour les raccords
    }
    for (const [cid, p] of Object.entries(rs.placements)) {
      if (p.cover && p.cell && byCell.get(`${p.zone}@${p.cell.join(',')}`) === cid
        && !Object.entries(rs.placements).some(([o, q]) => o !== cid && q.zone === p.zone && q.cell?.join() === p.cell!.join())) {
        warn(`étape ${sid} : ${cid} a "cover" mais ne recouvre aucune carte`);
      }
    }
    // Règles de pose des zones 'match' : raccords des côtés, et toute nouvelle carte touche une carte posée.
    const prevCells = i > 0 && !sc.steps[i].state ? cellsOf(resolved[i - 1].placements) : null;
    for (const [key, cid] of byCell) {
      const zid = key.split('@')[0];
      const mode = zones.get(zid)!.match;
      if (!mode) continue;
      const p = rs.placements[cid];
      const d = comps.get(cid)!.design;
      if (!d || p.faceUp === false) continue;
      let touching = 0;
      for (const side of SIDES) {
        const [dx, dy] = DIR[side];
        const other = byCell.get(`${zid}@${p.cell![0] + dx},${p.cell![1] + dy}`);
        if (!other) continue;
        touching++;
        if (side !== 'e' && side !== 's') continue; // chaque paire une seule fois
        const po = rs.placements[other], d2 = comps.get(other)!.design;
        if (!d2 || po.faceUp === false) continue;
        // Une carte posée par-dessus est volontairement penchée : on ignore cette inclinaison.
        const a = partAt(d, unrotateSide(side, p.rotate));
        const b = partAt(d2, unrotateSide(OPP[side], po.rotate));
        const tag = `${cid}|${other}|${describe(a)}|${describe(b)}`;
        if (!partsMatch(a, b, mode) && !reportedEdges.has(tag)) {
          reportedEdges.add(tag);
          err(`étape ${sid} : ${cid} (côté ${side} : ${describe(a)}) ne se raccorde pas à ${other} (${describe(b)})`);
        }
      }
      const isNew = prevCells && prevCells.get(key) !== cid && !p.cover;
      if (isNew && touching === 0 && [...prevCells!.keys()].some((k) => k.startsWith(`${zid}@`))) {
        err(`étape ${sid} : ${cid} est posé sans toucher aucune carte de « ${zid} »`);
      }
    }

    // Plateaux d'hexagones : une pièce par intersection / côté, règle de distance, réseaux reliés.
    for (const z of sc.zones) {
      if (z.layout !== 'hex') continue;
      const g = hexGeometry(z);
      const atV = new Map<string, string>(), atE = new Map<string, string>();
      for (const [cid, p] of Object.entries(rs.placements)) {
        if (p.zone !== z.id) continue;
        const put = (m: Map<string, string>, key: string, what: string) => {
          if (m.has(key)) err(`étape ${sid} : ${cid} et ${m.get(key)} sur la même ${what} de « ${z.id} »`);
          else m.set(key, cid);
        };
        if (p.vertex && g.has(p.vertex[0], p.vertex[1])) put(atV, g.vertexKey(...p.vertex), 'intersection');
        if (p.edge && g.has(p.edge[0], p.edge[1])) put(atE, g.edgeKey(...p.edge), 'côté');
      }
      const rules = z.hex?.rules ?? [];
      const { vertices, edges } = g.graph();
      const owner = (cid: string) => comps.get(cid)?.owner;
      if (rules.includes('distance')) {
        for (const [v, cid] of atV) for (const nb of vertices.get(v) ?? []) {
          const other = atV.get(nb);
          if (other && cid < other) err(`étape ${sid} : règle de distance — ${cid} et ${other} sont sur des intersections voisines`);
        }
      }
      if (rules.includes('connected')) {
        const edgeIds = [...atE.entries()];
        for (const [v, cid] of atV) {
          const o = owner(cid);
          if (!o) continue;
          if (!edgeIds.some(([e, eid]) => owner(eid) === o && edges.get(e)!.includes(v))) {
            err(`étape ${sid} : ${cid} (${o}) ne touche aucune pièce de côté de son joueur`);
          }
        }
        // Parcours depuis les pièces d'intersection du joueur, sans traverser l'intersection d'un autre joueur.
        const players = new Set(edgeIds.map(([, eid]) => owner(eid)).filter((o): o is string => !!o));
        for (const o of players) {
          const mine = edgeIds.filter(([, eid]) => owner(eid) === o);
          const seen = new Set<string>();
          const frontier = [...atV].filter(([, cid]) => owner(cid) === o).map(([v]) => v);
          const reached = new Set(frontier);
          while (frontier.length) {
            const v = frontier.pop()!;
            for (const [e, eid] of mine) {
              if (seen.has(eid)) continue;
              const [a, b] = edges.get(e)!;
              if (a !== v && b !== v) continue;
              seen.add(eid);
              const nxt = a === v ? b : a;
              const blocker = atV.get(nxt);
              if (blocker && owner(blocker) !== o) continue;
              if (!reached.has(nxt)) { reached.add(nxt); frontier.push(nxt); }
            }
          }
          for (const [, eid] of mine) if (!seen.has(eid)) err(`étape ${sid} : ${eid} (${o}) n'est pas relié au réseau de son joueur`);
        }
      }
    }

    const pos = layoutPositions(sc, rs.placements);
    for (const [cid, p] of pos) {
      const c = comps.get(cid)!;
      const [w, h] = componentSize(c, sc.board);
      const [zx, zy, zw, zh] = zones.get(rs.placements[cid].zone)!.rect;
      if (p.x < zx - 1 || p.y < zy - 1 || p.x + w > zx + zw + 1 || p.y + h > zy + zh + 1) {
        warn(`étape ${sid} : ${cid} déborde de la zone ${rs.placements[cid].zone}`);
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
