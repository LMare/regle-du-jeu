# Pipeline détaillé

## Modes

| | `rapide` | `valide` |
|---|---|---|
| Sources | 1 source officielle suffit si complète | ≥ 2 sources croisées |
| Point d'arrêt n°1 (règles) | non | **oui** |
| Point d'arrêt storyboard | seulement s'il y a des besoins moteur | **oui** |
| Validation schéma + sémantique | **oui** (bloquante) | **oui** (bloquante) |
| Relecture des captures | une par chapitre + étapes avec flèches/bulles | toutes, + passage mobile |
| Relecteur naïf | une passe | jusqu'à ce qu'il n'y ait plus de point bloquant |
| Point d'arrêt n°2 (tutoriel) | non | **oui** |

En mode `rapide`, ne pose aucune question après le choix du mode, sauf blocage réel (jeu introuvable, ambiguïté d'édition majeure).

## Gabarit `sources.md`

```markdown
# Sources — <Titre du jeu>

| id | Titre | Lien / fichier | Langue | Consulté le | Couvre |
|----|-------|----------------|--------|-------------|--------|
| s1 | Règle officielle (éditeur) | https://… | fr | 2026-12-04 | tout |
| s2 | Fiche BoardGameGeek | https://… | en | 2026-12-04 | matériel, nb joueurs |

## Édition décrite
<édition, année, éditeur ; variantes ignorées>

## Droits
Règles reformulées ; aucun texte ni visuel officiel reproduit.

## Droits des visuels
Verdict : réutilisables / non / inconnu. Licence (ex. CC BY 4.0) ou accord éditeur, où elle est écrite (source, page, lien), attribution demandée (auteurs, illustrateurs).

## Inventaire des visuels
| Composant | Source, page / fichier | Vue | Qualité | Remarque |
|-----------|------------------------|-----|---------|----------|
| Tuile ingrédient | s1 p.6, p06-066 | à plat | ~90 px par tuile | 2 sur 6 seulement |
| Plateau personnel | s1 p.4, p04-041 | biais, rendu 3D | moyenne | à redresser ; photo de face : à chercher |
```

## Gabarit `rules.md`

```markdown
# Règles — <Titre du jeu>

## But du jeu
- … [s1 p.1]

## Matériel
- … [s1 p.1]

## Anatomie des composants
<Pour chaque type de carte / tuile / plateau dont le dessin compte pour la règle : forme, découpage, ce que porte chaque partie, ce qui la borde, comment deux composants se raccordent. Un lecteur qui n'a jamais vu le jeu doit pouvoir en dessiner un.>
- … [s1 p.2 illustration]

## Mise en place
1. … [s1 p.2]

## Tour de jeu
1. … [s1 p.2]

## Cas particuliers
- … [s1 p.3]

## Fin de partie et score
- … [s1 p.4]

## Vocabulaire
| FR | EN | Sens |
|----|----|------|
| … | … | … |

## Points incertains
- <contradiction / flou> — choix retenu : … (raison)
```

## Gabarit `storyboard.md`

```markdown
# Storyboard — <Titre du jeu>

## Partie d'exemple
- Joueurs : Alice (p1, rouge), Bruno (p2, bleu).
- Composants montrés : <liste réduite, avec valeurs choisies et pourquoi : « le 41 pour illustrer… »>.
- Déroulé : <la partie en quelques lignes, de la mise en place au score final, avec les nombres>.

## Plateau
<repère (1000×640), liste des zones avec rect approximatif et rôle ; croquis ASCII si utile>

## Représentation des composants
| Type | Représentation (format) | Ce qui doit se voir |
|------|-------------------------|---------------------|
| Carte oiseau | `fields` : coût, points, habitat, pouvoir | coût et pouvoir ciblables |

## Étapes
### goal
| id | Bouge | Mis en valeur / flèches / bulles | Cadrage | Narration (FR) | Règle |
|----|-------|----------------------------------|---------|----------------|-------|
| goal-win | — | `score` | — | « Celui qui… » | [s1 p.1] |

### turn — section « Marchand » (une sous-section par section du menu)
| id (titre) | Temps : phrase de départ → ce qui bouge | Mis en valeur | Narration (FR) | Règle |
|----|----|----|----|----|
| turn-trader-bruno (Bruno vend) | 0 : rôle pris · « Bruno y vend » → indigo au commerce, puis doublons | `th`, `gold-p2` | « Bruno prend le Marchand. … » | [s1 p.5] |

### components
…

## Besoins moteur
<vide si le format suffit. Sinon, pour chaque besoin : ce qui manque, étapes concernées, extrait JSON souhaité, contournement possible et pourquoi il ne suffit pas.>

## Vérification
<script qui rejoue la partie (games/<slug>/gen.py pour un gros jeu, sinon script jetable) ; ce qu'il contrôle>
```

## Recherche web

- Requêtes : `"<jeu>" règles pdf`, `"<jeu>" rules pdf`, `"<jeu>" <éditeur> règle du jeu`.
- Préfère les PDF hébergés par l'éditeur. Les sites de revente / blogs servent seulement à recouper.
- Si une page refuse la lecture automatique, passe à une autre source.

## Après génération

- Les captures (`.snapshots/`) ne sont pas versionnées.
- `audio/` est versionné quand il existe (manifest + mp3).
- Ne lance pas `git commit` sauf demande explicite.
