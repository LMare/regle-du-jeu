# Format du scénario (`scenario.json`)

Source de vérité : `schema/scenario.schema.json`. Exemple complet et minimal : `games/demo/scenario.json`. Le lecteur (`player/`) lit ce fichier tel quel.

## Principe : images clés

Chaque étape décrit **où se trouve chaque composant**. Le lecteur calcule l'état de chaque étape puis **anime** les composants qui changent de zone ou de rang. Tu n'écris pas d'animation, seulement des états.

- `state` : état **complet** (tout composant absent disparaît du plateau). Obligatoire à la 1re étape. Utile aussi au début d'un chapitre qui repart d'une situation nouvelle.
- `delta` : modifications par rapport à l'étape précédente. `"c12": { "zone": "row1" }` déplace ; `"c12": null` retire.
- Ni l'un ni l'autre : le plateau ne bouge pas (l'étape met juste quelque chose en valeur).

Un composant n'existe sur le plateau que s'il est placé. Déclare dans `components` uniquement ce que tu montres.

## Blocs

| Bloc | Rôle |
|---|---|
| `game` | Fiche : `slug` (= nom du dossier), `title`, `tagline` (but du jeu en une phrase), `languages: ["fr","en"]`, `players [min,max]`, `durationMin`, `age`, `publisher`, `designers`, `year`, `sources[]` |
| `terrains` | Facultatif : terrains des cartes dessinées (`id`, `label`, `color`, `pattern`, `fence`). Voir [Cartes dessinées](#cartes-dessinées-design) |
| `board` | Repère : `width`, `height` (défaut conseillé 1000×640), `cardSize` (défaut `[64,92]`), `tokenSize` (défaut 36) |
| `players` | Joueurs fictifs de l'exemple : `id` (`p1`…), `name`, `color` (hex). Leurs zones prennent leur couleur |
| `zones` | Emplacements : `id`, `kind`, `rect [x,y,w,h]`, `label`, `owner`, `layout`, `gap`, `hidden`, `text` (zones `info`) |
| `components` | Cartes, jetons… : `id`, `kind`, `value`, `badge`, `label`, `tone`/`color`, `owner`, `shape`, `size`, `back`, `image: null` |
| `chapters` | `goal`, `components`, `setup`, `turn`, `special`, `end` (dans cet ordre, ceux qui servent) |
| `steps` | Étapes, **contiguës par chapitre** |

### Zones

L'étiquette d'une zone est à gauche (marge de 12). Le lecteur la centre de lui-même quand la place restante à droite serait plus petite que cette marge (zone étroite, texte plus long dans l'autre langue). `labelAlign: "middle"` la centre toujours (colonne de jetons ou de cartes).

**Zone secrète (`secret: true`)** : le contenu est caché aux autres joueurs (main, cartes Destination, objectifs, couleur secrète). Le lecteur dessine un œil barré en haut à droite de la zone (info-bulle « Caché aux autres joueurs »). Voir « Informations cachées » plus bas.

`kind` → disposition par défaut :

| kind | layout par défaut | usage |
|---|---|---|
| `row`, `hand`, `slot`, `track` | `row` (gauche → droite, se resserre si plein) | rangées, mains, pistes |
| `pile`, `deck`, `discard` | `stack` (pile légèrement décalée) | pioches, défausses, pénalités |
| `area` | `grid` | réserve, plateau personnel |
| `info` | `free` | encart de texte (`text`, multi-ligne avec `\n`) : score, rappel de règle |
| `group` | — | **cadre** autour d'autres zones (le plateau complet d'un joueur, avec `owner` pour sa couleur). Dessiné dessous, ne contient aucun composant ; ses zones intérieures ne comptent pas comme chevauchement. Ciblable pour montrer « tout ce qui appartient à Alice ». |

**Groupes et plateaux de plusieurs joueurs.** Les zones d'un plateau de joueur déclarent `"group": "mat-p1"`. Mettre en valeur une zone met aussi en valeur les zones qu'elle contient et leurs composants : un groupe entier, ou une ligne (zone `hidden` qui entoure l'action et la rangée d'un habitat).
Pour montrer le jeu de chaque joueur sans manquer de place, donne aux plateaux des joueurs le **même rectangle d'origine**. Le plateau au second plan reçoit une vue par défaut réduite dans un coin, par exemple `"view": { "x": 690, "y": 578, "scale": 0.22 }`. Quand c'est au tour de Bruno, l'étape échange les plateaux, et le passage est animé :
`"views": { "mat-p1": { "x": 690, "y": 578, "scale": 0.22 }, "mat-p2": { "x": 8, "y": 8, "scale": 1 } }`. Pour revenir, on met `null`, qui rend la vue par défaut. Les vues persistent d'une étape à l'autre. Le titre d'un groupe réduit reste lisible, placé au-dessus de son cadre. Quand une étape bascule les plateaux, le lecteur joue d'abord la bascule (les pièces suivent leur plateau), puis les déplacements de l'étape : pas besoin d'une étape à part pour la bascule. Il la rend visible tout seul : une flèche courbe va de l'ancienne à la nouvelle place de chaque plateau (deux plateaux échangés dessinent un ⇄), le cadre du plateau qui s'agrandit s'allume, et les pièces n'attendent la fin de la bascule qu'après un court arrêt. **Annonce-la aussi dans la narration**, en début de phrase (« Passons au domaine de Chloé. »), et mets en valeur le plateau qui arrive : sinon on ne remarque pas qu'on regarde le domaine d'un autre joueur.
Un groupe peut aussi servir de **sous-découpage** : un plateau commun découpé en colonnes (une par manche), chacune en layout `free`, pour que tout reste aligné.

`layout` peut forcer : `row`, `column`, `stack`, `fan` (éventail centré, idéal pour une main), `grid`, `free` (positions `x`,`y` relatives à la zone dans le placement), `cells` (quadrillage : chaque placement donne sa case `cell: [col, ligne]`, cartes jointives ; voir plus bas).

Une zone `hidden: true` n'est pas dessinée (emplacement invisible, ex. « carte en l'air »).

**Places fixes (`"slots": true`)**, layouts `row`, `column`, `grid` : l'`index` de chaque composant est sa place (0, 1, 2…). Une pièce qui part laisse un trou, une pièce qui arrive prend une place libre, **les autres ne bougent pas**. C'est ce que fait un joueur à la table : il ne retasse pas les pièces. Utilise-le pour tout ce qui reçoit et perd des pièces une par une : marché, cases d'un plateau commun (maison de commerce, navires, rangée de cartes à prendre), réserve personnelle de marchandises. Garde l'index d'une pièce d'une étape à l'autre, et donne à celle qui arrive la première place libre. Le validateur signale deux pièces sur la même place, ou une pièce sans `index`. Sans `slots`, les pièces se tassent (bien pour une pile de pièces de monnaie où l'on prend toujours la dernière).

**Emplacements vides (`places`)**, avec `slots` : `"places": { "count": 4, "size": [30, 30] }` dessine en pointillé les `count` places de la zone, à la position exacte où une pièce de taille `size` s'y pose (`"shape": "circle"` pour des ronds). Utilise-le dès qu'une zone a une **capacité** que la règle compte : navire de 4 places, maison de commerce à 4 cases, rangée de cartes, cases d'un plateau. Le joueur voit ce qui reste de libre, comme sur le vrai plateau, et le validateur refuse une pièce posée au-delà de la capacité (`index` ≥ `count`). Donne à `size` la taille des pièces qui viennent s'y poser. Dans une rangée (`layout: "row"`), le bloc des `count` places est **centré** dans la zone, et chaque pièce est centrée sur sa place : une carte seule dans une zone à une place est au milieu.

**Relief (`relief`) et décor (`backdrop`)** : pour le matériel en volume (train en carton, bâtiments, boîte). Le reste du plateau reste à plat.
```json
"board": { "width": 1100, "height": 760, "relief": { "angle": 30 } },
{ "id": "train", "kind": "group", "rect": [10, 8, 1080, 262], "backdrop": { "scene": "desert", "horizon": 0.36, "rails": 258, "gauge": 19.2 } },
{ "id": "in-1", "kind": "area", "rect": [275, 144, 205, 84], "label": {"fr": "Wagon 2", "en": "Car 2"}, "layout": "free",
  "relief": { "depth": 24, "look": "wagon", "bridge": 40 } },
{ "id": "in-3", "kind": "area", "rect": [765, 144, 130, 84], "relief": { "depth": 24, "look": "locomotive", "nose": 150 } }
```
- `look: "box"` (défaut) : boîte fermée, le rectangle est la face avant, épaisseur `depth` en haut et à droite.
- `look: "wagon"` : caisse **ouverte**, vue en coupe. Le rectangle de la zone est l'intérieur (paroi du fond à planches et fenêtres, plancher, porte à chaque bout). Le toit est dessiné au-dessus du rectangle, le châssis et les roues à rayons dessous, et la passerelle (`bridge`, plate-forme, garde-corps, attelage) à droite jusqu'au wagon suivant. Pour un toit où l'on pose des pions, déclare une zone `hidden` juste au-dessus : les pions s'y tiennent debout sur le toit.
- `look: "locomotive"` : cabine ouverte (le rectangle, plus petite qu'un wagon), chaudière, dôme, cheminée, lanterne et chasse-pierres sur `nose` unités à droite, grandes roues motrices avec bielle. Couleur sombre par défaut.
- `color` remplace la couleur de la caisse.
- `backdrop` dessine un décor dans la zone (souvent un `group` autour du train) : ciel, soleil, nuages, reliefs, sol (`desert` ou `meadow`), et une voie ferrée à l'ordonnée `rails`, qui doit être le dessous des roues de devant : `y + h + 8 + 6 + 2 × 10 − 4` pour une caisse en `[x, y, w, h]`. `gauge` donne l'écartement de la voie en perspective : `0,8 × depth`, pour que les roues de l'autre côté (dessinées en retrait, quatre paires par wagon) tombent sur le rail du fond. Sous la voie, s'il reste de la place dans la zone (une quarantaine d'unités), le décor pose des cailloux, des buissons et des cactus (ou des fleurs au pré). Le soleil est en haut, à droite et au fond : les ombres partent vers la gauche et vers l'avant. Elles sont plus douces dans une caisse en relief. Pose les pions **au fond** d'un toit ou d'un plancher, pour que leur ombre reste dessus. Des cactus lointains dépassent au-dessus des toits.
- **Le décor roule (`motion`, par étape, persiste ensuite)** : `"motion": { "train": 1 }`. Le décor défile en cinq plans à des vitesses différentes (nuages, reliefs, lointain, voie, premier plan), les roues tournent, et la fumée de la locomotive se couche avec la vitesse (presque horizontale vers 2,5). Le changement de vitesse est progressif (1,5 s). `0`, le défaut, met le décor **en pause** : tout se fige, y compris la fumée, qui reste couchée (le train roule toujours dans l'histoire, l'image est juste arrêtée). Le premier plan reste clairsemé, parce que ce qui défile attire l'œil. L'animation est désactivée si le système demande de réduire les animations. Usage : faire rouler le train pendant la phase où il « avance » (Colt Express : l'Action), l'accélérer pour une règle de vitesse, l'arrêter en gare.
- Les pions et jetons posés dans une zone en relief ou dans un décor ont une ombre au sol. Le contour de mise en valeur suit le rectangle de la zone. Pour allumer « tout le wagon », ajoute une zone `group` cachée qui couvre le toit et la caisse.
- **Place à prévoir** : avec `depth` 24 à 30°, il faut 22 unités au-dessus de la caisse (toit), 21 + `bridge` à droite, 30 en dessous (plancher, châssis, roues), et `nose` + 20 à droite d'une locomotive, plus 0,72 × h au-dessus de sa chaudière pour la cheminée. Le validateur refuse un relief qui sort du plateau et signale celui qui passe sous une autre zone visible.

Exemple : `games/colt-express`.

### Composants

- `kind` : `card`, `tile` (rectangles) ; `token`, `pawn`, `marker` (rond par défaut) ; `die` (carré).
- `value` : gros texte central (numéro, symbole court). Sinon `label` traduit (petit texte).
- `badge` : info secondaire courte dans le bandeau de la carte (`🐮×5`, `+2`, `★`).
- `tone` : `neutral`, `info`, `success`, `warning`, `danger`, `accent` — colore le bandeau. `color` (hex) est prioritaire. Sinon couleur du `owner`.
- `shape` : `rect`, `circle`, `hex`, `diamond`, `house` (maison à toit pointu), `city` (bâtiment à clocher), `meeple` (bonhomme stylisé, comme un pion en bois de joueur : bandit, ouvrier ; `value` court sur le buste, ou rien), `wagon` (wagon vu de côté, liseré clair et roues, dans le sens de la longueur : pièce posée sur une case de route) pour les jetons et pions, `none` (pas de forme ni de contour : seulement le symbole de `value`, en grand). `none` convient aux pièces en volume qu'un jeton rond trahirait : œufs, figurines, cubes de bois (`{ "kind": "token", "shape": "none", "value": "🥚", "size": [20, 20] }`).
- `back` : texte au dos (face cachée).
- `design` : dessin de la carte découpée en parties (voir ci-dessous). Remplace bandeau, `value` et `badge`.
- `fields` : **carte détaillée** (voir ci-dessous). Remplace aussi bandeau, `value` et `badge`.
- `choice: ["🐛", "🌾"]` : jeton ou dé dont la face donne **le choix** entre deux symboles. Ils sont séparés par une diagonale. Dis dans la narration que c'est au choix.
- Visuels abstraits par défaut : `image` reste `null`, sauf visuels officiels autorisés (voir ci-dessous).

### Visuels officiels (`image`)

Seulement si la **licence** (ex. CC BY) ou un **accord éditeur** l'autorise, vérifié et noté dans `sources.md` (texte de la licence, page, lien). Sinon tout reste abstrait.

Une image se pose **par-dessus** le dessin abstrait, qui reste dessous et sert de repli : image absente, illisible, ou lecteur ouvert avec `?art=0`. Le scénario garde donc tout son dessin abstrait (`value`, `design`, `fields`), et les parties restent ciblables (`"<carte>:<champ>"`, connecteurs…).

```json
"game":  { "credits": { "fr": "Visuels : <jeu>, <auteurs> (<éditeur>). Licence CC BY 4.0.", "en": "…" } },
"board": { "image": "images/plateau.webp" },
"zones": [{ "id": "main", "image": "images/plateau-principal.webp" }],
"components": [
  { "id": "o-r1", "kind": "card", "image": "images/ordre-rotate.webp", "backImage": "images/dos.webp", "fields": [ … ] },
  { "id": "a-o1", "kind": "tile", "design": { "split": "none", "fill": { "terrain": "bois" },
      "hub": { "color": "#25a7a4", "icon": "👁️", "image": "images/oeil.webp" }, "links": ["n", "e", "w"] } },
  { "id": "r-o1", "kind": "tile", "design": { "split": "none", "fill": { "terrain": "ing-o", "image": "images/oeil.webp" } } }
]
```

- Où : `board.image` (fond du plateau), `zone.image` (fond de zone ; `imageRect: [x, y, l, h]` si l'image doit déborder de la zone, par exemple un plateau imprimé avec un portrait à gauche des cases, recalé pour que ses cases tombent sur celles d'un quadrillage `cells` ; une zone avec image ne dessine plus ses emplacements vides `grid`/`places`, l'image montre les siens : donne aux pièces la taille des empreintes imprimées, et au quadrillage leur espacement avec `gap`), `component.image` (toute la face, découpée à la forme : carte, tuile, hexagone, jeton ; sur un jeton elle remplace le symbole), `component.backImage` (dos des cartes et tuiles), `design.hub.image` (dans le disque central), `part.image` (une partie de `design` : `fill` ou un quart), `field.image` (le rectangle d'un champ, sous son texte).
- **Caler la mise en page sur les mesures** (`images/mesures.json`, écrit par l'agent `extracteur-visuels`) : taille des tuiles = empreinte imprimée ; `gap` du quadrillage = pas × échelle − tuile ; proportions des cartes = celles de leur image. Pour un plateau à empreintes, avec `k = TILE / size` (moyenne x, y), on fait tomber le centre de la grille imprimée sur celui du quadrillage :
  ```python
  k = TILE / (sum(m['size']) / 2)
  cx = <x du centre du quadrillage>   # bord gauche des cases + ((cols - 1) * (TILE + gap) + TILE) / 2
  ix = cx - (m['first_center'][0] + (cols - 1) / 2 * m['pitch'][0]) * k     # idem en y
  zone['imageRect'] = [round(ix), round(iy), round(m['image_size'][0] * k), round(m['image_size'][1] * k)]
  ```
  Lis les mesures dans le générateur plutôt que de les recopier : une image refaite se recale toute seule.
- **Image d'une partie plutôt que de toute la face** quand la face porte une information que le lecteur dessine et anime : sur une tuile à connecteurs, mets l'image dans `hub` (les connecteurs restent dessinés et tournent avec la tuile) ; une image entière les montrerait figés.
- Fichiers dans `games/<slug>/images/`, en **webp**, à la taille d'affichage (une tuile de 72 unités : ~150 px suffisent). Chemins relatifs au dossier du jeu.
- `game.credits` est **obligatoire** dès qu'une image est utilisée : le lecteur l'affiche sous le menu des chapitres.
- `game.artRights` dit d'où vient le droit : `"licence"` (licence libre vérifiée), `"accord"` (accord de l'éditeur, détaillé dans `sources.md`) ou `"test"` (test privé : `npm run build` ne copie pas `images/`, la vidéo les masque sauf `--test-art`).
- Le validateur signale un fichier manquant, un chemin qui sort du dossier du jeu, une image trop lourde et l'absence de crédits.

### Cartes détaillées (`fields`)

Quand la carte porte **plusieurs informations utiles au jeu** (coût, points, type de pouvoir, habitat, limite…), décris-la en champs plutôt qu'avec `value`/`badge` :

```json
"fields": [
  { "id": "cost",   "x": 0.3, "y": 0,    "w": 0.7, "h": 0.18, "fill": "#ece3cf", "text": "🐛+🍒", "size": 0.1 },
  { "id": "points", "x": 0,   "y": 0.19, "w": 0.3, "h": 0.16, "text": "4🪶", "bold": true },
  { "id": "power",  "x": 0,   "y": 0.68, "w": 1,   "h": 0.32, "fill": "#8b5a2b", "color": "#fff",
    "text": { "fr": "Activation", "en": "When activated" } }
]
```

- `x, y, w, h` en fractions de la carte ; `text` court (symboles) ou traduit ; `fill`, `color` (texte), `size` (fraction de la hauteur de la carte), `align`, `bold`, `back: true` (dos de carte miniature, `text` = symbole du dos).
- **Une carte s'illustre par son dos** (`back: true`), pas par un emoji 🃏 (qui évoque un joker) : cases « piocher N cartes », échanges, cartes glissées. Ces cases peuvent être des tuiles `fields`.
- Chaque champ est **ciblable** : `"<carte>:<id>"` (highlight, callout, flèche) entoure seulement cette zone de la carte.
- Garde la même grille pour toutes les cartes d'un type : le joueur apprend où regarder.
- Le texte d'un champ tient sur **une seule ligne** (pas de retour à la ligne) : pour un pouvoir sur deux lignes, fais deux champs (`effect`, `effect2`). Vérifie sur la capture qu'il ne déborde pas, dans les deux langues.
- Cercles, cases ou symboles répétés (places de colons, emplacements) : espace les champs pour qu'ils ne se touchent pas, et pose les pions au centre exact du champ (calcule la position depuis les fractions du champ).
- Les petites tuiles avec texte traduit (ex. places d'un classement « 1er : 4 ») peuvent aussi utiliser un seul champ plein.

**Présenter une carte de près** : place-la dans une zone `hidden` (layout `free`) qui recouvre le plateau avec `"scale": 3` ; le passage d'une échelle à l'autre est animé (zoom). Enchaîne ensuite une étape par notion en ciblant ses champs (`"b-merle:cost"`, `"b-merle:points"`…) avec une bulle qui dit à quoi sert l'information (jouer la carte, marquer, objectifs). Pour comparer des variantes (types de pouvoir), montre 2 ou 3 cartes côte à côte en `scale: 2`. Puis remets les cartes à leur place.

### Cartes dessinées (`design`)

À utiliser **dès que la règle dépend de ce qui est dessiné sur la carte** : côtés à raccorder, zones, symboles par partie (jeux de tuiles, de pose, de connexion). Une carte « valeur + badge » ne suffit pas pour ces jeux.

```json
"terrains": [
  { "id": "pre", "label": {"fr": "Pré", "en": "Meadow"}, "color": "#a3d16b", "pattern": "grass", "fence": true },
  { "id": "foret", "label": {"fr": "Forêt", "en": "Forest"}, "color": "#2f6b45", "pattern": "trees", "fence": false }
],
"components": [
  { "id": "a1", "kind": "tile", "image": null, "design": {
      "split": "diagonals",
      "quarters": {
        "n": { "terrain": "pre", "icon": "sheep", "color": "#d64545" },
        "e": { "terrain": "pre", "icon": "sheep", "color": "#d64545" },
        "s": { "terrain": "foret" },
        "w": { "terrain": "foret" }
      },
      "open": ["ne"]
  } },
  { "id": "wolf", "kind": "tile", "image": null, "design": { "split": "none", "fill": { "terrain": "foret", "icon": "🐺" } } }
]
```

- `split: "diagonals"` : 4 triangles `n`, `e`, `s`, `w` (un par côté). Les demi-diagonales `ne`, `se`, `sw`, `nw` les séparent. `open` liste celles qui **manquent** : les deux quarts forment une seule région (même terrain obligatoire).
- `split: "none"` : une seule partie (`fill`), `count` 1 à 4 symboles répartis.
- Partie : `terrain` (id de `terrains`), `icon` (`"sheep"` = mouton dessiné coloré par `color`, sinon emoji ou texte court), `color`, `mark`, `count`.
- `mark` (`spots`, `stripes`, `checks`, `zigzag`) : motif sur la toison. **Obligatoire en pratique dès que des couleurs distinguent des joueurs** : un motif par couleur, pour les personnes daltoniennes. Annonce la correspondance dans la narration du matériel.
- Séparations : entre deux terrains à `fence: true` (défaut), le lecteur dessine une **clôture** ; avec un terrain à `fence: false` (forêt…), une simple lisière ; entre deux quarts d'un même terrain sans clôture, rien.
- `pattern` : `grass`, `trees`, `houses`, `water`, `stones`, `none`.
- Cartes carrées conseillées (`board.cardSize: [100, 100]` pour un plateau de tuiles lisible).
- **Connecteurs** (tuiles à chemins : tuyaux, routes, circuits, ingrédients reliés) : `"links": ["n", "e"]` dessine une barre du centre au milieu de chacun de ces côtés, et `"hub": { "color": "#2bb3b1", "icon": "👁️" }` un disque central cerclé avec son symbole (`linkColor` change la couleur des barres). Les côtés sont ceux de la tuile non tournée : ils tournent avec `rotate`. La cible `"<tuile>:<côté>"` vise le **connecteur** de ce côté (et n'existe que s'il y en a un) ; pour montrer que deux tuiles sont reliées, mets en valeur les deux connecteurs qui se touchent (côté de la tuile non tournée : convertis le côté affiché avec la rotation).
  ```json
  { "id": "a-o1", "kind": "tile", "image": null,
    "design": { "split": "none", "fill": { "terrain": "bois" }, "hub": { "color": "#2bb3b1", "icon": "👁️" }, "links": ["n", "e", "w"] } }
  ```
  Le validateur ne contrôle pas les liaisons (un connecteur face à un bord nu est souvent un état normal du jeu) : c'est le travail du script de la partie.
- Si le jeu a besoin d'un découpage absent (bandes, grille 3×3…), **ne bricole pas** : signale-le, il faut étendre `player/src/render/design.ts`. Pour un plateau d'hexagones, utilise `layout: "hex"` (ci-dessous).

### Quadrillage (`layout: "cells"`)

Pour les jeux où l'on pose des tuiles côte à côte : zone `{ "kind": "area", "layout": "cells", "match": "parts" }`, placements `{ "zone": "table", "cell": [col, ligne] }` (origine en haut à gauche de la zone, cases de la taille des cartes, sans espace). `rotate` par quarts de tour est pris en compte.
- `match` : le validateur vérifie **à chaque étape** les règles de pose : toute nouvelle carte touche une carte déjà posée, et les côtés qui se touchent se raccordent. `edges` : même terrain. `parts` : même terrain **et même couleur** (pré rouge contre pré rouge). Choisis selon la règle exacte (« le dessin correspond » ⇒ `parts`).
- Une demi-diagonale ouverte entre deux couleurs différentes produit un avertissement.
- `cover: true` : carte posée **par-dessus** celle de la case (ex. chasseur sur loup). Dessinée penchée ; c'est elle qui compte pour les raccords.
- Une vitrine de matériel peut réutiliser le quadrillage : laisse une case vide entre deux cartes pour éviter les raccords.
- Taille : `w ≥ 20 + cols × cw`, `h ≥ 22 + 20 + lignes × ch`.
- **Cases vides** : `"grid": { "cols": 6, "rows": 3, "size": [72, 72] }` dessine en pointillé les cases du quadrillage (taille des cartes posées). Utile quand le plateau a plus de cases qu'on n'en occupe (grille de 6×3 dont un niveau n'utilise que 4 colonnes). Le validateur signale une carte hors des cases dessinées ou d'une autre taille.

### Plateau d'hexagones (`layout: "hex"`)

Pour les jeux à plateau d'hexagones où l'on pose des pièces **aux intersections** et **sur les côtés** (Catan…). Exemple complet : `games/catan/scenario.json`.

```json
{ "id": "island", "kind": "area", "layout": "hex", "rect": [15, 15, 475, 610],
  "hex": { "rows": [3, 4, 5, 4, 3], "radius": 52, "rules": ["distance", "connected"] } }
```

- `rows` : nombre de cases par rangée, de haut en bas. Hexagones **pointe en haut**, rangées centrées (`stagger: "center"`, défaut) ou décalées d'un demi-hexagone (`"odd"` / `"even"`, carte rectangulaire). `radius` : centre → coin (défaut : le plus grand qui tient).
- Placements (exactement un des trois) :
  - `"cell": [col, ligne]` : centré sur la case (`col` compte depuis le début de la rangée). `x`/`y` décalent depuis le centre (jeton numéroté, voleur : `"y": 22`).
  - `"vertex": [col, ligne, coin]` : intersection, coin `n`, `ne`, `se`, `s`, `sw`, `nw` de la case. Les cases voisines désignent la même intersection (`[1,0,"s"]` = `[1,1,"ne"]`).
  - `"edge": [col, ligne, côté]` : côté `ne`, `e`, `se`, `sw`, `w`, `nw`. Le composant est centré sur le côté et **tourné automatiquement** dans son sens (une route : `pawn` `rect` de `[34, 9]` ; une colonie : `pawn` `house` ; une ville : `pawn` `city`).
- Tuile hexagonale : `{ "kind": "tile", "shape": "hex", "size": [2×radius, 2×radius], "color": …, "value": "🌲" }`. Le symbole est dans le tiers haut, ce qui laisse le centre libre pour un jeton. Pour un chiffre sombre sur un jeton clair, utilise `textColor`.
- Cibles en plus des ids : `"<zone>@h<col>,<ligne>"` (case), `"<zone>@v<col>,<ligne>,<coin>"` (intersection, même vide : idéal pour montrer une règle de distance), `"<zone>@e<col>,<ligne>,<côté>"` (côté). Les anneaux suivent la forme : hexagone, route tournée, petit cercle d'intersection.
- Ce qui est posé sur une case (jeton, voleur) partage la mise en valeur de la tuile.
- `rules` (validateur, à chaque étape) : une seule pièce par intersection et par côté, toujours vérifié. `distance` : deux pièces d'intersection jamais voisines. `connected` : chaque pièce de côté d'un joueur (`owner`) est reliée à une de ses pièces d'intersection par ses pièces de côté, sans traverser la pièce d'un autre joueur ; chaque pièce d'intersection touche une de ses pièces de côté. La production, les cartes et les scores restent à vérifier par ton script (générateur `gen.py` ou script jetable).
- Ordre d'affichage : cases, puis côtés, puis intersections.

### Piste numérotée (`layout: "track"`)

Pour une **piste de score** (ou tout compteur à cases) : les marqueurs des joueurs avancent case par case.

```json
{ "id": "track", "kind": "track", "layout": "track", "rect": [8, 8, 800, 844], "label": { "fr": "Piste de score", "en": "Scoring track" },
  "track": { "from": 0, "to": 99, "path": "loop", "start": "sw", "every": 5 } }
```

- `path` : `loop` (défaut) fait le tour du bord de la zone, sens horaire depuis le coin `start` ; l'intérieur reste libre pour d'autres zones (la carte, le plateau), sans avertissement de chevauchement. `rows` : serpentin (`cols` facultatif). `row` : une ligne.
- `every` : numéro écrit toutes les N cases (défaut 5) ; la première case est toujours numérotée.
- Marqueur : `{ "zone": "track", "value": 42 }` (pion rond de la couleur du joueur, `size` ≈ 60 % de la case). Plusieurs marqueurs sur la même case se décalent. Une valeur au-delà de `to` refait le tour.
- Le marqueur **suit la piste** en passant par les coins. Mets le changement de score dans un **temps** (`beats`, `"end": true`) : il avance quand la voix annonce les points, contrairement à `zoneText` qui change au début de l'étape.
- Cible : `"<zone>@t<valeur>"` met en valeur une case (« Alice arrive à 10 »).
- Vérifie que les cases font au moins une dizaine d'unités (le validateur avertit en dessous).

### Placement

`{ "zone": "row1", "index": 2, "faceUp": false, "rotate": 90, "x": 10, "y": 30, "scale": 2 }` — seul `zone` est obligatoire. `scale` agrandit le composant (mise en page et débordements en tiennent compte). Sans `index`, l'ordre suit l'ordre de déclaration dans `components`. `faceUp: false` montre le dos.

**Cartes prises dans une réserve / rendues à la banque** : quand une pile de la réserve est représentée par une seule carte (`bank-wood`) et que chaque carte en main est un composant distinct qui apparaît et disparaît, mets `"source": "bank-wood"` sur ces cartes. Entre deux étapes voisines, une carte qui apparaît s'envole depuis sa source, et une carte qui disparaît y retourne, au lieu d'un simple fondu. La source doit rester visible aux deux étapes.

### Ordre des mouvements (`sequence`, par étape)

Quand une étape contient **plusieurs gestes successifs**, ne les fais pas bouger en même temps : l'œil ne sait pas quoi suivre. Liste-les dans l'ordre du jeu :

```json
"sequence": [["r-trader"], ["g-indigo-2"], ["coin-22", "coin-23"]]
```

Chaque groupe bouge (arrive, part, se déplace) après la fin du précédent : ici, Bruno prend le rôle, puis vend son indigo, puis reçoit l'argent. Les composants modifiés mais non listés bougent avec le premier groupe. Bulles, flèches et anneaux apparaissent après le dernier groupe. Un groupe contient ce qui se passe vraiment en même temps (les pièces d'un même paiement). Ordre type : **rôle ou carte jouée → geste du joueur → paiement ou gain → remise en place**, et joueur par joueur quand plusieurs joueurs agissent dans la même étape.

### Mise en valeur (par étape)

**Zoom (`camera`)** : `"camera": ["<zone>", "<composant>"]` cadre la caméra sur ces cibles pendant l'étape, sur tous les écrans (zoom ×3 au plus), pour regarder de près une partie du plateau. Le lecteur joue la caméra **avant** les déplacements de pièces (ordre : bascule des plateaux, caméra, pièces) ; d'un gros plan à un autre éloigné, il recule d'abord pour montrer où l'on va. Évite de changer de cadrage à chaque étape : un changement de caméra se remarque mieux quand il est rare et annoncé par la voix. Dans une étape à temps, la caméra ne doit viser que ce qui est déjà là au temps 0 : une pièce qui n'arrive qu'à la fin (ligne de score, carte posée) ferait recadrer quand elle apparaît, souvent après la voix. Vise la zone qui la recevra (le validateur le signale). Vérifie que les bulles restent dans le cadre zoomé. Les composants posés sur un composant mis en valeur (même zone, par-dessus) passent devant avec lui.

- `highlight: [{ "target": "<zone|composant>", "style": "pulse|glow|outline|danger" }]` — anneau doré ; **le reste du plateau est atténué** ; un composant mis en valeur passe au-dessus des anneaux des autres (les composants d'une zone mise en valeur restent nets). `danger` : rouge, pour ce qui est annulé ou menacé.
- **Parties de carte** : toute cible (`highlight`, `arrows`, `callouts`) peut viser un quart `"<carte>:<n|e|s|w>"` d'une carte à `design` (quart de la carte elle-même, rotation comprise). En `highlight`, la surface du triangle est teintée : un enclos, une route, une forêt qui s'étend sur plusieurs cartes se montre en listant ses quarts.
- `arrows: [{ "from": "...", "to": "...", "label": {fr,en}, "bend": 1, "labelOffset": [dx, dy] }]` — flèche animée (déplacement, comparaison). L'étiquette doit être très courte (`41 > 27`).
  - **Pars de la carte, pas de la zone.** Une flèche dont `from` est une zone part du bord de la zone, ou de son **centre** si la zone touche la cible : elle semble alors sortir d'une carte quelconque. Vise la carte concernée (`bank-ore` → `c-ore-11`, pas `bank` → `c-ore-11`).
  - **Montre un déplacement avant qu'il ait lieu.** Si les cartes changent de main pendant l'étape, celle d'où elles partent n'existe plus. Ajoute une étape juste avant : cartes encore à leur place d'origine, flèches depuis elles ; l'étape suivante fait le déplacement (animé), sans flèche.
  - **Échange** : deux flèches en sens opposés entre les deux cartes (`A → B` et `B → A`) dessinent un ovale ; `bend: 2.5` l'élargit.
  - `bend` : courbure (1 par défaut, `-1` côté opposé, `0` droite, `2` plus marquée). Utile quand deux flèches proches se gênent.
  - `labelOffset` : décale l'étiquette (en unités du plateau) quand elle cache le départ d'une flèche ou une carte.
  - Une flèche qui passe sur des cartes atténuées (hors mise en valeur) n'est pas gênante : elles sont à l'arrière-plan.
  - Vérifie chaque étape à flèches sur la capture : départ, arrivée, étiquette lisible.
- `callouts: [{ "target": "...", "text": {fr,en}, "position": "top|bottom|left|right", "offset": [dx, dy] }]` — bulle de 240 de large au plus, 1 phrase courte. `position` est le côté **préféré** : si la bulle y couvrirait sa cible, une pièce mise en valeur ou pointée, ou une autre bulle, le lecteur prend le premier autre côté libre (dans l'ordre haut, bas, droite, gauche). S'il n'y en a aucun, il garde le moins gênant, et `snapshot` le signale dans « Mise en scène à revoir » (à chaque temps, même sans `--beats`) : écarte les cibles, raccourcis le texte ou décale avec `offset`. Pour des cartes comparées côte à côte, mets toutes les bulles du même côté (même `position`), alignées, et espace les cartes d'au moins 240.
- `zoneText: { "<zoneInfo>": {fr,en} }` — met à jour un encart `info` (persiste aux étapes suivantes).

Règle d'or : **ce que dit la narration doit être visible** (mis en valeur, fléché ou annoté) sur la même étape.

**Espacer ce qui est mis en valeur** : chaque anneau déborde de 6 autour de son composant. Deux composants mis en valeur côte à côte doivent donc être écartés d'**au moins 30** (soit environ 18 entre les anneaux), sinon les contours dorés se collent et c'est peu lisible. Une rangée (`gap` 8 par défaut) convient aux cartes non mises en valeur, pas à une vitrine de pièces. Pour présenter quelques pièces sur une seule étape, pose-les dans une zone `hidden` en `layout: "free"` placée au même endroit, et répartis-les sur toute la largeur disponible. Vérifie l'espacement sur la capture.

### Narration & sources

- `narration` : `{ "fr": "...", "en": "..." }`, 1 à 3 phrases, < 320 caractères (voir writing-guide.md).
- `title` : facultatif, titre court de l'étape (sinon le menu affiche le début de la narration). Recommandé pour les étapes clés. **Jamais lu par la voix**, comme le titre de section : la narration doit se suffire à elle-même.
- Voix : à la première étape d'un chapitre, le lecteur et `npm run tts` lisent d'abord le titre du chapitre (« Tour de jeu. »), puis la narration (`spokenText` dans `player/src/scenario.ts`). Rien à écrire dans le scénario ; les temps (`beats`) sont décalés d'eux-mêmes.
- `sourceRefs` : `["s1#p3"]` — id de source + ancre libre (page, section). Exigé partout sauf chapitre `goal`.

### Menu à trois niveaux (`sections`)

Un chapitre long se découpe en **sections** (niveau 2 du menu), par rôle, action ou moment du tour. Les étapes deviennent le niveau 3 ; chaque niveau se déplie et se replie, et le menu ouvre de lui-même le chapitre et la section en cours.

```json
"chapters": [{ "id": "turn", "title": { "fr": "Tour de jeu", "en": "A round" },
  "sections": [{ "id": "trader", "title": { "fr": "Marchand", "en": "Trader" } }] }],
"steps": [{ "id": "turn-trader-bruno", "chapter": "turn", "section": "trader", "title": { "fr": "Bruno vend", "en": "Bruno sells" }, … }]
```

- Les étapes d'une section se suivent. Une étape sans `section` reste directement sous son chapitre (chapitres courts : `goal`, `setup`…).
- Dans une section, **chaque étape a un `title`** court qui la distingue des autres (« Bruno vend », « Fin de phase ») : le nom de la section n'a pas à y être répété.

### Temps synchronisés avec la voix (`beats`)

Quand la narration décrit **plusieurs gestes l'un après l'autre**, montre chaque geste au moment où la voix le dit. Le texte reste affiché d'un bloc ; l'étape est découpée en temps invisibles :

```json
"narration": { "fr": "Plus personne ne peut charger, la phase se termine. Alice garde son indigo et rend son maïs.", "en": "…" },
"highlight": [{ "target": "goods-p1" }],
"beats": [
  { "at": { "fr": "Alice garde son indigo", "en": "Alice keeps her indigo" },
    "delta": { "g-corn-3": null },
    "highlight": [{ "target": "goods-p1" }, { "target": "supply" }] }
]
```

- L'état de l'étape (`state` / `delta`) est le **temps 0**, montré dès le début de la lecture. Chaque temps ajoute son `delta` et son `zoneText` (le score change quand la voix annonce les points, pas au début de l'étape), et peut avoir sa `sequence`, sa `camera` et ses mises en valeur (qui remplacent alors celles du temps précédent ; un temps sans `delta` ne fait que déplacer la mise en valeur).
- `at` est le **début exact d'une phrase** de la narration, dans chaque langue. Le validateur le vérifie. Une phrase par geste : c'est ce qui permet de couper sans blanc.
- **`"end": true` pour un geste** : le temps se joue à la **fin** de la phrase `at` (la phrase annonce le geste, le geste conclut la phrase). C'est le réglage normal pour tout ce qui bouge, y compris sur la première phrase de l'étape. Sans `end`, le temps se joue au début de la phrase : réservé au déplacement d'une mise en valeur (« La maison de commerce contient déjà un maïs » → on entoure la maison). Deux temps ne peuvent pas tomber au même instant (fin d'une phrase = début de la suivante) : fusionne-les.
- L'état de l'étape (temps 0) ne contient que ce qui doit être vu **avant** la voix : le rôle pris, l'état de départ. Le reste bouge dans des temps, pour qu'on voie le plateau avant le geste (navires encore vides, maison encore pleine).
- Lecture : avec la voix, chaque temps part quand l'audio arrive à sa phrase (le script `tts` note ces instants dans le manifest) ; sans voix, les temps s'enchaînent seuls, à peu près une seconde d'écart ; capture et saut direct montrent l'état final. `snapshot --beats` capture aussi chaque temps. Le lecteur joue la caméra puis les pièces, et allume les mises en valeur **tout de suite** quand rien ne bouge (temps « au début de la phrase »), sinon à la fin des mouvements. Un temps lancé par la voix avant la fin du précédent reprend les pièces là où elles sont, sans saut. Avec l'audio, le validateur vérifie que chaque temps a fini de s'afficher (bascule de plateaux, caméra, séquence, mises en valeur) avant le temps suivant : sinon il avertit, et on allonge la phrase ou on allège ce temps.
- **Étape, temps ou `sequence` ?** Une étape = une idée, avec un titre au menu. Un temps = un geste montré quand la phrase le dit. `sequence` = l'ordre des pièces à l'intérieur d'un même geste (le rôle, puis la marchandise, puis l'argent).

## Informations cachées

Quand la règle cache des cartes aux autres joueurs, choisis **une convention et garde-la tout le tutoriel** :
- toute zone dont le contenu est secret a `secret: true` (œil barré), y compris quand le tutoriel montre ses cartes ;
- le joueur que suit l'étape (plateau au premier plan, dont la voix décrit les choix) a ses cartes secrètes **face visible**, pour qu'on comprenne ce qu'il décide ; les autres joueurs ont les leurs **face cachée** (`faceUp: false`) ;
- la voix le dit une fois, à la mise en place (« Chacun garde ses cartes secrètes. Ici, on regarde celles d'Alice. »), puis n'y revient pas ;
- une carte secrète n'est montrée chez un autre joueur que quand la règle la révèle (fin de partie, décompte) : retourne-la à ce moment-là, à l'écran comme dans la narration.

Jeu simple où tout montrer aide davantage (deux joueurs, peu de cartes) : tout face visible est possible, mais les zones restent `secret` et la voix dit, à la mise en place, qu'en vrai ces cartes sont cachées.

## Mises en scène selon le jeu

Ces recettes ne valent **que si le jeu s'y prête** : choisis celles qui servent la règle, ignore les autres.

| Si le jeu… | alors | exemples |
|---|---|---|
| a des **informations cachées** (mains, objectifs secrets) | zones `secret: true` ; une seule convention pour tout le tutoriel (voir ci-dessous) | demo, Les Aventuriers du Rail |
| a du **matériel en volume** qui compte pour la règle (étages, train, bâtiments) | zone `relief` (boîte en carton en perspective, ombre sous les pions) ; seulement sur ces zones | Colt Express |
| a un **plateau personnel** par joueur | zone `group` par joueur ; plateaux au même rectangle d'origine, celui qui ne joue pas réduit dans un coin (`view`), bascule par `views` | Wingspan |
| se joue **à tour de rôle** avec des effets entre joueurs | alterne les tours des joueurs (sauter des tours complets est permis si l'état reste cohérent : pièces, ressources, cartes restantes) | Wingspan, Catan |
| se joue **en simultané** | une étape pour la révélation commune, puis la résolution dans l'ordre de la règle | 6 qui prend |
| a des **cartes riches** (plusieurs informations utiles) | cartes `fields` ; une carte présentée de près (`scale`), une étape par notion, puis comparaison de variantes côte à côte | Wingspan |
| a des **cartes ou tuiles dont le dessin compte** | `design` + `cells` + `match` | La guerre des moutons |
| a des **tuiles à chemins** qu'on tourne, échange ou décale pour relier des connecteurs | `design` à `links` + `hub` dans un quadrillage `cells` (`grid` pour les cases vides) ; `rotate` cumulé pour que la tuile tourne dans le bon sens ; liaisons montrées en ciblant les connecteurs `"<tuile>:<côté>"` | Pepper&Carrot: The Potion Contest |
| a des **visuels officiels autorisés** (licence libre, accord éditeur) | `image` sur les composants (ou sur une partie : `hub`, `fill`, champ) par-dessus le dessin abstrait, `game.credits` ; le composant sans image garde son dessin | Pepper&Carrot: The Potion Contest |
| a un **plateau commun d'hexagones** | `layout: "hex"`, intersections et côtés | Catan |
| a une **réserve commune** dont les pièces vont et viennent | `source` sur les pièces, zone `discard` pour ce qui est défaussé | Catan, Wingspan |
| a un **décompte final à plusieurs sources** | carnet de score : une tuile `fields` (une ligne par source, une colonne par joueur) dans une zone `hidden` au-dessus du matériel commun ; les valeurs apparaissent ligne par ligne, en mettant en valeur la ligne (`"<carnet>:<ligne>"`) et l'endroit du plateau d'où viennent les points | Wingspan |
| a un score simple | une zone `info` suffit | 6 qui prend |
| a une **piste de score** sur le plateau | zone `layout: "track"` (boucle autour du plateau commun), un marqueur par joueur, points ajoutés dans un temps | Les Aventuriers du Rail |
| a **beaucoup de types de composants** à présenter (bâtiments, pouvoirs) | **catalogue plein plateau** : zone `hidden` `free` déclarée **en dernier** (elle passe devant), une tuile de fond opaque à la taille du plateau, des en-têtes en tuiles `fields` (les étiquettes de zones restent dessous), puis une tuile grand format par type avec son descriptif complet. On l'affiche le temps de quelques étapes (vue d'ensemble, puis une famille mise en valeur par étape) et on la retire ensuite | Puerto Rico |
| fait **choisir des rôles / actions** communs | une zone unique « rôles disponibles » ; le rôle pris va dans un emplacement du joueur (près de son domaine), avec le marqueur de premier joueur ; les bonus posés sur les rôles non choisis sont des pièces placées sur la carte | Puerto Rico |
| a des **phases avec remise en place** | une étape « Fin de phase : … » par phase concernée, puis « Fin du tour » et « Nouveau premier joueur » | Puerto Rico |

## Ids

`[a-z0-9-]`, uniques entre joueurs, zones et composants. Conventions : `p1`, `hand-p1`, `penalty-p2`, `row1`, `deck`, `c55` (carte de valeur 55), `t-red-1` (jeton), étapes `<chapitre>-<sujet>` (`setup-deal`, `turn-take-row`).

## Dimensionner les zones

Bande d'étiquette : 22 en haut de chaque zone qui a un `label`. Marges internes : 10. Espacement `gap` défaut 8.

- Carte 64×92 → zone horizontale d'une carte de haut : **h ≥ 22 + 92 + 16 = 130**.
- Largeur pour *n* cartes en `row` : **w ≥ 20 + n×64 + (n−1)×8** (6 cartes → 444). Au-delà, les cartes se chevauchent (acceptable pour une main, pas pour une rangée qu'on doit lire).
- Pile/pioche : ~130×130.
- Laisse ≥ 15 entre deux zones (le validateur signale chevauchements et débordements).
- Place les **mains des joueurs en bas**, la zone commune au centre/haut, les encarts `info` sur le côté.

## Lisibilité mobile

Sous ~640 px, le lecteur zoome (×2 max) sur l'union des cibles de l'étape (`highlight`, `arrows`, `callouts`). Pour que ça marche : garde des cibles **proches les unes des autres** ; évite de mettre en valeur à la fois le haut et le bas du plateau quand ce n'est pas nécessaire.
