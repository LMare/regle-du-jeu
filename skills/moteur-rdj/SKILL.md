---
name: moteur-rdj
description: Étend le lecteur commun de Règle du jeu (player/, schema/, scripts/validate.ts) quand un tutoriel a besoin d'une capacité que le format scenario.json n'offre pas (nouveau découpage de carte, layout, animation, cible, règle de validation). Utiliser quand storyboard.md liste des « besoins moteur », quand le skill regle-du-jeu s'arrête faute de capacité, ou quand l'utilisateur demande de faire évoluer le lecteur.
argument-hint: <slug du jeu qui motive l'extension> [besoin en une phrase]
---

# Moteur — étendre le lecteur

Tu fais évoluer le **lecteur commun** pour qu'un jeu puisse montrer sa règle. Le besoin vient presque toujours de la section « Besoins moteur » de `games/<slug>/storyboard.md`. Tu touches au code ; le scénario du jeu, lui, reste le travail du skill `regle-du-jeu`.

Arguments reçus : `$ARGUMENTS`

## 0. Préparation

1. Lis [architecture.md](references/architecture.md) (carte du code et chaîne d'une capacité), puis `skills/regle-du-jeu/references/scenario-format.md` (ce que le format sait déjà faire).
2. Lis `games/<slug>/storyboard.md` (besoins moteur, étapes concernées) et la partie « Anatomie des composants » de `games/<slug>/rules.md`.
3. Regarde comment une capacité voisine est implémentée : les extensions précédentes sont de bons modèles (`git log --stat -- player/`, la liste est en fin de [architecture.md](references/architecture.md#extensions-précédentes-modèles)).

## 1. Proposer avant de coder

Pour chaque besoin, vérifie d'abord qu'il ne se fait **pas déjà** avec le format actuel (layout `free` + zone `hidden`, `fields`, `camera`, `views`…). Sinon, présente à l'utilisateur (AskUserQuestion) une proposition courte :
- le besoin, et l'étape du storyboard qui le montre ;
- l'extension proposée, sous forme de **l'extrait JSON** qu'écrira le scénario ;
- les fichiers touchés ;
- les autres jeux qui pourraient en profiter (une extension doit rester **générique**).

Ne code qu'après accord. Si plusieurs besoins, traite-les un par un.

## 2. Principes

- **Générique, jamais spécifique à un jeu** : pas de `if (slug === 'wingspan')`, pas de vocabulaire d'un jeu dans le code (« habitat », « mouton » ne vont que dans les données). Nomme les concepts d'après la forme (`split: "bands"`), pas d'après le jeu.
- **Données d'abord** : la nouvelle capacité est un champ facultatif du format, avec un défaut qui ne change rien aux scénarios existants. Les jeux existants doivent s'afficher **à l'identique**.
- **États, pas animations** : le scénario décrit des états ; le lecteur déduit les animations du passage d'un état à l'autre.
- **Visuels abstraits** : formes, couleurs, symboles courts. Les visuels officiels (`image`, quand une licence ou un accord le permet) se posent par-dessus et ne remplacent jamais le dessin abstrait, qui doit rester complet et lisible seul. Pense aux daltoniens (motif en plus de la couleur).
- **Tout texte visible est traduit** (`{ fr, en }`), et l'UI passe par `player/src/ui/i18n.ts`.
- **Ciblable** : si la capacité crée de nouvelles parties visibles, elles doivent pouvoir être visées par `highlight`, `arrows`, `callouts` et `camera` (voir `shapeOf`/`ringOf`/`bboxOf` dans `board.ts`).
- **Mobile** : vérifie la capacité en `--mobile` (caméra automatique sous 640 px).
- Pas de nouvelle dépendance sans accord.

## 3. Chaîne complète

Une capacité n'est finie que quand **toute la chaîne** est faite (détail dans [architecture.md](references/architecture.md#chaîne-dune-capacité)) :

1. `schema/scenario.schema.json` : le champ, ses valeurs, sa description en français.
2. `player/src/scenario.ts` : types miroirs (même nom, même forme) et géométrie pure (positions, polygones des parties, cibles).
3. Rendu : `player/src/render/board.ts` / `design.ts` / `highlight.ts`.
4. `scripts/validate.ts` : erreurs pour ce qui casserait l'affichage, avertissements pour ce qui est probablement une erreur de mise en scène, et vérifications de règle génériques si la capacité en permet (comme `match` ou `hex.rules`).
5. `skills/regle-du-jeu/references/scenario-format.md` : documentation avec un extrait JSON, et une ligne dans le tableau « Mises en scène selon le jeu » si c'est une recette réutilisable.
6. Démonstration : un petit cas dans `games/demo/scenario.json` si la capacité est générale (sinon, le jeu qui la motive suffit).

## 4. Vérifier

```
bin/rdj npm run typecheck
bin/rdj npm run validate                          # TOUS les jeux : non-régression
RDJ_IMAGE=playwright bin/rdj npm run snapshot -- demo
RDJ_IMAGE=playwright bin/rdj npm run snapshot -- <slug> --steps <étapes concernées> --mobile
```

- Ouvre les captures de la nouvelle capacité (Read) : rendu, mise en valeur de ses parties, desktop et mobile.
- **Non-régression** : pour chaque jeu existant dont le rendu peut être touché (même composant, même layout), recapture quelques étapes représentatives et compare aux captures d'avant ta modification (fais-les avant de commencer si le changement touche au rendu commun).
- `validate` doit rester sans erreur sur tous les jeux ; un nouvel avertissement sur un jeu existant doit être justifié ou corrigé.

## 5. Compte rendu

Capacité ajoutée (extrait JSON), fichiers touchés, vérifications faites (avec les jeux recapturés), limites connues. Indique au skill `regle-du-jeu` (ou à l'utilisateur) qu'il peut reprendre l'écriture du scénario. Ne lance pas `git commit` sauf demande explicite.
