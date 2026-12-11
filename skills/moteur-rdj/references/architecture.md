# Architecture du lecteur

Vite + TypeScript, sans framework. Le lecteur charge `games/<slug>/scenario.json`, calcule l'état de chaque étape, dessine le plateau en SVG et anime le passage d'un état à l'autre (WAAPI).

## Carte du code

| Fichier | Rôle | Quand y toucher |
|---|---|---|
| `schema/scenario.schema.json` | **Source de vérité** du format (JSON Schema 2020-12, `$defs` : `placement`, `design`, `part`, `target`, `text`…). Validé par ajv. | Toute nouvelle propriété du format |
| `player/src/scenario.ts` | Types miroirs du schéma ; **logique pure, sans DOM** : `resolveSteps` (state/delta → placements, `zoneText`, `views`), `layoutPositions`/`layoutRaw` (un `case` par layout : `row`, `column`, `stack`, `fan`, `grid`, `cells`, `free`, `hex`), géométrie (`quarterPolygon`, `fieldPolygon`, `hexGeometry`, `hexTargetPolygon`, `componentOutline`), cibles (`parseTarget` pour `"<carte>:<partie>"`, `parseHexTarget` pour `"<zone>@h\|v\|e…"`), vues de groupes (`zoneMap`, `zoneRect`, `defaultViews`). | Types, nouveau layout, nouvelle géométrie ou nouvelle forme de cible. Partagé par le lecteur **et** le validateur |
| `player/src/render/board.ts` | `BoardView` : construction des zones (`buildZone`) et composants (`buildComponent`, `drawFields`), puis `render(state, prev, step…)` : focus et atténuation, couches (`zonesLayer`, `compsLayer`, `ringLayer`, `focusLayer`, `overlayLayer`, `leaveLayer`), bascule des vues de groupes, déplacements animés, retours à la `source`, caméra (`frameStep`/`frame` : `step.camera`, sinon cadrage auto sous 640 px ; recul puis avance entre deux gros plans éloignés ; s'arrête en pause). Ordre d'une étape : bascule des vues (`VIEW_MS`, flèches ⇄ de `viewCues`), caméra (`CAM_MS`), puis pièces (`MOVE_MS`, groupes de `sequence` espacés de `BEAT_MS`) : le délai `PH` décale tout ce qui suit. Ces durées viennent de `player/src/timing.ts` (partagé avec le validateur, qui vérifie avec les marques de l'audio qu'un temps a fini avant le suivant : `settleMs`). Les mises en valeur apparaissent après la caméra et les mouvements (`overlayDelayMs`), tout de suite si rien ne bouge. Une animation interrompue par le temps suivant reprend de la position affichée (`liveTransform`, `viewBox` courant pour la caméra). `shapeOf`/`ringOf`/`bboxOf` traduisent une cible en forme. Étiquettes de zone : `placeLabel` (centrée d'office si la place manque) ; zone `secret` : œil barré en haut à droite (`SECRET_SIZE`). | Apparence d'un composant, nouvelle animation, nouvelle cible à mettre en valeur |
| `player/src/render/design.ts` | Cartes dessinées (`design`) : motifs de terrain, découpage `diagonals`/`none`, clôtures et lisières, icônes, moutons, `mark`. | Nouveau découpage (`split`), nouveau motif, nouvelle icône dessinée |
| `player/src/render/highlight.ts` | `renderOverlay` : surfaces des parties, anneaux, flèches (`bend`, `labelOffset`), bulles (`callouts`, mesurées puis placées par `placeCallout` : côté préféré puis premier côté libre, sans couvrir cible, pièces allumées ni autres bulles). Renvoie les défauts (bulle sans place libre) : `BoardView.overlayIssues` → `window.__rdj.issues()` → listés par `scripts/snapshot.ts`. | Nouveau style de mise en valeur, flèches, bulles |
| `player/src/render/art.ts` | Visuels officiels : `loadArt` (préchargement, une image qui ne charge pas est ignorée), `artImage` (image découpée à une forme, par-dessus le dessin abstrait), `Art`/`NO_ART`. `scenarioImages` (dans `scenario.ts`) liste les images d'un scénario. | Nouvel endroit où poser une image |
| `player/src/render/scenery.ts` | Volumes et décors : `drawRelief` (`zone.relief` : boîte, wagon ouvert, locomotive ; roues des deux côtés, passerelle, chaudière, fumée) et `drawBackdrop` (`zone.backdrop` : ciel, soleil, plans qui défilent, voie en perspective, végétation). Ils renvoient ce qui s'anime (`Moving`) ; `BoardView.buildMotion`/`setSpeed` créent les boucles WAAPI et règlent leur vitesse d'après `step.motion` (0 = pause). Géométrie partagée avec le validateur : `RELIEF_DIM`, `RAIL_GAUGE`, `reliefOffset`, `reliefExtent`, `hasGround` (ombre `sun`/`soft`) dans `scenario.ts`. | Nouveau volume, nouveau décor, nouvel élément animé |
| `player/src/render/svg.ts` | `svgEl` (création d'éléments SVG). | Rarement |
| `player/src/main.ts` | Accueil (liste des jeux), lecteur, langue, liens `?game=&lang=#step=`, `&snap=1` (sans animation, pour les captures), `window.__rdj` (piloté par `snapshot.ts`). | Navigation, nouveau paramètre d'URL |
| `player/src/ui/` | `stepper.ts` (menu des chapitres, progression), `narration.ts` (texte, sources), `i18n.ts` (textes de l'interface). | UI hors plateau |
| `player/src/audio.ts` | `Narrator` : mp3 du manifest, sinon Web Speech si une voix de la langue existe ; `pause()`/`resume()` gardent la position, `rate` s’applique en direct au mp3 ; `preload()` charge le mp3 de l’étape suivante pendant la lecture ; `pauseAfter()` donne la pause d’origine entre deux étapes (manifest `pause`, audio lu d’un seul tenant), sinon `startLoop` (`main.ts`) attend 700 ms. Le texte dit vient de `spokenText` (`scenario.ts`) : titre du chapitre en tête de sa première étape, puis la narration ; `scripts/tts.ts` l'utilise aussi. | Lecture audio |
| `player/src/style.css` | Styles de la page et du plateau. | Apparence |
| `scripts/validate.ts` | Schéma (ajv), puis sémantique : ids, textes dans toutes les langues, zones dans le plateau, chevauchements, cibles existantes, chapitres contigus, débordements, raccords `cells`/`match`, règles `hex`. Importe la géométrie de `scenario.ts`. | Toute capacité qui peut être mal utilisée |
| `scripts/snapshot.ts` | Playwright : une capture PNG par étape (`--lang`, `--mobile`, `--steps`), erreurs de console. | Rarement |
| `scripts/tts.ts` | Audio incrémental (Piper par défaut) ; `--gemini` : jeu lu d’un seul tenant puis recoupé par étape (`scripts/align.py`, Whisper : `marks`, `pause`). | Hors périmètre du moteur |
| `vite.config.ts` | Sert `games/` en dev, génère `games/index.json`, copie `games/` dans `dist/` (sans `.md` ni `.snapshots`). | Rarement |

## Repères

- Plateau : repère logique `board.width × board.height` (1000×640 par défaut), l'unité de toute la géométrie. Bande d'étiquette des zones : `LABEL_BAND` = 22.
- Une **cible** est un id de zone ou de composant, une partie `"<carte>:<partie>"` (quart `n|e|s|w` d'un `design`, ou `id` d'un `field`), ou une cible de plateau hexagonal `"<zone>@h…|@v…|@e…"`, ou une case de piste `"<zone>@t<valeur>"` (`parseTrackTarget`, `trackTargetPolygon`). Toute nouvelle forme de cible doit être reconnue par : `parseTarget`/`parseHexTarget` (ou équivalent), `shapeOf`/`ringOf`/`bboxOf` dans `board.ts`, et le contrôle `targetExists` de `validate.ts`.
- Mise en valeur : les composants ciblés passent dans `focusLayer` avec leur anneau juste dessous ; le reste est atténué. Ce qui est posé sur une cible (même zone, au-dessus) la suit.
- Animation : `render` compare `prev` et `state`. Une capacité qui change la position ou la forme doit s'animer depuis l'état précédent sans étape supplémentaire.

## Chaîne d'une capacité

Exemple : un découpage de carte en bandes horizontales (`design.split: "bands"`).

1. **Schéma** : dans `$defs.design`, ajouter `"bands"` à l'enum de `split` et la propriété `bands: part[]` (avec `description`).
2. **Types** : `Design` dans `scenario.ts` (`split: 'diagonals' | 'none' | 'bands'`, `bands?: Part[]`). Géométrie pure : polygone d'une bande (comme `quarterPolygon`), et extension de `parseTarget` pour viser `"<carte>:b2"`.
3. **Rendu** : `drawDesign` dans `design.ts` (un cas `bands`, séparations entre bandes) ; `shapeOf`/`ringOf` dans `board.ts` pour la mise en valeur de `"<carte>:b2"`.
4. **Validation** : `split: "bands"` sans `bands` → erreur ; terrain inconnu → erreur ; cible `:bN` hors limites → erreur.
5. **Documentation** : section « Cartes dessinées » de `scenario-format.md`, avec un extrait JSON ; ligne dans le tableau « Mises en scène selon le jeu ».
6. **Vérification** : typecheck, validate de tous les jeux, captures de la démo et du jeu concerné (desktop et mobile), non-régression sur `la-guerre-des-moutons` (même module de rendu).

## Extensions précédentes (modèles)

`git show --stat <commit>` pour voir la chaîne complète d'une extension réelle :
- `c2f1418` (Wingspan) : cartes `fields`, zones `group` et vues (`view`/`views`), `scale`, carnet de score.
- `e7b7e09` (Catan) : `layout: "hex"`, intersections et côtés, règles `distance`/`connected`.
- `ce93707` (Catan) : `source` (allers-retours avec la banque), `textColor`, flèches (`bend`, `labelOffset`).
- `e4c0629` (La guerre des moutons) : cartes `design`, terrains, `cells` et `match`.
- (Puerto Rico) : `step.sequence` (mouvements d'une étape les uns après les autres, `beat` dans `render`) et `zone.slots` (places fixes en row/column/grid, dans `layoutRaw`) ; validation des deux. `zone.places` (emplacements vides dessinés par `buildZone`, positions calculées par `placeRects` qui réutilise `layoutRaw` avec des pièces fictives ; le validateur contrôle la capacité).
- (Puerto Rico) : `chapters[].sections` + `step.section` (menu à trois niveaux, `<details>` dans `stepper.ts`) et `step.beats` (temps : sous-états dans `resolveSteps`, `beatView`/`beatOffsets` dans `scenario.ts`, `playBeat`/`autoBeats` dans `main.ts`, rappel `onBeat` dans `Narrator.speak`, morceaux recollés et `marks` dans `tts.ts`, `--beats` dans `snapshot.ts`).
- (Les Aventuriers du Rail) : `layout: "track"` (piste numérotée : `trackGeometry`/`trackWaypoints`/`parseTrackTarget` dans `scenario.ts`, cases dessinées par `buildZone`, trajet le long de la piste dans `render`, cibles `@t<valeur>`, contrôles dans `validate.ts`) et `shape: "wagon"` (branche dans `buildComponent`).
- (Wingspan) : `shape: "none"` (symbole seul, sans forme ni contour, branche dans `buildComponent` de `board.ts`).
- (Pepper&Carrot: The Potion Contest) : visuels officiels `image` (composant, `backImage`, `hub.image`, `part.image`, `field.image`, `zone.image`, `board.image`) par-dessus le dessin abstrait, `game.credits` affiché sous les chapitres, `?art=0` ; `art.ts`, `scenarioImages`, contrôles de fichiers dans `validate.ts`.
- (Pepper&Carrot: The Potion Contest) : `design.links` / `hub` / `linkColor` (connecteurs du centre au milieu des bords, `linkPolygon` dans `scenario.ts`, `drawLinks` dans `design.ts`, cible `<tuile>:<côté>` = connecteur dans `shapeOf`) et `zone.grid` (cases vides d'un quadrillage `cells`, `gridRects`, dessinées par `buildZone`).
- (Colt Express) : `shape: "meeple"` (pion bonhomme, branche dans `buildComponent`).
- (Colt Express) : `zone.relief` (`look` box/wagon/locomotive, `bridge`, `nose`), `zone.backdrop` (`scene`, `horizon`, `rails`, `gauge`), `board.relief.angle`, `step.motion` (persistant comme `views`, résolu dans `resolveSteps`) ; dessin dans `scenery.ts`, animations dans `BoardView.buildMotion`, contrôles `reliefExtent` et clés de `motion` dans `validate.ts`, ombres des pions (`relief-shadow`, `data-relief`). `snapshot --scale` pour regarder un dessin en haute définition.
