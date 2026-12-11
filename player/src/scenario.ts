// Types du scénario (miroir de schema/scenario.schema.json) et logique partagée
// entre le lecteur et scripts/validate.ts.

export type Lang = string;
export type Text = Record<Lang, string>;

export interface Source { id: string; label: string; url?: string; file?: string; accessed?: string }

export interface Game {
  slug: string;
  title: Text;
  tagline?: Text;
  languages: Lang[];
  players: [number, number];
  durationMin?: number;
  age?: number;
  year?: number;
  publisher?: string;
  /** Crédits des visuels officiels (obligatoire dès qu'une image est utilisée). */
  /** Droit d'utiliser les visuels : licence libre, accord éditeur, ou test privé (jamais publié). */
  artRights?: 'licence' | 'accord' | 'test';
  credits?: Text;
  designers?: string[];
  sources: Source[];
}

export interface Board { width: number; height: number; cardSize?: [number, number]; tokenSize?: number; image?: string; relief?: { angle?: number } }

/** Zone en relief : boîte en carton vue en légère perspective. wagon/locomotive : caisse ouverte vue en coupe (le rectangle de la zone
 * est l'intérieur), toit au-dessus, plancher, châssis et roues dessous ; bridge = passerelle vers la droite, nose = chaudière à droite. */
export interface Relief { depth: number; look?: 'box' | 'wagon' | 'locomotive'; color?: string; bridge?: number; nose?: number }

/** Décor de fond d'une zone : ciel, horizon, sol (et rails à l'ordonnée rails). */
export interface Backdrop { scene: 'desert' | 'meadow'; horizon?: number; rails?: number; gauge?: number }

/** Épaisseurs des caisses ouvertes : toit, plancher, châssis, rayon des roues. */
export const RELIEF_DIM = { roof: 10, floor: 8, chassis: 6, wheel: 10 };

/** Les roues de l'autre côté d'une caisse sont à cette fraction de sa profondeur : écartement des rails = RAIL_GAUGE × depth. */
export const RAIL_GAUGE = 0.8;

/** Ce que dessine une zone en relief, hors de son rectangle compris : [x0, y0, x1, y1]. */
export function reliefExtent(sc: Scenario, z: Zone): [number, number, number, number] {
  const r = z.relief!, [x, y, w, h] = z.rect, [dx, dy] = reliefOffset(sc, r), look = r.look ?? 'box';
  if (look === 'box') return [x, y + dy, x + w + dx, y + h];
  const D = RELIEF_DIM, bottom = y + h + D.floor + D.chassis + 2 * D.wheel - 4;
  let top = y - D.roof + dy, right = x + w + Math.max(dx + 6, r.bridge ?? 0);
  if (look === 'locomotive') {
    const nose = r.nose ?? w;
    right = Math.max(right, x + w + nose + 20);
    top = Math.min(top, y + h - 2 - h * 0.6 - h * 0.72);
  }
  return [x - 6, top, right, bottom];
}

/** Décalage de la profondeur d'une zone en relief (vers la droite et le haut). */
export function reliefOffset(sc: Scenario, r: Relief): [number, number] {
  const a = ((sc.board.relief?.angle ?? 30) * Math.PI) / 180;
  return [r.depth * Math.cos(a), -r.depth * Math.sin(a)];
}

/** Ombre au sol d'une pièce posée dans cette zone : 'soft' dans une caisse en relief (lumière des fenêtres),
 * 'sun' sur un décor ou sur une zone d'un groupe en relief, '0' sinon. */
export function hasGround(sc: Scenario, zoneId: string): '0' | 'soft' | 'sun' {
  const z = sc.zones.find((q) => q.id === zoneId);
  if (!z) return '0';
  if (z.relief) return 'soft';
  if (z.group && sc.zones.find((q) => q.id === z.group)?.relief) return 'sun';
  const [x, y, w, h] = z.rect;
  return sc.zones.some((b) => b.backdrop && b !== z && x >= b.rect[0] && y >= b.rect[1] && x + w <= b.rect[0] + b.rect[2] && y + h <= b.rect[1] + b.rect[3]) ? 'sun' : '0';
}

export interface Player { id: string; name: Text; color: string }

/** group : cadre qui entoure d'autres zones (le plateau complet d'un joueur), dessiné dessous, sans composant. */
export type ZoneKind = 'row' | 'hand' | 'pile' | 'deck' | 'discard' | 'area' | 'slot' | 'track' | 'info' | 'group';
export type ZoneLayout = 'row' | 'column' | 'stack' | 'fan' | 'grid' | 'free' | 'cells' | 'hex' | 'track';

/** Piste numérotée (score…) : cases from..to le long du bord (loop), en serpentin (rows) ou en ligne (row). */
export interface Track {
  from: number;
  to: number;
  path?: 'loop' | 'rows' | 'row';
  start?: 'nw' | 'ne' | 'se' | 'sw';
  cols?: number;
  every?: number;
}

/** Plateau d'hexagones (pointe en haut) : longueur de chaque rangée, rayon, décalage des rangées. */
export interface HexGrid {
  rows: number[];
  radius?: number;
  stagger?: 'center' | 'odd' | 'even';
  /** Règles de pose vérifiées par le validateur. */
  rules?: ('distance' | 'connected')[];
}
export type HexCorner = 'n' | 'ne' | 'se' | 's' | 'sw' | 'nw';
export type HexSide = 'ne' | 'e' | 'se' | 'sw' | 'w' | 'nw';

export interface Zone {
  id: string;
  kind: ZoneKind;
  label?: Text;
  owner?: string;
  /** Étiquette à gauche (défaut) ou centrée. */
  labelAlign?: 'start' | 'middle';
  /** Boîte en carton en perspective (épaisseur en haut et à droite). */
  relief?: Relief;
  /** Décor dessiné dans la zone (ciel, horizon, sol, rails), sous les autres zones. */
  backdrop?: Backdrop;
  /** Image de fond (chemin relatif au dossier du jeu). */
  image?: string;
  /** Rectangle de l'image de fond s'il déborde de la zone (repère du plateau). */
  imageRect?: [number, number, number, number];
  rect: [number, number, number, number];
  layout?: ZoneLayout;
  gap?: number;
  /** row/column/grid : index = place fixe, les pièces ne se tassent pas. */
  slots?: boolean;
  /** Avec slots : emplacements vides dessinés (contour), pour count pièces de taille size. */
  places?: { count: number; size: [number, number]; shape?: 'rect' | 'circle' };
  /** Layout cells : cases vides dessinées (cols × rows cases de taille size). */
  grid?: { cols: number; rows: number; size: [number, number] };
  hidden?: boolean;
  /** Contenu caché aux autres joueurs : œil barré en haut à droite de la zone. */
  secret?: boolean;
  text?: Text;
  match?: 'edges' | 'parts';
  hex?: HexGrid;
  track?: Track;
  /** Zone groupe qui contient cette zone : elle suit sa vue (déplacement, réduction). */
  group?: string;
  /** Zone groupe : vue par défaut (où se place son coin haut-gauche, et à quelle échelle). Défaut : sur place, échelle 1. */
  view?: View;
}

/** Vue d'un groupe de zones : coin haut-gauche du groupe sur le plateau, et échelle. */
export interface View { x: number; y: number; scale: number }

export interface Terrain {
  id: string;
  label?: Text;
  color: string;
  pattern?: 'none' | 'grass' | 'trees' | 'houses' | 'water' | 'stones';
  fence?: boolean;
}

export type Side = 'n' | 'e' | 's' | 'w';
export type HalfDiagonal = 'ne' | 'se' | 'sw' | 'nw';
export const SIDES: Side[] = ['n', 'e', 's', 'w'];

export type Mark = 'none' | 'spots' | 'stripes' | 'checks' | 'zigzag';
export interface Part { terrain: string; icon?: string; color?: string; mark?: Mark; count?: number; image?: string }

/**
 * Deux parties se raccordent-elles ? 'edges' : même terrain ; 'parts' : même terrain et même couleur
 * (une partie bleue ne touche qu'une partie bleue du même terrain). Une icône sans couleur ne compte pas.
 */
export function partsMatch(a: Part | undefined, b: Part | undefined, mode: 'edges' | 'parts'): boolean {
  if (!a || !b || a.terrain !== b.terrain) return false;
  if (mode === 'edges') return true;
  return (a.color ?? '').toLowerCase() === (b.color ?? '').toLowerCase();
}

export interface Design {
  split: 'none' | 'diagonals';
  fill?: Part;
  quarters?: Record<Side, Part>;
  open?: HalfDiagonal[];
  /** Connecteurs : barre du centre au milieu de chacun de ces côtés (carte non tournée). */
  links?: Side[];
  /** Disque central cerclé, par-dessus les connecteurs. */
  hub?: { color?: string; icon?: string; image?: string };
  linkColor?: string;
}

export type Tone = 'neutral' | 'info' | 'success' | 'warning' | 'danger' | 'accent';

/**
 * Champ d'une carte détaillée : rectangle (fractions 0–1 de la carte) avec un fond et un texte.
 * Ciblable comme partie de carte : '<carte>:<id du champ>'.
 */
export interface CardField {
  id: string;
  x: number; y: number; w: number; h: number;
  text?: string | Text;
  fill?: string;
  color?: string;
  /** Taille du texte en fraction de la hauteur de la carte (défaut : 60 % de la hauteur du champ). */
  size?: number;
  align?: 'start' | 'middle' | 'end';
  bold?: boolean;
  /** Dessine un dos de carte miniature dans le champ (ex. « piocher une carte »). */
  back?: boolean;
  /** Visuel officiel dans le rectangle du champ. */
  image?: string;
}

export interface Component {
  id: string;
  kind: 'card' | 'token' | 'pawn' | 'die' | 'tile' | 'marker';
  value?: string | number;
  badge?: string;
  label?: Text;
  tone?: Tone;
  color?: string;
  owner?: string;
  shape?: 'rect' | 'circle' | 'hex' | 'diamond' | 'house' | 'city' | 'wagon' | 'meeple' | 'none';
  size?: [number, number];
  /** Visuel officiel de la face (chemin relatif au dossier du jeu), par-dessus le dessin abstrait. */
  image?: string | null;
  backImage?: string;
  back?: string;
  design?: Design;
  /** Jeton ou dé à deux faces au choix : deux symboles séparés par une diagonale (remplace value). */
  choice?: [string, string];
  /** Carte détaillée : champs positionnés (remplace bandeau, value et badge). */
  fields?: CardField[];
  textColor?: string;
  /** Composant d'où il vient en apparaissant et où il retourne en disparaissant (pile de la banque). */
  source?: string;
}

export interface Placement {
  zone: string; index?: number; faceUp?: boolean; x?: number; y?: number; rotate?: number;
  cell?: [number, number];
  cover?: boolean;
  /** Agrandissement du composant (ex. 3 pour présenter une carte de près). Animé comme un déplacement. */
  scale?: number;
  /** Zone 'hex' : intersection [col, ligne, coin] ou côté [col, ligne, côté] d'une case. */
  vertex?: [number, number, HexCorner];
  edge?: [number, number, HexSide];
  /** Zone 'track' : valeur de la case (score). */
  value?: number;
}
export type StateMap = Record<string, Placement>;

export interface Highlight { target: string; style?: 'pulse' | 'glow' | 'outline' | 'danger' }
/** bend : courbure (1 par défaut, -1 côté opposé, 0 droite) ; labelOffset : décalage de l'étiquette. */
export interface Arrow { from: string; to: string; label?: Text; bend?: number; labelOffset?: [number, number] }
export interface Callout { target: string; text: Text; position?: 'top' | 'bottom' | 'left' | 'right'; offset?: [number, number] }

export interface Step {
  id: string;
  chapter: string;
  title?: Text;
  state?: StateMap;
  delta?: Record<string, Placement | null>;
  zoneText?: Record<string, Text>;
  /** Vues des groupes à partir de cette étape (null : vue par défaut du groupe). Ex. passer au premier plan le plateau d'un autre joueur. */
  views?: Record<string, View | null>;
  /** Vitesse des décors (zones à backdrop) à partir de cette étape (persiste ensuite) : 0 en pause, 1 normal, 2-3 rapide. */
  motion?: Record<string, number>;
  /** Ordre des mouvements : chaque groupe bouge après le précédent ; les composants non listés bougent avec le premier. */
  sequence?: string[][];
  /** Zoom de la caméra sur ces cibles pendant l'étape (sur tous les écrans). */
  camera?: string[];
  highlight?: Highlight[];
  arrows?: Arrow[];
  callouts?: Callout[];
  narration: Text;
  sourceRefs?: string[];
  /** Section (niveau 2 du menu) du chapitre de l'étape. */
  section?: string;
  /** Temps de l'étape : chacun démarre au début d'une phrase de la narration, synchronisé avec la voix. */
  beats?: Beat[];
}

/** Un temps : ce qui change quand la voix arrive à la phrase qui commence par `at`. */
export interface Beat {
  at: Text;
  /** true : le temps se joue à la FIN de la phrase `at` (l'action tombe quand la phrase qui la dit se termine). */
  end?: boolean;
  delta?: Record<string, Placement | null>;
  /** Encarts info mis à jour à ce temps (le score change quand la voix l'annonce) ; persiste ensuite. */
  zoneText?: Record<string, Text>;
  sequence?: string[][];
  camera?: string[];
  highlight?: Highlight[];
  arrows?: Arrow[];
  callouts?: Callout[];
}

export interface Section { id: string; title: Text }
export interface Chapter { id: string; title: Text; sections?: Section[] }

export interface Scenario {
  schemaVersion: '0.1';
  game: Game;
  board: Board;
  players: Player[];
  terrains?: Terrain[];
  zones: Zone[];
  components: Component[];
  chapters: Chapter[];
  steps: Step[];
}

/** État résolu d'une étape : placements + textes des zones info. */
export interface ResolvedStep {
  placements: StateMap;
  zoneText: Record<string, Text>;
  /** Vue courante de chaque groupe qui en a une (hors vue identité). */
  views: Record<string, View>;
  /** Vitesse courante de chaque décor qui roule. */
  motion: Record<string, number>;
  /** Étape à temps : sous-états, du temps 0 (début de l'étape) au dernier (= cet état final). */
  beats?: ResolvedStep[];
}

/** Ce que montre le temps k d'une étape : mises en valeur héritées du temps précédent si le temps n'en donne pas. */
export function beatView(step: Step, k: number): Step {
  if (!step.beats?.length || k <= 0) return { ...step, beats: undefined };
  let v: Step = { ...step, beats: undefined };
  for (let j = 0; j < Math.min(k, step.beats.length); j++) {
    const b = step.beats[j];
    const marks = b.highlight || b.arrows || b.callouts;
    v = {
      ...v,
      sequence: b.sequence,
      camera: b.camera ?? v.camera,
      highlight: marks ? b.highlight : v.highlight,
      arrows: marks ? b.arrows : v.arrows,
      callouts: marks ? b.callouts : v.callouts,
    };
  }
  return v;
}

/** Fin de la phrase qui commence en `i` : début de la phrase suivante, ou fin du texte. */
export function sentenceEnd(text: string, i: number): number {
  const m = /[.!?…]["»”]?\s+/g;
  m.lastIndex = i;
  const r = m.exec(text);
  return r ? r.index + r[0].length : text.length;
}

/** Ce que dit la voix pour l'étape i : le titre du chapitre quand l'étape l'ouvre (il situe
 *  l'auditeur), puis la narration. Les titres de section et d'étape ne sont jamais lus : la
 *  narration doit se comprendre sans eux. `shift` = longueur du préfixe (décale les temps). */
export function spokenText(sc: Scenario, i: number, lang: Lang, fallback?: Lang): { text: string; shift: number } {
  const step = sc.steps[i];
  const narration = t(step.narration, lang, fallback);
  if (i > 0 && sc.steps[i - 1].chapter === step.chapter) return { text: narration, shift: 0 };
  const title = t(sc.chapters.find((c) => c.id === step.chapter)?.title, lang, fallback).trim();
  if (!title) return { text: narration, shift: 0 };
  const prefix = (/[.!?…]$/.test(title) ? title : title + '.') + ' ';
  return { text: prefix + narration, shift: prefix.length };
}

/** Position (en caractères) où se joue chaque temps : début de la phrase `at`, ou sa fin si `end`.
 *  null si un repère manque. */
export function beatOffsets(step: Step, lang: Lang, fallback?: Lang): number[] | null {
  if (!step.beats?.length) return [];
  const text = t(step.narration, lang, fallback);
  const out: number[] = [];
  for (const b of step.beats) {
    const at = t(b.at, lang, fallback);
    const i = at ? text.indexOf(at) : -1;
    if (i < 0 || (i === 0 && !b.end)) return null;
    out.push(b.end ? sentenceEnd(text, i) : i);
  }
  return out;
}

/** Transformation d'une zone (de son groupe), ou null si elle reste sur place. */
export interface ZoneMap { gx: number; gy: number; x: number; y: number; scale: number }

export function zoneMap(sc: Scenario, zoneId: string, views: Record<string, View>): ZoneMap | null {
  const z = sc.zones.find((q) => q.id === zoneId);
  const gid = z?.kind === 'group' ? z.id : z?.group;
  const g = gid ? sc.zones.find((q) => q.id === gid) : undefined;
  const v = gid ? views[gid] : undefined;
  if (!g || !v) return null;
  return { gx: g.rect[0], gy: g.rect[1], x: v.x, y: v.y, scale: v.scale };
}

export function mapPoint(m: ZoneMap | null, x: number, y: number): [number, number] {
  return m ? [m.x + (x - m.gx) * m.scale, m.y + (y - m.gy) * m.scale] : [x, y];
}

/** Rectangle d'une zone tel qu'affiché (vue de son groupe appliquée). */
export function zoneRect(sc: Scenario, z: Zone, views: Record<string, View>): [number, number, number, number] {
  const m = zoneMap(sc, z.id, views);
  const [x, y] = mapPoint(m, z.rect[0], z.rect[1]);
  const s = m?.scale ?? 1;
  return [x, y, z.rect[2] * s, z.rect[3] * s];
}

/** Vues par défaut des groupes (celles déclarées sur les zones). */
export function defaultViews(sc: Scenario): Record<string, View> {
  const v: Record<string, View> = {};
  for (const z of sc.zones) if (z.kind === 'group' && z.view) v[z.id] = z.view;
  return v;
}

/** Applique state/delta étape par étape pour obtenir l'état complet de chacune. */
export function resolveSteps(sc: Scenario): ResolvedStep[] {
  const out: ResolvedStep[] = [];
  let placements: StateMap = {};
  let zoneText: Record<string, Text> = {};
  for (const z of sc.zones) if (z.text) zoneText[z.id] = z.text;
  const defaults = defaultViews(sc);
  let views: Record<string, View> = { ...defaults };
  let motion: Record<string, number> = {};

  for (const step of sc.steps) {
    if (step.state) {
      placements = { ...step.state };
    } else if (step.delta) {
      placements = { ...placements };
      for (const [id, p] of Object.entries(step.delta)) {
        if (p === null) delete placements[id];
        else placements[id] = p;
      }
    }
    if (step.zoneText) zoneText = { ...zoneText, ...step.zoneText };
    if (step.views) {
      views = { ...views };
      for (const [g, v] of Object.entries(step.views)) {
        if (v) views[g] = v;
        else if (defaults[g]) views[g] = defaults[g];
        else delete views[g];
      }
    }
    if (step.motion) motion = { ...motion, ...step.motion };
    const rs: ResolvedStep = { placements, zoneText, views, motion };
    if (step.beats?.length) {
      const subs: ResolvedStep[] = [rs];
      for (const b of step.beats) {
        placements = { ...placements };
        for (const [id, p] of Object.entries(b.delta ?? {})) {
          if (p === null) delete placements[id];
          else placements[id] = p;
        }
        if (b.zoneText) zoneText = { ...zoneText, ...b.zoneText };
        subs.push({ placements, zoneText, views, motion });
      }
      out.push({ ...subs[subs.length - 1], beats: subs });
    } else out.push(rs);
  }
  return out;
}

/** Texte dans la langue voulue, avec repli sur la langue par défaut du jeu. */
export function t(text: Text | undefined, lang: Lang, fallback: Lang = 'fr'): string {
  if (!text) return '';
  return text[lang] ?? text[fallback] ?? Object.values(text)[0] ?? '';
}

export const DEFAULT_CARD: [number, number] = [64, 92];
export const DEFAULT_TOKEN = 36;
/** Hauteur de la bande d'étiquette en haut des zones. */
export const LABEL_BAND = 22;

export function defaultLayout(kind: ZoneKind): ZoneLayout {
  switch (kind) {
    case 'pile': case 'deck': case 'discard': return 'stack';
    case 'area': return 'grid';
    case 'info': return 'free';
    default: return 'row';
  }
}

export function componentSize(c: Component, board: Board): [number, number] {
  if (c.size) return c.size;
  if (c.kind === 'card' || c.kind === 'tile') return board.cardSize ?? DEFAULT_CARD;
  const d = board.tokenSize ?? DEFAULT_TOKEN;
  return [d, d];
}

export interface Pos { x: number; y: number; rotate: number; z: number; scale?: number }

/** Taille affichée d'un composant placé (agrandissement compris). */
export function placedSize(c: Component, board: Board, scale = 1): [number, number] {
  const [w, h] = componentSize(c, board);
  return [w * scale, h * scale];
}

/** Rectangle d'un champ de carte détaillée, dans le repère de la carte (w×h). */
export function fieldPolygon(c: Component, id: string, w: number, h: number): [number, number][] | null {
  const f = c.fields?.find((x) => x.id === id);
  if (!f) return null;
  const x0 = f.x * w, y0 = f.y * h, x1 = (f.x + f.w) * w, y1 = (f.y + f.h) * h;
  return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];
}

/**
 * Calcule la position (coin haut-gauche, repère plateau) de chaque composant placé.
 * Les composants d'une zone sont triés par index explicite, puis ordre de déclaration.
 */
/**
 * Positions de chaque composant posé. Avec `views`, les composants des zones d'un groupe suivent sa vue ;
 * sans, tout est dans le repère d'origine des zones (utile pour vérifier les débordements).
 */
export function layoutPositions(sc: Scenario, placements: StateMap, views?: Record<string, View>): Map<string, Pos> {
  const res = layoutRaw(sc, placements);
  if (!views || !Object.keys(views).length) return res;
  for (const [id, pos] of res) {
    const m = zoneMap(sc, placements[id].zone, views);
    if (!m) continue;
    const [x, y] = mapPoint(m, pos.x, pos.y);
    res.set(id, { ...pos, x, y, scale: (pos.scale ?? 1) * m.scale });
  }
  return res;
}

/** Rectangles des emplacements d'une zone à `places` (repère d'origine de la zone, sans vue) : mêmes positions
 *  que des pièces de cette taille posées aux index 0 à count−1. */
export function placeRects(sc: Scenario, zone: Zone): [number, number, number, number][] {
  if (!zone.places) return [];
  const { count, size } = zone.places;
  const components = Array.from({ length: count }, (_, k) => ({ id: `__place${k}`, kind: 'token', shape: 'rect', size, image: null }) as unknown as Component);
  const placements: StateMap = Object.fromEntries(components.map((c, k) => [c.id, { zone: zone.id, index: k }]));
  const pos = layoutRaw({ ...sc, zones: [{ ...zone, slots: true }], components }, placements);
  return components.map((c) => { const p = pos.get(c.id)!; return [p.x, p.y, size[0], size[1]]; });
}

function layoutRaw(sc: Scenario, placements: StateMap): Map<string, Pos> {
  const zones = new Map(sc.zones.map((z) => [z.id, z]));
  const comps = new Map(sc.components.map((c, i) => [c.id, { c, order: i }]));
  const byZone = new Map<string, { id: string; p: Placement; order: number }[]>();

  for (const [id, p] of Object.entries(placements)) {
    const entry = comps.get(id);
    if (!entry || !zones.has(p.zone)) continue;
    const list = byZone.get(p.zone) ?? [];
    list.push({ id, p, order: entry.order });
    byZone.set(p.zone, list);
  }

  const res = new Map<string, Pos>();
  for (const [zid, items] of byZone) {
    const zone = zones.get(zid)!;
    const [zx, zy0, zw, zh0] = zone.rect;
    // Les étiquettes de zone occupent une bande en haut : on la retire de l'espace utile.
    const top = zone.label && !zone.hidden ? LABEL_BAND : 0;
    const zy = zy0 + top, zh = zh0 - top;
    const layout = zone.layout ?? defaultLayout(zone.kind);
    items.sort((a, b) => (a.p.cover ? 1 : 0) - (b.p.cover ? 1 : 0) || (a.p.index ?? 1e6 + a.order) - (b.p.index ?? 1e6 + b.order));
    const sizes = items.map((it) => placedSize(comps.get(it.id)!.c, sc.board, it.p.scale ?? 1));
    const pad = 10;
    const gap = zone.gap ?? 8;
    const n = items.length;
    const hg = layout === 'hex' ? hexGeometry(zone) : null;
    const tg = layout === 'track' ? trackGeometry(zone) : null;
    // Piste : pièces d'une même case, pour les décaler.
    const sameCell = new Map<number, string[]>();
    if (tg) for (const it of items) {
      const k = tg.indexOf(it.p.value ?? tg.from);
      sameCell.set(k, [...(sameCell.get(k) ?? []), it.id]);
    }
    // Plateau d'hexagones : tuiles, puis côtés (routes), puis intersections (pièces) au-dessus.
    const rank = (p: Placement) => (p.vertex ? 2 : p.edge ? 1 : 0);

    items.forEach((it, i) => {
      const [w, h] = sizes[i];
      let x = zx + pad, y = zy + (zh - h) / 2;
      let rot = it.p.rotate ?? 0;
      switch (layout) {
        case 'row': {
          // Centré verticalement, aligné à gauche ; se resserre si ça déborde.
          if (zone.slots) {
            // Places fixes : la place k est à k × (largeur + écart), resserrées si elles débordent.
            const k = it.p.index ?? i, m = Math.max(n, ...items.map((o) => (o.p.index ?? 0) + 1));
            const step = m > 1 ? Math.min(w + gap, (zw - 2 * pad - w) / (m - 1)) : 0;
            // Capacité connue (places) : le bloc des emplacements est centré dans la zone ; chaque pièce
            // est centrée sur sa place, même si elle est un peu plus petite ou plus grande.
            const pl = zone.places;
            if (pl && m <= pl.count) {
              const pw = pl.size[0], pstep = pl.count > 1 ? Math.min(pw + gap, (zw - 2 * pad - pw) / (pl.count - 1)) : 0;
              const block = pw + (pl.count - 1) * pstep;
              x = zx + Math.max(pad, (zw - block) / 2) + k * pstep + (pw - w) / 2;
              break;
            }
            x = zx + pad + k * step;
            break;
          }
          const total = sizes.reduce((s, [sw]) => s + sw, 0) + gap * (n - 1);
          const avail = zw - 2 * pad;
          // Tailles différentes : on cumule les largeurs qui précèdent.
          const before = sizes.slice(0, i).reduce((s, [sw]) => s + sw + gap, 0);
          x = zx + pad + (total > avail && n > 1 ? i * ((avail - w) / (n - 1)) : before);
          break;
        }
        case 'column': {
          if (zone.slots) {
            const k = it.p.index ?? i, m = Math.max(n, ...items.map((o) => (o.p.index ?? 0) + 1));
            const step = m > 1 ? Math.min(h + gap, (zh - 2 * pad - h) / (m - 1)) : 0;
            x = zx + (zw - w) / 2;
            y = zy + pad + k * step;
            break;
          }
          const total = sizes.reduce((s, [, sh]) => s + sh, 0) + gap * (n - 1);
          const avail = zh - 2 * pad;
          const before = sizes.slice(0, i).reduce((s, [, sh]) => s + sh + gap, 0);
          x = zx + (zw - w) / 2;
          y = zy + pad + (total > avail && n > 1 ? i * ((avail - h) / (n - 1)) : before);
          break;
        }
        case 'stack': {
          // Décalage de 3 max, réduit pour que la pile tienne dans la zone.
          const room = Math.max(0, Math.min(zw - w, zh - h) - 4);
          const off = n > 1 ? Math.min(3, room / (n - 1)) : 0;
          x = zx + (zw - w) / 2 - (n - 1) * off / 2 + i * off;
          y = zy + (zh - h) / 2 - (n - 1) * off / 2 + i * off;
          break;
        }
        case 'fan': {
          // Éventail centré : chevauchement automatique.
          const avail = zw - 2 * pad;
          const step = n > 1 ? Math.min(w + gap, (avail - w) / (n - 1)) : 0;
          const width = w + step * (n - 1);
          x = zx + (zw - width) / 2 + i * step;
          break;
        }
        case 'grid': {
          const cols = Math.max(1, Math.floor((zw - 2 * pad + gap) / (w + gap)));
          const k = zone.slots ? it.p.index ?? i : i;
          x = zx + pad + (k % cols) * (w + gap);
          y = zy + pad + Math.floor(k / cols) * (h + gap);
          break;
        }
        case 'cells': {
          // Quadrillage : la case [col, ligne] fixe la position, sans espace entre cartes par défaut.
          const [col, row] = it.p.cell ?? [i, 0];
          const g = zone.gap ?? 0;
          x = zx + pad + col * (w + g);
          y = zy + pad + row * (h + g);
          // Carte posée par-dessus : légèrement décalée et penchée pour qu'on voie qu'elle recouvre.
          if (it.p.cover) { x += w * 0.08; y -= h * 0.08; rot -= 7; }
          break;
        }
        case 'free': {
          x = zx + (it.p.x ?? pad);
          y = zy0 + (it.p.y ?? pad);
          break;
        }
        case 'hex': {
          // Centré sur la case, l'intersection ou le milieu du côté ; un côté donne aussi l'orientation.
          const p = it.p;
          let c: [number, number] = hg!.center(...(p.cell ?? [0, 0]) as [number, number]);
          if (p.vertex) c = hg!.corner(p.vertex[0], p.vertex[1], p.vertex[2]);
          else if (p.edge) {
            const [a, b] = hg!.edge(p.edge[0], p.edge[1], p.edge[2]);
            c = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
            rot += (Math.atan2(b[1] - a[1], b[0] - a[0]) * 180) / Math.PI;
          }
          x = c[0] - w / 2 + (p.x ?? 0);
          y = c[1] - h / 2 + (p.y ?? 0);
          res.set(it.id, { x, y, rotate: rot, z: rank(p) * 1000 + i, scale: it.p.scale ?? 1 });
          return;
        }
        case 'track': {
          // Centrée sur sa case ; plusieurs pièces sur la même case se décalent en diagonale.
          const k = tg!.indexOf(it.p.value ?? tg!.from);
          const [cx, cy, cw, ch] = tg!.cells[k];
          const mates = sameCell.get(k)!, j = mates.indexOf(it.id), m = mates.length;
          const d = m > 1 ? Math.min(5, (Math.min(cw, ch) * 0.6) / (m - 1)) : 0;
          x = cx + cw / 2 - w / 2 + (j - (m - 1) / 2) * d;
          y = cy + ch / 2 - h / 2 + (j - (m - 1) / 2) * d;
          break;
        }
      }
      res.set(it.id, { x, y, rotate: rot, z: i, scale: it.p.scale ?? 1 });
    });
  }
  return res;
}

// ------------------------------------------------------------------ Dessins de cartes (design)

/** Demi-diagonale qui sépare deux quarts voisins (dans l'ordre horaire). */
export const DIVIDERS: [HalfDiagonal, Side, Side][] = [['ne', 'n', 'e'], ['se', 'e', 's'], ['sw', 's', 'w'], ['nw', 'w', 'n']];

/** Cible '<id>' ou '<id>:<côté>' → [id, côté?]. */
export function parseTarget(target: string): [string, Side | undefined] {
  const [id, part] = target.split(':');
  return [id, part as Side | undefined];
}

/** Part dessinée sur un côté de la carte, dans le repère de la carte (sans rotation). */
export function partAt(d: Design, side: Side): Part | undefined {
  return d.split === 'none' ? d.fill : d.quarters?.[side];
}

/** Côté de la carte (non tournée) qui se retrouve sur le côté `shown` après une rotation horaire de `rotate` degrés. */
export function unrotateSide(shown: Side, rotate = 0): Side {
  const k = ((Math.round(rotate / 90) % 4) + 4) % 4;
  return SIDES[(SIDES.indexOf(shown) - k + 4) % 4];
}

/** Triangle d'un quart (repère de la carte, w×h), sommets dans l'ordre. */
export function quarterPolygon(side: Side, w: number, h: number): [number, number][] {
  const c: [number, number] = [w / 2, h / 2];
  switch (side) {
    case 'n': return [[0, 0], [w, 0], c];
    case 'e': return [[w, 0], [w, h], c];
    case 's': return [[w, h], [0, h], c];
    case 'w': return [[0, h], [0, 0], c];
  }
}

/** Connecteur d'un côté (repère de la carte, w×h) : rectangle du centre au milieu du bord. */
export function linkPolygon(side: Side, w: number, h: number, inner = 0): [number, number][] {
  const m = Math.min(w, h), t = m * LINK_WIDTH / 2, cx = w / 2, cy = h / 2, r = inner * m;
  switch (side) {
    case 'n': return [[cx - t, 0], [cx + t, 0], [cx + t, cy - r], [cx - t, cy - r]];
    case 's': return [[cx - t, cy + r], [cx + t, cy + r], [cx + t, h], [cx - t, h]];
    case 'e': return [[cx + r, cy - t], [w, cy - t], [w, cy + t], [cx + r, cy + t]];
    case 'w': return [[0, cy - t], [cx - r, cy - t], [cx - r, cy + t], [0, cy + t]];
  }
}
/** Rayon du disque central (hub), cercle compris, en fraction du petit côté : le connecteur visible commence là. */
export const HUB_RADIUS = 0.345;
/** Épaisseur d'un connecteur, en fraction du petit côté de la carte. */
export const LINK_WIDTH = 0.14;

/** Cases dessinées d'une zone cells à grid : [x, y, w, h] dans le repère d'origine de la zone, ligne par ligne. */
export function gridRects(zone: Zone): [number, number, number, number][] {
  if (!zone.grid || zone.layout !== 'cells') return [];
  const { cols, rows, size: [w, h] } = zone.grid;
  const top = zone.label && !zone.hidden ? LABEL_BAND : 0;
  const pad = 10, g = zone.gap ?? 0, [zx, zy] = zone.rect;
  const out: [number, number, number, number][] = [];
  for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) out.push([zx + pad + c * (w + g), zy + top + pad + r * (h + g), w, h]);
  return out;
}

/** Point d'un quart où poser son symbole (un peu vers le bord, là où le triangle est large). */
export function quarterAnchor(side: Side, w: number, h: number): [number, number] {
  const k = 0.23;
  switch (side) {
    case 'n': return [w / 2, h * k];
    case 'e': return [w * (1 - k), h / 2];
    case 's': return [w / 2, h * (1 - k)];
    case 'w': return [w * k, h / 2];
  }
}

/** Passe un point du repère de la carte au repère du plateau (rotation autour du centre). */
export function toBoard(pt: [number, number], pos: Pos, w: number, h: number): [number, number] {
  const a = (pos.rotate * Math.PI) / 180;
  const s = pos.scale ?? 1;
  const dx = (pt[0] - w / 2) * s, dy = (pt[1] - h / 2) * s;
  return [pos.x + (w * s) / 2 + dx * Math.cos(a) - dy * Math.sin(a), pos.y + (h * s) / 2 + dx * Math.sin(a) + dy * Math.cos(a)];
}

// ------------------------------------------------------------------ Plateau d'hexagones (layout 'hex')

export const HEX_CORNERS: HexCorner[] = ['n', 'ne', 'se', 's', 'sw', 'nw'];
export const HEX_SIDES: HexSide[] = ['ne', 'e', 'se', 'sw', 'w', 'nw'];
/** Côté → ses deux coins (sens horaire). */
const SIDE_CORNERS: Record<HexSide, [HexCorner, HexCorner]> = {
  ne: ['n', 'ne'], e: ['ne', 'se'], se: ['se', 's'], sw: ['s', 'sw'], w: ['sw', 'nw'], nw: ['nw', 'n'],
};
const CORNER_ANGLE: Record<HexCorner, number> = { n: -90, ne: -30, se: 30, s: 90, sw: 150, nw: 210 };

export interface HexGeometry {
  radius: number;
  /** Case existe-t-elle ? */
  has(col: number, row: number): boolean;
  center(col: number, row: number): [number, number];
  corner(col: number, row: number, k: HexCorner): [number, number];
  edge(col: number, row: number, s: HexSide): [[number, number], [number, number]];
  /** Clé commune aux cases qui partagent une intersection / un côté. */
  vertexKey(col: number, row: number, k: HexCorner): string;
  edgeKey(col: number, row: number, s: HexSide): string;
  /** Toutes les intersections : clé → coins voisins (clés), et côtés (clés) qui y aboutissent. */
  graph(): { vertices: Map<string, Set<string>>; edges: Map<string, [string, string]> };
  /** Hexagone d'une case (sommets n, ne, se, s, sw, nw). */
  polygon(col: number, row: number): [number, number][];
}

/** Géométrie d'une zone 'hex' (pointe en haut), centrée dans l'espace utile de la zone. */
export function hexGeometry(zone: Zone): HexGeometry {
  const g = zone.hex ?? { rows: [1] };
  const rows = g.rows.length ? g.rows : [1];
  const stagger = g.stagger ?? 'center';
  const maxLen = Math.max(...rows);
  const [zx, zy0, zw, zh0] = zone.rect;
  const top = zone.label && !zone.hidden ? LABEL_BAND : 0;
  const pad = 10;
  const availW = zw - 2 * pad, availH = zh0 - top - 2 * pad;
  const unitsW = Math.sqrt(3) * (maxLen + (stagger === 'center' ? 0 : 0.5));
  const unitsH = 2 + 1.5 * (rows.length - 1);
  const R = g.radius ?? Math.min(availW / unitsW, availH / unitsH);
  const W = Math.sqrt(3) * R;
  const cx = zx + zw / 2;
  const cy = zy0 + top + pad + availH / 2;
  const y0 = cy - (1.5 * R * (rows.length - 1)) / 2;
  const has = (col: number, row: number) => row >= 0 && row < rows.length && col >= 0 && col < rows[row];
  const center = (col: number, row: number): [number, number] => {
    const len = stagger === 'center' ? rows[row] ?? maxLen : maxLen;
    let shift = 0;
    if (stagger === 'odd') shift = (row % 2 === 1 ? 0.5 : 0) - 0.25;
    if (stagger === 'even') shift = (row % 2 === 0 ? 0.5 : 0) - 0.25;
    return [cx + (col - (len - 1) / 2 + shift) * W, y0 + row * 1.5 * R];
  };
  const corner = (col: number, row: number, k: HexCorner): [number, number] => {
    const [x, y] = center(col, row);
    const a = (CORNER_ANGLE[k] * Math.PI) / 180;
    return [x + R * Math.cos(a), y + R * Math.sin(a)];
  };
  const key = (pt: [number, number]) => `${Math.round(pt[0] * 2) / 2},${Math.round(pt[1] * 2) / 2}`;
  const edge = (col: number, row: number, s: HexSide): [[number, number], [number, number]] => {
    const [a, b] = SIDE_CORNERS[s];
    return [corner(col, row, a), corner(col, row, b)];
  };
  const vertexKey = (col: number, row: number, k: HexCorner) => key(corner(col, row, k));
  const edgeKey = (col: number, row: number, s: HexSide) => {
    const [a, b] = edge(col, row, s).map(key).sort();
    return `${a}|${b}`;
  };
  let cache: ReturnType<HexGeometry['graph']> | null = null;
  const graph = () => {
    if (cache) return cache;
    const vertices = new Map<string, Set<string>>();
    const edges = new Map<string, [string, string]>();
    rows.forEach((len, row) => {
      for (let col = 0; col < len; col++) for (const s of HEX_SIDES) {
        const [a, b] = edge(col, row, s).map(key);
        edges.set(edgeKey(col, row, s), [a, b]);
        if (!vertices.has(a)) vertices.set(a, new Set());
        if (!vertices.has(b)) vertices.set(b, new Set());
        vertices.get(a)!.add(b);
        vertices.get(b)!.add(a);
      }
    });
    cache = { vertices, edges };
    return cache;
  };
  const polygon = (col: number, row: number) => HEX_CORNERS.map((k) => corner(col, row, k));
  return { radius: R, has, center, corner, edge, vertexKey, edgeKey, graph, polygon };
}

/** Cible de plateau hexagonal : '<zone>@h<col>,<ligne>', '@v<col>,<ligne>,<coin>' ou '@e<col>,<ligne>,<côté>'. */
export type HexTarget =
  | { zone: string; kind: 'h'; col: number; row: number }
  | { zone: string; kind: 'v'; col: number; row: number; corner: HexCorner }
  | { zone: string; kind: 'e'; col: number; row: number; side: HexSide };

export function parseHexTarget(target: string): HexTarget | null {
  const m = /^([a-z0-9][a-z0-9-]*)@([hve])(\d+),(\d+)(?:,([a-z]+))?$/.exec(target);
  if (!m) return null;
  const [, zone, kind, c, r, k] = m;
  const col = Number(c), row = Number(r);
  if (kind === 'h') return k ? null : { zone, kind: 'h', col, row };
  if (kind === 'v') return HEX_CORNERS.includes(k as HexCorner) ? { zone, kind: 'v', col, row, corner: k as HexCorner } : null;
  return HEX_SIDES.includes(k as HexSide) ? { zone, kind: 'e', col, row, side: k as HexSide } : null;
}

/** Polygone (coordonnées plateau) d'une cible hexagonale : case, petit cercle d'intersection, bande le long d'un côté. */
export function hexTargetPolygon(sc: Scenario, target: string): [number, number][] | null {
  const ht = parseHexTarget(target);
  const zone = ht && sc.zones.find((z) => z.id === ht.zone);
  if (!ht || !zone || zone.layout !== 'hex') return null;
  const g = hexGeometry(zone);
  if (!g.has(ht.col, ht.row)) return null;
  if (ht.kind === 'h') return g.polygon(ht.col, ht.row);
  if (ht.kind === 'v') {
    const [x, y] = g.corner(ht.col, ht.row, ht.corner);
    const r = Math.max(9, g.radius * 0.2);
    return Array.from({ length: 20 }, (_, i) => [x + r * Math.cos((i * Math.PI) / 10), y + r * Math.sin((i * Math.PI) / 10)] as [number, number]);
  }
  const [a, b] = g.edge(ht.col, ht.row, ht.side);
  const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
  const ux = (b[0] - a[0]) / len, uy = (b[1] - a[1]) / len;
  const hw = Math.max(5, g.radius * 0.1), inset = g.radius * 0.18;
  const p = (t: number, s: number): [number, number] => [a[0] + ux * t - uy * s, a[1] + uy * t + ux * s];
  return [p(inset, -hw), p(len - inset, -hw), p(len - inset, hw), p(inset, hw)];
}

// ------------------------------------------------------------------ Piste numérotée (layout 'track')

export interface TrackGeometry {
  from: number;
  /** Nombre de valeurs (to − from + 1). */
  n: number;
  /** Rectangle [x, y, w, h] (plateau, sans vue) de la case de chaque valeur, dans l'ordre. */
  cells: [number, number, number, number][];
  /** Rang de la case d'une valeur (une valeur au-delà de 'to' refait le tour). */
  indexOf(value: number): number;
  /** Rangs où la piste tourne (coins), pour qu'une pièce qui avance suive la piste. */
  turns: number[];
}

export function trackGeometry(zone: Zone): TrackGeometry {
  const t = zone.track ?? { from: 0, to: 0 };
  const n = Math.max(1, t.to - t.from + 1);
  const top = zone.label && !zone.hidden ? LABEL_BAND : 0;
  const [zx, zy0, zw, zh0] = zone.rect;
  const pad = 4, X = zx + pad, Y = zy0 + top + pad, W = zw - 2 * pad, H = zh0 - top - 2 * pad;
  const cells: [number, number, number, number][] = [];
  const turns: number[] = [];
  const path = t.path ?? 'loop';
  if (path === 'row') {
    const cw = W / n;
    for (let k = 0; k < n; k++) cells.push([X + k * cw, Y, cw, H]);
  } else if (path === 'rows') {
    const cols = t.cols ?? Math.max(1, Math.round(Math.sqrt((n * W) / H)));
    const rows = Math.ceil(n / cols), cw = W / cols, ch = H / rows;
    for (let k = 0; k < n; k++) {
      const r = Math.floor(k / cols), c = r % 2 ? cols - 1 - (k % cols) : k % cols;
      cells.push([X + c * cw, Y + r * ch, cw, ch]);
      if (k % cols === cols - 1 && k < n - 1) turns.push(k);
    }
  } else {
    // Tour du rectangle : a cases en haut et en bas, b sur les côtés (coins compris), 2a + 2b − 4 ≥ n.
    const P = n + (n % 2);
    const a = Math.max(2, Math.min(P / 2, Math.round(((P + 4) / 2) * (W / (W + H)))));
    const b = (P + 4) / 2 - a;
    const cw = W / a, ch = H / Math.max(2, b);
    const ring: [number, number, number, number][] = [];
    for (let c = 0; c < a; c++) ring.push([X + c * cw, Y, cw, ch]);
    for (let r = 1; r < b; r++) ring.push([X + W - cw, Y + r * ch, cw, ch]);
    for (let c = a - 2; c >= 0; c--) ring.push([X + c * cw, Y + H - ch, cw, ch]);
    for (let r = b - 2; r >= 1; r--) ring.push([X, Y + r * ch, cw, ch]);
    const corners = [0, a - 1, a - 1 + b - 1, 2 * (a - 1) + b - 1];
    const s0 = corners[['nw', 'ne', 'se', 'sw'].indexOf(t.start ?? 'nw')];
    for (let k = 0; k < n; k++) cells.push(ring[(s0 + k) % ring.length]);
    for (const c of corners) {
      const k = (c - s0 + ring.length) % ring.length;
      if (k > 0 && k < n) turns.push(k);
    }
    turns.sort((p, q) => p - q);
  }
  const indexOf = (v: number) => ((((v - t.from) % n) + n) % n);
  return { from: t.from, n, cells, indexOf, turns };
}

/** Coins traversés (centres de cases, plateau sans vue) par une pièce qui avance de la valeur v0 à v1 sur la piste. */
export function trackWaypoints(zone: Zone, v0: number, v1: number): [number, number][] {
  const g = trackGeometry(zone);
  const i0 = g.indexOf(v0), steps = v1 - v0;
  if (steps === 0 || Math.abs(steps) >= g.n * 3) return [];
  const out: [number, number][] = [];
  const dir = Math.sign(steps);
  for (let s = 1; s < Math.abs(steps); s++) {
    const k = (((i0 + dir * s) % g.n) + g.n) % g.n;
    // Coin de la piste, ou bouclage (dernière case → première).
    if (g.turns.includes(k) || (dir > 0 && k === 0) || (dir < 0 && k === g.n - 1)) {
      const [x, y, w, h] = g.cells[k];
      out.push([x + w / 2, y + h / 2]);
    }
  }
  return out;
}

/** Cible de piste : '<zone>@t<valeur>'. */
export function parseTrackTarget(target: string): { zone: string; value: number } | null {
  const m = /^([a-z0-9][a-z0-9-]*)@t(-?\d+)$/.exec(target);
  return m ? { zone: m[1], value: Number(m[2]) } : null;
}

/** Polygone d'une case de piste visée par '<zone>@t<valeur>'. */
export function trackTargetPolygon(sc: Scenario, target: string): [number, number][] | null {
  const tt = parseTrackTarget(target);
  const zone = tt && sc.zones.find((z) => z.id === tt.zone);
  if (!tt || !zone || zone.layout !== 'track') return null;
  const [x, y, w, h] = trackGeometry(zone).cells[trackGeometry(zone).indexOf(tt.value)];
  return [[x, y], [x + w, y], [x + w, y + h], [x, y + h]];
}

/** Contour (coordonnées plateau) d'un composant placé : hexagone, ou rectangle tourné. Null = rectangle droit. */
export function componentOutline(c: Component, pos: Pos, board: Board): [number, number][] | null {
  const [w, h] = componentSize(c, board);
  if (c.shape === 'hex') {
    return Array.from({ length: 6 }, (_, i) => {
      const a = Math.PI / 6 + (i * Math.PI) / 3;
      return toBoard([w / 2 + (w / 2) * Math.cos(a), h / 2 + (h / 2) * Math.sin(a)], pos, w, h);
    });
  }
  if (((pos.rotate % 360) + 360) % 360 === 0 && (pos.scale ?? 1) === 1) return null;
  return ([[0, 0], [w, 0], [w, h], [0, h]] as [number, number][]).map((pt) => toBoard(pt, pos, w, h));
}

/** Toutes les images citées par le scénario (chemins relatifs au dossier du jeu), sans doublon. */
export function scenarioImages(sc: Scenario): string[] {
  const out = new Set<string>();
  const add = (x?: string | null) => { if (x) out.add(x); };
  add(sc.board.image);
  for (const z of sc.zones) add(z.image);
  for (const c of sc.components) {
    add(c.image);
    add(c.backImage);
    for (const f of c.fields ?? []) add(f.image);
    const d = c.design;
    if (d) {
      add(d.hub?.image);
      add(d.fill?.image);
      for (const q of Object.values(d.quarters ?? {})) add(q.image);
    }
  }
  return [...out];
}
