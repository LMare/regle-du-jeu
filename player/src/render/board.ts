// Rendu SVG du plateau : zones, composants, et animation entre deux états.
import {
  type Scenario, type Component, type Zone, type ResolvedStep, type Step, type Lang, type Tone,
  type Terrain, type Pos,
  layoutPositions, componentSize, t, LABEL_BAND, parseTarget, quarterPolygon, toBoard,
  parseHexTarget, hexTargetPolygon, componentOutline,
} from '../scenario.ts';
import { drawDesign, terrainPatterns } from './design.ts';
import { renderOverlay, type BBox, type Shape } from './highlight.ts';
import { svgEl } from './svg.ts';

const TONES: Record<Tone, string> = {
  neutral: '#8a9499', info: '#3d85c6', success: '#3f9e6b', warning: '#e8961e', danger: '#d64545', accent: '#8e5bd6',
};

const MOVE_MS = 520;
/** Décalage entre deux cartes qui partent de (ou rentrent dans) la même pile. */
const FLOW_STAGGER_MS = 90;
/** Largeur (px écran) du plateau sous laquelle la caméra suit l'action. */
const CAMERA_BELOW_PX = 640;
const EASE = 'cubic-bezier(.2,.75,.25,1)';

export class BoardView {
  private zonesLayer: SVGGElement;
  private compsLayer: SVGGElement;
  private overlayLayer: SVGGElement;
  /** Anneaux des zones et des cibles de plateau : au-dessus des composants atténués. */
  private ringLayer: SVGGElement;
  /** Composants mis en valeur, chacun précédé de son anneau : ils passent au-dessus des anneaux des autres. */
  private focusLayer: SVGGElement;
  /** Cartes qui retournent à leur source : au premier plan, hors des couches reconstruites à chaque rendu. */
  private leaveLayer: SVGGElement;
  private zoneEls = new Map<string, SVGGElement>();
  private compEls = new Map<string, SVGGElement>();
  private shown = new Map<string, string>(); // id → transform courant
  private zoneOrder: Map<string, number>;
  private comps: Map<string, Component>;
  private zones: Map<string, Zone>;
  private ownerColor: Map<string, string>;
  private terrains: Map<string, Terrain>;

  constructor(private svg: SVGSVGElement, private sc: Scenario) {
    const { width, height } = sc.board;
    svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
    svg.replaceChildren();
    this.zones = new Map(sc.zones.map((z) => [z.id, z]));
    this.comps = new Map(sc.components.map((c) => [c.id, c]));
    this.zoneOrder = new Map(sc.zones.map((z, i) => [z.id, i]));
    this.ownerColor = new Map(sc.players.map((p) => [p.id, p.color]));
    this.terrains = new Map((sc.terrains ?? []).map((tr) => [tr.id, tr]));

    this.defs();
    this.zonesLayer = svgEl('g', { class: 'zones' }, svg);
    this.compsLayer = svgEl('g', { class: 'comps' }, svg);
    this.ringLayer = svgEl('g', { class: 'rings' }, svg);
    this.focusLayer = svgEl('g', { class: 'comps focus' }, svg);
    this.leaveLayer = svgEl('g', { class: 'comps leaving' }, svg);
    this.overlayLayer = svgEl('g', { class: 'overlay' }, svg);
    for (const z of sc.zones) this.buildZone(z);
    for (const c of sc.components) this.buildComponent(c);
  }

  private defs() {
    const defs = svgEl('defs', {}, this.svg);
    const m = svgEl('marker', {
      id: 'arrowhead', viewBox: '0 0 10 10', refX: 6, refY: 5, markerWidth: 4.5, markerHeight: 4.5, orient: 'auto-start-reverse',
    }, defs);
    svgEl('path', { d: 'M0,0 L10,5 L0,10 z', class: 'arrow-head' }, m);
    const p = svgEl('pattern', {
      id: 'card-back-pat', width: 8, height: 8, patternUnits: 'userSpaceOnUse', patternTransform: 'rotate(45)',
    }, defs);
    svgEl('line', { x1: 0, y1: 0, x2: 0, y2: 8, stroke: 'rgba(255,255,255,.16)', 'stroke-width': 3 }, p);
    terrainPatterns(defs, this.sc.terrains ?? []);
  }

  private buildZone(z: Zone) {
    const g = svgEl('g', { class: 'zone', 'data-id': z.id, 'data-kind': z.kind }, this.zonesLayer);
    this.zoneEls.set(z.id, g);
    if (z.hidden) return;
    const [x, y, w, h] = z.rect;
    const bg = svgEl('rect', { class: 'zone-bg', x, y, width: w, height: h, rx: 12 }, g);
    const owner = z.owner ? this.ownerColor.get(z.owner) : undefined;
    if (owner) {
      bg.style.stroke = owner;
      bg.style.strokeWidth = '2.5';
      bg.style.fill = hexAlpha(owner, z.kind === 'info' ? 0.9 : 0.1);
    }
    if (z.label) {
      const lbl = svgEl('text', { class: 'zone-label', x: x + 12, y: y + LABEL_BAND - 5 }, g);
      if (owner) lbl.style.fill = owner === '#fff' ? '' : lighten(owner);
    }
    if (z.kind === 'info') svgEl('text', { class: 'zone-text', x: x + 14, y: y + (z.label ? LABEL_BAND : 0) + 28 }, g);
  }

  private buildComponent(c: Component) {
    const [w, h] = componentSize(c, this.sc.board);
    const g = svgEl('g', { class: 'comp', 'data-id': c.id, 'data-kind': c.kind }, this.compsLayer);
    g.style.display = 'none';
    g.style.opacity = '0';
    const color = c.color ?? (c.tone ? TONES[c.tone] : undefined) ?? (c.owner ? this.ownerColor.get(c.owner) : undefined);

    if (c.kind === 'tile' && c.shape === 'hex') {
      // Tuile hexagonale (pointe en haut) : couleur du terrain, symbole dans le tiers haut (le centre reste libre pour un jeton).
      const pts = Array.from({ length: 6 }, (_, i) => {
        const a = Math.PI / 6 + (i * Math.PI) / 3;
        return `${w / 2 + (w / 2) * Math.cos(a)},${h / 2 + (h / 2) * Math.sin(a)}`;
      }).join(' ');
      const front = svgEl('g', { class: 'face-up-only' }, g);
      const s = svgEl('polygon', { class: 'hex-tile', points: pts }, front);
      s.setAttribute('fill', color ?? '#e6d3a3');
      const v = svgEl('text', {
        class: 'hex-value card-value', x: w / 2, y: h * 0.3, 'text-anchor': 'middle', 'dominant-baseline': 'central',
        'data-label': c.value === undefined ? '1' : '0',
      }, front);
      v.style.fontSize = `${Math.min(w, h) * (c.value !== undefined ? 0.26 : 0.13)}px`;
      if (c.textColor) v.style.fill = c.textColor;
      const back = svgEl('g', { class: 'face-down-only card-back' }, g);
      svgEl('polygon', { class: 'card-bg', points: pts }, back);
    } else if (c.kind === 'card' || c.kind === 'tile') {
      const r = c.kind === 'card' ? 7 : 4;
      const front = svgEl('g', { class: 'face-up-only card-front' }, g);
      if (c.design) drawDesign(front, c, w, h, this.terrains);
      else {
      svgEl('rect', { class: 'card-bg', width: w, height: h, rx: r }, front);
      const band = Math.max(16, h * 0.2);
      const bandFill = color ?? '#ece4d4';
      svgEl('path', {
        class: 'card-tone', fill: bandFill,
        d: `M0,${band} V${r} Q0,0 ${r},0 H${w - r} Q${w},0 ${w},${r} V${band} Z`,
      }, front);
      if (c.badge) {
        const b = svgEl('text', { class: 'card-badge', x: w / 2, y: band / 2 + 4, 'text-anchor': 'middle' }, front);
        b.textContent = c.badge;
        if (color) b.style.fill = '#fff';
      }
      const main = svgEl('text', {
        class: 'card-value', x: w / 2, y: band + (h - band) / 2, 'text-anchor': 'middle', 'dominant-baseline': 'central',
        'data-label': c.value === undefined ? '1' : '0',
      }, front);
      main.style.fontSize = `${c.value !== undefined ? Math.min(w, h) * 0.42 : 12}px`;
      if (color && c.tone === 'danger') main.style.fill = TONES.danger;
      if (c.textColor) main.style.fill = c.textColor;
      }

      const back = svgEl('g', { class: 'face-down-only card-back' }, g);
      svgEl('rect', { class: 'card-bg', width: w, height: h, rx: r }, back);
      svgEl('rect', { x: 5, y: 5, width: w - 10, height: h - 10, rx: Math.max(2, r - 3), fill: 'url(#card-back-pat)', class: 'back-pattern' }, back);
      if (c.back) {
        const bt = svgEl('text', { class: 'back-text', x: w / 2, y: h / 2, 'text-anchor': 'middle', 'dominant-baseline': 'central' }, back);
        bt.textContent = c.back;
      }
    } else {
      const fill = color ?? TONES.neutral;
      const shape = c.shape ?? (c.kind === 'die' ? 'rect' : 'circle');
      let s: SVGElement;
      if (shape === 'circle') s = svgEl('ellipse', { cx: w / 2, cy: h / 2, rx: w / 2, ry: h / 2 }, g);
      else if (shape === 'rect') s = svgEl('rect', { width: w, height: h, rx: Math.min(w, h) * 0.2 }, g);
      else if (shape === 'diamond') s = svgEl('polygon', { points: `${w / 2},0 ${w},${h / 2} ${w / 2},${h} 0,${h / 2}` }, g);
      else if (shape === 'house') s = svgEl('polygon', { points: `0,${h} 0,${h * 0.45} ${w / 2},0 ${w},${h * 0.45} ${w},${h}` }, g);
      else if (shape === 'city') {
        // Clocher à gauche, nef à droite.
        const pts: [number, number][] = [[0, 1], [0, 0.32], [0.22, 0], [0.44, 0.32], [0.44, 0.52], [0.72, 0.28], [1, 0.52], [1, 1]];
        s = svgEl('polygon', { points: pts.map(([x, y]) => `${x * w},${y * h}`).join(' ') }, g);
      }
      else {
        const pts = Array.from({ length: 6 }, (_, i) => {
          const a = Math.PI / 6 + (i * Math.PI) / 3;
          return `${w / 2 + (w / 2) * Math.cos(a)},${h / 2 + (h / 2) * Math.sin(a)}`;
        });
        s = svgEl('polygon', { points: pts.join(' ') }, g);
      }
      s.setAttribute('class', 'token-shape');
      s.setAttribute('fill', fill);
      if (c.kind === 'die') { s.setAttribute('fill', '#fffdf8'); s.style.stroke = fill; s.style.strokeWidth = '2.5'; }
      const v = svgEl('text', {
        class: 'token-value card-value', x: w / 2, y: h / 2, 'text-anchor': 'middle', 'dominant-baseline': 'central',
        'data-label': c.value === undefined ? '1' : '0',
      }, g);
      v.style.fontSize = `${Math.min(w, h) * (c.value !== undefined ? 0.45 : 0.28)}px`;
      v.style.fill = c.textColor ?? (c.kind === 'die' ? fill : '#fff');
    }
    this.compEls.set(c.id, g);
  }

  /** Met à jour les textes dépendant de la langue. */
  private applyLang(lang: Lang, zoneText: Record<string, Record<string, string>>) {
    const fb = this.sc.game.languages[0];
    for (const z of this.sc.zones) {
      const g = this.zoneEls.get(z.id)!;
      const lbl = g.querySelector('.zone-label');
      if (lbl) lbl.textContent = t(z.label, lang, fb);
      const txt = g.querySelector<SVGTextElement>('.zone-text');
      if (txt) {
        txt.replaceChildren();
        const lines = t(zoneText[z.id], lang, fb).split('\n');
        lines.forEach((line, i) => {
          const ts = svgEl('tspan', { x: z.rect[0] + 14, dy: i === 0 ? 0 : '1.4em' }, txt);
          ts.textContent = line;
        });
      }
    }
    for (const c of this.sc.components) {
      const v = this.compEls.get(c.id)!.querySelector('.card-value');
      if (c.design) continue;
      if (v) v.textContent = c.value !== undefined ? String(c.value) : t(c.label, lang, fb);
    }
  }

  /** Partie de carte '<id>:<côté>' (côté de la carte elle-même, rotation comprise) en coordonnées plateau. */
  shapeOf(target: string, pos: Map<string, Pos>): Shape | null {
    const [id, side] = parseTarget(target);
    const c = this.comps.get(id);
    const p = pos.get(id);
    if (!side || !c?.design || !p) return null;
    const [w, h] = componentSize(c, this.sc.board);
    return { points: quarterPolygon(side, w, h).map((pt) => toBoard(pt, p, w, h)) };
  }

  /** Contour de l'anneau de mise en valeur : forme du composant (hexagone, rectangle tourné) ou cible de plateau hexagonal. */
  ringOf(target: string, pos: Map<string, Pos>): Shape | null {
    const hex = hexTargetPolygon(this.sc, target);
    if (hex) return { points: hex };
    const c = this.comps.get(target);
    const p = pos.get(target);
    if (!c || !p) return null;
    const pts = componentOutline(c, p, this.sc.board);
    return pts ? { points: pts } : null;
  }

  bboxOf(id: string, pos: ReturnType<typeof layoutPositions>): BBox | null {
    const poly = id.includes(':') ? this.shapeOf(id, pos) : this.ringOf(id, pos);
    if (poly || id.includes(':') || id.includes('@')) {
      if (!poly) return null;
      const xs = poly.points.map((q) => q[0]), ys = poly.points.map((q) => q[1]);
      return { x: Math.min(...xs), y: Math.min(...ys), w: Math.max(...xs) - Math.min(...xs), h: Math.max(...ys) - Math.min(...ys) };
    }
    const z = this.zones.get(id);
    if (z) return { x: z.rect[0], y: z.rect[1], w: z.rect[2], h: z.rect[3] };
    const c = this.comps.get(id);
    const p = pos.get(id);
    if (c && p) {
      const [w, h] = componentSize(c, this.sc.board);
      return { x: p.x, y: p.y, w, h };
    }
    return null;
  }

  render(state: ResolvedStep, prev: ResolvedStep | null, step: Step, lang: Lang, animate: boolean, flows = false) {
    this.applyLang(lang, state.zoneText);
    const pos = layoutPositions(this.sc, state.placements);

    // Allers-retours avec la source (pile de la banque) : position de la source, visible avant et après.
    const sourceTf = (id: string) => {
      const src = this.comps.get(id)?.source;
      if (!animate || !flows || !src || !pos.has(src)) return undefined;
      return this.shown.get(src);
    };
    // Plusieurs cartes d'une même source partent l'une après l'autre.
    const flowCount = new Map<string, number>();
    const flowDelay = (id: string) => {
      const src = this.comps.get(id)!.source!;
      const n = flowCount.get(src) ?? 0;
      flowCount.set(src, n + 1);
      return Math.min(n, 5) * FLOW_STAGGER_MS;
    };

    // Ordre d'affichage : par zone puis rang ; les composants qui changent de zone passent devant.
    const moved = (id: string) => !!prev && prev.placements[id]?.zone !== state.placements[id]?.zone;
    const ids = [...pos.keys()].sort((a, b) => {
      const ma = moved(a) ? 1 : 0, mb = moved(b) ? 1 : 0;
      if (ma !== mb) return ma - mb;
      const za = this.zoneOrder.get(state.placements[a].zone)!, zb = this.zoneOrder.get(state.placements[b].zone)!;
      return za - zb || pos.get(a)!.z - pos.get(b)!.z;
    });

    // Focus : tout ce qui est mis en valeur, pointé par une flèche ou une bulle.
    const focus = new Set<string>();
    // Une intersection / un côté / une case de plateau hexagonal ne met pas toute la zone au premier plan.
    const base = (target: string) => (parseHexTarget(target) ? '' : parseTarget(target)[0]);
    for (const h of step.highlight ?? []) focus.add(base(h.target));
    for (const a of step.arrows ?? []) { focus.add(base(a.from)); focus.add(base(a.to)); }
    for (const c of step.callouts ?? []) focus.add(base(c.target));
    for (const [cid, pl] of Object.entries(state.placements)) if (focus.has(pl.zone)) focus.add(cid);
    // Plateau hexagonal : ce qui est posé sur une case (jeton, voleur) suit la mise en valeur de la case, et inversement.
    const byCell = new Map<string, string[]>();
    for (const [cid, pl] of Object.entries(state.placements)) {
      if (!pl.cell || this.zones.get(pl.zone)?.layout !== 'hex') continue;
      const k = `${pl.zone}@${pl.cell.join(',')}`;
      byCell.set(k, [...(byCell.get(k) ?? []), cid]);
    }
    for (const ids of byCell.values()) if (ids.some((id) => focus.has(id))) ids.forEach((id) => focus.add(id));
    // Chaque composant mis en valeur reçoit un emplacement d'anneau juste sous lui.
    this.focusLayer.replaceChildren();
    const ringSlots = new Map<string, SVGGElement>();

    for (const id of ids) {
      const el = this.compEls.get(id)!;
      const c = this.comps.get(id)!;
      const p = pos.get(id)!;
      const [w, h] = componentSize(c, this.sc.board);
      const tf = `translate(${p.x + w / 2}px, ${p.y + h / 2}px) rotate(${p.rotate}deg) translate(${-w / 2}px, ${-h / 2}px)`;
      const before = this.shown.get(id);
      // Réordonne (les animations passent par WAAPI, insensibles au déplacement DOM).
      if (focus.has(id)) {
        ringSlots.set(id, svgEl('g', { class: 'ring-slot' }, this.focusLayer));
        this.focusLayer.appendChild(el);
      } else this.compsLayer.appendChild(el);
      el.style.display = '';
      el.dataset.face = state.placements[id].faceUp === false ? 'down' : 'up';
      el.style.transform = tf;
      el.style.opacity = '';
      el.getAnimations().forEach((a) => a.cancel());
      const from = !before ? sourceTf(id) : undefined;
      if (animate && before && before !== tf) {
        el.animate([{ transform: before }, { transform: tf }], { duration: MOVE_MS, easing: EASE });
      } else if (from) {
        el.animate([{ transform: from }, { transform: tf }],
          { duration: MOVE_MS, easing: EASE, delay: flowDelay(id), fill: 'backwards' });
      } else if (animate && !before) {
        el.animate([{ opacity: 0, transform: `${tf} scale(.9)` }, { opacity: 1, transform: tf }], { duration: 300, easing: 'ease-out' });
      }
      this.shown.set(id, tf);
    }

    for (const [id, el] of this.compEls) {
      if (pos.has(id) || !this.shown.has(id)) continue;
      const before = this.shown.get(id)!;
      this.shown.delete(id);
      el.getAnimations().forEach((a) => a.cancel());
      const hide = () => {
        if (this.shown.has(id)) return;
        el.style.display = 'none'; el.style.opacity = '0';
        if (el.parentNode === this.leaveLayer) this.compsLayer.appendChild(el);
      };
      const to = sourceTf(id);
      if (to) {
        // Retour à la source : la carte rejoint sa pile, passe devant, puis s'efface dessus.
        this.leaveLayer.appendChild(el);
        el.animate([
          { transform: before, opacity: 1 },
          { transform: to, opacity: 1, offset: 0.85 },
          { transform: to, opacity: 0 },
        ], { duration: MOVE_MS + 120, easing: EASE, delay: flowDelay(id), fill: 'backwards' }).onfinish = hide;
      } else if (animate) el.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 250 }).onfinish = hide;
      else hide();
    }

    this.svg.classList.toggle('has-focus', (step.highlight?.length ?? 0) > 0);
    for (const [id, el] of this.zoneEls) el.classList.toggle('is-focus', focus.has(id));
    for (const [id, el] of this.compEls) el.classList.toggle('is-focus', focus.has(id) || el.parentNode === this.leaveLayer);

    this.svg.style.setProperty('--overlay-delay', animate ? `${MOVE_MS * 0.7}ms` : '0ms');
    this.ringLayer.replaceChildren();
    renderOverlay(this.overlayLayer, step, lang, this.sc, (id) => this.bboxOf(id, pos), (id) => this.shapeOf(id, pos),
      (id) => this.ringOf(id, pos), (id) => ringSlots.get(id) ?? this.ringLayer);

    // Caméra : sur écran étroit, on cadre la zone d'action pour rester lisible.
    const targets = [...(step.highlight ?? []).map((h) => h.target), ...(step.arrows ?? []).flatMap((a) => [a.from, a.to]),
      ...(step.callouts ?? []).map((c) => c.target)];
    const boxes = targets.map((id) => this.bboxOf(id, pos)).filter((b): b is BBox => !!b);
    this.frame(this.svg.clientWidth < CAMERA_BELOW_PX && boxes.length ? boxes : null, animate);
  }

  private camera: [number, number, number, number] | null = null;
  private cameraAnim = 0;

  /** Ajuste le viewBox sur l'union des boîtes (au ratio du plateau), ou sur tout le plateau. */
  private frame(boxes: BBox[] | null, animate: boolean) {
    const { width: W, height: H } = this.sc.board;
    let target: [number, number, number, number] = [0, 0, W, H];
    if (boxes) {
      const pad = 70;
      let x0 = Math.min(...boxes.map((b) => b.x)) - pad, y0 = Math.min(...boxes.map((b) => b.y)) - pad;
      let x1 = Math.max(...boxes.map((b) => b.x + b.w)) + pad, y1 = Math.max(...boxes.map((b) => b.y + b.h)) + pad;
      // Ratio du plateau, zoom max ×2.
      let w = Math.max(x1 - x0, W / 2), h = Math.max(y1 - y0, H / 2);
      if (w / h > W / H) h = w * H / W; else w = h * W / H;
      if (w < W) {
        const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
        x0 = Math.max(0, Math.min(W - w, cx - w / 2));
        y0 = Math.max(0, Math.min(H - h, cy - h / 2));
        target = [x0, y0, Math.min(w, W), Math.min(h, H)];
      }
    }
    const from = this.camera ?? [0, 0, W, H];
    this.camera = target;
    cancelAnimationFrame(this.cameraAnim);
    const set = (v: number[]) => this.svg.setAttribute('viewBox', v.map((n) => n.toFixed(1)).join(' '));
    if (!animate) { set(target); return; }
    const t0 = performance.now();
    const tick = (now: number) => {
      const k = Math.min(1, (now - t0) / 600);
      const e = 1 - Math.pow(1 - k, 3);
      set(from.map((f, i) => f + (target[i] - f) * e));
      if (k < 1) this.cameraAnim = requestAnimationFrame(tick);
    };
    this.cameraAnim = requestAnimationFrame(tick);
  }
}

function hexAlpha(hex: string, a: number) {
  const n = hex.length === 4 ? hex.slice(1).split('').map((ch) => ch + ch).join('') : hex.slice(1);
  const r = parseInt(n.slice(0, 2), 16), g = parseInt(n.slice(2, 4), 16), b = parseInt(n.slice(4, 6), 16);
  return `rgba(${r},${g},${b},${a})`;
}

function lighten(hex: string) {
  const n = hex.length === 4 ? hex.slice(1).split('').map((ch) => ch + ch).join('') : hex.slice(1);
  const mix = (i: number) => Math.round(parseInt(n.slice(i, i + 2), 16) * 0.45 + 255 * 0.55);
  return `rgb(${mix(0)},${mix(2)},${mix(4)})`;
}
