# Pipeline détaillé

## Modes

| | `rapide` | `valide` |
|---|---|---|
| Sources | 1 source officielle suffit si complète | ≥ 2 sources croisées |
| Point d'arrêt n°1 (règles) | non | **oui** |
| Validation schéma + sémantique | **oui** (bloquante) | **oui** (bloquante) |
| Relecture des captures | une par chapitre + étapes avec flèches/bulles | toutes, + passage mobile |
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

## Points incertains
- <contradiction / flou> — choix retenu : … (raison)
```

## Recherche web

- Requêtes : `"<jeu>" règles pdf`, `"<jeu>" rules pdf`, `"<jeu>" <éditeur> règle du jeu`.
- Préfère les PDF hébergés par l'éditeur. Les sites de revente / blogs servent seulement à recouper.
- Si une page refuse la lecture automatique, passe à une autre source.

## Après génération

- Les captures (`.snapshots/`) ne sont pas versionnées.
- `audio/` est versionné quand il existe (manifest + mp3).
- Ne lance pas `git commit` sauf demande explicite.
