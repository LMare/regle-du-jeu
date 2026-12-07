// Décors en volume : zones en relief (boîte, wagon ouvert, locomotive) et décor de fond (ciel, horizon, sol, rails).
// Tout est dessiné une fois, dans le groupe SVG de la zone (il suit donc les vues et l'assombrissement de la zone).
import { type Scenario, type Zone, RELIEF_DIM, RAIL_GAUGE, reliefOffset } from '../scenario.ts';
import { svgEl } from './svg.ts';

type Pt = [number, number];

function rgb(hex: string): [number, number, number] {
  const n = hex.length === 4 ? hex.slice(1).split('').map((ch) => ch + ch).join('') : hex.slice(1);
  return [parseInt(n.slice(0, 2), 16), parseInt(n.slice(2, 4), 16), parseInt(n.slice(4, 6), 16)];
}

/** Couleur éclaircie (k > 1) ou assombrie (k < 1). */
export function shade(hex: string, k: number) {
  const [r, g, b] = rgb(hex).map((v) => Math.round(k >= 1 ? v + (255 - v) * (k - 1) : v * k));
  return `rgb(${r},${g},${b})`;
}

function alpha(hex: string, a: number) {
  const [r, g, b] = rgb(hex);
  return `rgba(${r},${g},${b},${a})`;
}

const pts = (p: Pt[]) => p.map((q) => `${q[0].toFixed(1)},${q[1].toFixed(1)}`).join(' ');

function poly(parent: SVGElement, p: Pt[], fill: string, cls = 'relief-face') {
  const e = svgEl('polygon', { class: cls, points: pts(p) }, parent);
  e.style.fill = fill;
  return e;
}

function rect(parent: SVGElement, x: number, y: number, w: number, h: number, fill: string, cls = 'relief-face', rx = 0) {
  const e = svgEl('rect', { class: cls, x, y, width: w, height: h, rx }, parent);
  e.style.fill = fill;
  return e;
}

/** Roue à rayons vue de côté : bandage, jante, rayons, moyeu. */
function wheel(parent: SVGElement, cx: number, cy: number, r: number, spokes = 8, far = false) {
  const g = svgEl('g', { class: far ? 'relief-wheel wheel-far' : 'relief-wheel' }, parent);
  svgEl('circle', { class: 'wheel-tyre', cx, cy, r }, g);
  svgEl('circle', { class: 'wheel-rim', cx, cy, r: r * 0.78 }, g);
  for (let k = 0; k < spokes; k++) {
    const a = (2 * Math.PI * k) / spokes;
    svgEl('line', { class: 'wheel-spoke', x1: cx + Math.cos(a) * r * 0.2, y1: cy + Math.sin(a) * r * 0.2, x2: cx + Math.cos(a) * r * 0.76, y2: cy + Math.sin(a) * r * 0.76 }, g);
  }
  svgEl('circle', { class: 'wheel-hub', cx, cy, r: Math.max(1.6, r * 0.2) }, g);
  return g;
}

/** Ce qui s'anime quand le décor roule : plans qui défilent (factor = part de la vitesse de la voie), roues, fumée. */
export interface Moving {
  layers: { el: SVGGElement; factor: number; width: number }[];
  wheels: { el: SVGGElement; r: number }[];
  smoke: { wrap: SVGGElement; puffs: SVGElement[]; x: number; y: number }[];
}
export const noMoving = (): Moving => ({ layers: [], wheels: [], smoke: [] });

/** Porte sur une paroi vue en biais : la paroi va de a (avant) à b (fond), du plancher (bas) jusqu'à la hauteur h. */
function sideDoor(parent: SVGElement, a: Pt, b: Pt, bottom: number, h: number, fill: string) {
  const at = (f: number, up: number): Pt => [a[0] + (b[0] - a[0]) * f, bottom + (b[1] - a[1]) * f - up];
  poly(parent, [at(0.25, 0), at(0.75, 0), at(0.75, h), at(0.25, h)], fill, 'relief-door');
  poly(parent, [at(0.34, h * 0.55), at(0.66, h * 0.55), at(0.66, h * 0.85), at(0.34, h * 0.85)], '#bfe3f5', 'relief-window');
}

const LOOKS = {
  wagon: { body: '#8e3b2a', wall: '#d8b98b', floor: '#7a5233', roof: '#4f2a22', chassis: '#2a2522' },
  locomotive: { body: '#2f3239', wall: '#4b4f58', floor: '#3a2d22', roof: '#1f2126', chassis: '#1b1b1e' },
};

/** Zone en relief, dessinée sous le fond de la zone. */
export function drawRelief(sc: Scenario, z: Zone, g: SVGGElement): Moving {
  const mv = noMoving();
  const r = z.relief!, [x, y, w, h] = z.rect, [dx, dy] = reliefOffset(sc, r), look = r.look ?? 'box';
  const rg = svgEl('g', { class: 'zone-relief', 'data-look': look }, g);
  if (look === 'box') {
    const base = r.color ?? '#ffffff';
    poly(rg, [[x, y], [x + w, y], [x + w + dx, y + dy], [x + dx, y + dy]], alpha(base, 0.14), 'relief-top');
    poly(rg, [[x + w, y], [x + w + dx, y + dy], [x + w + dx, y + h + dy], [x + w, y + h]], alpha(base, 0.05), 'relief-side');
    return mv;
  }
  const loco = look === 'locomotive', C = { ...LOOKS[look] };
  if (r.color) { C.body = r.color; C.roof = shade(r.color, 0.55); }
  const D = RELIEF_DIM, fl = y + h, fb = fl + D.floor, cb = fb + D.chassis, rail = cb + 2 * D.wheel - 4;
  const nose = loco ? (r.nose ?? w) : 0, big = D.wheel * 1.55, small = D.wheel * 0.9;
  // Roues : [x du centre, rayon, rayons]. Celles de l'autre côté (sur le rail du fond) sont dessinées d'abord, en retrait.
  // Locomotive : deux grandes roues motrices (sous la cabine et sous la chaudière), une petite sous l'arrière de la cabine, deux à l'avant.
  const wheels: [number, number, number][] = loco
    ? [[x + w * 0.62, big, 10], [x + w + nose * 0.25, big, 10], [x + w * 0.16, small, 6], [x + w + nose * 0.62, small, 6], [x + w + nose * 0.84, small, 6]]
    : [0.13, 0.28, 0.72, 0.87].map((f) => [x + w * f, D.wheel, 8]);
  const [gx, gy] = [dx * RAIL_GAUGE, dy * RAIL_GAUGE];
  for (const [cx, wr, n] of wheels) mv.wheels.push({ el: wheel(rg, cx + gx, rail + gy - wr, wr, n, true), r: wr });
  // Dessous de caisse en perspective (on le voit entre les roues).
  poly(rg, [[x, fb + D.chassis], [x + w + nose, fb + D.chassis], [x + w + nose + gx, fb + D.chassis + gy], [x + gx, fb + D.chassis + gy]], '#151515', 'relief-under');

  // Paroi du fond, avec planches (wagon) et fenêtres.
  rect(rg, x + dx, y, w, h + dy, C.wall);
  if (!loco) for (let py = y + 12; py < fl + dy; py += 13) svgEl('line', { class: 'relief-plank', x1: x + dx, y1: py, x2: x + w + dx, y2: py }, rg);
  const win = loco ? 1 : Math.max(2, Math.round(w / 70)), ww = loco ? w * 0.3 : Math.min(30, (w * 0.6) / win), wy = y + 22;
  for (let k = 0; k < win; k++) {
    const cx = x + dx + (w * (k + 0.5)) / win;
    rect(rg, cx - ww / 2 - 2, wy - 2, ww + 4, 22, C.body, 'relief-face', 2);
    rect(rg, cx - ww / 2, wy, ww, 18, '#bfe3f5', 'relief-window', 1);
  }
  // Paroi de gauche vue de l'intérieur (porte vers le wagon précédent), plancher.
  poly(rg, [[x, y], [x + dx, y], [x + dx, fl + dy], [x, fl]], shade(C.wall, 0.78));
  sideDoor(rg, [x, fl], [x + dx, fl + dy], fl, h * 0.72, shade(C.body, 0.85));
  poly(rg, [[x, fl], [x + w, fl], [x + w + dx, fl + dy], [x + dx, fl + dy]], C.floor);
  for (let k = 1; k < 4; k++) {
    const f = k / 4;
    svgEl('line', { class: 'relief-plank', x1: x + dx * f, y1: fl + dy * f, x2: x + w + dx * f, y2: fl + dy * f }, rg);
  }
  rect(rg, x - 4, fl, w + 8, D.floor, shade(C.body, 0.8));

  // Passerelle vers la droite (plate-forme, garde-corps, attelage).
  const br = r.bridge ?? 0;
  if (br > 0 && !loco) {
    poly(rg, [[x + w, fl], [x + w + br, fl], [x + w + br + dx, fl + dy], [x + w + dx, fl + dy]], shade(C.floor, 0.85));
    rect(rg, x + w, fl, br, D.floor * 0.6, shade(C.body, 0.6));
    rect(rg, x + w, cb - 4, br + 2, 3, '#3a3a3a', 'relief-coupler');
  }
  // Paroi de droite vue de l'extérieur, avec sa porte (on passe d'un wagon à l'autre).
  poly(rg, [[x + w, y], [x + w + dx, y + dy], [x + w + dx, fl + dy], [x + w, fb]], C.body);
  if (!loco) sideDoor(rg, [x + w, fl], [x + w + dx, fl + dy], fl, h * 0.72, shade(C.body, 0.62));
  if (br > 0 && !loco) {
    // Garde-corps au bord de la plate-forme.
    const px = x + w + br - 3;
    svgEl('line', { class: 'relief-rail', x1: px, y1: fl, x2: px, y2: fl - 22 }, rg);
    svgEl('line', { class: 'relief-rail', x1: px + dx, y1: fl + dy, x2: px + dx, y2: fl + dy - 22 }, rg);
    svgEl('line', { class: 'relief-rail', x1: px, y1: fl - 22, x2: px + dx, y2: fl + dy - 22 }, rg);
    svgEl('line', { class: 'relief-rail', x1: x + w + dx, y1: fl + dy - 22, x2: px + dx, y2: fl + dy - 22 }, rg);
  }
  // Montants avant (la caisse est ouverte devant).
  rect(rg, x - 4, y, 6, h, C.body);
  rect(rg, x + w - 2, y, 6, h + D.floor, C.body);

  // Toit : bord avant, dessus en perspective, tranche droite.
  const o = loco ? 8 : 5, R = D.roof, ry = y - R;
  poly(rg, [[x - o, ry], [x + w + o, ry], [x + w + o + dx, ry + dy], [x - o + dx, ry + dy]], shade(C.roof, 1.35), 'relief-top');
  poly(rg, [[x + w + o, ry], [x + w + o + dx, ry + dy], [x + w + o + dx, y + dy], [x + w + o, y]], shade(C.roof, 0.75));
  rect(rg, x - o, ry, w + 2 * o, R, C.roof, 'relief-face', 2);

  // Châssis et roues.
  rect(rg, x + 4, fb, w + nose - 8, D.chassis, C.chassis);
  if (loco) {
    mv.smoke.push(drawBoiler(rg, x + w, fl, h, nose, C, dx));
    for (const [cx, wr, n] of wheels) mv.wheels.push({ el: wheel(rg, cx, rail - wr, wr, n), r: wr });
    const drivers = [wheels[0][0], wheels[1][0]];
    svgEl('line', { class: 'relief-rod', x1: drivers[0] + big * 0.45, y1: rail - big, x2: drivers[1] + big * 0.45, y2: rail - big }, rg);
    const fx = x + w + nose;
    poly(rg, [[fx - 4, fb - 2], [fx + 18, rail - 1], [fx - 4, rail - 1]], '#b8452f', 'relief-face');
  } else {
    for (const [cx, wr, n] of wheels) mv.wheels.push({ el: wheel(rg, cx, rail - wr, wr, n), r: wr });
  }
  return mv;
}

/** Chaudière de locomotive à vapeur à droite de la cabine : corps, cerclages, dôme, cheminée, lanterne. */
function drawBoiler(rg: SVGGElement, x0: number, fl: number, h: number, nose: number, C: typeof LOOKS.wagon, dx: number): Moving['smoke'][number] {
  const D = RELIEF_DIM, bh = h * 0.6, top = fl - 2 - bh, x1 = x0 + nose;
  rect(rg, x0, fl, nose + 4, D.floor, '#b8452f');
  rect(rg, x0 + dx * 0.4, top, nose - dx * 0.4 - 6, bh, C.body, 'relief-face', 6);
  rect(rg, x0 + dx * 0.4 + 4, top + 5, nose - dx * 0.4 - 16, 5, shade(C.body, 1.6), 'relief-shine', 2);
  for (const f of [0.3, 0.55, 0.8]) rect(rg, x0 + nose * f, top, 4, bh, '#c9a24a', 'relief-band');
  // Boîte à fumée à l'avant, plus sombre, et sa porte ronde.
  rect(rg, x1 - 20, top - 3, 18, bh + 3, shade(C.body, 0.7), 'relief-face', 4);
  svgEl('circle', { class: 'relief-face', cx: x1 - 4, cy: top + bh / 2, r: bh * 0.32, fill: shade(C.body, 0.55) }, rg);
  // Dôme de vapeur (laiton) et cheminée évasée.
  const dm = x0 + nose * 0.42;
  svgEl('path', { class: 'relief-face', d: `M${dm - 11},${top} a11,11 0 0 1 22,0 Z`, fill: '#c9a24a' }, rg);
  const cx = x1 - 14, ch = h * 0.72;
  poly(rg, [[cx - 6, top], [cx + 6, top], [cx + 8, top - ch * 0.75], [cx + 13, top - ch], [cx - 13, top - ch], [cx - 8, top - ch * 0.75]], shade(C.body, 0.8));
  rect(rg, cx - 14, top - ch - 4, 28, 5, '#c9a24a', 'relief-band', 1);
  // Lanterne à l'avant.
  rect(rg, x1 - 10, top - 14, 12, 12, '#2a2a2a', 'relief-face', 2);
  svgEl('circle', { class: 'relief-lamp', cx: x1 - 4, cy: top - 8, r: 3.5 }, rg);
  // Fumée : des bouffées montent de la cheminée ; le groupe qui les porte se couche vers l'arrière avec la vitesse.
  const sy = top - ch - 4, wrap = svgEl('g', { class: 'relief-smoke' }, rg), puffs: SVGElement[] = [];
  for (let k = 0; k < 9; k++) puffs.push(svgEl('circle', { class: 'smoke-puff', cx: 0, cy: 0, r: 9 }, wrap));
  return { wrap, puffs, x: cx, y: sy };
}

const SCENES = {
  desert: { sky: ['#5aa9e0', '#bfe2f5'], ground: ['#e6c487', '#cf9a5c'], far: '#c47a4a', near: '#b0653b' },
  meadow: { sky: ['#5aa9e0', '#cdebf7'], ground: ['#9ccf6b', '#6fa64a'], far: '#7fae8a', near: '#5d9a62' },
};

/** Vitesse de défilement de la voie à la vitesse 1 (unités du plateau par seconde). */
export const TRACK_SPEED = 110;

/** Décor de fond : ciel, soleil, puis des plans qui défilent quand le décor roule (nuages, reliefs, lointain, voie, premier plan). */
export function drawBackdrop(sc: Scenario, z: Zone, g: SVGGElement): Moving {
  const mv = noMoving();
  const b = z.backdrop!, [x, y, w, h] = z.rect, S = SCENES[b.scene], hy = y + h * (b.horizon ?? 0.45);
  const id = `bd-${z.id}`;
  const defs = svgEl('defs', {}, g);
  const clip = svgEl('clipPath', { id: `${id}-clip` }, defs);
  svgEl('rect', { x, y, width: w, height: h, rx: 12 }, clip);
  for (const [k, c, y1, y2] of [['sky', S.sky, y, hy], ['ground', S.ground, hy, y + h]] as const) {
    const lg = svgEl('linearGradient', { id: `${id}-${k}`, x1: 0, y1, x2: 0, y2, gradientUnits: 'userSpaceOnUse' }, defs);
    svgEl('stop', { offset: 0, 'stop-color': c[0] }, lg);
    svgEl('stop', { offset: 1, 'stop-color': c[1] }, lg);
  }
  const d = svgEl('g', { class: 'zone-backdrop', 'clip-path': `url(#${id}-clip)` }, g);
  svgEl('rect', { x, y, width: w, height: hy - y + 1, fill: `url(#${id}-sky)` }, d);
  // Soleil haut, à droite et au fond : les ombres viennent vers l'avant et vers la gauche.
  const sx = x + w * 0.86, sy = y + h * 0.15, sr = Math.min(h * 0.07, 22);
  svgEl('circle', { cx: sx, cy: sy, r: sr * 1.8, fill: 'rgba(255,236,150,.35)' }, d);
  svgEl('circle', { cx: sx, cy: sy, r: sr, fill: '#ffd447' }, d);
  // Plan qui défile : dessiné deux fois côte à côte, il glisse d'une largeur puis recommence.
  const layer = (factor: number, draw: (p: SVGGElement) => void) => {
    const el = svgEl('g', { class: 'scroll-layer' }, d), a = svgEl('g', {}, el);
    draw(a);
    const c2 = a.cloneNode(true) as SVGGElement;
    c2.setAttribute('transform', `translate(${w},0)`);
    el.appendChild(c2);
    mv.layers.push({ el, factor, width: w });
  };
  layer(0.04, (p) => {
    for (const [fx, fy, s] of [[0.1, 0.12, 1], [0.36, 0.07, 0.8], [0.62, 0.17, 1.15], [0.9, 0.3, 0.7]]) {
      const cx = x + w * fx, cy = y + h * fy, k = s * Math.min(h / 260, 1.2);
      for (const [ox, oy, rx, ry] of [[-20, 4, 18, 9], [0, 0, 20, 12], [20, 4, 17, 9], [6, 7, 26, 8]])
        svgEl('ellipse', { cx: cx + ox * k, cy: cy + oy * k, rx: rx * k, ry: ry * k, fill: 'rgba(255,255,255,.92)' }, p);
    }
  });
  layer(0.1, (p) => {
    const far: Pt[] = [[x, hy]], n = 7;
    for (let k = 0; k < n; k++) {
      const a = x + (w * k) / n, bb = x + (w * (k + 1)) / n, hh = h * (0.05 + 0.06 * ((k * 37) % 5) / 4);
      if (b.scene === 'desert' && k % 2 === 0) far.push([a + 12, hy], [a + 26, hy - hh], [bb - 26, hy - hh], [bb - 12, hy]);
      else far.push([(a + bb) / 2, hy - hh * 0.5], [bb, hy]);
    }
    far.push([x + w, hy], [x + w, hy + 2], [x, hy + 2]);
    poly(p, far, S.far, 'backdrop-far');
  });
  svgEl('rect', { x, y: hy, width: w, height: y + h - hy, fill: `url(#${id}-ground)` }, d);
  d.insertBefore(d.lastChild!, mv.layers[0].el);   // le sol passe sous les plans qui défilent
  const ang = ((sc.board.relief?.angle ?? 30) * Math.PI) / 180;
  const floorY = b.rails !== undefined ? b.rails + 10 : hy;
  // Lointain : touffes et cactus entre l'horizon et la voie ; ils dépassent au-dessus des toits.
  layer(0.35, (p) => {
    for (let k = 0; k < 18; k++) {
      const bx = x + (((k * 173) % 997) / 997) * w, by = hy + 3 + (((k * 59) % 13) / 13) * Math.max(4, (floorY - hy) * 0.5);
      svgEl('ellipse', { cx: bx, cy: by, rx: 4 + (k % 3) * 2, ry: 1.8, fill: S.near, opacity: 0.5 }, p);
    }
    if (b.scene !== 'desert') return;
    const n = Math.round(w / 95);
    for (let k = 0; k < n; k++) {
      const bx = x + ((k + 0.5) / n) * w + (((k * 41) % 9) - 4) * 6, depth = ((k * 23) % 7) / 7;
      const by = hy + 4 + depth * 14;
      svgEl('ellipse', { cx: bx - 6, cy: by, rx: 9, ry: 1.8, fill: 'rgba(80,45,15,.22)' }, p);
      cactus(p, bx, by, 24 + depth * 18, 0.85);
    }
  });
  if (b.rails !== undefined) {
    // Voie en perspective : ballast, traverses de biais, rail du fond puis rail de devant (écartement gauge).
    const ry = b.rails, gx = (b.gauge ?? 0) * Math.cos(ang), gy = -(b.gauge ?? 0) * Math.sin(ang);
    layer(1, (p) => {
      poly(p, [[x, ry + 7], [x + w, ry + 7], [x + w, ry + gy - 4], [x, ry + gy - 4]], 'rgba(128,100,74,.85)', 'backdrop-ballast');
      const step = w / Math.round(w / 17);
      for (let sx2 = x - gx; sx2 < x + w; sx2 += step)
        poly(p, [[sx2 - 3, ry + 4], [sx2 + 5, ry + 4], [sx2 + 5 + gx * 1.15, ry + gy * 1.15 - 1], [sx2 - 3 + gx * 1.15, ry + gy * 1.15 - 1]], '#5a3e2a', 'backdrop-sleeper');
      for (const yy of [ry + gy, ry]) {
        svgEl('rect', { x, y: yy - 1.5, width: w, height: 3, fill: yy === ry ? '#6a6b72' : '#55565c' }, p);
        svgEl('rect', { x, y: yy - 1.5, width: w, height: 1, fill: 'rgba(255,255,255,.45)' }, p);
      }
    });
  }
  // Juste derrière la voie, quelques touffes et cailloux (visibles entre les wagons et sous les caisses).
  if (b.rails !== undefined) {
    const back = b.rails - (b.gauge ?? 0) * Math.sin(ang) - 6;
    layer(0.75, (p) => {
      const n = Math.max(3, Math.round(w / 150));
      for (let k = 0; k < n; k++) {
        const px = x + ((k + 0.3) / n) * w + (((k * 31) % 7) - 3) * 9, py = back - ((k * 17) % 5);
        svgEl('ellipse', { cx: px - 6, cy: py + 1, rx: 9, ry: 2, fill: 'rgba(80,45,15,.25)' }, p);
        if (b.scene === 'desert' && k % 3 === 1) cactus(p, px, py, 26);
        else if (k % 2) poly(p, [[px - 7, py], [px - 4, py - 5], [px + 2, py - 6], [px + 7, py]], '#9a8574', 'backdrop-rock');
        else for (const [ox, oy, rr] of [[-5, -2, 4], [0, -4, 5], [5, -2, 4]]) svgEl('circle', { cx: px + ox, cy: py + oy, r: rr, fill: b.scene === 'desert' ? '#8f9a4e' : '#4f8f45' }, p);
      }
    });
  }
  // Premier plan : cailloux, buissons et cactus devant la voie, clairsemés (ils défilent : pas trop, pour ne pas attirer l'œil).
  const fy0 = b.rails !== undefined ? b.rails + 12 : hy + (y + h - hy) * 0.4, fy1 = y + h - 3;
  if (fy1 - fy0 < 8) return mv;
  layer(1.4, (p) => {
    const props = b.scene === 'desert' ? ['cactus', 'rock', 'bush', 'cactus', 'rock', 'bush', 'cactus'] : ['bush', 'rock', 'flower', 'bush', 'flower', 'rock'];
    const n2 = Math.round(w / 115);
    for (let k = 0; k < n2; k++) {
      const kind = props[k % props.length];
      const px = x + ((k + 0.5) / n2) * w + (((k * 37) % 11) - 5) * 3, py = fy0 + ((((k * 53) % 17) / 17) * 0.6 + 0.4) * (fy1 - fy0);
      const sz = Math.min(1.3, (fy1 - fy0) / 36) * (0.85 + ((k * 29) % 7) / 14);
      if (kind === 'cactus') {
        const ch = Math.min(52, py - (b.rails ?? hy) + 4);
        svgEl('ellipse', { cx: px - ch * 0.3, cy: py + 1.5, rx: ch * 0.4, ry: 2.6, fill: 'rgba(80,45,15,.3)', transform: `rotate(-14 ${px - ch * 0.3} ${py + 1.5})` }, p);
        cactus(p, px, py, ch);
        continue;
      }
      svgEl('ellipse', { cx: px - 7 * sz, cy: py + 1, rx: 11 * sz, ry: 2.4 * sz, fill: 'rgba(80,45,15,.3)' }, p);
      if (kind === 'rock') poly(p, [[px - 9 * sz, py], [px - 6 * sz, py - 6 * sz], [px + 1 * sz, py - 8 * sz], [px + 8 * sz, py - 4 * sz], [px + 10 * sz, py]], k % 2 ? '#a08a78' : '#8c7b6e', 'backdrop-rock');
      else if (kind === 'bush') for (const [ox, oy, rr] of [[-6, -3, 5], [0, -5, 6], [6, -3, 5]]) svgEl('circle', { cx: px + ox * sz, cy: py + oy * sz, r: rr * sz, fill: b.scene === 'desert' ? '#8f9a4e' : '#4f8f45' }, p);
      else for (const [ox, c] of [[-4, '#f2d14b'], [3, '#e86a8c'], [8, '#ffffff']] as const) {
        svgEl('line', { x1: px + ox * sz, y1: py, x2: px + ox * sz, y2: py - 8 * sz, stroke: '#4f8f45', 'stroke-width': 1.2 }, p);
        svgEl('circle', { cx: px + ox * sz, cy: py - 9 * sz, r: 2.2 * sz, fill: c }, p);
      }
    }
  });
  return mv;
}

/** Cactus à bras (saguaro), pied en (x, y), hauteur h. */
function cactus(parent: SVGElement, x: number, y: number, h: number, opacity = 1) {
  const t = h * 0.2, g = svgEl('g', { class: 'backdrop-cactus', opacity }, parent), col = '#5d8f3e';
  const pill = (px: number, py: number, pw: number, ph: number) => svgEl('rect', { x: px, y: py, width: pw, height: ph, rx: pw / 2, fill: col }, g);
  pill(x - t / 2, y - h, t, h);
  pill(x - t / 2 - t * 1.4, y - h * 0.72, t * 0.8, h * 0.38);
  svgEl('rect', { x: x - t * 1.3, y: y - h * 0.42, width: t * 1.2, height: t * 0.7, fill: col }, g);
  pill(x + t * 0.7, y - h * 0.85, t * 0.8, h * 0.42);
  svgEl('rect', { x: x + t * 0.2, y: y - h * 0.5, width: t * 1.2, height: t * 0.7, fill: col }, g);
  svgEl('line', { x1: x, y1: y - h + 3, x2: x, y2: y - 2, stroke: 'rgba(255,255,255,.25)', 'stroke-width': 1 }, g);
  // Côté droit éclairé par le soleil, côté gauche dans l'ombre.
  svgEl('rect', { x: x - t / 2, y: y - h + t / 2, width: t * 0.35, height: h - t / 2, fill: 'rgba(0,0,0,.18)' }, g);
}
