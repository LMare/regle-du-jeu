---
name: regle-du-jeu
description: Produit le tutoriel interactif d'un jeu de société (scénario JSON pas-à-pas, plateau abstrait animé, narration FR/EN, audio) à partir de ses règles (PDF fourni et/ou recherche web). Utiliser quand l'utilisateur veut « faire les règles de <jeu> », générer/mettre à jour le tutoriel d'un jeu, ou lance /regle-du-jeu.
argument-hint: <nom du jeu> [--mode rapide|valide] [--pdf <chemin>] [--slug <slug>]
---

# Règle du jeu — production d'un tutoriel

Tu produis les **données** d'un tutoriel pour un jeu de société. Le rendu est assuré par le lecteur commun (`player/`) : tu n'écris **jamais** de HTML/CSS/JS pour un jeu. Tout ce qui change d'un jeu à l'autre est dans `games/<slug>/`.

Arguments reçus : `$ARGUMENTS`

## 0. Préparation

1. Travaille à la racine du dépôt *regle-du-jeu* (le dossier qui contient `schema/scenario.schema.json` et `bin/rdj`). Si ce n'est pas le répertoire courant, demande son chemin.
2. Toutes les commandes Node passent par `bin/rdj` (Node local, sinon Docker) :
   - `bin/rdj npm install` (si `node_modules/` absent)
   - `bin/rdj npm run validate -- games/<slug>`
   - `RDJ_IMAGE=playwright bin/rdj npm run snapshot -- <slug> [--lang en] [--mobile]`
   - `bin/rdj npm run tts -- <slug>`
3. Analyse les arguments :
   - **jeu** (obligatoire) ; **slug** = nom en kebab-case ASCII (`6-qui-prend`, `les-aventuriers-du-rail`) sauf `--slug`.
   - **mode** : `rapide` ou `valide`. S'il manque, demande-le avec AskUserQuestion (`valide` recommandé pour un nouveau jeu).
   - **pdf** : règle fournie. Les deux sources peuvent se combiner (PDF prioritaire, web en complément).
4. Si `games/<slug>/` existe déjà, lis-le et demande s'il faut repartir de zéro ou l'améliorer.
5. Lis les références avant d'écrire : [scenario-format.md](references/scenario-format.md) (obligatoire), [writing-guide.md](references/writing-guide.md) (obligatoire), [pipeline.md](references/pipeline.md) (détail des phases et gabarits).

## 1. Sources → `games/<slug>/sources.md`

- PDF fourni : lis-le en entier (skill pdf si besoin).
- Sinon / en plus : WebSearch puis WebFetch. Priorité : règle officielle de l'éditeur (PDF ou page), puis sites de référence (BoardGameGeek pour la fiche, sites de règles). Croise **au moins 2 sources** pour les points ambigus.
- Note pour chaque source : id court (`s1`, `s2`…), titre, URL ou fichier, date d'accès, langue, et ce qu'elle couvre.
- Variantes / éditions : identifie l'édition décrite ; ignore les variantes avancées sauf demande.

## 2. Règles → `games/<slug>/rules.md`

Extraction structurée **reformulée** (jamais de copier-coller de paragraphes officiels) : But · Matériel · **Anatomie des composants** · Mise en place · Tour de jeu · Cas particuliers · Fin de partie & score. Chaque point porte sa référence `[s1 p.3]`. Liste en fin de fichier les **points incertains** (contradictions entre sources, règles floues).

**Anatomie des composants** : décris ce qui est *dessiné* sur chaque type de composant dès que la règle en dépend (côtés à raccorder, zones, symboles par partie, bords). Regarde les illustrations des règles (PDF scannés : convertis les pages en images et lis-les) ; le texte seul ne suffit pas. Si un mot clé de la règle reste flou parce que tu ne vois pas le matériel (« enclos fermé », « route complète », « côté correspondant »…), c'est un manque d'anatomie, pas un simple point incertain.

**Matériel inhabituel → point d'arrêt, même en mode `rapide`** : si l'anatomie est incertaine, ou si la mécanique centrale repose sur le dessin des composants (jeux de tuiles, de pose, de connexion), présente l'anatomie à l'utilisateur et demande validation (AskUserQuestion) avant d'aller plus loin.

**Mode `valide` → point d'arrêt n°1** : résume les règles (10 lignes max) et les points incertains, puis demande validation avec AskUserQuestion (Valider / Corriger : préciser quoi). Applique les corrections avant de continuer.

## 3. Mise en scène

Conçois le tutoriel avant d'écrire le JSON (garde-le en tête ou en brouillon) :
- **Chapitres** dans cet ordre (ids fixes, omettre ceux qui ne servent pas) : `goal`, `components`, `setup`, `turn`, `special`, `end`.
- **Partie d'exemple** : 2 à 4 joueurs fictifs (`Alice`, `Bruno`, `Chloé`, `David`), un nombre réduit de composants (seulement ce qui est montré), des valeurs choisies pour illustrer chaque règle — y compris les cas particuliers.
- **Une action ou une idée = une étape.** Viser 15 à 40 étapes. Chaque étape change le plateau ou met quelque chose en valeur.
- **Plateau** : repère 1000×640 par défaut ; zones calculées selon les tailles de [scenario-format.md](references/scenario-format.md#dimensionner-les-zones). Garde l'action **locale** (la caméra mobile zoome sur les éléments mis en valeur).
- **Représentation des composants** : pour chaque type, choisis comment le format le dessine. Si la règle dépend du dessin, utilise `design` (+ `terrains`) et un quadrillage `cells` avec `match: "edges"` ([scenario-format.md](references/scenario-format.md#cartes-dessinées-design)). Montre les notions spatiales (enclos, forêt, route…) en mettant en valeur les **parties** de cartes (`"<carte>:<côté>"`).
- **La partie d'exemple doit respecter la règle à chaque étape**, pas seulement à la fin : chaque pose, chaque pioche (nombre de cartes), chaque score. Le validateur contrôle ce qui est générique (raccords des côtés, contact avec une carte posée). Pour le reste, écris un petit script jetable (hors du dépôt) qui **rejoue toutes les étapes** et vérifie chaque règle de `rules.md` : régions, enclos, nombre de cartes piochées, totaux. Fais correspondre la narration aux résultats.
- **Lis les règles de pose au mot près** : « les dessins correspondent » ne veut pas dire « même terrain » si les dessins portent aussi des couleurs ou des symboles. Dans le doute, demande.
- **Le format ne suffit pas pour la mécanique centrale ? Arrête-toi** : dis à l'utilisateur ce qui manque et propose une extension du lecteur, au lieu de produire un tutoriel qui ne montre pas la règle. Les contournements (zone `info`, bulle) ne valent que pour des règles secondaires.

## 4. Scénario → `games/<slug>/scenario.json`

Écris le fichier conforme à `schema/scenario.schema.json` (commence par `"$schema": "../../schema/scenario.schema.json"`). Puis boucle :

```
bin/rdj npm run validate -- games/<slug>
```

Corrige **toutes les erreurs** et traite les avertissements (chevauchements, débordements, étapes sans source, narrations trop longues) jusqu'à un résultat propre. Ne passe jamais à la suite avec des erreurs.

## 5. Relecture visuelle

```
RDJ_IMAGE=playwright bin/rdj npm run snapshot -- <slug>
```

Ouvre les captures (`games/<slug>/.snapshots/*.png`, outil Read) : toutes en mode `valide`, au minimum une par chapitre et toutes celles avec flèches/bulles en mode `rapide`. Vérifie : lisibilité, composants qui se chevauchent ou débordent, contours dorés collés les uns aux autres (espace les composants mis en valeur), bulles qui masquent l'action ou se chevauchent entre elles, bulles d'une même étape mal alignées, cohérence texte ↔ plateau (la carte citée est bien celle mise en valeur), progression logique. Pose-toi surtout la question : **quelqu'un qui n'a jamais vu le jeu reconnaîtrait-il le matériel, et comprendrait-il la règle rien qu'en regardant le plateau ?** Si non, c'est un défaut bloquant, pas un détail. Corrige puis recapture les étapes touchées (`--steps id1,id2`). Fais un passage `--mobile` sur quelques étapes.

**Mode `valide` → point d'arrêt n°2** : donne à l'utilisateur la commande pour voir le tutoriel (`RDJ_PORT=5173 bin/rdj npm run dev` puis `http://localhost:5173/?game=<slug>`), le nombre d'étapes par chapitre, et demande validation (Valider / Corriger : préciser quoi).

## 6. Audio

```
RDJ_IMAGE=tts bin/rdj npm run tts -- <slug>
```

Génère un mp3 par étape et par langue avec **Piper** (local, gratuit ; voix `fr_FR-siwis-medium` et `en_US-lessac-medium`, téléchargées au premier usage). Le script est incrémental : seules les narrations modifiées sont régénérées. **Relance-le après chaque modification de narration.** Écoute 2 ou 3 fichiers si tu peux, et vérifie surtout que les nombres et les noms propres sont bien prononcés. Sinon, reformule la narration (par exemple « sept » au lieu de « 7 » si besoin) et régénère. Un fournisseur cloud (`TTS_PROVIDER=openai`) existe pour plus tard : ne l'utilise que si l'utilisateur le demande.

## 7. Compte rendu

Termine par : chemin du dossier, nombre de chapitres/étapes, sources utilisées, points incertains restants, avertissements non résolus (avec la raison), commande pour lancer le lecteur.

## Règles absolues

- **Droits** : reformule toujours ; cite les sources (`game.sources` + `sourceRefs` par étape). Pas d'image officielle : `image` reste `null` (réservé aux accords éditeurs).
- **Fidélité** : n'invente aucune règle. En cas de doute, choisis la lecture de la règle officielle et note le doute dans `rules.md`.
- **Langues** : chaque texte existe en `fr` **et** `en` (`game.languages: ["fr", "en"]`). L'anglais est une vraie rédaction, pas un calque ; utilise le nom officiel anglais du jeu et du vocabulaire si tu le connais (ex. *6 qui prend!* = *Take 5* / *6 nimmt!*).
- **Données seulement** : ne modifie pas `player/`, `schema/` ni `scripts/` pendant la production d'un jeu. Si le format ne permet pas de montrer une règle secondaire, contourne au mieux (zone `info`, bulle) et signale le manque dans le compte rendu. Si c'est la mécanique centrale, arrête-toi et demande (voir § 3) : l'extension du lecteur se fait à part, avec l'accord de l'utilisateur.
- **Vocabulaire** : nomme le matériel comme les joueurs le nomment (demande en cas de doute) ; la règle officielle peut employer un terme moins parlant (ex. « pions » pour des cartes terrain).
