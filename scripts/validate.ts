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
  type Scenario, type Text, type Side, type Part, type Placement, resolveSteps, layoutPositions, componentSize, placedSize, zoneRect, defaultViews,
  DIVIDERS, SIDES, gridRects, beatOffsets, beatView, parseTarget, partAt, partsMatch, unrotateSide, parseHexTarget, hexGeometry,
  parseTrackTarget, trackGeometry, scenarioImages, type ResolvedStep, type Step,
  reliefExtent,
} from '../player/src/scenario.ts';
import { settleMs } from '../player/src/timing.ts';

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
        const tt = parseTrackTarget(target);
        if (tt) return zones.get(tt.zone)?.layout === 'track';
        const ht = parseHexTarget(target);
        const z = ht && zones.get(ht.zone);
        return !!z && z.layout === 'hex' && hexGeometry(z).has(ht!.col, ht!.row);
      }
      const [id, side] = parseTarget(target);
      if (!side) return zoneIds.has(id) || compIds.has(id);
      const c = comps.get(id);
      // Une partie n'existe que sur une carte dessinée (quart) ou détaillée (champ).
      // Tuile à connecteurs : seuls les côtés qui portent un connecteur sont des parties.
      if (c?.design?.links) return c.design.links.includes(side);
      return (!!c?.design && SIDES.includes(side)) || !!c?.fields?.some((f) => f.id === side);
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
    if (d.hub && !d.links?.length) warn(`${where} : "hub" sans "links"`);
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
    const fieldIds = new Set<string>();
    for (const f of c.fields ?? []) {
      const where = `composant ${c.id}.fields.${f.id}`;
      if (fieldIds.has(f.id)) err(`${where} : champ dupliqué`);
      fieldIds.add(f.id);
      if ([f.x, f.y, f.w, f.h].some((v) => v < 0 || v > 1) || f.x + f.w > 1.001 || f.y + f.h > 1.001) err(`${where} : rectangle hors de la carte (fractions 0–1)`);
      if (f.text && typeof f.text !== 'string') texts(where, f.text);
    }
    if (c.fields && c.kind !== 'card' && c.kind !== 'tile') err(`composant ${c.id}.fields : réservé aux cartes et tuiles (kind ${c.kind})`);
    if (c.fields && c.design) warn(`composant ${c.id} : "fields" ignoré avec "design"`);
    if (c.owner && !playerIds.has(c.owner)) err(`composant ${c.id} : owner « ${c.owner} » inconnu`);
  });

  // Zones dans le plateau.
  const { width: W, height: H } = sc.board;
  // Rectangles tels qu'affichés par défaut (vue par défaut des groupes appliquée).
  const dv = defaultViews(sc);
  const shown = new Map(sc.zones.map((z) => [z.id, zoneRect(sc, z, dv)]));
  for (const z of sc.zones) {
    texts(`zone ${z.id}.label`, z.label);
    texts(`zone ${z.id}.text`, z.text);
    if (z.group) {
      const g = zones.get(z.group);
      if (!g || g.kind !== 'group') err(`zone ${z.id} : group « ${z.group} » n'est pas une zone groupe`);
      else if (z.kind === 'group') err(`zone ${z.id} : un groupe ne peut pas être dans un groupe`);
      else {
        const [gx, gy, gw, gh] = g.rect, [zx, zy, zw, zh] = z.rect;
        if (zx < gx || zy < gy || zx + zw > gx + gw || zy + zh > gy + gh) err(`zone ${z.id} : sort de son groupe « ${z.group} »`);
      }
    }
    if (z.layout === 'track') {
      if (!z.track) err(`zone ${z.id} : layout "track" sans "track"`);
      else {
        if (z.track.to < z.track.from) err(`zone ${z.id} : track.to (${z.track.to}) < track.from (${z.track.from})`);
        const g = trackGeometry(z), small = Math.min(...g.cells.map(([, , w, h]) => Math.min(w, h)));
        if (small < 10) warn(`zone ${z.id} : cases de piste trop petites (${small.toFixed(1)}), agrandis la zone ou réduis la piste`);
      }
    } else if (z.track) warn(`zone ${z.id} : "track" ignoré (layout n'est pas "track")`);
    if (z.view && z.kind !== 'group') err(`zone ${z.id} : "view" réservé aux zones groupe`);
    const [x, y, w, h] = shown.get(z.id)!;
    if (x < 0 || y < 0 || x + w > W || y + h > H) err(`zone ${z.id} : rect [${z.rect}] sort du plateau ${W}×${H}`);
    if (z.owner && !playerIds.has(z.owner)) err(`zone ${z.id} : owner « ${z.owner} » inconnu`);
  }
  // Chevauchement de zones visibles (souvent une erreur de mise en page).
  const vis = sc.zones.filter((z) => !z.hidden);
  const inside = (a: number[], b: number[]) => a[0] >= b[0] - 0.01 && a[1] >= b[1] - 0.01 && a[0] + a[2] <= b[0] + b[2] + 0.01 && a[1] + a[3] <= b[1] + b[3] + 0.01;
  for (let i = 0; i < vis.length; i++) for (let j = i + 1; j < vis.length; j++) {
    const ra = shown.get(vis[i].id)!, rb = shown.get(vis[j].id)!;
    const [ax, ay, aw, ah] = ra, [bx, by, bw, bh] = rb;
    // Un groupe entoure ses zones : seul un chevauchement partiel est suspect.
    if (vis[i].kind === 'group' && inside(rb, ra)) continue;
    if (vis[j].kind === 'group' && inside(ra, rb)) continue;
    // Une piste en boucle entoure un intérieur libre : une zone posée dedans, sans toucher les cases, est normale.
    const ringFree = (t: typeof vis[number], r: number[], o: number[]) => {
      if (t.layout !== 'track' || (t.track?.path ?? 'loop') !== 'loop' || !inside(o, r)) return false;
      return !trackGeometry(t).cells.some(([cx, cy, cw, ch]) => cx < o[0] + o[2] && o[0] < cx + cw && cy < o[1] + o[3] && o[1] < cy + ch);
    };
    if (ringFree(vis[i], ra, rb) || ringFree(vis[j], rb, ra)) continue;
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
    for (const zid of Object.keys(s.motion ?? {})) if (!sc.zones.some((z) => z.id === zid && z.backdrop)) err(`${where} : motion « ${zid} » n'est pas une zone à décor (backdrop)`);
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
      if (p && zones.get(p.zone)?.kind === 'group') err(`${where} : ${cid} posé dans la zone groupe « ${p.zone} » (un groupe ne contient que des zones)`);
      if (p?.scale !== undefined && !(p.scale > 0)) err(`${where} : ${cid} a un "scale" invalide (${p.scale})`);
      if (p && zones.get(p.zone)?.layout === 'cells' && !p.cell) err(`${where} : ${cid} posé dans la zone « ${p.zone} » (cells) sans "cell"`);
      const zl = p && zones.get(p.zone)?.layout;
      if (p && zl === 'hex') {
        const n = [p.cell, p.vertex, p.edge].filter(Boolean).length;
        if (n !== 1) err(`${where} : ${cid} posé dans la zone hexagonale « ${p.zone} » avec ${n === 0 ? 'ni' : 'plusieurs de'} "cell", "vertex", "edge"`);
        const at = p.cell ?? p.vertex ?? p.edge;
        if (at && !hexGeometry(zones.get(p.zone)!).has(at[0] as number, at[1] as number)) err(`${where} : ${cid} sur une case [${at[0]},${at[1]}] absente du plateau « ${p.zone} »`);
      } else if (p && (p.vertex || p.edge)) warn(`${where} : "vertex"/"edge" ignoré pour ${cid} (zone « ${p.zone} » n'est pas en layout hex)`);
      if (p && zl === 'track' && (p.value === undefined || !Number.isInteger(p.value))) err(`${where} : ${cid} posé sur la piste « ${p.zone} » sans "value" entière`);
      if (p?.value !== undefined && zones.get(p.zone) && zl !== 'track') warn(`${where} : "value" ignoré pour ${cid} (zone « ${p.zone} » n'est pas une piste)`);
      if (p?.cell && zones.get(p.zone) && zl !== 'cells' && zl !== 'hex') warn(`${where} : "cell" ignoré pour ${cid} (zone « ${p.zone} » n'est pas en layout cells)`);
      const gz = p && zones.get(p.zone)?.layout === 'cells' ? zones.get(p.zone)!.grid : undefined;
      if (gz && p?.cell && (p.cell[0] < 0 || p.cell[1] < 0 || p.cell[0] >= gz.cols || p.cell[1] >= gz.rows)) warn(`${where} : ${cid} sur la case [${p.cell}], hors des ${gz.cols}×${gz.rows} cases dessinées de « ${p.zone} »`);
      if (gz && p) {
        const [cw, ch] = componentSize(comps.get(cid)!, sc.board);
        if (Math.abs(cw - gz.size[0]) > 0.5 || Math.abs(ch - gz.size[1]) > 0.5) warn(`${where} : ${cid} (${cw}×${ch}) n'a pas la taille des cases de « ${p.zone} » (${gz.size.join('×')})`);
      }
      if (p?.rotate !== undefined && p.rotate % 90 !== 0 && zones.get(p.zone)?.layout === 'cells') warn(`${where} : ${cid} tourné de ${p.rotate}° dans un quadrillage`);
    }
    for (const t of s.camera ?? []) if (!targetIds.has(t)) err(`${where} : camera cible inconnue « ${t} »`);
    const seen = new Set<string>();
    for (const g of s.sequence ?? []) for (const cid of g) {
      if (!compIds.has(cid)) err(`${where} : sequence vers composant inconnu « ${cid} »`);
      else if (seen.has(cid)) err(`${where} : « ${cid} » apparaît deux fois dans sequence`);
      else if (!(cid in placements)) warn(`${where} : « ${cid} » est dans sequence mais ne change pas dans cette étape`);
      seen.add(cid);
    }
    for (const gid of Object.keys(s.views ?? {})) {
      if (zones.get(gid)?.kind !== 'group') err(`${where} : views vers « ${gid} », qui n'est pas une zone groupe`);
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
    // Section : dans le chapitre de l'étape.
    if (s.section) {
      const ch = sc.chapters.find((c) => c.id === s.chapter);
      if (!ch?.sections?.some((x) => x.id === s.section)) err(`${where} : section « ${s.section} » absente du chapitre « ${s.chapter} »`);
      if (!s.title) warn(`${where} : étape sans titre dans une section (le menu affichera le début du texte)`);
    }
    // Temps : chaque repère est le début d'une phrase de la narration ; les temps se suivent dans l'ordre du texte.
    (s.beats ?? []).forEach((b, k) => {
      const bw = `${where}.beats[${k}]`;
      texts(`${bw}.at`, b.at);
      for (const l of langs) {
        const text = s.narration[l] ?? '', at = b.at[l] ?? '';
        const i = at ? text.indexOf(at) : -1;
        if (i < 0) { err(`${bw} : « ${at} » introuvable dans la narration ${l}`); continue; }
        if (text.indexOf(at, i + 1) >= 0) err(`${bw} : « ${at} » apparaît plusieurs fois dans la narration ${l}`);
        if (i > 0 && !/[.!?…]["»”]?\s+$/.test(text.slice(0, i))) err(`${bw} : « ${at} » ne commence pas une phrase (${l}) — un temps se cale sur une phrase entière`);
        if (i === 0 && !b.end) err(`${bw} : un temps au début de la première phrase se confond avec l'étape — mets "end": true, ou l'action dans l'état de l'étape`);
      }
      if (k > 0) for (const l of langs) {
        // Instant où se joue chaque temps (début ou fin de sa phrase) : strictement croissant.
        const o = beatOffsets(s, l, l);
        if (o && o[k] <= o[k - 1]) err(`${bw} : temps dans le désordre, ou au même instant que le précédent (${l})`);
      }
      for (const [cid, p] of Object.entries(b.delta ?? {})) {
        if (!compIds.has(cid)) err(`${bw} : composant « ${cid} » inconnu`);
        if (p && !zoneIds.has(p.zone)) err(`${bw} : zone « ${p.zone} » inconnue (pour ${cid})`);
      }
      for (const zid of Object.keys(b.zoneText ?? {})) {
        if (zones.get(zid)?.kind !== 'info') err(`${bw} : zoneText vers « ${zid} », qui n'est pas une zone info`);
        texts(`${bw}.zoneText.${zid}`, b.zoneText![zid]);
      }
      for (const t of b.camera ?? []) if (!targetIds.has(t)) err(`${bw} : camera cible inconnue « ${t} »`);
      for (const h of b.highlight ?? []) if (!targetIds.has(h.target)) err(`${bw} : highlight cible inconnue « ${h.target} »`);
      for (const a of b.arrows ?? []) {
        if (!targetIds.has(a.from) || !targetIds.has(a.to)) err(`${bw} : flèche vers une cible inconnue`);
        texts(`${bw}.arrow.label`, a.label);
      }
      for (const c of b.callouts ?? []) {
        if (!targetIds.has(c.target)) err(`${bw} : callout cible inconnue « ${c.target} »`);
        texts(`${bw}.callout`, c.text);
      }
      for (const g of b.sequence ?? []) for (const cid of g) {
        if (!(cid in (b.delta ?? {}))) warn(`${bw} : « ${cid} » est dans sequence mais ne change pas dans ce temps`);
      }
      if (!b.delta && !b.highlight && !b.arrows && !b.callouts && !b.camera) warn(`${bw} : ce temps ne change rien`);
    });
    if (i > 0 && !s.highlight?.length && !s.arrows?.length && !s.callouts?.length && !s.state && !s.delta) {
      warn(`${where} : rien ne change ni n'est mis en valeur sur le plateau`);
    }
  });
  for (const c of sc.chapters) if (!usedChapters.has(c.id)) err(`chapitre « ${c.id} » sans étape`);
  // Sections : étapes contiguës, et chaque section a au moins une étape.
  {
    const seen = new Set<string>();
    let cur = '';
    for (const s of sc.steps) {
      const key = s.section ? `${s.chapter}/${s.section}` : '';
      if (key !== cur) {
        if (key && seen.has(key)) err(`étape ${s.id} : section « ${s.section} » non contiguë`);
        if (key) seen.add(key);
        cur = key;
      }
    }
    for (const c of sc.chapters) for (const x of c.sections ?? []) {
      if (!seen.has(`${c.id}/${x.id}`)) warn(`section « ${x.id} » du chapitre « ${c.id} » sans étape`);
      texts(`chapitre ${c.id}.section ${x.id}`, x.title);
    }
  }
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

  for (const z of sc.zones) {
    if (z.grid && z.layout !== 'cells') warn(`zone ${z.id} : "grid" ne sert qu'au layout cells`);
    if (z.grid && z.layout === 'cells') {
      const last = gridRects(z).at(-1)!, [x, y, w, h] = z.rect;
      if (last[0] + last[2] > x + w + 0.5 || last[1] + last[3] > y + h + 0.5) err(`zone ${z.id} : les ${z.grid.cols}×${z.grid.rows} cases de "grid" débordent de la zone`);
    }
    if (z.secret && z.hidden) warn(`zone ${z.id} : "secret" ignoré sur une zone invisible`);
    if (z.places && !z.slots) err(`zone ${z.id} : "places" demande "slots": true (les emplacements sont des places fixes)`);
  }
  // Débordements : composant hors de sa zone après mise en page.
  const resolved = resolveSteps(sc);
  // Places fixes (slots) : deux pièces sur la même place d'une zone se superposent.
  // Chaque temps d'une étape est un état à contrôler, comme une étape.
  const flat = resolved.flatMap((r, i) => (r.beats ?? [r]).map((rs, k, all) => ({
    i, rs, sid: r.beats ? `${sc.steps[i].id} (temps ${k})` : sc.steps[i].id,
    prevRs: k > 0 ? all[k - 1] : i > 0 && !sc.steps[i].state ? resolved[i - 1] : null,
  })));
  flat.forEach(({ rs: r, sid: fsid }) => {
    const taken = new Map<string, string>();
    for (const [cid, p] of Object.entries(r.placements)) {
      const z = zones.get(p.zone);
      if (!z?.slots) continue;
      if (z.places && p.index !== undefined && p.index >= z.places.count) err(`étape ${fsid} : ${cid} sur la place ${p.index} de « ${p.zone} », qui n'a que ${z.places.count} place(s)`);
      if (p.index === undefined) { warn(`étape ${fsid} : ${cid} dans la zone à places fixes « ${p.zone} » sans "index"`); continue; }
      const key = `${p.zone}#${p.index}`;
      if (taken.has(key)) warn(`étape ${fsid} : ${cid} et ${taken.get(key)} sur la même place ${p.index} de « ${p.zone} »`);
      taken.set(key, cid);
    }
  });
  // Caméra : une cible absente au début de l'étape (pièce qui n'arrive qu'à un temps suivant) fait recadrer
  // en cours d'étape, souvent quand la voix a fini. Viser plutôt la zone qui la recevra.
  resolved.forEach((r, i) => {
    const st = sc.steps[i];
    if (!r.beats) return;
    r.beats.forEach((rs, k) => {
      for (const id of beatView(st, k).camera ?? []) {
        const base = parseTarget(id)[0];
        if (zones.has(base) || rs.placements[base]) continue;
        warn(`étape ${st.id} (temps ${k}) : la caméra vise ${id}, absent à ce moment ; elle recadrera quand il arrivera. Vise la zone qui le recevra`);
      }
    });
  });
  // ---- Mise en scène de chaque changement d'état (entrée d'étape, puis chaque temps).
  type Change = { st: (typeof sc.steps)[number]; k: number; where: string; from: ResolvedStep; to: ResolvedStep; view: Step; prevView: Step | null; own: boolean };
  const changes: Change[] = [];
  resolved.forEach((r, i) => {
    const st = sc.steps[i];
    const prevFinal = i > 0 ? resolved[i - 1] : null;
    const prevView = i > 0 ? beatView(sc.steps[i - 1], sc.steps[i - 1].beats?.length ?? 0) : null;
    const states = r.beats ?? [r];
    states.forEach((to, k) => {
      const from = k === 0 ? prevFinal : states[k - 1];
      if (!from) return;
      const b = k > 0 ? st.beats![k - 1] : null;
      changes.push({
        st, k, where: r.beats ? `étape ${st.id} (temps ${k})` : `étape ${st.id}`, from, to, view: beatView(st, k),
        prevView: k === 0 ? prevView : beatView(st, k - 1),
        // Le temps donne ses propres mises en valeur (sinon il hérite de celles du temps précédent).
        own: !b || !!(b.highlight || b.arrows || b.callouts),
      });
    });
  });
  const samePlace = (a?: Placement, b?: Placement) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
  const changedIds = (c: Change) => [...new Set([...Object.keys(c.from.placements), ...Object.keys(c.to.placements)])]
    .filter((id) => !samePlace(c.from.placements[id], c.to.placements[id]));
  /** Ce que montre un état : cibles des mises en valeur, flèches et bulles (identifiant de base). */
  const shownIds = (v: Step) => new Set([...(v.highlight ?? []).map((h) => h.target), ...(v.arrows ?? []).flatMap((a) => [a.from, a.to]),
    ...(v.callouts ?? []).map((c) => c.target)].map((id) => parseTarget(id)[0].split('@')[0]));
  /** Une zone et tous ses groupes parents (un groupe peut être dans un groupe). */
  const withGroups = (zid?: string): string[] => {
    const out: string[] = [];
    for (let z = zid; z && !out.includes(z); z = zones.get(z)?.group) out.push(z);
    return out;
  };

  // Déplacement : la pièce, son origine ou sa destination doit être mise en valeur, sinon l'œil ne sait pas où regarder.
  for (const c of changes) {
    // Entrée d'une étape qui repose tout le plateau (« state », ou plus de 4 pièces qui changent de zone) :
    // changement de scène, pas un geste à suivre.
    const zoneMoves = changedIds(c).filter((id) => c.from.placements[id]?.zone !== c.to.placements[id]?.zone).length;
    if ((c.k === 0 && (c.st.state || zoneMoves > 4)) || zoneMoves > 12) continue;
    // Allumé au temps précédent (annonce du geste au début de la phrase) ou à ce temps-ci.
    const seen = new Set([...shownIds(c.view), ...(c.k > 0 && c.prevView ? shownIds(c.prevView) : [])]);
    const lost = changedIds(c).filter((id) => {
      const a = c.from.placements[id], b = c.to.placements[id];
      if (!a || !b || a.zone === b.zone) return false;
      if (sc.components.find((x) => x.id === id)?.source) return false; // aller-retour avec la réserve : la source suffit
      if (zones.get(a.zone)?.hidden || zones.get(b.zone)?.hidden) return false; // retour d'une présentation (zone cachée)
      return ![id, ...withGroups(a.zone), ...withGroups(b.zone)].some((x) => seen.has(x));
    });
    if (lost.length) warn(`${c.where} : ${lost.slice(0, 4).join(', ')}${lost.length > 4 ? '…' : ''} change de zone sans que la pièce, son origine ou sa destination soit mise en valeur`);
  }

  // Geste en fin de phrase : ce qui va bouger (pièce, origine ou destination) doit être allumé avant, dès le début
  // de la phrase, sinon tout s'allume après coup. Et une énumération éteint l'élément précédent : un temps qui
  // ne fait qu'ajouter des mises en valeur à celles du temps d'avant les accumule.
  for (const c of changes) {
    const b = c.k > 0 ? c.st.beats![c.k - 1] : null;
    if (!b || !c.prevView) continue;
    if (b.end && b.delta) {
      const before = shownIds(c.prevView);
      const movers = Object.keys(b.delta).filter((id) => c.from.placements[id] && c.to.placements[id] && c.from.placements[id].zone !== c.to.placements[id].zone);
      if (movers.length > 12) continue; // plateau réarrangé (changement de scène) : pas un geste à suivre
      const blind = movers.filter((id) => ![id, ...withGroups(c.from.placements[id].zone), ...withGroups(c.to.placements[id].zone)].some((x) => before.has(x)));
      if (blind.length) warn(`${c.where} : ${blind.slice(0, 3).join(', ')}${blind.length > 3 ? '…' : ''} bouge en fin de phrase sans être allumé avant (ni son origine, ni sa destination) : ajoute un temps au début de la phrase qui les allume`);
    }
    if (!b.end && (b.highlight || b.callouts)) {
      const prevT = new Set((c.prevView.highlight ?? []).map((h) => h.target)), nowT = new Set((b.highlight ?? []).map((h) => h.target));
      const prevC = new Set((c.prevView.callouts ?? []).map((x) => x.target)), nowC = new Set((b.callouts ?? []).map((x) => x.target));
      const grows = (p: Set<string>, n: Set<string>) => p.size > 0 && n.size > p.size && [...p].every((x) => n.has(x));
      if (grows(prevC, nowC)) warn(`${c.where} : les bulles s'accumulent (celles du temps précédent restent) : chaque temps ne garde que la bulle de sa phrase`);
      else if (grows(prevT, nowT) && prevT.size >= 2) warn(`${c.where} : ce temps ajoute ses mises en valeur à celles du temps précédent ; n'allume que ce que dit sa phrase (garde l'ancien seulement si la phrase en parle encore)`);
    }
  }

  // Doublon : une pièce allumée dans une zone elle-même allumée fait deux contours au même endroit.
  for (const c of changes) {
    if (!c.own) continue;
    const lit = new Set((c.view.highlight ?? []).map((h) => h.target));
    // Seulement quand la pièce occupe une bonne part de sa zone (case d'une carte, place unique) : sur un grand
    // plateau, allumer le plateau et un pion désigne deux choses différentes.
    const pos = layoutPositions(sc, c.to.placements, c.to.views);
    const fills = (id: string) => {
      const z = zones.get(c.to.placements[id].zone)!, p = pos.get(id), comp = sc.components.find((x) => x.id === id);
      if (!p || !comp) return false;
      const [w, h] = componentSize(comp, sc.board);
      const sc2 = (p.scale ?? 1) ** 2;
      return (w * h * sc2) / (z.rect[2] * z.rect[3]) >= 0.3;
    };
    const dup = [...lit].filter((id) => !id.includes(':') && c.to.placements[id] && lit.has(c.to.placements[id].zone)
      && zones.get(c.to.placements[id].zone)?.kind !== 'group' && fills(id));
    if (dup.length) warn(`${c.where} : ${dup.slice(0, 3).join(', ')}${dup.length > 3 ? '…' : ''} allumé en plus de sa zone « ${c.to.placements[dup[0]].zone} » (deux contours au même endroit) : garde l'un ou l'autre`);
  }

  // Zone trop large : la zone est mise en valeur alors qu'une seule de ses pièces change sur place (pivote, se
  // retourne, change de case) : la pièce elle-même est plus précise.
  for (const c of changes) {
    if (!c.own) continue;
    const moved = changedIds(c);
    for (const h of c.view.highlight ?? []) {
      const z = zones.get(h.target);
      if (!z || z.kind === 'group') continue;
      const inZone = Object.entries(c.to.placements).filter(([, p]) => p.zone === z.id).map(([id]) => id);
      if (inZone.length < 3) continue;
      const touched = moved.filter((id) => c.from.placements[id]?.zone === z.id || c.to.placements[id]?.zone === z.id);
      const stays = touched.filter((id) => c.from.placements[id]?.zone === z.id && c.to.placements[id]?.zone === z.id);
      if (touched.length === 1 && stays.length === 1 && !shownIds(c.view).has(stays[0])) {
        warn(`${c.where} : toute la zone « ${z.id} » est mise en valeur alors que seul ${stays[0]} change : mets plutôt en valeur ${stays[0]}`);
      }
    }
  }

  // Rythme : chaque changement doit avoir fini de s'afficher (caméra, pièces, mises en valeur) avant que la voix
  // lance le temps suivant (marques de l'audio). Sinon les animations se coupent et tout arrive d'un coup.
  const manifestFile = join(dirname(file), 'audio', 'manifest.json');
  if (existsSync(manifestFile)) {
    const manifest = JSON.parse(readFileSync(manifestFile, 'utf8')) as Record<string, Record<string, { marks?: number[] }>>;
    const camOf = (v: Step | null) => JSON.stringify(v?.camera ?? []);
    for (const c of changes) {
      if (!c.st.beats?.length) continue;
      const views = JSON.stringify(c.from.views) !== JSON.stringify(c.to.views);
      const camera = camOf(c.view) !== camOf(c.prevView);
      const moves = changedIds(c).length > 0;
      const need = settleMs(views, camera, moves, c.view.sequence?.length ?? 1) / 1000;
      for (const lang of Object.keys(manifest)) {
        const marks = manifest[lang][c.st.id]?.marks;
        if (!marks || marks.length !== c.st.beats.length) continue;
        const start = c.k === 0 ? 0 : marks[c.k - 1];
        const next = marks[c.k];
        if (next === undefined) continue;
        if (need > next - start + 0.1) {
          warn(`${c.where} [${lang}] : l'affichage dure ~${need.toFixed(1)} s${views ? ' (bascule de plateaux)' : ''}${camera ? ' (caméra)' : ''}, mais la voix passe au temps suivant après ${(next - start).toFixed(1)} s ; allonge la phrase, ou allège ce temps`);
        }
      }
    }
  }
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
  flat.forEach(({ rs, sid, prevRs }) => {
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
    const prevCells = prevRs ? cellsOf(prevRs.placements) : null;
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
      const [w, h] = placedSize(c, sc.board, p.scale ?? 1);
      const [zx, zy, zw, zh] = zones.get(rs.placements[cid].zone)!.rect;
      if (p.x < zx - 1 || p.y < zy - 1 || p.x + w > zx + zw + 1 || p.y + h > zy + zh + 1) {
        warn(`étape ${sid} : ${cid} déborde de la zone ${rs.placements[cid].zone}`);
      }
    }
  });

  // Visuels officiels : fichiers présents dans le dossier du jeu, crédits affichés.
  const images = scenarioImages(sc);
  for (const img of images) {
    if (img.split('/').includes('..')) { err(`image « ${img} » : le chemin doit rester dans le dossier du jeu`); continue; }
    const f = join(dirname(file), img);
    if (!existsSync(f) || !statSync(f).isFile()) err(`image « ${img} » introuvable (chemin relatif au dossier du jeu)`);
    else if (statSync(f).size > 400_000) warn(`image « ${img} » lourde (${Math.round(statSync(f).size / 1000)} ko) : la convertir en webp ou la réduire`);
  }
  for (const z of sc.zones) {
    if (!z.imageRect) continue;
    if (!z.image) warn(`zone ${z.id} : "imageRect" sans "image"`);
    const [ix, iy, iw, ih] = z.imageRect;
    if (ix < 0 || iy < 0 || ix + iw > sc.board.width || iy + ih > sc.board.height) warn(`zone ${z.id} : "imageRect" déborde du plateau`);
  }
  // Zones en relief : ce qu'elles dessinent hors de leur rectangle (toit, roues, passerelle, chaudière) reste sur le plateau
  // et ne passe pas sous une zone visible voisine (les groupes et décors qui les entourent ne comptent pas).
  for (const z of sc.zones) {
    if (!z.relief) continue;
    if (z.relief.look !== 'locomotive' && z.relief.nose !== undefined) warn(`zone ${z.id} : "nose" ne sert qu'à look « locomotive »`);
    const [x0, y0, x1, y1] = reliefExtent(sc, z);
    if (x0 < 0 || y0 < 0 || x1 > sc.board.width || y1 > sc.board.height) err(`zone ${z.id} : son relief (toit, roues, passerelle) sort du plateau`);
    for (const o of sc.zones) {
      if (o === z || o.hidden || o.kind === 'group' || o.backdrop) continue;
      const [ox, oy, ow, oh] = o.rect;
      if (ox < x1 && ox + ow > x0 && oy < y1 && oy + oh > y0) warn(`zone ${z.id} : son relief (toit, roues, passerelle) passe sous la zone ${o.id}`);
    }
  }
  for (const z of sc.zones) if (z.backdrop && z.backdrop.rails !== undefined && (z.backdrop.rails < z.rect[1] || z.backdrop.rails > z.rect[1] + z.rect[3])) warn(`zone ${z.id} : "rails" hors de la zone`);
  if (images.length && !sc.game.artRights) warn('images utilisées sans game.artRights (licence, accord ou test)');
  if (images.length && sc.game.artRights === 'test') warn('visuels en test privé (game.artRights = "test") : ni le build ni la vidéo ne les publient');
  if (images.length && !sc.game.credits) err('images utilisées sans game.credits : la licence ou l\'accord éditeur impose de créditer les auteurs');
  for (const c of sc.components) {
    if (c.image && c.kind !== 'card' && c.kind !== 'tile' && (c.shape === 'none' || c.shape === 'wagon')) warn(`composant ${c.id} : "image" ignoré pour la forme « ${c.shape} »`);
    if (c.backImage && c.kind !== 'card' && c.kind !== 'tile') warn(`composant ${c.id} : "backImage" ignoré (seules les cartes et tuiles ont un dos)`);
  }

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
