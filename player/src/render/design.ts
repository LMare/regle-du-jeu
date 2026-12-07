// Dessin abstrait des cartes découpées en parties (component.design) :
// terrains (couleur + motif), demi-diagonales (clôtures ou simples bords), icônes dessinées ou emoji.
import {
  type Component, type Design, type Mark, type Part, type Side, type Terrain,
  DIVIDERS, SIDES, quarterPolygon, quarterAnchor, linkPolygon, HUB_RADIUS,
} from '../scenario.ts';
import { svgEl } from './svg.ts';
import { type Art, NO_ART, artImage } from './art.ts';

const FENCE = '#7a4a22';

/** Motifs de terrain (un <pattern> par terrain, dans le repère de la carte). */
export function terrainPatterns(defs: SVGDefsElement, terrains: Terrain[]) {
  for (const tr of terrains) {
    const size = tr.pattern === 'houses' ? 16 : tr.pattern === 'trees' ? 14 : 10;
    const p = svgEl('pattern', { id: `terrain-${tr.id}`, width: size, height: size, patternUnits: 'userSpaceOnUse' }, defs);
    svgEl('rect', { width: size, height: size, fill: tr.color }, p);
    const ink = 'rgba(0,0,0,.18)', light = 'rgba(255,255,255,.35)';
    switch (tr.pattern) {
      case 'grass':
        svgEl('path', { d: 'M2,7 l1,-3 M6,9 l1,-3 M7,3 l1,-2', stroke: light, 'stroke-width': 1, fill: 'none', 'stroke-linecap': 'round' }, p);
        break;
      case 'trees':
        svgEl('circle', { cx: 4, cy: 4, r: 3.4, fill: ink }, p);
        svgEl('circle', { cx: 11, cy: 11, r: 3.4, fill: ink }, p);
        svgEl('circle', { cx: 3, cy: 3, r: 1.3, fill: 'rgba(255,255,255,.12)' }, p);
        svgEl('circle', { cx: 10, cy: 10, r: 1.3, fill: 'rgba(255,255,255,.12)' }, p);
        break;
      case 'houses':
        // Petites maisons (mur + toit) en quinconce.
        for (const [x, y] of [[2, 3], [10, 11]] as const) {
          svgEl('rect', { x, y: y + 2, width: 5, height: 4, fill: 'rgba(255,255,255,.55)' }, p);
          svgEl('path', { d: `M${x - 1},${y + 2.5} L${x + 2.5},${y - 0.5} L${x + 6},${y + 2.5} Z`, fill: 'rgba(170,60,40,.75)' }, p);
        }
        break;
      case 'water':
        svgEl('path', { d: 'M0,5 q2.5,-2 5,0 t5,0', stroke: light, fill: 'none' }, p);
        break;
      case 'stones':
        svgEl('circle', { cx: 3, cy: 3, r: 1.5, fill: ink }, p);
        svgEl('circle', { cx: 8, cy: 7, r: 1.2, fill: ink }, p);
        break;
    }
  }
}

/** Dessine la face d'une carte à design dans `g` (repère 0..w × 0..h). */
export function drawDesign(g: SVGGElement, c: Component, w: number, h: number, terrains: Map<string, Terrain>, art: Art = NO_ART) {
  const d = c.design!;
  const clipId = `clip-${c.id}`;
  const clip = svgEl('clipPath', { id: clipId }, g);
  svgEl('rect', { width: w, height: h, rx: 3 }, clip);
  const body = svgEl('g', { 'clip-path': `url(#${clipId})` }, g);
  const fill = (p: Part) => (terrains.has(p.terrain) ? `url(#terrain-${p.terrain})` : '#ccc');
  const color = (p: Part) => terrains.get(p.terrain)?.color ?? '#ccc';

  if (d.split === 'none' && d.fill) {
    svgEl('rect', { width: w, height: h, fill: fill(d.fill) }, body);
    const partArt = art(d.fill.image);
    // Visuel officiel de la partie : à la place des icônes.
    if (partArt) artImage(body, partArt, 0, 0, w, h);
    else drawIcons(body, d.fill, w, h, null);
  } else if (d.split === 'diagonals' && d.quarters) {
    for (const s of SIDES) {
      const q = d.quarters[s];
      // Trait de la même couleur pour masquer les jointures entre triangles.
      svgEl('polygon', {
        points: quarterPolygon(s, w, h).map((pt) => pt.join(',')).join(' '),
        fill: fill(q), stroke: color(q), 'stroke-width': 0.8, 'stroke-linejoin': 'round',
      }, body);
    }
    for (const s of SIDES) {
      const qa = art(d.quarters[s].image);
      if (qa) artImage(body, qa, 0, 0, w, h, svgEl('polygon', { points: quarterPolygon(s, w, h).map((pt) => pt.join(',')).join(' ') }));
    }
    drawDividers(body, d, w, h, terrains);
    for (const s of SIDES) if (!art(d.quarters[s].image)) drawIcons(body, d.quarters[s], w, h, s);
  }
  if (d.links?.length || d.hub) drawLinks(body, d, w, h, art);
  svgEl('rect', { class: 'tile-outline', width: w, height: h, rx: 3 }, g);
}

const LINK = '#e8d39a';

/** Connecteurs (barres du centre au milieu des bords) puis disque central cerclé avec son symbole. */
function drawLinks(g: SVGGElement, d: Design, w: number, h: number, art: Art) {
  const m = Math.min(w, h), ink = d.linkColor ?? LINK;
  for (const s of d.links ?? []) {
    svgEl('polygon', {
      class: 'design-link', points: linkPolygon(s, w, h).map((pt) => pt.join(',')).join(' '),
      fill: ink, stroke: 'rgba(0,0,0,.45)', 'stroke-width': 1, 'stroke-linejoin': 'round',
    }, g);
  }
  if (!d.hub) return;
  const r = m * (HUB_RADIUS - 0.045);
  svgEl('circle', { cx: w / 2, cy: h / 2, r: r + m * 0.045, fill: ink, stroke: 'rgba(0,0,0,.45)', 'stroke-width': 1 }, g);
  svgEl('circle', { cx: w / 2, cy: h / 2, r, fill: d.hub.color ?? '#888' }, g);
  const hubArt = art(d.hub.image);
  // Visuel officiel dans le disque, à la place du symbole ; le cercle et les connecteurs restent dessinés.
  if (hubArt) artImage(g, hubArt, w / 2 - r, h / 2 - r, 2 * r, 2 * r, svgEl('circle', { cx: w / 2, cy: h / 2, r }));
  else if (d.hub.icon) {
    const t = svgEl('text', { class: 'design-icon', x: w / 2, y: h / 2, 'text-anchor': 'middle', 'dominant-baseline': 'central' }, g);
    t.style.fontSize = `${r * 1.15}px`;
    t.textContent = d.hub.icon;
  }
}

function drawDividers(g: SVGGElement, d: Design, w: number, h: number, terrains: Map<string, Terrain>) {
  const open = new Set(d.open ?? []);
  const corner: Record<string, [number, number]> = { ne: [w, 0], se: [w, h], sw: [0, h], nw: [0, 0] };
  const fenced = (p: Part) => terrains.get(p.terrain)?.fence !== false;
  for (const [hd, a, b] of DIVIDERS) {
    if (open.has(hd)) continue;
    const qa = d.quarters![a], qb = d.quarters![b];
    const [x2, y2] = corner[hd];
    if (fenced(qa) && fenced(qb)) {
      // Clôture : barre en bois + piquets.
      svgEl('line', { x1: w / 2, y1: h / 2, x2, y2, stroke: FENCE, 'stroke-width': 3, 'stroke-linecap': 'round' }, g);
      for (const k of [0, 0.35, 0.7]) {
        svgEl('circle', { cx: w / 2 + (x2 - w / 2) * k, cy: h / 2 + (y2 - h / 2) * k, r: 2.6, fill: '#4e2e12' }, g);
      }
    } else if (qa.terrain === qb.terrain) {
      // Même terrain sans clôture : d'un seul tenant.
      continue;
    } else {
      // Terrain sans clôture d'un côté : simple bord.
      svgEl('line', { x1: w / 2, y1: h / 2, x2, y2, stroke: 'rgba(0,0,0,.3)', 'stroke-width': 1.2 }, g);
    }
  }
}

const SPREAD: Record<number, [number, number][]> = {
  1: [[0.5, 0.5]],
  2: [[0.32, 0.5], [0.68, 0.5]],
  3: [[0.3, 0.32], [0.7, 0.32], [0.5, 0.7]],
  4: [[0.3, 0.3], [0.7, 0.3], [0.3, 0.7], [0.7, 0.7]],
};

/** Symboles d'une partie : centrés dans la carte (side null) ou dans leur quart. */
function drawIcons(g: SVGGElement, p: Part, w: number, h: number, side: Side | null) {
  if (!p.icon) return;
  const n = Math.min(4, Math.max(1, p.count ?? 1));
  const m = Math.min(w, h);
  if (side) {
    const [x, y] = quarterAnchor(side, w, h);
    drawIcon(g, p, x, y, m * 0.28);
    return;
  }
  const size = n === 1 ? m * 0.5 : m * 0.3;
  for (const [fx, fy] of SPREAD[n]) drawIcon(g, p, fx * w, fy * h, size);
}

function drawIcon(g: SVGGElement, p: Part, x: number, y: number, size: number) {
  // Icônes dessinées (bibliothèque à compléter selon les jeux) ; sinon emoji / texte.
  if (p.icon === 'sheep') { drawSheep(g, x, y, size, p.color ?? '#f5f1e6', p.mark); return; }
  const t = svgEl('text', {
    class: 'design-icon', x, y, 'text-anchor': 'middle', 'dominant-baseline': 'central',
  }, g);
  t.style.fontSize = `${size}px`;
  if (p.color) t.style.fill = p.color;
  t.textContent = p.icon ?? '';
}

/** Encre lisible sur une couleur : blanc sur fond sombre, brun très foncé sinon. */
function inkOn(hex: string) {
  const n = hex.length === 4 ? hex.slice(1).split('').map((ch) => ch + ch).join('') : hex.slice(1);
  const [r, g, b] = [0, 2, 4].map((i) => parseInt(n.slice(i, i + 2), 16));
  return 0.299 * r + 0.587 * g + 0.114 * b < 110 ? 'rgba(255,255,255,.9)' : 'rgba(40,20,10,.7)';
}

/** Motif d'icône (pois, rayures, carreaux, zigzag) : distingue les couleurs sans dépendre de leur perception. */
function drawMark(g: SVGGElement, mark: Mark | undefined, s: number, rx: number, ry: number, ink: string) {
  if (!mark || mark === 'none') return;
  const id = `wool-${++markSeq}`;
  const clip = svgEl('clipPath', { id }, g);
  svgEl('ellipse', { cx: 0, cy: 0, rx, ry }, clip);
  const m = svgEl('g', { 'clip-path': `url(#${id})`, fill: 'none', stroke: ink, 'stroke-width': Math.max(1, s * 0.07), 'stroke-linecap': 'round' }, g);
  switch (mark) {
    case 'spots':
      for (const [dx, dy] of [[-0.18, -0.1], [0.14, -0.12], [0, 0.12], [0.3, 0.08], [-0.3, 0.1]]) {
        svgEl('circle', { cx: dx * s, cy: dy * s, r: s * 0.075, fill: ink, stroke: 'none' }, m);
      }
      break;
    case 'stripes':
      for (const dx of [-0.26, -0.08, 0.1, 0.28]) svgEl('line', { x1: dx * s, y1: -s, x2: dx * s, y2: s }, m);
      break;
    case 'checks':
      for (const d of [-0.2, 0, 0.2]) {
        svgEl('line', { x1: d * s, y1: -s, x2: d * s, y2: s }, m);
        svgEl('line', { x1: -s, y1: d * s * 0.8, x2: s, y2: d * s * 0.8 }, m);
      }
      break;
    case 'zigzag': {
      const pts = [-0.45, -0.3, -0.15, 0, 0.15, 0.3, 0.45].map((t, i) => `${t * s},${(i % 2 ? -0.12 : 0.12) * s}`);
      svgEl('polyline', { points: pts.join(' ') }, m);
      break;
    }
  }
}
let markSeq = 0;

/** Mouton vu de dessus : toison colorée (couleur du troupeau) avec motif, tête sombre. */
function drawSheep(g: SVGGElement, x: number, y: number, s: number, wool: string, mark?: Mark) {
  const sg = svgEl('g', { class: 'sheep', transform: `translate(${x},${y})` }, g);
  const rx = s * 0.5, ry = s * 0.36;
  for (const [dx, dy] of [[-0.28, -0.2], [0.05, -0.24], [0.3, -0.12], [0.3, 0.14], [0.02, 0.24], [-0.28, 0.18]]) {
    svgEl('circle', { cx: dx * s, cy: dy * s, r: s * 0.17, fill: wool, stroke: '#fff', 'stroke-width': 1 }, sg);
  }
  svgEl('ellipse', { cx: 0, cy: 0, rx: rx * 0.82, ry: ry * 0.82, fill: wool }, sg);
  drawMark(sg, mark, s, rx * 0.95, ry * 0.95, inkOn(wool));
  svgEl('ellipse', { cx: -rx * 0.98, cy: 0, rx: s * 0.17, ry: s * 0.14, fill: '#2b2420', stroke: '#fff', 'stroke-width': 0.8 }, sg);
}
