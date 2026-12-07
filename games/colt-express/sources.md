# Sources — Colt Express

| id | Titre | Lien / fichier | Langue | Consulté le | Couvre |
|----|-------|----------------|--------|-------------|--------|
| s1 | Règle officielle Ludonaute, 1re édition (2014), 6 pages carrées | https://www.data.ludonaute.fr/Colt_Express/RULES/Colt_Express_Rules_2014_FR.pdf | fr | 2026-12-07 | tout : matériel, mise en place, tour, actions, Marshal, personnages, cartes Manche et événements, fin de partie, règles 2 joueurs, variante Experts |
| s2 | Rulebook officiel Ludonaute, 1re édition (2014) | https://www.data.ludonaute.fr/Colt_Express/RULES/Colt_Express_Rules_2014_EN.pdf | en | 2026-12-07 | recoupement mot à mot de s1, vocabulaire anglais officiel |
| s3 | Règle officielle Ludonaute révisée (© 2016, réimprimée pour l'édition « 10 ans »), 12 pages | https://www.data.ludonaute.fr/Colt_Express_10ans/RULES/RULES%20BASE%20FR.pdf | fr | 2026-12-07 | recoupement, précisions (Freinage, Rébellion, ordre Balle/fuite), composition des 10 cartes Action, illustrations haute définition des cartes |
| s4 | Rulebook officiel Ludonaute révisé (2016) | https://www.data.ludonaute.fr/Colt_Express/RULES/Colt_Express_Rules_2016_EN.pdf | en | 2026-12-07 | vocabulaire anglais révisé (*Shoot*, *Change Floor*, *Character sheet*) |
| s5 | Résumé officiel des cartes Manche (FR/EN/DE) | https://www.data.ludonaute.fr/Colt_Express/EXTRA/Colt_Express_Round_Cards_Summary_FR_EN_DE.pdf | fr/en | 2026-12-07 | icônes des tours et des événements (jeu de base et extensions ; seule la partie « jeu de base » est retenue) |

Pages : s1 est numérotée 2 à 6 (la page 1 est la couverture) ; les références `[s1 p.N]` suivent la numérotation imprimée. s3 : numérotation imprimée 2 à 12.

## Édition décrite
*Colt Express*, Christophe Raimbault (auteur), Jordi Valbuena (illustrateur), Ludonaute, 1re édition 2014 (As d'Or 2015, Spiel des Jahres 2015). Règle retenue : **s1 (2014)**, pour 3 à 6 joueurs, avec pouvoirs des personnages, cartes Arrivée en gare et événements **toujours en jeu** (c'est la règle de base de 2014).

- La révision de 2016 (s3, s4) présente les mêmes règles mais en deux paliers : une « première partie » sans pouvoirs ni événements (5 cartes Manche ordinaires), puis des « règles avancées » qui ajoutent pouvoirs et Arrivée en gare. Elle ajoute aussi un grand plateau individuel (« fiche Personnage »). Ces différences sont notées dans `rules.md`, « Points incertains ».
- Ignorés : extensions *Chevaux & Diligence*, *Marshal & Prisonniers*, *Bandits*, *Convoyeurs & Train blindé*, *Colt Express Big Box*, la variante Experts (décrite brièvement dans `rules.md` seulement parce que la règle 2 joueurs de s1 l'impose), la variante « 2 bandits par joueur » de s3 (2-3 joueurs) et le dépliant de variantes 2-3 joueurs.
- Les règles 2 joueurs de 2014 (s1 p.6) sont résumées dans « Cas particuliers ».

## Droits
Règles reformulées ; aucun texte ni visuel officiel reproduit.

## Droits des visuels
Verdict : **non**. s1 p.6 et s3 p.11 portent « © 2014 (resp. 2016) Ludonaute, All Rights Reserved. © COLT Express, All Rights Reserved. » Aucune licence libre trouvée dans les règles ni sur l'espace de téléchargement de l'éditeur (data.ludonaute.fr) ; les PDF sont seulement mis à disposition gratuitement, ce qui n'est pas une licence. Réutilisation possible uniquement avec un accord écrit de Ludonaute (contact indiqué dans s1 p.6 : contact@ludonaute.fr). Attribution qui serait due : Christophe Raimbault (auteur), Jordi Valbuena (illustrations), Ludonaute (éditeur).

## Inventaire des visuels
Planches contact (hors dépôt, à refaire avec `python3 scripts/art-tools.py pdf <pdf> <dossier>`) : s1 n'a que 10 images matricielles utiles (le reste est vectoriel ou intégré à la mise en page, en basse définition) ; **s3 est la meilleure source** (images de cartes isolées, ~115×160 px à ~530×380 px).

| Composant | Source, page / fichier | Vue | Qualité | Remarque |
|-----------|------------------------|-----|---------|----------|
| Wagon (maquette 3D en carton) | s3 p.3 (illustration de mise en place) ; s1 p.2 et p.4 (petits schémas) | biais, photo/rendu 3D | moyenne (~200 px par wagon dans s3 p.3 rendue à 90 dpi) | aucun wagon vu à plat ; marquage du plancher lisible seulement pour un wagon (4 Bourses + 1 Bijou) |
| Train complet (Locomotive + wagons, de profil) | s1 p.2 et p.4 (schémas) ; s3 p07-1056 (2427×467 px, train de profil avec pions) | profil, rendu 3D | bonne pour s3 p07-1056 | sert de modèle de mise en page du plateau (deux niveaux par wagon) |
| Locomotive | s1 p.2 ; s3 p.3 | biais, rendu 3D | moyenne | Marshal et Cagnotte posés dans la cabine sur l'illustration |
| Carte Action (6 types × 6 couleurs) | s3 p.10 (p10-1304…p10-1522), p07-1062/1070/1078, p02-172/180, p11-1591 | à plat | ~115×160 px par carte | toutes les actions vues au moins pour Belle (violet) et Django (noir) ; autres couleurs partielles |
| Dos des cartes Action / Balle | s3 p07-1101 | à plat | ~115×160 px | locomotive sur fond rouge-orangé, logo « Colt Express » |
| Carte Balle de joueur (1 à 6 balles) | s3 p02-092 (1), p02-100 (2), p02-116 (3), p02-124 / p02-132 / p11-1583 (4 à 6, non vérifiées une à une) | à plat | ~115×160 px | barillet en haut, silhouette noire touchée |
| Carte Balle neutre | s3 p02-068, p07-1093 | à plat | ~115×160 px | cadre orange, sans barillet |
| Carte Personnage 2014 (portrait) | s3 p.10 (p10-1312 Ghost, p10-1320 Doc, p10-1328 Cheyenne, p10-1336 Belle, p10-1344 Django, p10-1530 Tuco) | à plat | ~115×160 px | verso (As de la gâchette) non vu |
| Fiche Personnage 2016 (paysage) | s3 p07-1036 / 1044 / 1052, p02-084, p11-1575 | à plat | ~530×380 px | matériel de l'édition révisée seulement |
| Portraits des bandits (têtes) | s3 p08-1148…p08-1158 | buste | ~640×450 px | pour illustrer les pouvoirs |
| Carte Manche 2-4 joueurs | s3 p09-1207, 1235, 1243, 1251, 1259, 1267 | à plat | ~335×239 px | 5 cartes distinctes sur 7 vues |
| Carte Manche 5-6 joueurs | — | — | — | **aucune vue** ; seul le badge « 5-6 » (p02-222) est visible |
| Carte Arrivée en gare | s3 p09-1275, 1283, 1291 | à plat | ~320×228 px | les 3 vues |
| Bourse (jeton) | s3 p07-1083 | à plat | ~90 px | face illustrée seulement ; face chiffrée non vue |
| Bijou (jeton) | s1 p.2, s3 p.3 | à plat | ~30 px | petit |
| Cagnotte / mallette (jeton) | s3 p02-051 | à plat | ~120×90 px | |
| Pion Marshal, pions Bandit | s1 p.2 ; s3 p.3 | à plat / 3D | ~40 px | meeples en bois avec chapeau |
| Icônes de tour (normal, tunnel, accélération, aiguillage) et d'événements | s3 p09 (bandeaux des cartes Manche), s5 | à plat | ~30 px par icône | |
| Badges « 5-6 », « STOP » | s3 p02-222, p02-218 | à plat | ~190×100 px | p02-256 / p02-272 (382×272 px) non ouvertes, probablement badges ou icônes de la même série |
