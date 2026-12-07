# Storyboard — Pepper&Carrot: The Potion Contest

## Partie d'exemple
- Niveau 1 (4 ingrédients, grille de 4×3, sans ordres personnels), 2 joueuses : Alice (p1, rouge) et Bruno (p2, bleu). Un chapitre « Cas particuliers » repart d'une situation de niveau 2 pour les ordres personnels.
- Ingrédients du niveau 1 : Champignons (rouge, coude), Fiole de cristaux (magenta, coude), Potion verte (vert, coude), Œil (turquoise, T). Corne d'ogre (bleu, T) et Ailes de vampire nain (jaune-vert, T) n'apparaissent qu'au catalogue et au niveau 2 (Corne seulement).
- Recettes (tirées au hasard à la mise en place, 3 tuiles de chaque ingrédient) :
  1. Champignons · Fiole · Œil · Potion
  2. Œil · Potion · Champignons · Fiole
  3. Fiole · Œil · Potion · Champignons
- File des ordres au tour 1 : ordre du tour = Pivoter ; ensuite Échanger, puis Pousser. Chaque Entretien pioche une carte.
- Déroulé (grilles calculées par `gen.py`, chaque coup a un rôle dans la recette finale) :
  - Tour 1 (Pivoter) : Alice et Bruno font chacun pivoter une tuile. Personne ne réalise de recette.
  - Tour 2 (Échanger) : Alice échange deux tuiles ; Bruno aussi, et réalise la recette 2 → jeton 2.
  - Tour 3 (Pousser) : Alice pousse une rangée (la tuile qui sort revient de l'autre côté) et réalise la recette 1, lue à l'envers → jeton 1. Bruno passe.
  - Fin : quelques tours plus tard, Alice a les jetons 1 et 3, Bruno le 2 et le 1 ; ordre du tour Pivoter : Alice pivote une tuile, réalise la recette 2 → 3 jetons, elle gagne seule.
- `gen.py` cherche les grilles de départ telles qu'aucune recette n'existe avant le coup prévu, que chaque coup montré touche une tuile du chemin final, et vérifie chaque chemin (ordre, sens, aucune fausse connexion).

## Plateau (1050×680)
```
+-- Plateau principal (15,15) -------+  +-- Plateau d'Alice (395,15) ----------------------------+
| Recette 1  [48][48][48][48]        |  | grille 6×3, tuiles 72 (4 colonnes utilisées au niv. 1) | Jetons | Ordres perso (niv. 2)
| Recette 2  ...                     |  +--------------------------------------------------------+
| Recette 3  ...                     |  +-- Plateau de Bruno (395,345) -------------------------+
+-- Ordres (15,360) -----------------+  | idem                                                   |
| [suiv.2][suiv.1][DU TOUR]  Jetons  |  +--------------------------------------------------------+
| Pioche  Défausse            recette|
+------------------------------------+
```
- Groupes : « Plateau principal » (3 rangées-recettes, `row` à places fixes), « Ordres » (file de 3 places, pioche, défausse, réserve des jetons recette), un groupe par joueuse (grille `cells` 6×3, jetons gagnés, ordres personnels).
- Vitrine plein plateau (zone `hidden` `free`, déclarée en dernier, fond opaque) pour le chapitre `components` et les exemples de liaison (`special`).
- Zone cachée hors grille, à côté de chaque bout de rangée, pour l'animation de Pousser : la tuile sort (temps 1) puis entre de l'autre côté (temps 2).

## Représentation des composants
| Type | Représentation | Ce qui doit se voir |
|---|---|---|
| Tuile ingrédient (joueur) | **besoin moteur** : `design` à connecteurs — fond bois, disque coloré + symbole au centre, barres jusqu'au milieu des bords listés (`links`) ; `rotate` par quarts de tour | ingrédient, forme coude/T, orientation ; chaque connecteur ciblable (`t-a3:n`) |
| Tuile recette | `design` `split: none`, fond plein de la couleur + même symbole | quel ingrédient, sans connecteur |
| Carte ordre | carte `fields` : grande icône (⟳ / ⇄ / ⇉), nom, couleur du parchemin (vert anis / jaune / lavande) | type d'ordre |
| Ordre personnel | même carte en petit, liseré de la joueuse ; face cachée = utilisé | |
| Jeton recette | `token` rond, chiffre 1/2/3, couleur de la joueuse | rangée réalisée |
| Dos des tuiles | `back` aux couleurs de la joueuse (non vu sur le vrai matériel : convention) | |

Symboles : 🍄 Champignons, ⚗️ Fiole de cristaux, 🧪 Potion verte, 👁️ Œil, 📯 Corne d'ogre, 🦇 Ailes de vampire nain (couleur + symbole : lisible pour les daltoniens).

## Étapes (≈ 42)
### goal (2)
| id | Bouge | Mis en valeur | Narration (FR) | Règle |
|---|---|---|---|---|
| goal-contest | — | plateau principal, grille d'Alice | « Tu es une jeune sorcière au concours de potions de Komona. Sur ton plateau, tu réorganises tes ingrédients pour reproduire les trois recettes du plateau principal. » | s1 p.1-2 |
| goal-win | — | jetons, ordre du tour | « Tout le monde joue en même temps, avec le même ordre. La première à réaliser ses trois recettes gagne le concours. » | s1 p.5, p.9 |

### components (7)
| id | Bouge | Mis en valeur | Narration (FR) |
|---|---|---|---|
| comp-mainboard | — | 3 rangées | Le plateau principal montre trois recettes, une par rangée, numérotées de un à trois. Une recette se lit d'un bout à l'autre de sa rangée. |
| comp-ingredients | vitrine : 4 paires tuile recette / tuile joueur | chaque paire | Chaque ingrédient a sa couleur et son dessin. Sur le plateau principal, la tuile recette dit seulement quel ingrédient il faut. |
| comp-connectors | vitrine | connecteurs (parties), coude vs T | Tes tuiles ingrédient ont des connecteurs. Champignons, fiole et potion en ont deux, en coude. L'œil en a trois, en T. |
| comp-link | vitrine : paires reliées / non reliées | parties `:e`/`:w` | Deux tuiles voisines sont reliées quand leurs connecteurs se touchent, un de chaque côté du bord. Un seul connecteur ne suffit pas, et jamais en diagonale. |
| comp-orders | vitrine : 3 cartes | chaque carte, bulles | Pivoter, Échanger, Pousser (une phrase et un temps par carte). |
| comp-queue | — | file, pioche, défausse | Sous le plateau, la carte de droite est l'ordre du tour ; les deux autres annoncent les tours suivants. |
| comp-mats | — | grilles, jetons | Chaque joueuse a son plateau personnel, une grille de six colonnes sur trois rangées, et ses jetons de recette numérotés un, deux, trois. |

### setup (5)
| id | Temps → bouge | Narration (FR) |
|---|---|---|
| setup-level | — (bulle niveau 1) | Choisis un niveau. Au niveau 1, on retire la corne d'ogre et les ailes de vampire nain, il reste quatre ingrédients. |
| setup-orders | cartes → file (3) puis pioche | On mélange les treize ordres. On en retourne trois sous le plateau, le reste forme la pioche. |
| setup-neighbor | tuiles face cachée de Bruno → grille de Bruno, puis celles d'Alice → grille d'Alice | Tu mélanges face cachée les tuiles de ta voisine de droite et tu les poses sur sa grille, quatre colonnes sur trois rangées. Personne ne choisit sa grille de départ. |
| setup-recipes | tuiles recette face cachée → 3 rangées | Une joueuse fait de même avec les tuiles recette, quatre par rangée. |
| setup-reveal | retournement de gauche à droite, sur place | Chacune retourne ses tuiles sur place, de gauche à droite, sans les tourner. Puis on retourne les recettes. |

### turn — section « Un tour » (1)
| turn-phases | — | Un tour a trois phases. D'abord l'ordre, puis la vérification des recettes, enfin l'entretien de la file d'ordres. |

### turn — section « Tour 1 : Pivoter » (5)
| id (titre) | Temps → bouge | Mis en valeur | Narration |
|---|---|---|---|
| t1-order (L'ordre du tour) | — | carte de droite + les deux suivantes | L'ordre du tour est Pivoter. Chacune l'applique une fois sur son propre plateau, ou passe. Les deux cartes suivantes aident à prévoir. |
| t1-alice (Alice pivote) | « …elle fait pivoter… » end → rotation | tuile, connecteurs | Alice veut relier … ; elle fait pivoter la tuile … d'un quart de tour. |
| t1-bruno (Bruno pivote) | idem | | En même temps, Bruno pivote … |
| t1-verif (Vérification) | — | 3 recettes, grilles | Vérification. Aucune recette n'est réalisée. |
| t1-maint (Entretien) | ordre → défausse ; file glisse ; pioche → place libre (sequence) | file, défausse, pioche | Entretien. L'ordre du tour part à la défausse. Les deux autres avancent d'une place. On retourne la première carte de la pioche. |

### turn — section « Tour 2 : Échanger » (5)
| t2-alice | échange (2 tuiles se croisent, sans tourner) |
| t2-bruno | échange |
| t2-verif (Bruno réalise la recette 2) | temps : rangée 2 → chemin chez Bruno (tuiles + connecteurs) → jeton 2 vers Bruno |
| t2-path (Un chemin relié) | rappel : dans l'ordre, chaque tuile reliée à la suivante, le chemin peut tourner |
| t2-maint | entretien |

### turn — section « Tour 3 : Pousser » (5)
| t3-alice | Pousser une rangée : temps 1 les tuiles glissent et celle du bout sort ; temps 2 elle revient de l'autre côté |
| t3-bruno (Bruno passe) | Bruno ne veut pas défaire son plateau, il passe |
| t3-verif (Alice réalise la recette 1) | chemin lu à l'envers → jeton 1 |
| t3-maint | entretien |

### special (≈ 8)
- Section « Relier » : special-reverse (une recette se lit dans les deux sens), special-false (fausse connexion : exemple en vitrine, un T qui relie deux tuiles non consécutives du chemin → pas de recette), special-kept (une recette réalisée reste acquise, on peut ensuite déplacer ses tuiles ; plusieurs recettes au même tour possibles).
- Section « Pioche vide » : special-reshuffle (nouvelle situation : pioche vide pendant l'entretien → défausse mélangée → nouvelle pioche → on pioche).
- Section « Niveaux 2 et 3 » (nouvelle situation de niveau 2) : special-level2 (corne d'ogre ajoutée, grille 5×3, recettes de 4, 5 et 6), special-level3 (ailes, 6×3, recettes de 5, 6 et 7), special-personal (3 ordres personnels par joueuse), special-personal-play (ordre du tour Pivoter ; Alice joue son Pousser personnel à la place, puis le retourne face cachée ; Bruno pivote).

### end (5)
| end-later | nouvelle situation : quelques tours plus tard (jetons 1-3 chez Alice, 2-1 chez Bruno), ordre du tour Pivoter |
| end-win | Alice pivote, réalise la recette 2 → troisième jeton, elle gagne |
| end-tie | égalité : moins d'ordres personnels utilisés, puis recette de départage de cinq ingrédients, sinon victoire partagée |
| end-solo | solo : trois recettes avant que la pioche s'épuise pour la deuxième fois ; variantes plus dures |
| end-handicap | handicap : joueuse très expérimentée sans ordres personnels, expérimentée un seul |

## Besoins moteur
1. **Tuile à connecteurs** (mécanique centrale, toutes les étapes à partir de `comp-connectors`). Le `design` sait faire des quarts et des clôtures, pas des barres qui vont du centre au milieu des bords. Extrait souhaité :
   ```json
   { "id": "a-o1", "kind": "tile", "image": null,
     "design": { "split": "none", "fill": { "terrain": "bois" },
                 "hub": { "color": "#2bb3b1", "icon": "👁️" },
                 "links": ["n", "e", "w"] } }
   ```
   `links` : côtés qui portent un connecteur (barre claire du disque au milieu du bord, tournée avec la tuile) ; `hub` : disque central coloré cerclé avec son symbole. Cibles `"<tuile>:n"` … mettent en valeur le connecteur de ce côté (côté affiché, rotation comprise, comme les quarts). Utile aussi pour tout jeu de tuiles à chemins (tuyaux, routes, circuits). Validateur facultatif (`match: "links"` qui signalerait un connecteur face à un bord sans connecteur) : **non demandé**, car ici c'est un état normal du jeu.
2. **Cases vides d'un quadrillage** (secondaire) : dessiner en pointillé les cases d'une zone `cells` (`"places": { "cols": 6, "rows": 3 }` ou équivalent), pour montrer la grille de 6×3 dont le niveau 1 n'utilise que 4 colonnes. Contournement possible : une tuile-fond dessinée par champs `fields` sous la grille.

## Vérification
`games/<slug>/gen.py` : rejoue la partie (ordres, rotations, échanges, poussées avec retour au bout), cherche les chemins de recette (dans les deux sens, sans fausse connexion), vérifie qu'aucune recette n'apparaît avant le coup prévu, que la file d'ordres et la pioche comptent toujours treize cartes, et l'état final (trois jetons pour Alice seule).
