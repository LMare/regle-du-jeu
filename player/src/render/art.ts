// Visuels officiels (licence libre ou accord éditeur) : images posées par-dessus le dessin abstrait,
// qui reste dessous comme solution de repli (image absente, illisible, ou ?art=0).
import { svgEl } from './svg.ts';

/** Chemin d'image du scénario → URL chargée, ou null (pas d'image : dessin abstrait seul). */
export type Art = (path?: string | null) => string | null;
export const NO_ART: Art = () => null;

let seq = 0;

/** Image qui couvre le rectangle (x, y, w, h), découpée à la forme `clip` si elle est donnée (élément pas encore attaché). */
export function artImage(parent: Element, href: string, x: number, y: number, w: number, h: number, clip?: SVGElement): SVGImageElement {
  let target = parent;
  if (clip) {
    const id = `art-clip-${++seq}`;
    svgEl('clipPath', { id }, parent).appendChild(clip);
    target = svgEl('g', { 'clip-path': `url(#${id})` }, parent);
  }
  return svgEl('image', { class: 'art', href, x, y, width: w, height: h, preserveAspectRatio: 'xMidYMid slice' }, target);
}

/** Précharge les images du scénario (base : dossier du jeu) ; celles qui ne chargent pas sont ignorées (repli abstrait). */
export async function loadArt(base: string, paths: string[], timeoutMs = 8000): Promise<Art> {
  const ok = new Map<string, string>();
  await Promise.all(paths.map((p) => new Promise<void>((resolve) => {
    const url = base + p.split('/').map(encodeURIComponent).join('/');
    const img = new Image();
    const timer = setTimeout(() => { console.warn(`Image trop lente, ignorée : ${p}`); resolve(); }, timeoutMs);
    img.onload = () => { clearTimeout(timer); ok.set(p, url); resolve(); };
    img.onerror = () => { clearTimeout(timer); console.warn(`Image introuvable, dessin abstrait à la place : ${p}`); resolve(); };
    img.src = url;
  })));
  return (p) => (p ? ok.get(p) ?? null : null);
}
