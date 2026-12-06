# Storyboard — La Guerre des Moutons

Le scénario est écrit par `gen.py` (on retouche le script, jamais `scenario.json`). Ce fichier en donne le plan.

## Partie d'exemple
- Joueurs : Alice (p1, rouge en secret), Bruno (p2, bleu en secret). À deux joueurs, les deux autres cartes « ? » restent dans la boîte.
- Le plan de la partie (`PLAN`, `END_PRE`, `END_POST` dans `gen.py`) donne chaque coup : joueur, carte, case. Les cartes de l'histoire ont un dessin choisi à la main ; les cartes de fin de partie ont leurs côtés libres tirés au hasard (graine fixe), les côtés touchés étant recopiés des voisines.
- Une première passe rejoue le plan pour savoir ce que chacun pioche : la carte tirée du sac est la prochaine que ce joueur posera (le sac est mélangé, rien ne distingue deux dos). Les cartes que Bruno garde en main en abandonnant sont des cartes de remplissage (`x1`…).
- Déroulé : village au centre · Alice pose contre la fontaine (1 pioche) · Bruno raccorde rouge contre rouge (1) · Alice touche deux cartes, multipioche (2) · cinq tours en une étape · Alice ferme un enclos de **6 moutons rouges** · Bruno ferme un enclos de **4 bleus** bordé de forêt · Alice pose un loup dans cette forêt (enclos bleu à 0) · Bruno le couvre d'un chasseur, hors de son tour (2 pioches) · Alice garde une autre forêt avec un chasseur · Bruno dévoile sa couleur, pose son berger, rejoue une carte (2) et prend le marqueur bleu · le sac se vide · Bruno abandonne le premier (+6) · Alice pose ses 9 dernières cartes et finit deuxième (+3).
- Score : Alice 6 + 3 = 9, Bruno 4 + 6 = **10, vainqueur**. Un second enclos bleu de 2 moutons illustre le départage.

## Plateau (repère 1165 × 672, cartes 100 × 100)
- `table` : quadrillage 7 × 6 (`cells`, `match: "parts"`), village en (3, 3).
- Colonne de droite : `reserve` (sac, marqueurs de berger sur 4 places), `dom-p1` et `dom-p2` (couleur secrète, main en éventail), encart `score`.
- Les cartes en main, dans le sac et devant les joueurs sont réduites (`scale` 0,8).
- `showcase` : vitrine cachée posée sur la table (déclarée en dernier) pour le chapitre Matériel ; les cartes montrées viennent du sac et y retournent.

## Représentation des composants
| Type | Représentation | Ce qui doit se voir |
|------|----------------|---------------------|
| Carte terrain | `design` en diagonales, `open` pour une clôture absente | quarts, couleur + motif du mouton, clôtures / lisières |
| Village, loup, chasseur | `design` d'une seule pièce (⛲, 🐺, 🏹) | terrain des quatre côtés |
| Carte « ? » | dos « ? », face : pré de 4 moutons de la couleur | secret puis dévoilé |
| Marqueur de berger | jeton coloré 🧑‍🌾 | rappel de la couleur dévoilée |
| Enclos, forêt | mise en valeur des quarts (`<carte>:<côté>`) calculés par le script | étendue réelle de la région |

## Étapes
- **goal** (2) : paysage final, enclos rouge de 6 · couleurs secrètes, loups.
- **components** (5) : quarts et terrains (jamais forêt et village sur une carte) · moutons et motifs · clôtures, lisière, clôture absente · cartes spéciales · le sac et les blocs de la table.
- **setup** (3) : village · cartes « ? » · quatre cartes chacun.
- **turn** (9) — *Poser une carte* : première carte, pas de côté village, dessins identiques · *Piocher* : multipioche, cinq tours · *Les enclos* : pré ouvert, enclos fermé, compter, bordé de forêt.
- **special** (8) — *Le loup* : loup, forêt, enclos menacé · *Le chasseur* : sur le loup, garde d'une forêt, à tout moment · *Dévoiler sa couleur* : berger posé, coup gratuit et marqueur.
- **end** (6) : sac vide · abandon et bonus · dernières cartes · décompte d'Alice · vainqueur · départage.

Chaque geste est calé sur la fin de sa phrase (`beats` avec `end`), la pose puis la pioche en `sequence`.

## Besoins moteur
Aucun : `design`, `cells` + `match: "parts"`, `cover`, parties de carte et `beats` suffisent.

## Vérification (`gen.py`)
- Chaque pose : case libre, contact avec le paysage, dessins identiques sur chaque côté touché, première carte contre la fontaine, pas de loup dans une forêt gardée (et un essai de loup refusé est vérifié).
- Aucune carte avec forêt et village ; clôture absente seulement entre deux prés de même couleur.
- Pioche = nombre de cartes touchées (chasseur sur un loup compris), mains et sac comptés ; le sac finit vide, Alice finit la main vide.
- Régions recalculées à chaque étape : enclos fermés, moutons, forêts voisines, menace d'un loup non recouvert ; les nombres de la narration (3, 6, 4, 2) et les scores finaux sont des assertions.
