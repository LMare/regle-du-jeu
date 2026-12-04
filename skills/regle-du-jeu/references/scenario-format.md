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

`kind` → disposition par défaut :

| kind | layout par défaut | usage |
|---|---|---|
| `row`, `hand`, `slot`, `track` | `row` (gauche → droite, se resserre si plein) | rangées, mains, pistes |
| `pile`, `deck`, `discard` | `stack` (pile légèrement décalée) | pioches, défausses, pénalités |
| `area` | `grid` | réserve, plateau personnel |
| `info` | `free` | encart de texte (`text`, multi-ligne avec `\n`) : score, rappel de règle |

`layout` peut forcer : `row`, `column`, `stack`, `fan` (éventail centré, idéal pour une main), `grid`, `free` (positions `x`,`y` relatives à la zone dans le placement), `cells` (quadrillage : chaque placement donne sa case `cell: [col, ligne]`, cartes jointives ; voir plus bas).

Une zone `hidden: true` n'est pas dessinée (emplacement invisible, ex. « carte en l'air »).

### Composants

- `kind` : `card`, `tile` (rectangles) ; `token`, `pawn`, `marker` (rond par défaut) ; `die` (carré).
- `value` : gros texte central (numéro, symbole court). Sinon `label` traduit (petit texte).
- `badge` : info secondaire courte dans le bandeau de la carte (`🐮×5`, `+2`, `★`).
- `tone` : `neutral`, `info`, `success`, `warning`, `danger`, `accent` — colore le bandeau. `color` (hex) est prioritaire. Sinon couleur du `owner`.
- `shape` : `rect`, `circle`, `hex`, `diamond` (jetons).
- `back` : texte au dos (face cachée).
- `design` : dessin de la carte découpée en parties (voir ci-dessous). Remplace bandeau, `value` et `badge`.
- Visuels abstraits uniquement : `image` reste `null`.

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
- Si le jeu a besoin d'un découpage absent (bandes, hexagones, grille 3×3…), **ne bricole pas** : signale-le, il faut étendre `player/src/render/design.ts`.

### Quadrillage (`layout: "cells"`)

Pour les jeux où l'on pose des tuiles côte à côte : zone `{ "kind": "area", "layout": "cells", "match": "parts" }`, placements `{ "zone": "table", "cell": [col, ligne] }` (origine en haut à gauche de la zone, cases de la taille des cartes, sans espace). `rotate` par quarts de tour est pris en compte.
- `match` : le validateur vérifie **à chaque étape** les règles de pose : toute nouvelle carte touche une carte déjà posée, et les côtés qui se touchent se raccordent. `edges` : même terrain. `parts` : même terrain **et même couleur** (pré rouge contre pré rouge). Choisis selon la règle exacte (« le dessin correspond » ⇒ `parts`).
- Une demi-diagonale ouverte entre deux couleurs différentes produit un avertissement.
- `cover: true` : carte posée **par-dessus** celle de la case (ex. chasseur sur loup). Dessinée penchée ; c'est elle qui compte pour les raccords.
- Une vitrine de matériel peut réutiliser le quadrillage : laisse une case vide entre deux cartes pour éviter les raccords.
- Taille : `w ≥ 20 + cols × cw`, `h ≥ 22 + 20 + lignes × ch`.

### Placement

`{ "zone": "row1", "index": 2, "faceUp": false, "rotate": 90, "x": 10, "y": 30 }` — seul `zone` est obligatoire. Sans `index`, l'ordre suit l'ordre de déclaration dans `components`. `faceUp: false` montre le dos.

### Mise en valeur (par étape)

- `highlight: [{ "target": "<zone|composant>", "style": "pulse|glow|outline|danger" }]` — anneau doré ; **le reste du plateau est atténué** (les composants d'une zone mise en valeur restent nets). `danger` : rouge, pour ce qui est annulé ou menacé.
- **Parties de carte** : toute cible (`highlight`, `arrows`, `callouts`) peut viser un quart `"<carte>:<n|e|s|w>"` d'une carte à `design` (quart de la carte elle-même, rotation comprise). En `highlight`, la surface du triangle est teintée : un enclos, une route, une forêt qui s'étend sur plusieurs cartes se montre en listant ses quarts.
- `arrows: [{ "from": "...", "to": "...", "label": {fr,en} }]` — flèche animée (déplacement, comparaison). L'étiquette doit être très courte (`41 > 27`).
- `callouts: [{ "target": "...", "text": {fr,en}, "position": "top|bottom|left|right" }]` — bulle de 240 de large, 1 phrase courte.
- `zoneText: { "<zoneInfo>": {fr,en} }` — met à jour un encart `info` (persiste aux étapes suivantes).

Règle d'or : **ce que dit la narration doit être visible** (mis en valeur, fléché ou annoté) sur la même étape.

### Narration & sources

- `narration` : `{ "fr": "...", "en": "..." }`, 1 à 3 phrases, < 320 caractères (voir writing-guide.md).
- `title` : facultatif, titre court de l'étape (sinon le menu affiche le début de la narration). Recommandé pour les étapes clés.
- `sourceRefs` : `["s1#p3"]` — id de source + ancre libre (page, section). Exigé partout sauf chapitre `goal`.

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
