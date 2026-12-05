# Storyboard — Puerto Rico

## Partie d'exemple
- Joueurs : Alice (p1, rouge), Bruno (p2, bleu), Chloé (p3, vert). Partie à 3 : 6 rôles (pas de Chercheur d'or), navires de 4, 5 et 6, 2 doublons chacun, 75 PV, 55 colons + 3 sur le bateau.
- Composants montrés : le domaine d'Alice en entier (12 cases d'île, 12 cases de cité) ; les domaines de Bruno et Chloé en vignettes ; un marché réduit à 15 bâtiments (ceux qui servent + quelques violets) ; 4 plantations visibles + pile de carrières ; bateau de colons, 3 navires, maison de commerce, réserves.
- Déroulé :
  - **Tour 1** (Alice gouverneur). Alice prend le Paysan → carrière (privilège) ; Bruno prend un Maïs, Chloé un Sucre ; les 2 tuiles restantes sont défaussées, 4 nouvelles retournées. Bruno prend le Maire → 1 colon de la réserve + 1 du bateau ; Chloé et Alice 1 chacune ; Alice occupe sa carrière, Bruno indigo + maïs, Chloé maïs ; aucune case de bâtiment vide → le bateau reçoit le minimum, 3. Chloé prend le Bâtisseur → Petite raffinerie de sucre 2 − 1 = 1 doublon ; Alice Petite teinturerie d'indigo 1 − 1 carrière = 0 ; Bruno passe. Fin du tour : 1 doublon sur Producteur, Marchand, Capitaine ; gouverneur → Bruno.
  - **Quelques tours plus tard** (Alice de nouveau gouverneur). Alice : 2 Indigo, 2 carrières, Maïs, Sucre occupés, Tabac vide ; Petite teinturerie, Petite raffinerie, Petit marché occupés ; 1 Sucre en stock, 3 doublons. Alice prend le Producteur (+1 doublon posé dessus) → Maïs 1, Indigo min(2,1) = 1, Sucre 1, + privilège 1 Sucre. Bruno prend le Marchand : Indigo 1 + 1 = 2 doublons ; Chloé Tabac 3 ; Alice ne peut pas vendre d'Indigo (déjà là) → Sucre 2 + 1 (Petit marché) = 3 ; la maison (maïs, indigo, tabac, sucre) est pleine → vidée en fin de phase. Chloé prend le Capitaine : 2 Café sur le navire de 6 (plus grand vide) → 2 + 1 PV ; Alice 2 Sucre sur le 5 → 2 PV ; Bruno 4 Maïs sur le 4 → plein, 4 PV ; plus personne ne peut charger ; Alice garde 1 baril (Indigo), son Maïs retourne à la réserve ; le navire de 4 plein est vidé, les autres restent.
  - **Fin** : nouvel état final. Alice : 21 PV en jetons + 16 PV de bâtiments + 6 (Résidence occupée, 11 cases d'île) = 43 ; Bruno 39 ; Chloé 38.

## Plateau
Repère 1400×862.
- **Domaines** (gauche) [8,8,632,676] : domaine d'Alice (groupe `mat-p1`) : cité en haut [18,36,612,262], île en dessous [18,308,612,206], puis San Juan, doublons, marchandises, jetons de points. Domaines de Bruno et Chloé : même rectangle, vignettes ×0,2 en (8,694) et (150,694). À côté des vignettes : « Rôle de <joueur> » ×3 [292+116i, 694, 108, 160] (rôle choisi réduit + carte Gouverneur).
- **Rôles disponibles** (haut droite) [655,8,737,158] : les 6 cartes, doublons posés dessus.
- **Plateau commun** (groupe `phase`) [655,176,737,228] : plantations visibles, bateau de colons, commerce (4 cases + barème), 3 navires côte à côte (largeur = capacité).
- **Réserve** (groupe) [655,414,300,440] : marchandises, pioche face cachée, défausse, carrières, colons, banque, points.
- **Plateau des bâtiments** (groupe) [965,414,427,440] : 4 colonnes, les 23 bâtiments réduits (les achats en partent).
- **Catalogue** : zone cachée plein plateau, déclarée en dernier (fond opaque + 23 tuiles détaillées), affichée dans 4 étapes du chapitre Matériel.

## Représentation des composants
| Type | Représentation (format) | Ce qui doit se voir |
|------|-------------------------|---------------------|
| Plantation / carrière | tuile 80×80 `fields` : fond couleur, nom, symbole, cercle ◯ | couleur = marchandise, cercle de colon |
| Bâtiment | tuile 140×70 (grand : 140×148) `fields` : nom, PV, cercles, coût, effet | coût, PV, nombre de cercles |
| Colon | pion rond marron posé sur un cercle (zones `free`) | occupé / vide |
| Marchandise | jeton carré coloré + symbole | type |
| Doublon / PV | jeton rond argent « 1 » / hexagone bleu « 1 » | quantités |
| Rôle | carte `fields` : nom, symbole, action, privilège | privilège distinct de l'action |
| Navire | zone `row` de largeur = capacité | places |
| Maison de commerce | groupe : 4 cases + barème 0-1-2-3-4 | prix |
| Marché | 4 colonnes, plafond de carrières dans l'étiquette | réduction max |

## Étapes
Voir `scenario.json` (généré) : goal 2, components 10, setup 3, turn 25, special 4, end 5 = 49.
Chaque phase se termine par une étape « Fin de phase » quand le rôle a une remise en place (Paysan : défausse + 4 nouvelles ; Maire : remplissage du bateau ; Marchand : maison pleine vidée ; Capitaine : stockage + navires pleins vidés), puis « Fin du tour » (doublons sur les rôles non choisis) et « Nouveau gouverneur ».

| Chapitre | Étapes |
|---|---|
| goal | goal-domain, goal-win |
| components | components-plantation, components-building, components-role, components-market, components-catalogue, components-catalogue-prod, components-catalogue-violet, components-catalogue-large, components-board, components-ships |
| setup | setup-players, setup-supply, setup-roles |
| turn | turn-choose, turn-phase, turn-settler, turn-settler-others, turn-settler-refill, turn-mayor, turn-mayor-place, turn-mayor-refill, turn-builder-chloe, turn-builder-alice, turn-round-end, turn-governor, turn-later, turn-craft-rule, turn-craft-produce, turn-trader-bruno, turn-trader-chloe, turn-trader-alice, turn-trader-end, turn-captain-chloe, turn-captain-alice, turn-captain-bruno, turn-captain-stuck, turn-captain-store, turn-captain-ships |
| special | special-quarry-cap, special-buildings, special-violet, special-prospector |
| end | end-triggers, end-score-tokens, end-score-buildings, end-score-bonus, end-tie |

## Besoins moteur
Aucun : les cercles de colons sont des champs de tuile, les colons sont posés en `free` par-dessus.

## Vérification
Script générateur + vérification hors dépôt (`$CLAUDE_JOB_DIR/tmp/gen.py`) : il rejoue la partie (doublons, PV, production = min(plantations, cercles occupés), prix de vente, contrainte de type unique de la maison de commerce, chargement obligatoire sur le plus grand navire vide, stockage d'un baril, remplissage du bateau de colons) et écrit `scenario.json`.

## Mouvements
- Un geste à la fois : les étapes à plusieurs gestes ont une `sequence` (rôle pris → geste → paiement/gain ; joueur après joueur pour le Paysan, le Maire et le Producteur).
- Places fixes (`slots`) : maison de commerce, navires, plantations visibles, colonnes du plateau des bâtiments, marchandises et San Juan de chaque joueur. Une pièce qui arrive prend la première place libre, les autres ne bougent pas.

## Menu et temps
- Sections : Matériel (Tuiles et rôles, Tous les bâtiments, Matériel commun) ; Tour de jeu (Tour et phase, Paysan, Maire, Bâtisseur, Fin du tour, Producteur, Marchand, Capitaine). Chaque étape d'une section a un titre court.
- Temps (`beats`, synchronisés avec la voix) : chaque geste se joue à la fin de la phrase qui le dit (`end`, par défaut dans gen.py pour tout temps qui bouge). Toutes les étapes du Tour de jeu qui font bouger quelque chose en ont, ainsi que le décompte final. Seuls restent au début de l'étape : le rôle pris et l'état de départ.
- Générateur : `gen.py` (on retouche le script, puis `python3 games/puerto-rico/gen.py`).
