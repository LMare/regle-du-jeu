# Règles — Catan

## But du jeu
- Développer ses colonies sur l'île de Catan : construire des routes, des colonies et des villes. Le premier joueur qui a **10 points de victoire pendant son tour** gagne. [s1 p2, p5]

## Matériel
- 19 tuiles Terrain : 4 forêts, 4 prés, 4 champs, 3 collines, 3 montagnes, 1 désert. [s1 p2] [s2 Matériel]
- 6 pièces de cadre (la mer) portant 9 ports. [s1 p2]
- 18 jetons numérotés (2, 12 ; 3 à 6 et 8 à 11 en double). Les 6 et 8 sont imprimés en rouge : ce sont les plus fréquents. [s1 p3]
- 95 cartes Ressource, 19 de chaque : bois, laine, blé, argile, minerai. [s1 p2] [s2 Matériel]
- 25 cartes Développement : 14 Chevaliers, 6 Progrès (2 Construction de routes, 2 Invention, 2 Monopole), 5 Points de victoire. [s1 p2] [s2 Matériel]
- 2 cartes spéciales : Route commerciale la plus longue, Armée la plus puissante. [s1 p2]
- Par couleur : 5 colonies (maisons), 4 villes (églises), 15 routes (barres). 4 fiches Coûts de construction. [s1 p2]
- 2 dés, 1 voleur (« pion Voleurs » dans la règle française 2022 ; anciennement « brigand »). [s1 p2] [s2]

## Anatomie des composants
- **Tuile Terrain** : hexagone d'une seule couleur ou d'un seul paysage, sans découpage. Le paysage fixe la ressource produite : forêt → bois, pré → laine, champs → blé, colline → argile, montagne → minerai, désert → rien. [s1 p3 illustration]
- **Plateau** : les tuiles sont jointives, en rangées de 3, 4, 5, 4, 3, dans un cadre de mer. [s1 p3 illustration A]
- **Intersection** : coin où se touchent 3 hexagones (ou 1 à 2 hexagones et la mer sur la côte). Colonies et villes se posent **uniquement** sur les intersections. [s1 p3 illustration C] [s1 almanach « Intersections »]
- **Chemin** : côté commun à 2 hexagones (ou à un hexagone et la mer). Une route se pose sur un chemin, une seule route par chemin. [s1 p3 illustration D] [s2 « Chemin »]
- **Jeton numéroté** : disque posé au centre d'une tuile (sauf le désert). Le voleur se pose sur le jeton et le masque. [s1 p5]
- **Port** : sur le cadre, il touche 2 intersections côtières. Port 3:1 (générique) ou 2:1 (une ressource). [s1 almanach « Harbors », « Maritime Trade »]

Représentation abstraite choisie : hexagones colorés (emoji de paysage), jetons ronds sombres (rouges pour 6 et 8), colonie = petit carré, ville = grand losange, route = barre tournée selon le côté de l'hexagone. Le plateau est une zone `free` dont les positions sont calculées.

## Mise en place
1. Construire l'île : cadre, 19 tuiles, puis les jetons numérotés (carte pour débutants ou disposition variable ; en variable, ne jamais mettre deux jetons rouges côte à côte). [s1 p2-3] [s1 almanach « Set-up, Variable »]
2. Voleur sur le désert. Cartes Ressource en 5 piles face visible (la réserve, ou la banque). Cartes Développement mélangées face cachée. Cartes spéciales et dés à côté. [s1 p3] [s2 Phase de placement]
3. Phase de placement, **1er tour** : dans le sens horaire, chacun pose 1 colonie + 1 route qui la touche. [s2 Phase de placement]
4. **2e tour** en sens inverse : le dernier joueur commence ; chacun pose sa 2e colonie + 1 route qui la touche. [s2 Phase de placement]
5. Ressources de départ : 1 carte par terrain adjacent à la **2e** colonie. [s2 Phase de placement]
6. Le dernier à avoir posé sa 2e colonie (donc le 1er joueur) commence. [s2 Phase de placement]
- Règle de distance dès la mise en place. [s2 Phase de placement]

## Tour de jeu
- **Niveaux** : la partie est une suite de tours, chacun son tour dans le sens des aiguilles d'une montre ; un tour = le tour d'un joueur, en trois phases (production, commerce, construction). Pas de manche ni de changement de premier joueur. [s1 p3]
1. **Production** : lancer les 2 dés. Chaque terrain portant le résultat produit, pour **tous** les joueurs : 1 carte par colonie adjacente, 2 par ville adjacente. Si la réserve n'en a pas assez, personne ne la reçoit (sauf si un seul joueur est concerné). [s1 p3-4]
2. **Commerce** : échanges libres avec les autres joueurs, mais **seulement avec le joueur actif**. Commerce maritime : 4 cartes identiques → 1 au choix, toujours possible ; 3:1 avec un port générique, 2:1 avec un port spécialisé. [s1 p4]
3. **Construction** (autant qu'on peut payer, dans la limite des pièces) : [s1 p4-5]
   - Route : argile + bois. Elle touche une de ses routes, colonies ou villes.
   - Colonie : argile + bois + laine + blé. Règle de distance (les 3 intersections voisines vides, toutes couleurs) et reliée à une de ses routes. 1 point.
   - Ville : 3 minerais + 2 blés. Remplace une de ses colonies (qui revient dans sa réserve). Produit double. 2 points.
   - Carte Développement : minerai + laine + blé. On pioche la carte du dessus et on la garde cachée.
- On peut jouer **1 carte Développement** à tout moment de son tour, jamais une carte achetée pendant ce tour (sauf Point de victoire). [s1 p5]
- Puis on passe les dés au joueur de gauche. [s1 p3]

## Cas particuliers
- **7 aux dés** : personne ne produit. Tout joueur qui a **plus de 7** cartes Ressource en défausse la moitié, arrondie à l'inférieur (9 → 4). Puis le joueur actif déplace le voleur sur le jeton d'un autre terrain (ou sur le désert) et vole 1 carte au hasard à un joueur qui a une colonie ou une ville sur ce terrain (il choisit sa victime s'il y en a plusieurs). [s1 p5] [s2 7 aux dés]
- **Voleur** : le terrain où il se trouve ne produit pas. [s1 p5]
- **Chevalier** : déplace le voleur et vole comme sur un 7 ; la carte reste face visible devant soi. Le premier à avoir 3 Chevaliers prend **Armée la plus puissante** (2 points) ; un joueur qui en a strictement plus la lui reprend. [s1 p5]
- **Cartes Progrès** : Construction de routes (2 routes gratuites), Invention (2 ressources au choix de la réserve), Monopole (annonce une ressource, tous les autres te donnent toutes leurs cartes de ce type). Retirées du jeu après usage. [s1 p5, almanach « Progress Cards »] [s2]
- **Cartes Point de victoire** : 1 point, cachées ; on les révèle pour gagner. [s1 p5]
- **Route commerciale la plus longue** : premier à avoir une route continue d'au moins 5 tronçons (les embranchements ne comptent pas) ; 2 points ; un joueur qui en construit une strictement plus longue la reprend. [s1 p4, almanach « Longest Road »]

## Fin de partie et score
- Colonie 1, ville 2, carte spéciale 2, carte Point de victoire 1. [s1 p4-5]
- Dès qu'un joueur a 10 points ou plus **pendant son tour**, il gagne. S'il les atteint hors de son tour, la partie continue jusqu'à ce qu'un joueur ait 10 points pendant son propre tour. [s1 p5]

## Vocabulaire

| FR | EN | Remarque |
|----|----|----------|
| tuile Terrain | terrain hex | forêt, pré, champs, colline, montagne, désert / forest, pasture, fields, hills, mountains, desert |
| jeton numéroté | number token | 6 et 8 en rouge |
| intersection | intersection | colonies et villes |
| chemin | path | routes |
| colonie, ville, route | settlement, city, road | |
| carte Ressource | resource card | bois, laine, blé, argile, minerai / lumber, wool, grain, brick, ore |
| réserve | bank | |
| carte Développement | development card | Chevalier / Knight ; Progrès / Progress (Construction de routes / Road Building, Invention / Year of Plenty, Monopole / Monopoly) ; Point de victoire / Victory Point |
| Armée la plus puissante | Largest Army | carte spéciale, 2 points |
| Route la plus longue | Longest Road | carte spéciale, 2 points (« Route commerciale la plus longue » dans s2) |
| voleur | robber | |
| port | harbor | 3:1 ou 2:1 |
| domaine | — | mot du tutoriel pour l'espace d'un joueur (main, cartes, pièces) |

## Points incertains
- Nom du voleur en français : « pion Voleurs » (almanach Kosmos 2022) contre « voleur » ou « brigand » dans l'usage courant. Choix retenu : « le voleur », plus parlant à l'oral.
- Mise en place : s1 propose une carte fixe pour la 1re partie, s2 et l'almanach de s1 décrivent la phase de placement en deux tours. Choix retenu : la phase de placement, avec une île variable inventée pour l'exemple (comptes officiels de tuiles et de jetons, aucun 6 ou 8 adjacents).
- Nom anglais de « réserve » : *supply* ou *bank* dans s1. Choix retenu : *bank*.
- Ports : le tutoriel n'en dessine qu'un seul (3:1), celui qui sert à l'exemple ; les 9 ports du cadre ne sont pas tous représentés.
