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
  designers?: string[];
  sources: Source[];
}

export interface Board { width: number; height: number; cardSize?: [number, number]; tokenSize?: number }
export interface Player { id: string; name: Text; color: string }

export type ZoneKind = 'row' | 'hand' | 'pile' | 'deck' | 'discard' | 'area' | 'slot' | 'track' | 'info';
export type ZoneLayout = 'row' | 'column' | 'stack' | 'fan' | 'grid' | 'free';

export interface Zone {
  id: string;
  kind: ZoneKind;
  label?: Text;
  owner?: string;
  rect: [number, number, number, number];
  layout?: ZoneLayout;
  gap?: number;
  hidden?: boolean;
  text?: Text;
}

export type Tone = 'neutral' | 'info' | 'success' | 'warning' | 'danger' | 'accent';

export interface Component {
  id: string;
  kind: 'card' | 'token' | 'pawn' | 'die' | 'tile' | 'marker';
  value?: string | number;
  badge?: string;
  label?: Text;
  tone?: Tone;
  color?: string;
  owner?: string;
  shape?: 'rect' | 'circle' | 'hex' | 'diamond';
  size?: [number, number];
  image?: string | null;
  back?: string;
}

export interface Placement { zone: string; index?: number; faceUp?: boolean; x?: number; y?: number; rotate?: number }
export type StateMap = Record<string, Placement>;

export interface Highlight { target: string; style?: 'pulse' | 'glow' | 'outline' }
export interface Arrow { from: string; to: string; label?: Text }
export interface Callout { target: string; text: Text; position?: 'top' | 'bottom' | 'left' | 'right' }

export interface Step {
  id: string;
  chapter: string;
  title?: Text;
  state?: StateMap;
  delta?: Record<string, Placement | null>;
  zoneText?: Record<string, Text>;
  highlight?: Highlight[];
  arrows?: Arrow[];
  callouts?: Callout[];
  narration: Text;
  sourceRefs?: string[];
}

export interface Chapter { id: string; title: Text }

export interface Scenario {
  schemaVersion: '0.1';
  game: Game;
  board: Board;
  players: Player[];
  zones: Zone[];
  components: Component[];
  chapters: Chapter[];
  steps: Step[];
}

/** État résolu d'une étape : placements + textes des zones info. */
export interface ResolvedStep {
  placements: StateMap;
  zoneText: Record<string, Text>;
}

/** Applique state/delta étape par étape pour obtenir l'état complet de chacune. */
export function resolveSteps(sc: Scenario): ResolvedStep[] {
  const out: ResolvedStep[] = [];
  let placements: StateMap = {};
  let zoneText: Record<string, Text> = {};
  for (const z of sc.zones) if (z.text) zoneText[z.id] = z.text;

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
    out.push({ placements, zoneText });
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

export interface Pos { x: number; y: number; rotate: number; z: number }

/**
 * Calcule la position (coin haut-gauche, repère plateau) de chaque composant placé.
 * Les composants d'une zone sont triés par index explicite, puis ordre de déclaration.
 */
export function layoutPositions(sc: Scenario, placements: StateMap): Map<string, Pos> {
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
    items.sort((a, b) => (a.p.index ?? 1e6 + a.order) - (b.p.index ?? 1e6 + b.order));
    const sizes = items.map((it) => componentSize(comps.get(it.id)!.c, sc.board));
    const pad = 10;
    const gap = zone.gap ?? 8;
    const n = items.length;

    items.forEach((it, i) => {
      const [w, h] = sizes[i];
      let x = zx + pad, y = zy + (zh - h) / 2;
      const rot = it.p.rotate ?? 0;
      switch (layout) {
        case 'row': {
          // Centré verticalement, aligné à gauche ; se resserre si ça déborde.
          const total = sizes.reduce((s, [sw]) => s + sw, 0) + gap * (n - 1);
          const avail = zw - 2 * pad;
          const step = total > avail && n > 1 ? (avail - w) / (n - 1) : w + gap;
          x = zx + pad + i * step;
          break;
        }
        case 'column': {
          const total = sizes.reduce((s, [, sh]) => s + sh, 0) + gap * (n - 1);
          const avail = zh - 2 * pad;
          const step = total > avail && n > 1 ? (avail - h) / (n - 1) : h + gap;
          x = zx + (zw - w) / 2;
          y = zy + pad + i * step;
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
          x = zx + pad + (i % cols) * (w + gap);
          y = zy + pad + Math.floor(i / cols) * (h + gap);
          break;
        }
        case 'free': {
          x = zx + (it.p.x ?? pad);
          y = zy0 + (it.p.y ?? pad);
          break;
        }
      }
      res.set(it.id, { x, y, rotate: rot, z: i });
    });
  }
  return res;
}
