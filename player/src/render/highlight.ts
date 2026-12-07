// Calque de mise en valeur : anneaux, flèches animées, bulles explicatives.
import { type Scenario, type Step, type Lang, t } from '../scenario.ts';
import { svgEl } from './svg.ts';

export interface BBox { x: number; y: number; w: number; h: number }
/** Forme exacte d'une partie de carte (polygone, coordonnées plateau). */
export interface Shape { points: [number, number][] }

const RING_PAD = 6;
const CALLOUT_W = 240;
const CALLOUT_H = 110;
/** Marge autour d'une bulle dans son cadre, pour son ombre. */
const SHADOW = 16;
const XHTML = 'http://www.w3.org/1999/xhtml';

const center = (b: BBox) => ({ x: b.x + b.w / 2, y: b.y + b.h / 2 });

/** Point où la demi-droite partant du centre de b, de direction (dx,dy), sort du rectangle (+ marge). */
function exitPoint(b: BBox, dx: number, dy: number, margin: number) {
  const c = center(b);
  const len = Math.hypot(dx, dy) || 1;
  const ux = dx / len, uy = dy / len;
  const tx = ux !== 0 ? (b.w / 2) / Math.abs(ux) : Infinity;
  const ty = uy !== 0 ? (b.h / 2) / Math.abs(uy) : Infinity;
  const tt = Math.min(tx, ty) + margin;
  return { x: c.x + ux * tt, y: c.y + uy * tt };
}

export function renderOverlay(
  layer: SVGGElement, step: Step, lang: Lang, sc: Scenario, bbox: (id: string) => BBox | null,
  shape: (id: string) => Shape | null = () => null,
  ring: (id: string) => Shape | null = () => null,
  /** Calque où dessiner l'anneau d'une cible (sous le composant mis en valeur). Défaut : le calque d'overlay. */
  ringLayer: (id: string) => SVGGElement = () => layer,
): string[] {
  layer.replaceChildren();
  const issues: string[] = [];
  const fb = sc.game.languages[0];
  const W = sc.board.width, H = sc.board.height;

  // Parties de carte : surface dorée qui épouse le triangle (une zone qui s'étend sur plusieurs cartes = plusieurs parties).
  for (const h of step.highlight ?? []) {
    const sh = shape(h.target);
    if (!sh) continue;
    svgEl('polygon', { class: 'hl-area', 'data-style': h.style ?? 'pulse', points: sh.points.map((p) => p.join(',')).join(' ') }, layer);
  }

  for (const h of step.highlight ?? []) {
    if (h.target.includes(':')) continue;
    const r = ring(h.target);
    if (r) {
      // Anneau qui suit la forme : agrandi autour de son centre.
      const cx = r.points.reduce((s, p) => s + p[0], 0) / r.points.length;
      const cy = r.points.reduce((s, p) => s + p[1], 0) / r.points.length;
      const pts = r.points.map(([x, y]) => {
        const d = Math.hypot(x - cx, y - cy) || 1;
        return [x + ((x - cx) / d) * RING_PAD, y + ((y - cy) / d) * RING_PAD].join(',');
      });
      svgEl('polygon', { class: 'hl-ring', 'data-style': h.style ?? 'pulse', points: pts.join(' '), 'stroke-linejoin': 'round' }, ringLayer(h.target));
      continue;
    }
    const b = bbox(h.target);
    if (!b) continue;
    svgEl('rect', {
      class: 'hl-ring', 'data-style': h.style ?? 'pulse',
      x: b.x - RING_PAD, y: b.y - RING_PAD, width: b.w + 2 * RING_PAD, height: b.h + 2 * RING_PAD, rx: 14,
    }, ringLayer(h.target));
  }

  for (const a of step.arrows ?? []) {
    const fa = bbox(a.from), fb2 = bbox(a.to);
    if (!fa || !fb2) continue;
    const ca = center(fa), cb = center(fb2);
    let p1 = exitPoint(fa, cb.x - ca.x, cb.y - ca.y, 4);
    const p2 = exitPoint(fb2, ca.x - cb.x, ca.y - cb.y, 10);
    // Zones collées : la flèche serait invisible, on la fait partir du centre de la source.
    if (Math.hypot(p2.x - p1.x, p2.y - p1.y) < 60) p1 = ca;
    const mx = (p1.x + p2.x) / 2, my = (p1.y + p2.y) / 2;
    const len = Math.hypot(p2.x - p1.x, p2.y - p1.y);
    // Courbe douce : point de contrôle décalé perpendiculairement.
    const k = Math.min(0.18 * len, 80) * (a.bend ?? 1);
    const nx = -(p2.y - p1.y) / (len || 1), ny = (p2.x - p1.x) / (len || 1);
    const cx = mx + nx * k, cy = my + ny * k;
    const g = svgEl('g', { class: 'arrow' }, layer);
    svgEl('path', { class: 'arrow-path', d: `M${p1.x},${p1.y} Q${cx},${cy} ${p2.x},${p2.y}`, 'marker-end': 'url(#arrowhead)' }, g);
    if (a.label) {
      const text = t(a.label, lang, fb);
      const lx = 0.25 * p1.x + 0.5 * cx + 0.25 * p2.x + (a.labelOffset?.[0] ?? 0);
      const ly = 0.25 * p1.y + 0.5 * cy + 0.25 * p2.y + (a.labelOffset?.[1] ?? 0);
      const w = text.length * 8.5 + 18;
      const lg = svgEl('g', { class: 'arrow-label' }, g);
      svgEl('rect', { x: lx - w / 2, y: ly - 13, width: w, height: 26, rx: 13 }, lg);
      const tx = svgEl('text', { x: lx, y: ly, 'text-anchor': 'middle', 'dominant-baseline': 'central' }, lg);
      tx.textContent = text;
    }
  }

  // Bulles : côté demandé (ou au-dessus / en dessous), sinon le premier autre côté libre. Une bulle ne doit couvrir
  // ni sa cible, ni une pièce mise en valeur ou pointée, ni une autre bulle. Aucun côté libre : le moins gênant,
  // et un avertissement (lu par le script de captures).
  const zoneIds = new Set(sc.zones.map((z) => z.id));
  const isZone = (id: string) => zoneIds.has(id);
  const obstacles: { id: string; b: BBox; weight: number }[] = [];
  const addObstacle = (id: string) => {
    const b = bbox(id);
    if (b && !obstacles.some((o) => o.id === id)) obstacles.push({ id, b, weight: isZone(id) ? 0 : 1 });
  };
  for (const h of step.highlight ?? []) addObstacle(h.target);
  for (const a of step.arrows ?? []) { addObstacle(a.from); addObstacle(a.to); }
  const placed: { id: string; b: BBox }[] = [];
  for (const c of step.callouts ?? []) {
    const b = bbox(c.target);
    if (!b) continue;
    const text = t(c.text, lang, fb);
    const fo = svgEl('foreignObject', { x: 0, y: 0, width: CALLOUT_W, height: CALLOUT_H, class: 'callout' }, layer);
    const box = document.createElementNS(XHTML, 'div') as HTMLDivElement;
    box.className = 'callout-box';
    box.textContent = text;
    fo.appendChild(box);
    // Taille réelle de la bulle (unités du plateau) ; estimée si le plateau n'est pas encore affiché.
    // Arrondi vers le haut : une largeur arrondie vers le bas ferait passer le texte à la ligne.
    const bw = Math.min(CALLOUT_W, Math.ceil(box.getBoundingClientRect().width ? box.offsetWidth + 1 : text.length * 8 + 24));
    const bh = Math.min(CALLOUT_H, Math.ceil(box.offsetHeight ? box.offsetHeight + 1 : Math.ceil((text.length * 8) / (CALLOUT_W - 24)) * 20 + 16));
    const best = placeCallout(c.position, b, [bw, bh], c.offset, W, H, c.target, obstacles, placed);
    // Le cadre déborde de la bulle de SHADOW de chaque côté, pour ne pas rogner son ombre.
    fo.setAttribute('x', String(best.rect.x - SHADOW));
    fo.setAttribute('y', String(best.rect.y - SHADOW));
    fo.setAttribute('width', String(bw + 2 * SHADOW));
    fo.setAttribute('height', String(bh + 2 * SHADOW));
    box.style.margin = `${SHADOW}px`;
    box.style.width = `${bw}px`;
    box.style.boxSizing = 'border-box';
    placed.push({ id: c.target, b: best.rect });
    if (best.hits.length) issues.push(`bulle « ${text.slice(0, 40)} » (${c.target}) : aucun côté libre, elle couvre ${best.hits.join(', ')}`);
  }
  return issues;
}

type Side = 'top' | 'bottom' | 'left' | 'right';
const overlap = (a: BBox, b: BBox) =>
  Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x)) * Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));

/** Place une bulle de taille [bw, bh] autour de la boîte b de sa cible : côté préféré d'abord, puis les autres ;
 *  garde le premier qui ne couvre rien (cible, pièces mises en valeur, bulles déjà posées), sinon le moins gênant.
 *  Pur (sans DOM) : `hits` liste ce qu'elle couvre encore. */
export function placeCallout(
  pref: Side | undefined, b: BBox, [bw, bh]: [number, number], offset: [number, number] | undefined, W: number, H: number,
  target: string, obstacles: { id: string; b: BBox; weight: number }[], placed: { id: string; b: BBox }[],
): { rect: BBox; hits: string[] } {
  const first: Side = pref ?? (b.y > bh + 10 ? 'top' : 'bottom');
  const order = [first, ...(['top', 'bottom', 'right', 'left'] as Side[]).filter((s) => s !== first)];
  const cx = b.x + b.w / 2, cy = b.y + b.h / 2;
  let best: { rect: BBox; hits: string[]; score: number } | null = null;
  for (const side of order) {
    let x = cx - bw / 2, y = b.y - bh - 8;
    if (side === 'bottom') y = b.y + b.h + 8;
    if (side === 'left') { x = b.x - bw - 8; y = cy - bh / 2; }
    if (side === 'right') { x = b.x + b.w + 8; y = cy - bh / 2; }
    x += offset?.[0] ?? 0;
    y += offset?.[1] ?? 0;
    const rect = { x: Math.max(4, Math.min(W - bw - 4, x)), y: Math.max(4, Math.min(H - bh - 4, y)), w: bw, h: bh };
    // Petit recouvrement toléré (coin de l'anneau doré) : 4 % de la plus petite des deux boîtes.
    const covers = (o: BBox) => overlap(rect, o) > 0.04 * Math.min(o.w * o.h, bw * bh);
    const hits: string[] = [];
    let score = 0;
    // Bulle repoussée par le bord du plateau : elle s'éloigne de sa cible, petit malus.
    score += (Math.abs(rect.x - x) + Math.abs(rect.y - y)) * 0.01;
    if (covers(b)) { hits.push(`sa cible ${target}`); score += 1000 * overlap(rect, b); }
    for (const o of obstacles) if (o.id !== target && o.weight && covers(o.b)) { hits.push(o.id); score += 100 * overlap(rect, o.b); }
    for (const p of placed) if (covers(p.b)) { hits.push(`la bulle de ${p.id}`); score += 1000 * overlap(rect, p.b); }
    if (!hits.length) return { rect, hits };
    if (!best || score < best.score) best = { rect, hits, score };
  }
  return { rect: best!.rect, hits: best!.hits };
}
