// Rendu SVG du plateau : zones, composants, et animation entre deux états.
import {
  type Scenario, type Component, type Zone, type ResolvedStep, type Step, type Lang, type Tone,
  type Terrain, type Pos,
  layoutPositions, componentSize, t, LABEL_BAND, parseTarget, quarterPolygon, linkPolygon, HUB_RADIUS, gridRects, toBoard,
  parseHexTarget, hexTargetPolygon, componentOutline, fieldPolygon, type CardField,
  type View, zoneMap, zoneRect, defaultViews, placeRects,
  trackGeometry, trackWaypoints, parseTrackTarget, trackTargetPolygon, hasGround,
} from '../scenario.ts';
import { drawRelief, drawBackdrop, type Moving, TRACK_SPEED } from './scenery.ts';
import { drawDesign, terrainPatterns } from './design.ts';
import { type Art, NO_ART, artImage } from './art.ts';
import { renderOverlay, type BBox, type Shape } from './highlight.ts';
import { svgEl } from './svg.ts';
import { ui } from '../ui/i18n.ts';
import { MOVE_MS, BEAT_MS, VIEW_MS, VIEW_HOLD_MS, CAM_MS, overlayDelayMs } from '../timing.ts';
export { MOVE_MS, BEAT_MS };

const TONES: Record<Tone, string> = {
  neutral: '#8a9499', info: '#3d85c6', success: '#3f9e6b', warning: '#e8961e', danger: '#d64545', accent: '#8e5bd6',
};

/** Côté du logo « caché aux autres joueurs » (zone secret). */
const SECRET_SIZE = 18;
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
  /** Repères de bascule de plateaux (flèches d'échange), effacés à chaque rendu. */
  private cueLayer: SVGGElement;
  private zoneEls = new Map<string, SVGGElement>();
  private compEls = new Map<string, SVGGElement>();
  private shown = new Map<string, string>(); // id → transform courant
  private zoneOrder: Map<string, number>;
  private comps: Map<string, Component>;
  private zones: Map<string, Zone>;
  private ownerColor: Map<string, string>;
  private terrains: Map<string, Terrain>;

  /** art : visuels officiels chargés (par-dessus le dessin abstrait) ; NO_ART pour le seul dessin abstrait. */
  constructor(private svg: SVGSVGElement, private sc: Scenario, private art: Art = NO_ART) {
    const { width, height } = sc.board;
    svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
    svg.replaceChildren();
    this.zones = new Map(sc.zones.map((z) => [z.id, z]));
    this.comps = new Map(sc.components.map((c) => [c.id, c]));
    this.zoneOrder = new Map(sc.zones.map((z, i) => [z.id, i]));
    this.ownerColor = new Map(sc.players.map((p) => [p.id, p.color]));
    this.terrains = new Map((sc.terrains ?? []).map((tr) => [tr.id, tr]));

    this.defs();
    const boardArt = this.art(sc.board.image);
    if (boardArt) artImage(svgEl('g', { class: 'board-art' }, svg), boardArt, 0, 0, width, height);
    this.zonesLayer = svgEl('g', { class: 'zones' }, svg);
    this.compsLayer = svgEl('g', { class: 'comps' }, svg);
    this.ringLayer = svgEl('g', { class: 'rings' }, svg);
    this.focusLayer = svgEl('g', { class: 'comps focus' }, svg);
    this.leaveLayer = svgEl('g', { class: 'comps leaving' }, svg);
    this.overlayLayer = svgEl('g', { class: 'overlay' }, svg);
    this.cueLayer = svgEl('g', { class: 'view-cues' }, svg);
    for (const z of sc.zones) this.buildZone(z);
    for (const c of sc.components) this.buildComponent(c);
    this.views = defaultViews(sc);
    this.buildMotion();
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
    if (z.backdrop) this.movers.set(z.id, drawBackdrop(this.sc, z, g));
    if (z.relief) this.reliefMovers.set(z.id, drawRelief(this.sc, z, g));
    const open = !!z.relief && (z.relief.look ?? 'box') !== 'box';
    const bg = svgEl('rect', { class: 'zone-bg', x, y, width: w, height: h, rx: z.relief ? 3 : 12 }, g);
    if (z.relief) g.dataset.relief = z.relief.look ?? 'box';
    // Caisse ouverte : la paroi du fond tient lieu de fond. Décor : seul le cadre reste.
    if (open || z.backdrop) bg.style.fill = 'none';
    if (open) bg.style.stroke = 'none';
    const owner = z.owner ? this.ownerColor.get(z.owner) : undefined;
    if (owner) {
      bg.style.stroke = owner;
      bg.style.strokeWidth = '2.5';
      bg.style.fill = hexAlpha(owner, z.kind === 'info' ? 0.9 : 0.1);
    }
    const zoneArt = this.art(z.image);
    if (zoneArt) {
      const [ix, iy, iw, ih] = z.imageRect ?? z.rect;
      artImage(g, zoneArt, ix, iy, iw, ih, svgEl('rect', { x: ix, y: iy, width: iw, height: ih, rx: 12 }));
    }
    if (z.label) {
      const lbl = svgEl('text', { class: 'zone-label', x: x + 12, y: y + LABEL_BAND - 5 }, g);
      if (owner) lbl.style.fill = owner === '#fff' ? '' : lighten(owner);
    }
    if (z.secret) {
      // Œil barré : ce que contient la zone est caché aux autres joueurs.
      const sg = svgEl('g', { class: 'zone-secret', transform: `translate(${x + w - SECRET_SIZE - 6}, ${y + 5})` }, g);
      svgEl('title', {}, sg);
      svgEl('rect', { class: 'zone-secret-bg', x: -3, y: -3, width: SECRET_SIZE + 6, height: SECRET_SIZE + 6, rx: 6 }, sg);
      svgEl('path', { class: 'zone-secret-eye', d: 'M1 9C4 4.2 14 4.2 17 9C14 13.8 4 13.8 1 9Z M9 6.6A2.4 2.4 0 1 1 9 11.4A2.4 2.4 0 1 1 9 6.6Z M3 15L15 3' }, sg);
      if (owner && owner !== '#fff') sg.style.color = lighten(owner);
    }
    if (z.kind === 'info') svgEl('text', { class: 'zone-text', x: x + 14, y: y + (z.label ? LABEL_BAND : 0) + 28 }, g);
    // Piste numérotée : une case par valeur, numéro toutes les « every » cases.
    if (z.layout === 'track' && z.track) {
      const tg = trackGeometry(z), every = z.track.every ?? 5;
      tg.cells.forEach(([cx, cy, cw, ch], k) => {
        const v = tg.from + k, num = k === 0 || v % every === 0;
        svgEl('rect', { class: `track-cell${num ? ' track-cell-num' : ''}`, x: cx + 0.75, y: cy + 0.75, width: cw - 1.5, height: ch - 1.5, rx: 2 }, g);
        if (num) {
          const tx = svgEl('text', { class: 'track-num', x: cx + cw / 2, y: cy + ch / 2, 'text-anchor': 'middle', 'dominant-baseline': 'central' }, g);
          tx.textContent = String(v);
          tx.style.fontSize = `${Math.min(cw * 0.5, ch * 0.62)}px`;
        }
      });
    }
    // Les emplacements dessinés par le lecteur ne servent qu'au rendu abstrait : un visuel officiel montre déjà les siens.
    if (zoneArt) return;
    // Quadrillage : cases vides dessinées (les cartes posées les recouvrent).
    for (const [px, py, pw, ph] of gridRects(z)) svgEl('rect', { class: 'zone-place', x: px + 1, y: py + 1, width: pw - 2, height: ph - 2, rx: 5 }, g);
    // Emplacements vides : là où une pièce peut venir (les pièces posées les recouvrent).
    for (const [px, py, pw, ph] of placeRects(this.sc, z)) {
      if (z.places?.shape === 'circle') svgEl('circle', { class: 'zone-place', cx: px + pw / 2, cy: py + ph / 2, r: Math.min(pw, ph) / 2 - 1 }, g);
      else svgEl('rect', { class: 'zone-place', x: px + 1, y: py + 1, width: pw - 2, height: ph - 2, rx: 5 }, g);
    }
  }

  private buildComponent(c: Component) {
    const [w, h] = componentSize(c, this.sc.board);
    const g = svgEl('g', { class: 'comp', 'data-id': c.id, 'data-kind': c.kind }, this.compsLayer);
    // Ombre au sol, visible seulement dans une zone en relief (data-relief).
    // Le soleil du décor est en haut, à droite et au fond : l'ombre part vers la gauche et vers l'avant.
    if (c.kind === 'pawn' || c.kind === 'token') {
      const sx = w * 0.18, sy = h + 1;
      svgEl('ellipse', { class: 'relief-shadow', cx: sx, cy: sy, rx: w * 0.6, ry: Math.max(2.6, h * 0.08), transform: `rotate(-14 ${sx} ${sy})` }, g);
    }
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
      const faceArt = this.art(c.image);
      if (faceArt) artImage(front, faceArt, 0, 0, w, h, svgEl('polygon', { points: pts }));
      const back = svgEl('g', { class: 'face-down-only card-back' }, g);
      svgEl('polygon', { class: 'card-bg', points: pts }, back);
      const backArt = this.art(c.backImage);
      if (backArt) artImage(back, backArt, 0, 0, w, h, svgEl('polygon', { points: pts }));
    } else if (c.kind === 'card' || c.kind === 'tile') {
      const r = c.kind === 'card' ? 7 : 4;
      const front = svgEl('g', { class: 'face-up-only card-front' }, g);
      if (c.design) drawDesign(front, c, w, h, this.terrains, this.art);
      else if (c.fields) this.drawFields(front, c.fields, w, h, r);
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
      // Visuel officiel de toute la face : par-dessus le dessin abstrait (les parties restent ciblables).
      const faceArt = this.art(c.image);
      if (faceArt) {
        artImage(front, faceArt, 0, 0, w, h, svgEl('rect', { width: w, height: h, rx: r }));
        svgEl('rect', { class: 'art-outline', width: w, height: h, rx: r }, front);
      }

      const back = svgEl('g', { class: 'face-down-only card-back' }, g);
      svgEl('rect', { class: 'card-bg', width: w, height: h, rx: r }, back);
      svgEl('rect', { x: 5, y: 5, width: w - 10, height: h - 10, rx: Math.max(2, r - 3), fill: 'url(#card-back-pat)', class: 'back-pattern' }, back);
      const backArt = this.art(c.backImage);
      if (backArt) {
        artImage(back, backArt, 0, 0, w, h, svgEl('rect', { width: w, height: h, rx: r }));
        svgEl('rect', { class: 'art-outline', width: w, height: h, rx: r }, back);
      } else if (c.back) {
        const bt = svgEl('text', { class: 'back-text', x: w / 2, y: h / 2, 'text-anchor': 'middle', 'dominant-baseline': 'central' }, back);
        bt.textContent = c.back;
      }
    } else {
      const fill = color ?? TONES.neutral;
      const shape = c.shape ?? (c.kind === 'die' ? 'rect' : 'circle');
      if (shape === 'none') {
        // Symbole seul, sans forme ni contour (pièce en volume représentée par un émoji).
        const v = svgEl('text', {
          class: 'token-symbol card-value', x: w / 2, y: h / 2, 'text-anchor': 'middle', 'dominant-baseline': 'central',
          'data-label': c.value === undefined ? '1' : '0',
        }, g);
        v.style.fontSize = `${Math.min(w, h) * (c.value !== undefined ? 0.9 : 0.4)}px`;
        if (c.textColor) v.style.fill = c.textColor;
        this.compEls.set(c.id, g);
        return;
      }
      if (shape === 'wagon') {
        // Wagon vu de côté : roues, caisse à liseré clair (se détache de ce qui est dessous), bande de fenêtres.
        const r = h * 0.17, body = h - r;
        for (const fx of [0.24, 0.76]) svgEl('circle', { class: 'wagon-wheel', cx: w * fx, cy: h - r, r }, g);
        const b = svgEl('rect', { class: 'token-shape wagon-body', width: w, height: body, rx: Math.min(w, body) * 0.22 }, g);
        b.setAttribute('fill', fill);
        svgEl('rect', { class: 'wagon-windows', x: w * 0.12, y: body * 0.22, width: w * 0.76, height: body * 0.28, rx: 1 }, g);
        this.compEls.set(c.id, g);
        return;
      }
      let s: SVGElement;
      if (shape === 'circle') s = svgEl('ellipse', { cx: w / 2, cy: h / 2, rx: w / 2, ry: h / 2 }, g);
      else if (shape === 'rect') s = svgEl('rect', { width: w, height: h, rx: Math.min(w, h) * 0.2 }, g);
      else if (shape === 'diamond') s = svgEl('polygon', { points: `${w / 2},0 ${w},${h / 2} ${w / 2},${h} 0,${h / 2}` }, g);
      else if (shape === 'house') s = svgEl('polygon', { points: `0,${h} 0,${h * 0.45} ${w / 2},0 ${w},${h * 0.45} ${w},${h}` }, g);
      else if (shape === 'meeple') {
        // Bonhomme stylisé (pion en bois) : tête ronde, bras écartés, jambes. Le symbole de value se pose sur le buste.
        const M = 'M.5,0C.63,0 .71,.09 .71,.2C.71,.27 .67,.32 .62,.35L.94,.45C1,.47 1,.58 .94,.6L.72,.62L.88,.95C.9,1 .86,1 .82,1'
          + 'L.6,1L.5,.8L.4,1L.18,1C.14,1 .1,1 .12,.95L.28,.62L.06,.6C0,.58 0,.47 .06,.45L.38,.35C.33,.32 .29,.27 .29,.2C.29,.09 .37,0 .5,0Z';
        s = svgEl('path', { d: M, transform: `scale(${w},${h})`, 'vector-effect': 'non-scaling-stroke' }, g);
      }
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
      const tokArt = this.art(c.image);
      if (tokArt) {
        // Visuel officiel découpé à la forme du jeton : il remplace le symbole.
        artImage(g, tokArt, 0, 0, w, h, s.cloneNode() as SVGElement);
        this.compEls.set(c.id, g);
        return;
      }
      // Bonhomme sans value : la silhouette suffit (l'étiquette reste dans les mises en valeur, pas sur le pion).
      if (shape === 'meeple' && c.value === undefined) { this.compEls.set(c.id, g); return; }
      if (c.kind === 'die') { s.setAttribute('fill', '#fffdf8'); s.style.stroke = fill; s.style.strokeWidth = '2.5'; }
      if (c.choice) {
        // Face au choix : diagonale, un symbole de chaque côté.
        svgEl('line', { class: 'choice-line', x1: w * 0.88, y1: h * 0.12, x2: w * 0.12, y2: h * 0.88, stroke: c.kind === 'die' ? fill : '#fff' }, g);
        c.choice.forEach((sym, i) => {
          const tv = svgEl('text', {
            class: 'token-choice', x: w * (i ? 0.7 : 0.3), y: h * (i ? 0.7 : 0.3), 'text-anchor': 'middle', 'dominant-baseline': 'central',
          }, g);
          tv.textContent = sym;
          tv.style.fontSize = `${Math.min(w, h) * 0.32}px`;
        });
        this.compEls.set(c.id, g);
        return;
      }
      const v = svgEl('text', {
        class: 'token-value card-value', x: w / 2, y: shape === 'meeple' ? h * 0.56 : h / 2, 'text-anchor': 'middle', 'dominant-baseline': 'central',
        'data-label': c.value === undefined ? '1' : '0',
      }, g);
      v.style.fontSize = `${Math.min(w, h) * (c.value !== undefined ? (shape === 'meeple' ? 0.26 : 0.45) : 0.28)}px`;
      v.style.fill = c.textColor ?? (c.kind === 'die' ? fill : '#fff');
    }
    this.compEls.set(c.id, g);
  }

  /** Carte détaillée : fond de carte puis chaque champ (rectangle coloré + texte, traduit dans applyLang). */
  private drawFields(front: SVGGElement, fields: CardField[], w: number, h: number, r: number) {
    svgEl('rect', { class: 'card-bg', width: w, height: h, rx: r }, front);
    // Les champs qui touchent un bord suivent l'arrondi de la carte.
    const clipId = `clip-${Math.random().toString(36).slice(2, 9)}`;
    const cp = svgEl('clipPath', { id: clipId }, front);
    svgEl('rect', { width: w, height: h, rx: r }, cp);
    const g = svgEl('g', { 'clip-path': `url(#${clipId})` }, front);
    for (const f of fields) {
      const x = f.x * w, y = f.y * h, fw = f.w * w, fh = f.h * h;
      if (f.fill) svgEl('rect', { class: 'field-bg', x, y, width: fw, height: fh, fill: f.fill }, g);
      const fieldArt = this.art(f.image);
      if (fieldArt) artImage(g, fieldArt, x, y, fw, fh);
      if (f.back) {
        // Dos de carte miniature, au ratio d'une carte, centré dans le champ.
        const [cw0, ch0] = this.sc.board.cardSize ?? [72, 100];
        const k = Math.min((fw * 0.9) / cw0, (fh * 0.9) / ch0);
        const bw = cw0 * k, bh = ch0 * k, bx = x + (fw - bw) / 2, by = y + (fh - bh) / 2;
        const bg = svgEl('g', { class: 'card-back' }, g);
        svgEl('rect', { class: 'card-bg', x: bx, y: by, width: bw, height: bh, rx: Math.max(1.5, bw * 0.1) }, bg);
        svgEl('rect', { x: bx + bw * 0.12, y: by + bh * 0.1, width: bw * 0.76, height: bh * 0.8, rx: 1, fill: 'url(#card-back-pat)', class: 'back-pattern' }, bg);
        const bt = svgEl('text', { class: 'back-text', x: bx + bw / 2, y: by + bh / 2, 'text-anchor': 'middle', 'dominant-baseline': 'central' }, bg);
        bt.textContent = typeof f.text === 'string' ? f.text : '';
        bt.style.fontSize = `${bw * 0.45}px`;
        continue;
      }
      if (f.text === undefined) continue;
      const anchor = f.align ?? 'middle';
      const tx = anchor === 'start' ? x + 2 : anchor === 'end' ? x + fw - 2 : x + fw / 2;
      const t = svgEl('text', {
        class: 'field-text', 'data-field': f.id, x: tx, y: y + fh / 2,
        'text-anchor': anchor, 'dominant-baseline': 'central',
      }, g);
      t.style.fontSize = `${(f.size ?? (f.h * 0.6)) * h}px`;
      if (f.color) t.style.fill = f.color;
      if (f.bold) t.style.fontWeight = '800';
    }
  }

  /** Met à jour les textes dépendant de la langue. */
  private applyLang(lang: Lang, zoneText: Record<string, Record<string, string>>) {
    const fb = this.sc.game.languages[0];
    for (const z of this.sc.zones) {
      const g = this.zoneEls.get(z.id)!;
      const lbl = g.querySelector<SVGTextElement>('.zone-label');
      const sec = g.querySelector('.zone-secret title');
      if (sec) sec.textContent = ui(lang, 'secret');
      if (lbl) {
        lbl.textContent = t(z.label, lang, fb);
        this.placeLabel(z, lbl, z.kind === 'group' ? this.views[z.id]?.scale ?? 1 : 1);
      }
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
      for (const f of c.fields ?? []) {
        const el = this.compEls.get(c.id)!.querySelector(`.field-text[data-field="${f.id}"]`);
        if (el) el.textContent = typeof f.text === 'string' ? f.text : t(f.text, lang, fb);
      }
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
    if (!side || !c || !p) return null;
    const [w, h] = componentSize(c, this.sc.board);
    const field = fieldPolygon(c, side, w, h);
    if (field) return { points: field.map((pt) => toBoard(pt, p, w, h)) };
    if (!c.design) return null;
    // Tuile à connecteurs : la partie d'un côté est son connecteur.
    if (c.design.links) return { points: linkPolygon(side, w, h, c.design.hub ? HUB_RADIUS : 0).map((pt) => toBoard(pt, p, w, h)) };
    return { points: quarterPolygon(side, w, h).map((pt) => toBoard(pt, p, w, h)) };
  }

  /** Contour de l'anneau de mise en valeur : forme du composant (hexagone, rectangle tourné) ou cible de plateau hexagonal. */
  ringOf(target: string, pos: Map<string, Pos>): Shape | null {
    const hex = hexTargetPolygon(this.sc, target) ?? trackTargetPolygon(this.sc, target);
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
    if (z) {
      const [x, y, w, h] = zoneRect(this.sc, z, this.views);
      return { x, y, w, h };
    }
    const c = this.comps.get(id);
    const p = pos.get(id);
    if (c && p) {
      const [w, h] = componentSize(c, this.sc.board);
      const s = p.scale ?? 1;
      return { x: p.x, y: p.y, w: w * s, h: h * s };
    }
    return null;
  }

  render(state: ResolvedStep, prev: ResolvedStep | null, step: Step, lang: Lang, animate: boolean, flows = false) {
    this.applyLang(lang, state.zoneText);
    const pos = layoutPositions(this.sc, state.placements, state.views);
    const oldViews = this.views;
    this.views = state.views;
    this.applyViews(animate, oldViews);
    for (const id of this.motion.keys()) this.setSpeed(id, state.motion[id] ?? 0, animate);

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
    const base = (target: string) => (parseHexTarget(target) || parseTrackTarget(target) ? '' : parseTarget(target)[0]);
    for (const h of step.highlight ?? []) focus.add(base(h.target));
    for (const a of step.arrows ?? []) { focus.add(base(a.from)); focus.add(base(a.to)); }
    for (const c of step.callouts ?? []) focus.add(base(c.target));
    // Une zone mise en valeur emporte les zones qu'elle contient (ligne d'habitat, groupe) et leurs composants.
    const inside = (a: number[], b: number[]) => a[0] >= b[0] && a[1] >= b[1] && a[0] + a[2] <= b[0] + b[2] && a[1] + a[3] <= b[1] + b[3];
    for (const id of [...focus]) {
      const f = this.zones.get(id);
      if (!f) continue;
      for (const z of this.sc.zones) {
        if (z.id === id || z.kind === 'group') continue;
        if (z.group === id || ((z.group ?? '') === (f.group ?? '') && inside(z.rect, f.rect))) focus.add(z.id);
      }
    }
    for (const [cid, pl] of Object.entries(state.placements)) if (focus.has(pl.zone)) focus.add(cid);
    // Plateau hexagonal : ce qui est posé sur une case (jeton, voleur) suit la mise en valeur de la case, et inversement.
    const byCell = new Map<string, string[]>();
    for (const [cid, pl] of Object.entries(state.placements)) {
      if (!pl.cell || this.zones.get(pl.zone)?.layout !== 'hex') continue;
      const k = `${pl.zone}@${pl.cell.join(',')}`;
      byCell.set(k, [...(byCell.get(k) ?? []), cid]);
    }
    for (const ids of byCell.values()) if (ids.some((id) => focus.has(id))) ids.forEach((id) => focus.add(id));
    // Ce qui est posé sur un composant mis en valeur (même zone, au-dessus, à l'intérieur) passe devant avec lui.
    for (const id of [...focus]) {
      const pl = state.placements[id], p = pos.get(id), c = this.comps.get(id);
      if (!pl || !p || !c) continue;
      const [w, h] = componentSize(c, this.sc.board);
      const s0 = p.scale ?? 1;
      for (const [oid, opl] of Object.entries(state.placements)) {
        const q = pos.get(oid), oc = this.comps.get(oid);
        if (oid === id || opl.zone !== pl.zone || !q || !oc || q.z <= p.z) continue;
        const [ow, oh] = componentSize(oc, this.sc.board);
        const s1 = q.scale ?? 1;
        if (q.x >= p.x && q.y >= p.y && q.x + ow * s1 <= p.x + w * s0 && q.y + oh * s1 <= p.y + h * s0) focus.add(oid);
      }
    }
    // Chaque composant mis en valeur reçoit un emplacement d'anneau juste sous lui.
    this.focusLayer.replaceChildren();
    const ringSlots = new Map<string, SVGGElement>();
    const tfOf = (c: Component, p: Pos) => {
      const [w, h] = componentSize(c, this.sc.board);
      const s = p.scale ?? 1;
      return `translate(${p.x + (w * s) / 2}px, ${p.y + (h * s) / 2}px) rotate(${p.rotate}deg) scale(${s}) translate(${-w / 2}px, ${-h / 2}px)`;
    };
    // Bascule de plateaux : d'abord les plateaux changent de place (composants compris), puis les pièces bougent.
    const twoPhase = animate && !!prev && JSON.stringify(prev.views) !== JSON.stringify(state.views);
    const midPos = twoPhase ? layoutPositions(this.sc, prev!.placements, state.views) : null;
    // Ordre : bascule des plateaux, puis caméra, puis pièces.
    const viewLead = twoPhase ? VIEW_MS + VIEW_HOLD_MS : 0;
    const camMs = this.frameStep(step, pos, animate, viewLead);
    const PH = viewLead + (camMs ? camMs + 120 : 0);
    let anyMove = false;
    // Séquence : chaque groupe de composants bouge après le précédent.
    const beatOf = new Map<string, number>();
    if (animate) (step.sequence ?? []).forEach((g, i) => g.forEach((id) => beatOf.set(id, i)));
    const beats = animate ? Math.max(0, (step.sequence?.length ?? 1) - 1) : 0;
    const beat = (id: string) => (beatOf.get(id) ?? 0) * BEAT_MS;
    const midTf = (id: string) => {
      const q = midPos?.get(id);
      return q ? tfOf(this.comps.get(id)!, q) : undefined;
    };

    for (const id of ids) {
      const el = this.compEls.get(id)!;
      const c = this.comps.get(id)!;
      const p = pos.get(id)!;
      const tf = tfOf(c, p);
      // Animation en cours (temps lancé par la voix avant la fin du précédent) : on repart de la position
      // affichée, au lieu de sauter à la destination précédente.
      const before = liveTransform(el) ?? this.shown.get(id);
      // Réordonne (les animations passent par WAAPI, insensibles au déplacement DOM).
      if (focus.has(id)) {
        ringSlots.set(id, svgEl('g', { class: 'ring-slot' }, this.focusLayer));
        this.focusLayer.appendChild(el);
      } else this.compsLayer.appendChild(el);
      el.style.display = '';
      el.dataset.face = state.placements[id].faceUp === false ? 'down' : 'up';
      el.dataset.relief = hasGround(this.sc, state.placements[id].zone);
      el.style.transform = tf;
      el.style.opacity = '';
      el.getAnimations().forEach((a) => a.cancel());
      const from = !before ? sourceTf(id) : undefined;
      const mid = before ? midTf(id) : undefined;
      if (animate && ((before && before !== tf) || mid || from || !before)) anyMove = true;
      if (animate && before && mid) {
        // Suit son plateau pendant la bascule, attend, puis fait son propre déplacement.
        const T = PH + MOVE_MS;
        el.animate([{ transform: before, easing: EASE }, { transform: mid, offset: VIEW_MS / T }, { transform: mid, offset: PH / T, easing: EASE }, { transform: tf }],
          { duration: T, delay: beat(id), fill: 'backwards' });
      } else if (animate && before && before !== tf) {
        // Sur une piste, la pièce suit les cases (passe par les coins) au lieu de couper au travers.
        const pz = prev?.placements[id], nz = state.placements[id];
        const tz = pz && pz.zone === nz.zone ? this.zones.get(nz.zone) : undefined;
        const way = tz?.layout === 'track' && !tz.group && pz!.value !== undefined && nz.value !== undefined
          ? trackWaypoints(tz, pz!.value!, nz.value!) : [];
        const [cw0, ch0] = componentSize(c, this.sc.board);
        const mids = way.map(([wx, wy]) => ({ transform: tfOf(c, { ...p, x: wx - (cw0 * (p.scale ?? 1)) / 2, y: wy - (ch0 * (p.scale ?? 1)) / 2 }) }));
        el.animate([{ transform: before }, ...mids, { transform: tf }],
          { duration: MOVE_MS * (1 + Math.min(1, way.length * 0.25)), easing: EASE, delay: PH + beat(id), fill: 'backwards' });
      } else if (from) {
        el.animate([{ transform: from }, { transform: tf }],
          { duration: MOVE_MS, easing: EASE, delay: PH + beat(id) + flowDelay(id), fill: 'backwards' });
      } else if (animate && !before) {
        el.animate([{ opacity: 0, transform: `${tf} scale(.9)` }, { opacity: 1, transform: tf }],
          { duration: 300, easing: 'ease-out', delay: PH + beat(id), fill: 'backwards' });
      }
      this.shown.set(id, tf);
    }

    for (const [id, el] of this.compEls) {
      if (pos.has(id) || !this.shown.has(id)) continue;
      const before = liveTransform(el) ?? this.shown.get(id)!;
      this.shown.delete(id);
      if (animate) anyMove = true;
      el.getAnimations().forEach((a) => a.cancel());
      const hide = () => {
        if (this.shown.has(id)) return;
        el.style.display = 'none'; el.style.opacity = '0';
        if (el.parentNode === this.leaveLayer) this.compsLayer.appendChild(el);
      };
      const to = sourceTf(id);
      const mid = midTf(id);
      if (to) {
        // Retour à la source : la carte rejoint sa pile, passe devant, puis s'efface dessus.
        this.leaveLayer.appendChild(el);
        const T = PH + MOVE_MS + 120;
        const frames: Keyframe[] = mid
          ? [{ transform: before, opacity: 1, easing: EASE }, { transform: mid, opacity: 1, offset: VIEW_MS / T },
            { transform: mid, opacity: 1, offset: PH / T, easing: EASE }, { transform: to, opacity: 1, offset: (PH + MOVE_MS) / T }, { transform: to, opacity: 0 }]
          : [{ transform: before, opacity: 1 }, { transform: to, opacity: 1, offset: 0.85 }, { transform: to, opacity: 0 }];
        el.animate(frames, mid
          ? { duration: T, easing: 'linear', delay: beat(id) + flowDelay(id), fill: 'backwards' }
          : { duration: MOVE_MS + 120, easing: EASE, delay: PH + beat(id) + flowDelay(id), fill: 'backwards' }).onfinish = hide;
      } else if (animate && mid) {
        el.animate([{ transform: before, opacity: 1, easing: EASE }, { transform: mid, opacity: 1, offset: VIEW_MS / (VIEW_MS + 250) }, { transform: mid, opacity: 0 }],
          { duration: VIEW_MS + 250, delay: beat(id), fill: 'backwards' }).onfinish = hide;
      } else if (animate) el.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 250, delay: PH + beat(id), fill: 'backwards' }).onfinish = hide;
      else hide();
    }

    this.svg.classList.toggle('has-focus', (step.highlight?.length ?? 0) > 0);
    for (const [id, el] of this.zoneEls) el.classList.toggle('is-focus', focus.has(id));
    for (const [id, el] of this.compEls) el.classList.toggle('is-focus', focus.has(id) || el.parentNode === this.leaveLayer);

    // Mises en valeur : après la caméra et les mouvements ; tout de suite si rien ne bouge (temps « au début
    // de la phrase » qui ne fait que désigner un objet).
    this.svg.style.setProperty('--overlay-delay', animate ? `${overlayDelayMs(PH, anyMove, beats + 1)}ms` : '0ms');
    this.ringLayer.replaceChildren();
    this.overlayIssues = renderOverlay(this.overlayLayer, step, lang, this.sc, (id) => this.bboxOf(id, pos), (id) => this.shapeOf(id, pos),
      (id) => this.ringOf(id, pos), (id) => ringSlots.get(id) ?? this.ringLayer);

  }

  /** Caméra de l'étape : zoom demandé (tous écrans), sinon cadrage auto sur écran étroit. Renvoie sa durée (0 si immobile). */
  private frameStep(step: Step, pos: Map<string, Pos>, animate: boolean, delay: number): number {
    // Caméra : sur écran étroit, on cadre la zone d'action pour rester lisible.
    const targets = [...(step.highlight ?? []).map((h) => h.target), ...(step.arrows ?? []).flatMap((a) => [a.from, a.to]),
      ...(step.callouts ?? []).map((c) => c.target)];
    const boxes = targets.map((id) => this.bboxOf(id, pos)).filter((b): b is BBox => !!b);
    // Zoom demandé par l'étape (tous écrans), sinon cadrage automatique sur écran étroit.
    const cam = (step.camera ?? []).map((id) => this.bboxOf(id, pos)).filter((b): b is BBox => !!b);
    if (cam.length) return this.frame(cam, animate, 3, 30, delay);
    return this.frame(this.svg.clientWidth < CAMERA_BELOW_PX && boxes.length ? boxes : null, animate, 2, 70, delay);
  }

  private views: Record<string, View> = {};

  // ---- Décors qui roulent (zone.backdrop + step.motion) : plans qui défilent, roues qui tournent, fumée.
  private movers = new Map<string, Moving>();
  private reliefMovers = new Map<string, Moving>();
  private motion = new Map<string, { layers: Animation[]; wheels: Animation[]; puffs: Animation[]; smoke: Moving['smoke']; speed: number; raf: number }>();
  private static still = typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;

  /** Animations en boucle, créées à l'arrêt (vitesse 0) ; render() règle leur vitesse. */
  private buildMotion() {
    for (const [id, mv] of this.movers) {
      const [bx, by, bw, bh] = this.zones.get(id)!.rect;
      // Les caisses posées dans le décor roulent avec lui.
      for (const [rid, rm] of this.reliefMovers) {
        const [x, y, w, h] = this.zones.get(rid)!.rect;
        if (x >= bx && y >= by && x + w <= bx + bw && y + h <= by + bh) { mv.wheels.push(...rm.wheels); mv.smoke.push(...rm.smoke); }
      }
      const loop = { iterations: Infinity, easing: 'linear' };
      const layers = mv.layers.map((l) => l.el.animate([{ transform: 'translateX(0px)' }, { transform: `translateX(${-l.width}px)` }],
        { ...loop, duration: (l.width / (TRACK_SPEED * l.factor)) * 1000 }));
      const wheels = mv.wheels.map((wh) => {
        wh.el.style.transformBox = 'fill-box';
        wh.el.style.transformOrigin = 'center';
        return wh.el.animate([{ transform: 'rotate(0deg)' }, { transform: 'rotate(360deg)' }], { ...loop, duration: ((2 * Math.PI * wh.r) / TRACK_SPEED) * 1000 });
      });
      const puffs: Animation[] = [];
      for (const sm of mv.smoke) sm.puffs.forEach((pf, k, all) => {
        const T = 2600;
        puffs.push(pf.animate([
          { transform: 'translate(0px, 0px) scale(.6)', opacity: 0.95 },
          { transform: 'translate(0px, -55px) scale(1.7)', opacity: 0.8, offset: 0.45 },
          { transform: 'translate(0px, -125px) scale(2.8)', opacity: 0 },
        ], { iterations: Infinity, duration: T, delay: -(k * T) / all.length, easing: 'linear' }));
      });
      for (const a of [...layers, ...wheels, ...puffs]) a.playbackRate = 0;
      this.motion.set(id, { layers, wheels, puffs, smoke: mv.smoke, speed: 0, raf: 0 });
      this.applySpeed(id, 0);
    }
  }

  /** Vitesse du décor : les plans, les roues et le rythme des bouffées suivent ; la fumée se couche vers l'arrière. */
  private applySpeed(id: string, v: number) {
    const m = this.motion.get(id)!;
    m.speed = v;
    for (const a of [...m.layers, ...m.wheels]) a.playbackRate = v;
    // Vitesse 0 = pause (le train roule toujours dans l'histoire) : la fumée se fige, encore couchée par la vitesse.
    for (const a of m.puffs) a.playbackRate = v > 0 ? 0.6 + 0.5 * v : 0;
    const tilt = Math.min(82, 50 + 13 * Math.max(1, v));
    for (const sm of m.smoke) sm.wrap.setAttribute('transform', `translate(${sm.x},${sm.y}) rotate(${-tilt})`);
  }

  /** Changement de vitesse progressif (environ 1,5 s), sauf sans animation. 0 met le décor en pause. */
  private setSpeed(id: string, target: number, animate: boolean) {
    const m = this.motion.get(id)!;
    if (BoardView.still) target = 0;
    cancelAnimationFrame(m.raf);
    if (!animate || m.speed === target) { this.applySpeed(id, target); return; }
    const from = m.speed, t0 = performance.now(), T = 1500;
    const tick = (now: number) => {
      const f = Math.min(1, (now - t0) / T), e = f * f * (3 - 2 * f);
      this.applySpeed(id, from + (target - from) * e);
      if (f < 1) m.raf = requestAnimationFrame(tick);
    };
    m.raf = requestAnimationFrame(tick);
  }
  /** Défauts de mise en scène vus au dernier rendu (bulle sans place libre…), lus par le script de captures. */
  overlayIssues: string[] = [];

  /** Étiquette de zone : à gauche avec une marge de 12, sauf si la marge restante à droite serait plus petite
   *  (zone étroite, texte long, autre langue) ou si `labelAlign: "middle"` : alors centrée. Groupe réduit par
   *  sa vue (s < 1) : titre juste au-dessus du cadre, à gauche, pour ne pas masquer son contenu. */
  private placeLabel(z: Zone, lbl: SVGTextElement, s: number) {
    const [x, y, w] = z.rect, m = 12;
    if (s < 1) {
      lbl.setAttribute('text-anchor', 'start');
      lbl.setAttribute('x', String(x + 4 / s));
      lbl.setAttribute('y', String(y - 4 / s));
      return;
    }
    let len = 0;
    try { len = lbl.getComputedTextLength(); } catch { /* pas encore affiché */ }
    // Zone secrète : le logo occupe le coin droit, l'étiquette se range à sa gauche.
    const icon = z.secret ? SECRET_SIZE + 10 : 0;
    const mid = z.labelAlign === 'middle' || (len > 0 && w - icon - m - len < m);
    lbl.setAttribute('text-anchor', mid ? 'middle' : 'start');
    lbl.setAttribute('x', String(mid ? x + (w - icon) / 2 : x + m));
    lbl.setAttribute('y', String(y + LABEL_BAND - 5));
  }
  private zoneTf = new Map<string, string>();

  /** Zones d'un groupe : déplacées et réduites selon la vue du groupe (animé). Le titre du groupe garde une taille lisible. */
  private applyViews(animate: boolean, oldViews: Record<string, View> = this.views) {
    this.cueLayer.getAnimations({ subtree: true }).forEach((a) => a.cancel());
    this.cueLayer.replaceChildren();
    const swaps: { from: number[]; to: number[]; g: SVGGElement; grows: boolean }[] = [];
    for (const z of this.sc.zones) {
      const g = this.zoneEls.get(z.id)!;
      const m = zoneMap(this.sc, z.id, this.views);
      const tf = m ? `translate(${m.x - m.gx * m.scale}px, ${m.y - m.gy * m.scale}px) scale(${m.scale})` : 'translate(0px, 0px) scale(1)';
      const before = liveTransform(g) ?? this.zoneTf.get(z.id) ?? 'translate(0px, 0px) scale(1)';
      g.getAnimations().forEach((a) => a.cancel());
      g.style.transform = tf;
      if (animate && before !== tf) {
        g.animate([{ transform: before }, { transform: tf }], { duration: VIEW_MS, easing: EASE });
        if (z.kind === 'group') {
          const s0 = oldViews[z.id]?.scale ?? 1, s1 = this.views[z.id]?.scale ?? 1;
          swaps.push({ from: zoneRect(this.sc, z, oldViews), to: zoneRect(this.sc, z, this.views), g, grows: s1 > s0 });
        }
      }
      this.zoneTf.set(z.id, tf);
      if (z.kind === 'group') {
        const lbl = g.querySelector<SVGTextElement>('.zone-label');
        const s = m?.scale ?? 1;
        if (lbl) {
          lbl.style.fontSize = `${13 / s}px`;
          this.placeLabel(z, lbl, s);
        }
        const bg = g.querySelector<SVGRectElement>('.zone-bg');
        if (bg) bg.style.strokeWidth = `${3 / s}px`;
      }
    }
    if (swaps.length) this.viewCues(swaps);
  }

  /** Bascule de plateaux : une flèche courbe de l'ancienne à la nouvelle place de chaque plateau (deux plateaux
   *  qui échangent leur place dessinent un ⇄), et le cadre du plateau qui s'agrandit s'allume à l'arrivée. */
  private viewCues(swaps: { from: number[]; to: number[]; g: SVGGElement; grows: boolean }[]) {
    const accent = getComputedStyle(this.svg).getPropertyValue('--accent').trim() || '#f4a62a';
    const life = VIEW_MS + VIEW_HOLD_MS + 500;
    for (const sw of swaps) {
      const [ax, ay] = [sw.from[0] + sw.from[2] / 2, sw.from[1] + sw.from[3] / 2];
      const [bx, by] = [sw.to[0] + sw.to[2] / 2, sw.to[1] + sw.to[3] / 2];
      const d = Math.hypot(bx - ax, by - ay);
      if (d < 20) continue;
      // Courbe à gauche du trajet : l'aller et le retour de deux plateaux échangés ne se superposent pas.
      const k = 0.22 * d;
      const cx = (ax + bx) / 2 + ((by - ay) / d) * k, cy = (ay + by) / 2 - ((bx - ax) / d) * k;
      const path = svgEl('path', {
        class: 'view-cue', d: `M${ax},${ay} Q${cx},${cy} ${bx},${by}`, pathLength: 1, 'marker-end': 'url(#arrowhead)',
      }, this.cueLayer);
      path.animate([{ strokeDashoffset: 1, opacity: 0 }, { strokeDashoffset: 1, opacity: 1, offset: 0.08 },
        { strokeDashoffset: 0, opacity: 1, offset: VIEW_MS / life }, { strokeDashoffset: 0, opacity: 1, offset: 0.85 }, { strokeDashoffset: 0, opacity: 0 }],
      { duration: life, easing: 'ease-in-out', fill: 'both' });
      const bg = sw.g.querySelector<SVGRectElement>('.zone-bg');
      if (sw.grows && bg) {
        bg.animate([{ stroke: accent, opacity: 1 }, { stroke: accent, opacity: 1, offset: 0.7 }, {}],
          { duration: VIEW_HOLD_MS + 1200, delay: VIEW_MS * 0.7, fill: 'backwards' });
      }
    }
  }

  private camera: [number, number, number, number] | null = null;
  private cameraAnim = 0;

  /** Ajuste le viewBox sur l'union des boîtes (au ratio du plateau), ou sur tout le plateau. */
  private frame(boxes: BBox[] | null, animate: boolean, maxZoom = 2, pad = 70, delay = 0): number {
    const { width: W, height: H } = this.sc.board;
    /** Boîte au ratio du plateau, zoom max ×maxZoom, tenue dans le plateau. */
    const fit = (x0: number, y0: number, x1: number, y1: number, mz: number): number[] => {
      let w = Math.max(x1 - x0, W / mz), h = Math.max(y1 - y0, H / mz);
      if (w / h > W / H) h = w * H / W; else w = h * W / H;
      if (w >= W) return [0, 0, W, H];
      const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
      return [Math.max(0, Math.min(W - w, cx - w / 2)), Math.max(0, Math.min(H - h, cy - h / 2)), Math.min(w, W), Math.min(h, H)];
    };
    const target = boxes
      ? fit(Math.min(...boxes.map((b) => b.x)) - pad, Math.min(...boxes.map((b) => b.y)) - pad,
        Math.max(...boxes.map((b) => b.x + b.w)) + pad, Math.max(...boxes.map((b) => b.y + b.h)) + pad, maxZoom)
      : [0, 0, W, H];
    // Caméra en mouvement (temps suivant lancé avant la fin) : on repart du cadrage affiché, sans saut.
    const shownBox = this.svg.getAttribute('viewBox')?.split(/[\s,]+/).map(Number);
    const from = shownBox?.length === 4 && shownBox.every(Number.isFinite) ? shownBox : this.camera ?? [0, 0, W, H];
    this.camera = target as [number, number, number, number];
    cancelAnimationFrame(this.cameraAnim);
    const set = (v: number[]) => this.svg.setAttribute('viewBox', v.map((n) => n.toFixed(1)).join(' '));
    if (!animate || from.every((f, i) => Math.abs(f - target[i]) < 1)) { set(target); return 0; }
    // D'un gros plan à un autre, loin : on recule d'abord pour montrer où l'on va, puis on avance.
    const area = (v: number[]) => v[2] * v[3];
    const u = fit(Math.min(from[0], target[0]), Math.min(from[1], target[1]),
      Math.max(from[0] + from[2], target[0] + target[2]), Math.max(from[1] + from[3], target[1] + target[3]), 1);
    const via = area(u) > 1.6 * Math.max(area(from), area(target)) ? u : null;
    const dur = via ? CAM_MS * 1.6 : CAM_MS;
    const ease = (k: number) => (k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2);
    const lerp = (a: number[], b: number[], k: number) => a.map((f, i) => f + (b[i] - f) * k);
    let t0 = performance.now() + delay, last = performance.now();
    const tick = (now: number) => {
      // En pause, la caméra s'arrête aussi.
      if (document.body.classList.contains('paused')) t0 += now - last;
      last = now;
      const k = Math.max(0, Math.min(1, (now - t0) / dur));
      if (!via) set(lerp(from, target, ease(k)));
      else set(k < 0.5 ? lerp(from, via, ease(2 * k)) : lerp(via, target, ease(2 * k - 1)));
      if (k < 1) this.cameraAnim = requestAnimationFrame(tick);
    };
    this.cameraAnim = requestAnimationFrame(tick);
    return dur;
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

/** Transformation affichée d'un élément en cours d'animation (null s'il est immobile). */
function liveTransform(el: Element): string | null {
  if (!el.getAnimations().some((a) => a.playState === 'running' || a.playState === 'paused')) return null;
  const tf = getComputedStyle(el).transform;
  return tf && tf !== 'none' ? tf : null;
}
