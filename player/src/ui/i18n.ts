// Textes de l'interface du lecteur (indépendants des jeux).
const UI = {
  fr: {
    chapters: 'Chapitres', prev: 'Étape précédente', next: 'Étape suivante', play: 'Lecture automatique',
    pause: 'Pause', listen: 'Recommencer l’étape', mute: 'Couper le son', unmute: 'Rétablir le son',
    speed: 'Vitesse de lecture', fullscreen: 'Plein écran (F)', exitFullscreen: 'Quitter le plein écran', hideSide: 'Masquer le texte et les étapes', showSide: 'Afficher le texte et les étapes', step: 'Étape', source: 'Source', sources: 'Sources',
    homeTitle: 'Apprendre à jouer, pas à pas', homeSub: 'Choisis un jeu : le plateau s’anime et une voix t’explique chaque étape.',
    players: 'joueurs', minutes: 'min', age: 'ans et +', noGames: 'Aucun jeu pour l’instant.',
    loadError: 'Impossible de charger ce jeu.', back: 'Retour à la liste', secret: 'Caché aux autres joueurs',
  },
  en: {
    chapters: 'Chapters', prev: 'Previous step', next: 'Next step', play: 'Autoplay',
    pause: 'Pause', listen: 'Restart this step', mute: 'Mute', unmute: 'Unmute',
    speed: 'Playback speed', fullscreen: 'Full screen (F)', exitFullscreen: 'Exit full screen', hideSide: 'Hide text and steps', showSide: 'Show text and steps', step: 'Step', source: 'Source', sources: 'Sources',
    homeTitle: 'Learn to play, step by step', homeSub: 'Pick a game: the board comes alive and a voice walks you through each step.',
    players: 'players', minutes: 'min', age: '+', noGames: 'No games yet.',
    loadError: 'Could not load this game.', back: 'Back to the list', secret: 'Hidden from other players',
  },
} as const;

export type UiKey = keyof typeof UI.fr;

export function ui(lang: string, key: UiKey): string {
  return (UI as Record<string, Record<UiKey, string>>)[lang]?.[key] ?? UI.en[key];
}

/** Applique data-i18n (texte) et data-i18n-title (title + aria-label) sous root. */
export function applyUi(root: ParentNode, lang: string) {
  root.querySelectorAll<HTMLElement>('[data-i18n]').forEach((e) => { e.textContent = ui(lang, e.dataset.i18n as UiKey); });
  root.querySelectorAll<HTMLElement>('[data-i18n-title]').forEach((e) => {
    const s = ui(lang, e.dataset.i18nTitle as UiKey);
    e.title = s;
    e.setAttribute('aria-label', s);
  });
}
