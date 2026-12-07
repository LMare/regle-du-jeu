// Durées des animations du plateau : partagées par le rendu (render/board.ts) et le validateur
// (scripts/validate.ts), qui vérifie qu'un temps a la place de jouer avant que la voix lance le suivant.

/** Durée d'un déplacement de pièce. */
export const MOVE_MS = 750;
/** Pause entre deux groupes d'une séquence (step.sequence) : le mouvement précédent est fini avant le suivant. */
export const BEAT_MS = MOVE_MS + 220;
/** Bascule de plateaux (vues de groupes), puis un temps d'arrêt avant que les pièces bougent. */
export const VIEW_MS = 1100;
export const VIEW_HOLD_MS = 350;
/** Mouvement de caméra ; les pièces attendent qu'il soit fini pour bouger. */
export const CAM_MS = 900;
/** Apparition des anneaux, flèches et bulles. */
export const OVERLAY_FADE_MS = 300;

/** Délai avant que les pièces bougent : bascule de plateaux, puis caméra. */
export function leadMs(views: boolean, camera: boolean): number {
  const viewLead = views ? VIEW_MS + VIEW_HOLD_MS : 0;
  return viewLead + (camera ? CAM_MS + 120 : 0);
}

/** Délai d'apparition des mises en valeur : après la caméra, et après les mouvements s'il y en a
 *  (pendant les derniers 30 % du dernier groupe de la séquence). Sans mouvement : tout de suite. */
export function overlayDelayMs(lead: number, moves: boolean, groups: number): number {
  return lead + (moves ? MOVE_MS * 0.7 + Math.max(0, groups - 1) * BEAT_MS : 0);
}

/** Durée totale d'un changement d'état, mises en valeur comprises. */
export function settleMs(views: boolean, camera: boolean, moves: boolean, groups: number): number {
  const lead = leadMs(views, camera);
  const pieces = moves ? MOVE_MS + Math.max(0, groups - 1) * BEAT_MS : 0;
  return Math.max(lead + pieces, overlayDelayMs(lead, moves, groups) + OVERLAY_FADE_MS);
}
