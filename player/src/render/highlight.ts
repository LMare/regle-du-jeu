// Calque de mise en valeur : anneaux, flèches animées, bulles explicatives.
import { type Scenario, type Step, type Lang, t } from '../scenario.ts';
import { svgEl } from './svg.ts';

export interface BBox { x: number; y: number; w: number; h: number }
/** Forme exacte d'une partie de carte (polygone, coordonnées plateau). */
export interface Shape { points: [number, number][] }

const RING_PAD = 6;
const CALLOUT_W = 240;
const CALLOUT_H = 110;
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
) {
  layer.replaceChildren();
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

  for (const c of step.callouts ?? []) {
    const b = bbox(c.target);
    if (!b) continue;
    const ce = center(b);
    const pos = c.position ?? (b.y > CALLOUT_H + 10 ? 'top' : 'bottom');
    let x = ce.x - CALLOUT_W / 2, y = b.y - CALLOUT_H - 8;
    let justify = 'center', align = 'flex-end';
    if (pos === 'bottom') { y = b.y + b.h + 8; align = 'flex-start'; }
    if (pos === 'left') { x = b.x - CALLOUT_W - 8; y = ce.y - CALLOUT_H / 2; justify = 'flex-end'; align = 'center'; }
    if (pos === 'right') { x = b.x + b.w + 8; y = ce.y - CALLOUT_H / 2; justify = 'flex-start'; align = 'center'; }
    x += c.offset?.[0] ?? 0;
    y += c.offset?.[1] ?? 0;
    x = Math.max(4, Math.min(W - CALLOUT_W - 4, x));
    y = Math.max(4, Math.min(H - CALLOUT_H - 4, y));
    const fo = svgEl('foreignObject', { x, y, width: CALLOUT_W, height: CALLOUT_H, class: 'callout' }, layer);
    const wrap = document.createElementNS(XHTML, 'div') as HTMLDivElement;
    wrap.style.cssText = `display:flex;width:100%;height:100%;justify-content:${justify};align-items:${align};`;
    const box = document.createElementNS(XHTML, 'div') as HTMLDivElement;
    box.className = 'callout-box';
    box.textContent = t(c.text, lang, fb);
    wrap.appendChild(box);
    fo.appendChild(wrap);
  }
}
