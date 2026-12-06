# Storyboard — Wingspan

Généré par `games/wingspan/gen.py` (on modifie le script, jamais `scenario.json`). Ce fichier est le plan ; le script en est la version exacte (narrations FR/EN, temps, deltas).

## Partie d'exemple
- Joueurs : Alice (p1, rouge, plateau au premier plan), Bruno (p2, bleu, plateau réduit en bas à droite ; bascule animée quand c'est son tour). Partie à 2, manche 1 jouée en entier (8 tours chacun), puis saut à la fin de la manche 4.
- Composants montrés : 6 oiseaux nommés de la règle (Gobemoucheron, Merlebleu, Pélican, Paruline, Crécerelle, Tyran) + oiseaux anonymes « Oiseau d'exemple » ; 5 dés (mangeoire de départ : invertébré, graine, graine, fruit, invertébré/graine) ; réserve (5 nourritures + œufs) ; 4 tuiles Objectif (manche 1 : le plus d'oiseaux en forêt) ; 4 cartes Bonus anonymes ; jeton Premier joueur ; carnet de score.
- Déroulé (manche 1, Alice premier joueur) :
  - Mise en place : Alice garde Gobemoucheron, Merlebleu, Pélican + invertébré et fruit (5 éléments), 1 Bonus sur 2. Bruno garde 2 oiseaux + 3 nourritures.
  - T1 A joue le Gobemoucheron en forêt (invertébré, col. 1 = 0 œuf) · B joue un oiseau de marais (invertébré + poisson).
  - T2 A nourriture : forêt 1 oiseau → 1 dé (invertébré), puis le cube revient : Gobemoucheron marron +1 invertébré · B nourriture : dé au choix → graine.
  - T3 A pond : prairie vide → 2 œufs sur le Gobemoucheron (limite 3) · B pond 2 œufs sur son oiseau de marais (limite 2).
  - T4 A pioche au marais (vide → 1 carte) : le Tyran tritri au plateau Oiseaux ; fin de son tour : place remplie depuis la pioche · B pioche : marais 1 oiseau → 1 carte + échange (1 œuf défaussé → 1 carte de plus) = 2 cartes du dessus de la pioche.
  - T5 A joue le Tyran en forêt col. 2 : invertébré + 1 œuf du Gobemoucheron · B joue un oiseau de forêt (graine) → pouvoir rose du Tyran d'Alice : +1 invertébré.
  - T6 A joue le Merlebleu en prairie (invertébré + fruit, col. 1) ; pouvoir blanc inutilisé (pas d'autre oiseau de prairie en main).
  - T6 B nourriture : 1 dé, le fruit → il reste deux graines dans la mangeoire.
  - T7 A : tous les dés montrent la même face → relance des 5 ; forêt 2 oiseaux → 2 dés (poisson, graine) ; le cube revient : Tyran (rose, rien), Gobemoucheron (+1 invertébré). B pond 2 œufs sur son oiseau de forêt.
  - T8 A joue le Pélican (2 poissons) : 1 poisson + graine + invertébré (deux pour un) ; dernier cube. B dernier cube : nourriture, rongeur.
  - Fin de manche 1 : objectif « oiseaux en forêt » Alice 2 > Bruno 1 → Alice 1re (4), Bruno 2e (1) ; cubes repris (7 pour la manche 2) ; plateau Oiseaux défaussé et rempli ; jeton Premier joueur → Bruno.
  - Fin de manche 4 (état nouveau) : Alice 10 oiseaux, Bruno 8 ; égalité en tête manche 3 ; score final calculé par le script (oiseaux, Bonus, objectifs, œufs, nourriture stockée, cartes glissées).

## Plateau
Repère 1180×800.
- **Plateau d'Alice** (groupe `mat-p1`) [8,8,672,784] : ligne « Jouer un oiseau » (coût en œufs par colonne), puis forêt, prairie, marais (action à gauche, 6 cases à droite), cubes (8 places), nourriture (places fixes), jeton Premier joueur, main, cartes Bonus. Plateau de Bruno : même rectangle, vignette ×0,18 en bas à droite (850, 650).
- **Mangeoire** (groupe) [690,8,482,108] : mangeoire (5 places) + dés pris.
- **Cartes Oiseau** (groupe) [690,126,482,170] : plateau Oiseaux (3 places), pioche, défausse.
- **Réserve** (groupe) [690,306,482,148] : nourriture et œufs ; pioche et défausse Bonus.
- **Plateau Objectifs** (groupe) [690,464,482,176] : 4 colonnes (tuile + 1er/2e/3e).
- Carnet de score : zone cachée au-dessus de la mangeoire et des cartes (chapitre Fin).
- Vitrine : zone cachée sur le plateau d'Alice (cartes agrandies).

## Représentation des composants
| Type | Représentation (format) | Ce qui doit se voir |
|------|-------------------------|---------------------|
| Carte Oiseau | carte `fields` : habitat, coût, nom, points, nid, œufs max, illustration, envergure, pouvoir (couleur + texte) | chaque partie ciblable |
| Case d'habitat | tuile/marqueur couleur de l'habitat (« 1🎲 », « 2🥚 », « 1 + dos de carte ») + bandeau d'échange une case sur deux | gain qui grandit vers la droite |
| Coût en œufs | jeton violet « 0 🥚 »… au-dessus de chaque colonne | cube de « Jouer un oiseau » posé dessus |
| Dé | `die` brun à symbole, `choice` pour invertébré/graine | face au choix |
| Nourriture | jeton rond à symbole, `source` = jeton de la réserve | vient de / retourne à la réserve |
| Œuf | `shape: "none"` + 🥚 (pièce en volume, pas un jeton), réserve d'œufs séparée de la nourriture | vient de / retourne à la réserve |
| Cube Action | carré couleur du joueur, 8 places | 1 cube = 1 tour |
| Objectif | tuile + 3 tuiles de place « 1er : 4 » ; cube du joueur posé sur sa place | classement |
| Carnet de score | tuile `fields` une ligne par source | lignes remplies une à une |

## Étapes
Gestes calés en fin de phrase (`beats` `end`), mises en valeur en début de phrase. Bascule vers Bruno annoncée (« Passons au plateau de Bruno ») et plateau de Bruno mis en valeur.

### goal (2)
goal-aviary (ton plateau, celui de Bruno en vignette) · goal-win (le plateau se remplit : état de fin de partie, on montre les oiseaux posés, pas ceux de la main ; le chapitre Matériel repart de l'état après mise en place).

### components
- **Plateau Joueur** : components-mat (3 habitats + actions), components-slots (gain croissant, case libre la plus à gauche), components-trades (échanges), components-play-row (ligne Jouer un oiseau, coût en œufs).
- **Carte Oiseau** : card (nom), card-play (habitat + coût), card-points, card-eggs (nid + limite), card-wingspan, powers (3 couleurs côte à côte).
- **Matériel commun** : components-common (4 blocs encadrés), components-food (5 nourritures, dés, face au choix), components-goals (une tuile par manche, classement).

### setup (5)
setup-board (pioche → 3 cartes au plateau Oiseaux ; dés lancés ; tuiles Objectif) · setup-deal (chacun : cubes, 2 Bonus de la pioche Bonus, 5 oiseaux de la pioche, 5 nourritures de la réserve — en `sequence`) · setup-keep-choose (5 éléments, Alice garde 3 oiseaux + 2 nourritures) · setup-keep (défausses : oiseaux → défausse, nourriture → réserve, Bonus → défausse Bonus ; Bruno idem) · setup-first (jeton Premier joueur → Alice).

### turn
- **Un tour** : turn-round (manche = jusqu'à ce que tous les cubes soient posés), turn-actions (un cube = une action, 4 actions).
- **Jouer un oiseau** : A1 choisir (flèche vers la case) → A1 poser (cube sur le coût 0, invertébré à la réserve, carte) → B1 (bascule, oiseau de marais).
- **Gagner de la nourriture** : A2 (cube sur la case, dé sorti, jeton) → A2 pouvoir marron (cube revient sur le Gobemoucheron, +1) → A2 fin (cube sur l'action) → B2 (dé au choix).
- **Pondre des œufs** : A3 (2 œufs sur le Gobemoucheron) → B3.
- **Piocher des cartes** : A4 (Tyran pris au plateau Oiseaux) → Fin du tour (place remplie depuis la pioche) → B4 (échange : 1 œuf → 1 carte de plus, 2 cartes de la pioche).
- **Coût en œufs** : A5 choisir (Tyran, col. 2 = 1 œuf) → A5 payer.
- **Pouvoirs roses** : B5 (oiseau de forêt) → Alice gagne un invertébré.
- **Pouvoir de pose** : A6 Merlebleu, pouvoir blanc.

### special
- **La mangeoire** : B6 (fruit, reste deux graines) → même face, relance → A7 deux dés.
- **Oiseau par oiseau** : cube sur le Tyran (rose, rien) → sur le Gobemoucheron (+1) → sur l'action ; B7 pond.
- **Deux pour un** : A8 choisir le Pélican → payer 1 poisson + graine + invertébré ; dernier cube.
- **Stocker et glisser** : effets (Crécerelle, Pélican) → points.

### end
- **Fin de manche** : B8 dernier cube → objectif de la manche (cubes sur 1er/2e) → plateau Oiseaux défaussé et rempli → les cubes reviennent (7 en manche 2) → nouveau premier joueur.
- **Fin de partie** : après 4 manches (égalité en manche 3) → carnet : oiseaux → Bonus + objectifs → œufs, stocké, glissé → total et égalité.

## Besoins moteur
Fait : `shape: "none"` (symbole seul, sans forme) pour les œufs. Le reste est couvert par le format (plateaux personnels, cartes `fields`, places fixes, temps, vitrine).

## Vérification
`gen.py` rejoue la partie : habitats des oiseaux, 5 par habitat, coût en œufs par colonne, paiement exact de la nourriture (deux pour un), gains par case (dés, œufs, cartes, échange), limites d'œufs, pouvoirs marron de droite à gauche, dés de la mangeoire (relance seulement si même face), 8 cubes par manche, classement et égalité des objectifs, décompte final. Les nombres de la narration viennent du script.
