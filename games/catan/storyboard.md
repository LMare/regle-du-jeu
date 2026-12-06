# Storyboard — Catan

Généré par `games/catan/gen.py` (on modifie le script, jamais `scenario.json`). Ce fichier est le plan ; le script en est la version exacte (narrations FR/EN, temps, deltas, vérifications).

## Partie d'exemple
- Joueurs : Alice (p1, rouge), Bruno (p2, bleu), Chloé (p3, blanc). Partie à 3.
- Île variable inventée : comptes officiels de tuiles et de jetons, aucun 6 ou 8 voisins (vérifié par le script). Un seul port dessiné, un port 3:1 à l'est du pré du haut.
- Déroulé :
  - Mise en place : 1er tour Alice → Bruno → Chloé, 2e tour Chloé → Bruno → Alice (colonie + route, règle de distance). Ressources de départ selon la 2e colonie (Alice laine, bois, blé).
  - Tour d'Alice : dés 5 → forêt 5 (Alice 2 bois), champs 5 (Bruno 1 blé) ; commerce avec Chloé (2 bois contre 1 argile) ; route ; fin du tour, dés à Bruno.
  - Quelques tours plus tard : Alice construit une colonie au bout de sa route, puis une ville (la colonie revient dans ses pièces). Tour de Bruno, 9 : ville d'Alice 2 minerais, colonie de Chloé 1 bois.
  - Plus tard : Bruno fait 7 → Chloé (9 cartes) en rend 4, Alice (7) garde tout ; voleur sur la montagne 9, Bruno vole un minerai à Alice. Bruno achète un Chevalier, le joue au tour suivant (voleur sur la colline 11, vol à Chloé), 3e Chevalier → Armée la plus puissante. Chloé joue Construction de routes → route de 5 → Route la plus longue. Alice échange 3 laines contre 1 minerai à son port 3:1.
  - Fin : au tour de Bruno, 8 points visibles, il révèle 2 cartes Point de victoire → 10 points pendant son tour, il gagne. Alice 6, Chloé 5 (décompte vérifié par le script).

## Plateau
Repère 1180×800.
- **Île** [8,8,600,582] : `layout: "hex"`, rangées 3-4-5-4-3, rayon 66, règles `distance` et `connected`. Jetons numérotés sous le symbole, voleur posé sur le jeton.
- **Réserve** (groupe) [8,598,600,152] : cartes Ressource (5 piles, une carte par ressource, `source` des cartes en main), pioche Développement, cartes spéciales.
- **Dés** [620,8,120,112] et **fiche** (zone `info`) [750,8,422,112] : rappel des points, puis des phases, des coûts, des cartes Développement, du score.
- **Domaine de chaque joueur** (groupe à sa couleur) [620, y, 552, 216] : main (éventail), cartes Développement, puis ses pièces (5 colonies, 4 villes à places fixes avec emplacements vides ; 15 routes en pile). Les pièces posées sur l'île viennent de là ; une colonie remplacée par une ville y retourne.

## Représentation des composants
| Type | Représentation (format) | Ce qui doit se voir |
|------|-------------------------|---------------------|
| Tuile Terrain | tuile `hex` couleur + emoji du paysage | ressource produite |
| Jeton numéroté | jeton clair, chiffre sombre, 6 et 8 en rouge | nombre à faire aux dés |
| Colonie / ville / route | `pawn` `house` / `city` / `rect` à la couleur du joueur, sur intersection / côté | prise dans les pièces du joueur |
| Carte Ressource | carte couleur + emoji, `source` = carte de la réserve | vient de / retourne à la réserve |
| Carte Développement | carte face cachée (pioche, achetée) ; jouée face visible | Chevalier, Construction de routes, Point de victoire |
| Cartes spéciales | carte dorée ★★ | va au joueur qui la gagne |
| Port | jeton bleu « 3:1 » en mer, contre 2 intersections | colonie dessus |

## Étapes
Gestes calés en fin de phrase (`beats` `end`), mises en valeur en début de phrase ; paiements et gains en `sequence`.

### goal (2)
goal-island (l'île, les domaines) · goal-win (dix points pendant son tour ; fiche des points).

### components (5)
components-terrain (5 paysages + désert) · components-resources (terrain → ressource, réserve) · components-numbers (jetons, dés, 6 et 8) · components-blocks (réserve, dés et fiche, domaines) · components-pieces (colonies, villes, routes dans le domaine).

### setup (7)
setup-board (voleur sur le désert, pioche Développement, cartes spéciales) · setup-first-alice (colonie sur une intersection, puis route) · setup-first-others (Bruno, Chloé) · setup-distance (3 intersections voisines interdites) · setup-second-chloe (2e tour à l'envers) · setup-second-others (Bruno, Alice) · setup-resources (cartes depuis la réserve).

### turn
- **Un tour** : turn-phases (3 phases, 1 carte Développement à tout moment).
- **Production** : turn-roll (5) · turn-produce (tous les joueurs).
- **Commerce** : turn-trade (2 bois contre 1 argile, seul le joueur actif échange).
- **Construction** : turn-costs (fiche) · turn-road.
- **Fin du tour** : turn-pass (dés au voisin de gauche).
- **Colonies et villes** : turn-settlement · turn-city (colonie rendue) · turn-city-produce (production double).

### special
- **Le sept** : special-seven · special-discard · special-robber · special-steal.
- **Cartes Développement** : special-buy-dev · special-knight · special-army · special-road-building · special-longest-road · special-dev-cards.
- **Commerce maritime** : special-harbor (4:1, port 3:1).

### end (2)
end-count (points de chacun, fiche) · end-win (révélation des cartes Point de victoire, 10 pendant son tour).

## Besoins moteur
Aucun.

## Vérification
`gen.py` rejoue la partie : règle de distance, routes reliées, production (voleur compris), défausse sur 7 (moitié arrondie en dessous), victimes possibles du voleur, route la plus longue (5, sans embranchement), Armée la plus puissante (3 Chevaliers), points finaux (6, 10, 5), comptes de pièces.
