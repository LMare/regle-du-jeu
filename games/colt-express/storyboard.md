# Storyboard — Colt Express

## Partie d'exemple
- Joueurs : Alice joue **Doc** (bleu, p1, Premier Joueur), Bruno joue **Django** (gris foncé, p2), Chloé joue **Belle** (violet, p3). Trois joueurs : trois wagons + la Locomotive. Personnages choisis pour que leurs pouvoirs ne changent rien à la manche montrée (Doc pioche 7 cartes, c'est montré ; Django rate son Tir ; Belle n'est jamais une cible possible).
- Train (de l'arrière vers l'avant) : Wagon de queue (W1) 1 Bourse + 1 Bijou ; Wagon 2 (W2) 2 Bourses + 1 Bijou ; Wagon 3 (W3) 3 Bourses ; Locomotive : Marshal + Cagnotte. Répartition inventée (le contenu imprimé n'est pas dans la règle).
- Départ : Alice (1) et Chloé (3) dans le Wagon de queue, Bruno (2) dans le Wagon 2, tous à l'intérieur.
- Manche 1 : carte « normal, normal, Tunnel, Aiguillage — Marshal en colère ».
  - Mains : Alice 7 cartes (Changement d'étage ×2, Déplacement ×2, Braquage ×2, Coup de poing), Bruno et Chloé 6 cartes cachées.
  - Plan : T1 Alice Étage, Bruno Braquage, Chloé Déplacement · T2 Alice Déplacement, Bruno Tir, Chloé Braquage · T3 (Tunnel, face cachée) Alice pioche 3 cartes (Tir, Tir, Marshal), Bruno Marshal, Chloé Coup de poing · T4 (Aiguillage : Alice, Chloé, Bruno) Alice Tir, Chloé Étage, Bruno Étage.
  - Action : Alice monte sur le toit W1 · Bruno vole le Bijou de W2 · Chloé va à l'intérieur de W2 · Alice avance d'un wagon sur les toits (toit W2) · Bruno tire : aucune cible (Chloé est sur sa position, les intérieurs voisins sont vides), sans effet · Chloé vole une Bourse de W2 · Bruno déplace le Marshal de la Locomotive à W3 · Chloé frappe Bruno : il fait tomber le Bijou dans W2, elle le pousse dans W3 où est le Marshal : Balle neutre, il monte sur le toit W3 · Alice tire sur Bruno (toit W2 → toit W3, ligne de vue libre) : il reçoit la Balle n°6 d'Alice · Chloé monte sur le toit W2 · Bruno descend dans W3 : le Marshal → Balle neutre, il remonte.
  - Événement Marshal en colère : Bruno sur le toit du wagon du Marshal reçoit une Balle neutre ; le Marshal recule dans W2 (personne à l'intérieur).
  - Fin de manche : pioches mélangées (celle de Bruno contient 10 Actions + 4 Balles), Bruno devient Premier Joueur.
- Fin de partie (saut après la 5e manche) : barillets restants Alice 2, Bruno 4, Chloé 3 → Alice As de la gâchette. Butins : Alice 250 + 350 + 500 (Bijou) + 1000 (As) = 2100 ; Bruno 250 + 400 + 500 + 1000 (Cagnotte) = 2150 ; Chloé 250 + 300 + 450 + 500 = 1500. Bruno gagne.

## Plateau (1100×760)
- Haut (y 10–260) : le train, 4 cadres (`group`) de gauche à droite : Wagon de queue, Wagon 2, Wagon 3, Locomotive (l'avant à droite). Dans chaque cadre, zone `Toit` (haut) et zone `Intérieur` (bas), en `free` : bandits sur une ligne, Marshal à droite, butin sur une seconde ligne.
- Milieu (y 275–440) : pile des cartes Manche · Manche en cours (grande carte) · Pile commune (rangée : la première carte posée à gauche) · Réserve (Balles neutres, 2e Cagnotte), sous la Locomotive comme dans la règle.
- Bas (y 455–750) : trois domaines (`group`), un par joueur : Main (secrète ; celle d'Alice face visible), Barillet, Butin, Pioche.

## Représentation des composants
| Type | Représentation | Ce qui doit se voir |
|------|----------------|---------------------|
| Bandit | `pawn` rond couleur joueur, initiale | position |
| Marshal | `pawn` ocre ★ | position |
| Bourse | `tile` 26×26, dos 💰, face = valeur | valeur cachée jusqu'à la fin |
| Bijou | `token` losange rouge 💎 | 500 $ visible |
| Cagnotte | `tile` brune 💼 | 1000 $ |
| Carte Action | `card` 44×62 `fields` : bandeau couleur, icône (⇄ ↕ 🔫 $ 👊 ★) | type d'action, propriétaire |
| Carte Balle | `card` `fields` : 💥 + nombre de balles restantes (6…1) ; neutre orange ★ | barillet décroissant |
| Carte Manche | `tile` 300×120 `fields` : cases de tour + événement | types de tours |
| Vitrine | zone `cat` plein plateau pour les actions, les tours, événements, pouvoirs | |

## Étapes (≈ 50)
- goal (2) : butin ; As de la gâchette.
- components (6) : train (2 niveaux, avant/arrière) ; butin ; domaine du joueur (pioche 10 cartes, barillet) ; vitrine des 6 actions ; carte Manche ; Marshal + Balles neutres.
- setup (5) : wagons et butin ; Locomotive (Marshal, Cagnotte) + réserve ; domaines (Bourse 250 $) ; cartes Manche ; Premier Joueur et départ des bandits.
- turn : Structure (manche, plan, action) ; Début de manche (pioche 6/7 + carte retournée) ; Plan (choix poser ou piocher, T1, T2, T3 Tunnel, T4 Aiguillage, fin du plan) ; Action (retournement, 11 cartes) ; Fin de manche (événement, pioches mélangées et Premier Joueur).
- special : Accélération ; ligne de vue bloquée ; événements (2 vitrines) ; pouvoirs (2 vitrines) ; limites (plus de balles, on ne quitte pas le train) ; 2 joueurs.
- end : arrivée en gare ; butin révélé ; As de la gâchette ; vainqueur et égalité.

## Besoins moteur
Faits à la demande de l'utilisateur (2026-12-07), voir `gen.py` pour l'état à jour :
- pions `shape: "meeple"` (bandits et Marshal) ;
- train en volume : intérieurs `relief` (`wagon` ouvert avec `bridge`, `locomotive` avec `nose`), toits en zones cachées au-dessus, décor `backdrop` (désert, voie en perspective) ;
- `step.motion` : le train roule pendant l'Action et file pendant l'Accélération ; en pause ailleurs.
La programmation est une pile (`stack`, seule la carte du dessus visible), retournée d'un bloc pour l'Action ; chaque carte passe par la zone « Carte jouée ».

## Vérification
`gen.py` rejoue la manche : positions, Marshal (balle + montée), ciblage des Tirs (même étage, intérieur adjacent, ligne de vue sur les toits), Braquage à sa position, Coup de poing (même position, butin au sol, poussée adjacente), comptes de cartes en main/pioche, totaux finaux et As de la gâchette.
