# Storyboard — Les Aventuriers du Rail (Ticket to Ride)

Le scénario est écrit par `gen.py` (générateur : on retouche le script, jamais `scenario.json`).

## Partie d'exemple
- Joueurs : Alice (p1, rouge), Bruno (p2, bleu), Chloé (p3, vert). Trois joueurs : la règle des routes doubles à 2-3 joueurs s'applique.
- Carte : extrait simplifié de l'Ouest (14 villes, 30 voies), routes et billets de la carte des États-Unis. Le générateur vérifie que la valeur de chaque billet de l'extrait égale le plus court chemin.
- Billets : Alice garde Seattle–Los Angeles 9 et Helena–Los Angeles 8 (rend Los Angeles–Miami 20) ; Bruno Denver–El Paso 4, Portland–Phoenix 11, puis pioche Vancouver–Santa Fe 13 en cours de partie ; Chloé Calgary–Phoenix 13 et Calgary–Salt Lake City 7.
- Tours montrés : Alice pioche (violet visible, remplacement, carte cachée) ; Bruno prend une Locomotive visible (une seule carte) ; Chloé pioche une Locomotive cachée puis un vert visible ; Alice prend Portland–San Francisco violet (4 violets + 1 Locomotive, 10 points) ; Bruno pioche 3 billets, en garde 1 ; Chloé prend Calgary–Helena gris avec 4 verts (7 points). Puis Alice pioche : une 3e Locomotive apparaît, la rangée est défaussée et renouvelée.
- Fin : bond en avant (les autres routes des joueurs sont « plus à l'est, hors de notre carte », longueurs déclarées dans `OFFMAP`). Bruno prend Santa Fe–El Paso et tombe à 2 wagons ; dernier tour de Chloé (Calgary–Winnipeg), Alice (Los Angeles–El Paso), Bruno (pioche).
- Décompte : Alice 74 + 17 = 91 ; Bruno 83 + 4 + 11 − 13 = 85 ; Chloé 72 + 13 − 7 + 10 (plus long chemin, 19 wagons de Winnipeg à Phoenix) = 88. Alice gagne.

## Plateau (1420×860)
- `map` [8,8,800,690] : carte (layout free) ; cases = jetons rectangulaires tournés, villes = disques + étiquettes ; wagons posés par-dessus (plus épais, couleur du joueur, `source` = pièce de la réserve du joueur).
- `supply` (groupe « Réserve ») : `market` (5 places fixes), `deck`, `discard`, `tickets`.
- `track` : piste de score (boucle autour de la carte, marqueurs `mk-p*`) ; `aid` (info, à droite) : table des points des routes.
- Domaines `dom-p1..p3` (même rectangle, vues réduites dans la colonne de droite, places qui tournent à chaque bascule) : main (éventail), billets, réserve de wagons + compteur.
- `show` (cachée, sur la carte) : catalogue des 9 cartes Wagon et billet présenté de près.

## Représentation des composants
| Type | Représentation | Ce qui doit se voir |
|------|----------------|---------------------|
| Carte Wagon | `fields` : fond couleur, 🚃, nom de la couleur (daltonisme) | couleur |
| Locomotive | `fields` : 8 bandes de couleurs, 🚂, « Locomotive » | multicolore = joker |
| Billet | `fields` paysage : ville A, ville B, valeur | villes et valeur ciblables |
| Route | jetons rectangulaires de la couleur de la route, un par case | longueur, couleur, voie double |
| Wagon | pion rectangulaire de la couleur du joueur, sur une case | route prise |

## Étapes
| Chapitre | Étapes |
|----------|--------|
| goal (2) | goal-intro, goal-win |
| components (6) | comp-map, comp-gray, comp-cards, comp-loco, comp-ticket, comp-blocks |
| setup (6) | setup-wagons, setup-deal, setup-market, setup-tickets, setup-keep, setup-first |
| turn (14) | actions : turn-actions · draw : turn-draw-alice, -alice-2, -loco, -blind-loco, -second · claim : turn-claim-cards, -wagons, -points · tickets : turn-tickets-draw, -keep · gray : turn-claim-gray, -gray-2, -free |
| special (4) | special-double, special-three-locos, special-three-locos-2, special-reshuffle |
| end (10) | trigger : end-trigger, end-last-round, end-last-chloe, end-last-alice, end-last-bruno · count : end-tickets-alice, -bruno, -chloe, end-longest, end-winner |

Narration et temps : voir `gen.py` (une phrase par geste, gestes en fin de phrase).

## Besoins moteur
Faits (skill `moteur-rdj`) :
- `layout: "track"` : piste de score en boucle autour de la carte (0 à 99, départ en bas à gauche), un marqueur par joueur, qui avance dans le temps où la voix annonce les points.
- `shape: "wagon"` : wagons posés lisibles par-dessus les cases vides.

Reste : le compteur de wagons est un `zoneText`, qui change au début de l'étape.

## Vérification
`gen.py` vérifie : valeur des billets = plus court chemin ; paiement d'une route (longueur, couleur unique, gris, Locomotives) ; route libre ; jamais les deux voies d'une route double, une seule voie à 3 joueurs ; Locomotive visible interdite en 2e carte ; 3 Locomotives visibles → rangée renouvelée ; wagons restants (déclenchement à 2) ; billets réussis/ratés par connexité ; plus long chemin (chaque route une fois, villes repassables) ; totaux finaux.
