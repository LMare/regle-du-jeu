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

`layout` peut forcer : `row`, `column`, `stack`, `fan` (éventail centré, idéal pour une main), `grid`, `free` (positions `x`,`y` relatives à la zone dans le placement).

Une zone `hidden: true` n'est pas dessinée (emplacement invisible, ex. « carte en l'air »).

### Composants

- `kind` : `card`, `tile` (rectangles) ; `token`, `pawn`, `marker` (rond par défaut) ; `die` (carré).
- `value` : gros texte central (numéro, symbole court). Sinon `label` traduit (petit texte).
- `badge` : info secondaire courte dans le bandeau de la carte (`🐮×5`, `+2`, `★`).
- `tone` : `neutral`, `info`, `success`, `warning`, `danger`, `accent` — colore le bandeau. `color` (hex) est prioritaire. Sinon couleur du `owner`.
- `shape` : `rect`, `circle`, `hex`, `diamond` (jetons).
- `back` : texte au dos (face cachée).
- Visuels abstraits uniquement : `image` reste `null`.

### Placement

`{ "zone": "row1", "index": 2, "faceUp": false, "rotate": 90, "x": 10, "y": 30 }` — seul `zone` est obligatoire. Sans `index`, l'ordre suit l'ordre de déclaration dans `components`. `faceUp: false` montre le dos.

### Mise en valeur (par étape)

- `highlight: [{ "target": "<zone|composant>", "style": "pulse|glow|outline" }]` — anneau doré ; **le reste du plateau est atténué** (les composants d'une zone mise en valeur restent nets).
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
