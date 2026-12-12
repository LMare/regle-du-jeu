---
name: regle-du-jeu
description: Produit le tutoriel interactif d'un jeu de société (scénario JSON pas-à-pas, plateau abstrait animé, narration FR/EN, audio) à partir de ses règles (PDF fourni et/ou recherche web). Utiliser quand l'utilisateur veut « faire les règles de <jeu> », générer/mettre à jour le tutoriel d'un jeu, ou lance /regle-du-jeu.
argument-hint: <nom du jeu> [--mode rapide|valide] [--pdf <chemin>] [--slug <slug>] [--art [--force]]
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
   - **art** : habiller le tutoriel avec les visuels officiels (§ Visuels officiels). Sans `--art`, tout reste abstrait. `--art` sur un jeu qui existe déjà : fais seulement l'habillage, sans refaire la règle ni le storyboard. `--force` (avec `--art`) : habiller même sans licence libre (accord particulier ou simple test, voir § Visuels officiels).
4. Si `games/<slug>/` existe déjà, lis-le et demande s'il faut repartir de zéro ou l'améliorer. S'il contient un `gen.py`, c'est lui qu'on modifie (voir Règles absolues).
5. Lis les références avant d'écrire : [scenario-format.md](references/scenario-format.md) (obligatoire), [writing-guide.md](references/writing-guide.md) (obligatoire), [pipeline.md](references/pipeline.md) (détail des phases et gabarits).

## 1–2. Sources et règles → sous-agent `lecteur-regles`

Délègue la lecture au sous-agent **`lecteur-regles`** (outil Agent). Il lit le PDF et regarde ses illustrations dans son propre contexte, puis écrit `games/<slug>/sources.md` et `games/<slug>/rules.md`. Les pages en images ne passent donc pas dans ton contexte. Donne-lui : nom du jeu, slug, chemin absolu du PDF éventuel, mode, et les consignes connues (édition, variantes). S'il n'est pas disponible, fais ce travail toi-même en suivant `agents/lecteur-regles.md`.

`rules.md` contient : But · Matériel · **Anatomie des composants** · Mise en place · Tour de jeu · Cas particuliers · Fin de partie & score · Vocabulaire FR/EN · Points incertains, chaque point avec sa référence `[s1 p.3]`.

À son retour, **lis `rules.md` en entier** : c'est ta source pour toute la suite. Vérifie surtout l'anatomie. Si un mot clé de la règle reste flou parce qu'on ne voit pas le matériel (« enclos fermé », « route complète », « côté correspondant »…), c'est un manque d'anatomie, pas un simple point incertain : relance l'agent avec une question précise.

**Questions de l'agent** : il ne peut pas interroger l'utilisateur. Pose ses « Questions pour l'utilisateur » avec AskUserQuestion, puis fais corriger `rules.md` (relance l'agent avec les réponses, ou corrige toi-même si c'est court).

**Matériel inhabituel → point d'arrêt, même en mode `rapide`** : si l'anatomie est incertaine, ou si la mécanique centrale repose sur le dessin des composants (jeux de tuiles, de pose, de connexion), présente l'anatomie à l'utilisateur et demande validation (AskUserQuestion) avant d'aller plus loin.

**Mode `valide` → point d'arrêt n°1** : résume les règles (10 lignes max) et les points incertains, puis demande validation avec AskUserQuestion (Valider / Corriger : préciser quoi). Applique les corrections avant de continuer.

## Visuels officiels (`--art`) → sous-agent `extracteur-visuels`

`lecteur-regles` remplit toujours « Droits des visuels » et « Inventaire des visuels » dans `sources.md`. Avec `--art` :

1. **Droits** : lis le verdict. Licence libre vérifiée → `game.artRights: "licence"`. Ni licence libre ni accord noté → sans `--force`, arrête l'habillage, explique pourquoi à l'utilisateur, et continue en abstrait. Avec `--force`, demande la raison (AskUserQuestion) :
   - **accord de l'éditeur ou de l'auteur** : note dans « Droits des visuels » de `sources.md` qui l'a donné, quand, sous quelle forme (courriel, contrat) et pour quel usage ; `game.artRights: "accord"` ;
   - **test privé** : `game.artRights: "test"`. Le build ne publie pas les images (le lecteur retombe sur l'abstrait), la vidéo les masque sauf `--test-art`, le validateur le rappelle. Dis à l'utilisateur de ne pas commiter les images dans un dépôt public.
   Dans tous les cas, `game.credits` reste obligatoire (auteurs et illustrateurs).
2. **En parallèle** : lance **`extracteur-visuels`** (outil Agent, en arrière-plan) dès le retour de `lecteur-regles`, avec le slug (et, avec `--force`, la raison retenue : il ne s'arrêtera pas sur la licence). Pendant qu'il extrait, redresse et mesure, écris le storyboard (§ 3) : il ne dépend pas des mesures. Gros jeu (plus de 30 visuels) : tu peux lancer deux extracteurs sur des listes de composants séparées (plateaux d'un côté, cartes et tuiles de l'autre).
3. **Avant d'écrire la mise en page** (§ 4) : attends son compte rendu et lis `games/<slug>/art.md`. Les **dimensions viennent de ses mesures** (`images/mesures.json`) : tuiles à la taille des empreintes imprimées, espacement du quadrillage, proportions des cartes. Recaler après coup coûte plus cher : il faut retailler tout le plateau.
4. Pose les images et `game.credits` ([scenario-format.md](references/scenario-format.md#visuels-officiels-image)). Dans un générateur, lis `images/mesures.json` au lieu de recopier les nombres.
5. Relecture visuelle (§ 5) avec et sans `?art=0` : le rendu abstrait doit rester juste. Vérifie que les pièces recouvrent exactement les empreintes (pas de trait du plateau visible autour) et qu'aucune image ne déborde sur un titre.

L'agent ne lit pas les images en grand, il travaille à partir de l'inventaire avec `scripts/art-tools.py`. Ne lui demande pas de revoir le PDF entier. Ce qui manque reste abstrait : signale-le dans le compte rendu (« une photo de face du plateau aiderait »).

## 3. Mise en scène → `games/<slug>/storyboard.md`

Conçois le tutoriel **par écrit** avant d'écrire le JSON, selon le gabarit de [pipeline.md](references/pipeline.md#gabarit-storyboardmd) : partie d'exemple, plan du plateau, représentation de chaque type de composant, puis une ligne par étape (id, ce qui bouge, ce qui est mis en valeur, cadrage, narration FR). L'anglais s'écrit au moment du JSON. Ce fichier est le plan de travail : le JSON doit le suivre, et tu le mets à jour si tu changes de plan.

- **Chapitres** dans cet ordre (ids fixes, omettre ceux qui ne servent pas) : `goal`, `components`, `setup`, `turn`, `special`, `end`.
- **Sections** : un chapitre de plus de 6 à 8 étapes se découpe en sections (un rôle, une action, un moment : « Paysan », « Fin du tour »), chaque étape y porte un titre court ([scenario-format.md](references/scenario-format.md#menu-à-trois-niveaux-sections)).
- **L'image suit la voix** : un geste se voit quand la phrase qui le dit se termine, jamais avant que la voix l'annonce. Écris une phrase par geste, contrainte d'abord et geste en dernier (« elle doit prendre le plus grand navire pour charger ses deux cafés »), et cale chaque geste sur la fin de sa phrase (`beats` avec `"end": true`). L'état de départ de l'étape reste visible pendant la première phrase : c'est valable aussi pour les étapes à un seul geste (fin de phase, vente, décompte). À l'inverse, une **mise en valeur ou une bulle** s'allume au **début** de la phrase qui nomme l'objet (temps sans `end`) : quand une étape cite plusieurs objets (« le port… Le petit entrepôt… »), mets chacun dans sa phrase et donne-lui son temps. Vérifie sur la capture qu'aucune bulle ne cache la carte dont elle parle. **Changement de point de vue** (bascule vers le domaine d'un autre joueur, ou caméra qui part ailleurs) : la voix l'annonce (« Passons au domaine de Chloé ») et le plateau qui arrive est mis en valeur ; le lecteur ajoute de lui-même les flèches d'échange ⇄ et joue la caméra avant les pièces ([scenario-format.md](references/scenario-format.md#temps-synchronisés-avec-la-voix-beats), [writing-guide.md](references/writing-guide.md)). **Une phrase, ses mises en valeur** : chaque temps remplace ce qui est allumé ; dans une énumération (« Pivoter… Échanger… Pousser… »), l'élément précédent et sa bulle s'éteignent quand la phrase suivante commence. Ne garde un élément allumé que si la nouvelle phrase en parle encore. **Un geste en fin de phrase s'annonce** : ajoute un temps au début de la même phrase (même `at`, sans `end`) qui allume la pièce, son origine et sa destination, puis le temps `end` qui la fait bouger. Si la phrase précédente finit par un geste, ce début de phrase tombe au même instant : mets ces mises en valeur dans le temps du geste précédent, à la place des siennes : le geste qui se termine a déjà été annoncé, la voix est passée à la phrase suivante. Un `gen.py` le fait d'office (`scripts/rdjgen.py`, `Builder.step`). Le validateur signale les accumulations et les gestes non annoncés.
- **Partie d'exemple** : 2 à 4 joueurs fictifs (`Alice`, `Bruno`, `Chloé`, `David`), un nombre réduit de composants (seulement ce qui est montré), des valeurs choisies pour illustrer chaque règle — y compris les cas particuliers.
- **Une action ou une idée = une étape.** Viser 15 à 40 étapes. Chaque étape change le plateau ou met quelque chose en valeur.
- **Plateau** : repère 1000×640 par défaut ; zones calculées selon les tailles de [scenario-format.md](references/scenario-format.md#dimensionner-les-zones). Garde l'action **locale** (la caméra mobile zoome sur les éléments mis en valeur).
- **Range le matériel commun en blocs selon leur rôle**, chacun dans un cadre (zone `group`) au titre explicite : par exemple « domaines des joueurs », « choix en cours » (rôles, cartes à prendre), « état de la phase » (ce qui se remplit et se vide pendant le tour : navires, marché du tour), « réserve » (pioches, défausses, banque, jetons), « plateau des bâtiments / cartes à acheter ». Ce qui appartient à un joueur (rôle choisi, premier joueur) va près de son domaine. Une étape du chapitre `components` présente ces blocs. Reprends l'orientation du vrai matériel (ce qui est en haut sur le plateau du jeu reste en haut) ; demande en cas de doute.
- **Structure du tour** : si le jeu distingue tour, manche et phase, définis chaque niveau dans une étape (« un tour = … », « une phase = … ») et nomme-les toujours pareil. Chaque **fin de phase** qui remet du matériel en place (pioche retournée, bateau rempli, marché vidé, défausse) a **sa propre étape**, titrée « Fin de phase : <rôle> ». La fin du tour (bonus sur ce qui n'a pas été choisi, rangement) et le **changement de premier joueur** ont aussi chacun leur étape.
- **Un geste à la fois, comme à la table** : dans une étape où plusieurs choses bougent (rôle pris, puis marchandise vendue, puis argent reçu ; ou un joueur après l'autre), donne l'ordre avec `sequence`. Et ne fais bouger que ce que le joueur bouge vraiment : dans les zones qui reçoivent et perdent des pièces (marché, cases communes, réserve personnelle), utilise des places fixes (`slots`) pour qu'une pièce qui arrive ou part ne décale pas les autres, et dessine les emplacements vides (`places`) quand la zone a une capacité (navire, marché) ([scenario-format.md](references/scenario-format.md#ordre-des-mouvements-sequence-par-étape)).
- **Rien n'apparaît ni ne disparaît sans origine** : chaque pièce gagnée vient d'un composant visible de la réserve (`source`), chaque carte ou tuile achetée part de sa place au marché (`source` = la tuile du marché, ou déplacement de la tuile elle-même), chaque élément défaussé va dans une zone de défausse visible (déplacement, pas suppression). Une pioche face cachée sert de source aux cartes retournées.
- **Beaucoup de types de composants à présenter** (bâtiments, cartes de pouvoir…) : en plus de leur place en jeu, prévois une vue **catalogue plein plateau** dans `components` (recette dans [scenario-format.md](references/scenario-format.md#mises-en-scène-selon-le-jeu)), avec des tuiles grand format et un descriptif complet ; le plateau de jeu peut alors garder des tuiles réduites.
- **Informations cachées** : si la règle cache des cartes (mains, objectifs), applique la convention de [scenario-format.md](references/scenario-format.md#informations-cachées) : zones `secret: true` (œil barré), cartes du joueur suivi face visible, celles des autres face cachée, et la voix le dit une fois à la mise en place. Ne mélange pas les conventions d'une étape à l'autre.
- **Représentation des composants** : pour chaque type, choisis comment le format le dessine. Si la règle dépend du dessin, utilise `design` (+ `terrains`) et un quadrillage `cells` avec `match: "edges"` ([scenario-format.md](references/scenario-format.md#cartes-dessinées-design)). Montre les notions spatiales (enclos, forêt, route…) en mettant en valeur les **parties** de cartes (`"<carte>:<côté>"`).
- **La partie d'exemple doit respecter la règle à chaque étape**, pas seulement à la fin : chaque pose, chaque pioche (nombre de cartes), chaque score. Le validateur contrôle ce qui est générique (raccords des côtés, contact avec une carte posée). Pour le reste, écris dès le storyboard un script qui **rejoue toutes les étapes** et vérifie chaque règle de `rules.md` : régions, enclos, nombre de cartes piochées, totaux. Les nombres de la narration viennent de lui. Relance-le sur le JSON final. Petit jeu : un script de vérification jetable suffit. Gros jeu : c'est le générateur `games/<slug>/gen.py` (voir Règles absolues).
- **Fin de partie crédible** : l'état final montre une condition de fin réellement atteinte (réserve vide, plateau rempli…), dite par la voix et mise en valeur, et les domaines de **tous** les joueurs remplis en cohérence avec le décompte (le script le vérifie). Un plateau vide chez les autres joueurs fait croire que la partie n'a pas eu lieu.
- **Lis les règles de pose au mot près** : « les dessins correspondent » ne veut pas dire « même terrain » si les dessins portent aussi des couleurs ou des symboles. Dans le doute, demande.
- **Le format ne suffit pas pour la mécanique centrale ? Arrête-toi** : remplis la section « Besoins moteur » du storyboard (ce qui manque, étapes concernées, extrait JSON souhaité), dis-le à l'utilisateur et propose de lancer le skill **`moteur-rdj`** (avec son accord) au lieu de produire un tutoriel qui ne montre pas la règle. Reprends ensuite ici avec le format étendu. Les contournements (zone `info`, bulle) ne valent que pour des règles secondaires.

**Point d'arrêt storyboard** (mode `valide`, et dans tous les modes s'il y a des besoins moteur) : donne le nombre d'étapes par chapitre, la partie d'exemple en 3 lignes, les besoins moteur éventuels, et le chemin du fichier ; demande validation (Valider / Corriger : préciser quoi). C'est le moment le moins coûteux pour changer de plan.

## 4. Scénario → `games/<slug>/scenario.json`

Traduis le storyboard en un fichier conforme à `schema/scenario.schema.json` (commence par `"$schema": "../../schema/scenario.schema.json"`), étape par étape, en rédigeant l'anglais. Puis boucle :

```
bin/rdj npm run validate -- games/<slug>
```

Corrige **toutes les erreurs** et traite les avertissements (chevauchements, débordements, étapes sans source, narrations trop longues) jusqu'à un résultat propre. Ne passe jamais à la suite avec des erreurs.

## 5. Relecture visuelle

```
RDJ_IMAGE=playwright bin/rdj npm run snapshot -- <slug>
```

Ouvre les captures (`games/<slug>/.snapshots/*.png`, outil Read) : toutes en mode `valide`, au minimum une par chapitre et toutes celles avec flèches/bulles en mode `rapide`. Vérifie : lisibilité, composants qui se chevauchent ou débordent, contours dorés collés les uns aux autres (espace les composants mis en valeur), bulles qui masquent l'action ou se chevauchent entre elles, bulles d'une même étape mal alignées, cohérence texte ↔ plateau (la carte citée est bien celle mise en valeur), progression logique. Pose-toi surtout la question : **quelqu'un qui n'a jamais vu le jeu reconnaîtrait-il le matériel, et comprendrait-il la règle rien qu'en regardant le plateau ?** Si non, c'est un défaut bloquant, pas un détail. Corrige puis recapture les étapes touchées (`--steps id1,id2`). Fais un passage `--mobile` sur quelques étapes.

**Cohérence narration ↔ mises en valeur, temps par temps** : lance `bin/rdj npm run -s beats -- <slug>` (et `--lang en` si l'anglais a ses propres temps). Le tableau donne, pour chaque temps, la phrase qui le déclenche (début ou fin de phrase), ce qui est allumé, les bulles, les flèches, la caméra et ce qui bouge, avec des noms lisibles. Relis-le ligne par ligne. C'est le seul moyen de voir les mises en valeur des temps intermédiaires, que les captures (état final) ne montrent pas :
- **chaque lieu ou pièce que la phrase cite** (« de la réserve », « le bateau », « sa fiole ») est allumé dès le début de cette phrase, pas seulement à sa fin ;
- **le plus précis possible** : la pièce plutôt que sa zone, la partie de carte plutôt que la carte, quand la phrase parle de cette pièce ou de cette partie ;
- **rien en trop** : rien ne reste allumé d'une phrase précédente si la phrase en cours n'en parle plus, et rien n'est allumé que la phrase ne cite pas ;
- **pas deux contours au même endroit** : une pièce et la zone qui la contient ne s'allument pas ensemble quand la pièce remplit la zone (place unique, case) ; pour un déplacement annoncé, la pièce allumée montre l'origine, n'allume en plus que la destination ; quand la phrase suivante commence, tout s'éteint sauf ce qu'elle cite ;
- **chaque déplacement** a son origine et sa destination allumées ;
- **les mots de lieu** de la phrase correspondent à la disposition actuelle (après un réaménagement du plateau, relis le tableau).

Une mise en valeur sur le mauvais élément est un défaut bloquant. Pour un cas douteux (la ligne ne suffit pas à juger), capture seulement ces étapes avec leurs temps : `snapshot -- <slug> --steps a,b --beats`. Ne capture pas tous les temps de tout le jeu : c'est coûteux et le tableau suffit presque toujours. Le validateur ajoute des contrôles mécaniques (déplacement sans origine ni destination allumées, zone allumée alors que seule une de ses pièces change, temps trop serré pour son animation) ; `snapshot` liste les bulles sans place libre. Traite-les comme les autres avertissements.

**Relecture naïve** : une fois tes corrections faites, recapture tout le tutoriel en français et lance le sous-agent **`relecteur-naif`** (outil Agent) en lui donnant la liste des captures à lire (chemins absolus de `games/<slug>/.snapshots/desktop-fr-*.png`, obtenus avec `ls` : le dossier est ignoré par git, une recherche de fichiers peut ne pas le voir). Ne lui donne **aucune** explication de la règle : il ne doit connaître que l'écran. Compare son « jeu tel que je l'ai compris » à `rules.md` : chaque règle absente, fausse ou mal chiffrée dans son explication est un défaut **bloquant** de l'étape correspondante, même si la capture te semblait correcte. Corrige, recapture, et relance-le si les corrections sont importantes (en mode `rapide`, une seule relecture suffit). Ses remarques « détail » sont à ton jugement.

**Mode `valide` → point d'arrêt n°2** : donne à l'utilisateur la commande pour voir le tutoriel (`RDJ_PORT=5173 bin/rdj npm run dev` puis `http://localhost:5173/?game=<slug>`), le nombre d'étapes par chapitre, et demande validation (Valider / Corriger : préciser quoi).

**Relecture de la langue** : avant l'audio, écris tous les textes dans un fichier (`bin/rdj npm run -s texts -- <slug> > <scratchpad>/textes.txt`) et lance le sous-agent **`relecteur-langue`** (outil Agent) avec son chemin absolu **et celui de `games/<slug>/rules.md`** : il y lit le vocabulaire officiel, qu'il ne doit pas remplacer. Ses lignes `vocabulaire` (terme officiel discutable) ne s'appliquent pas d'office : elles se décident avec l'utilisateur. Il signale fautes, tournures qui sonneront mal à la voix de synthèse, noms de cartes mal introduits, écarts de personne et de vocabulaire, en français et en anglais. Applique ses corrections (dans `gen.py` s'il existe), sauf celles qui changeraient la règle ou casseraient un temps (le mot qui déclenche un geste doit rester en fin de phrase) : note celles que tu écartes et pourquoi. Puis `validate` à nouveau. Une faute d'orthographe dans un texte affiché est un défaut bloquant, comme une faute dans la narration.

## 6. Audio

```
RDJ_IMAGE=tts bin/rdj npm run tts -- <slug>
```

Génère un mp3 par étape et par langue avec **Piper** (local, gratuit ; voix `fr_FR-siwis-medium` et `en_US-lessac-medium`, téléchargées au premier usage). Le script est incrémental : seules les narrations modifiées sont régénérées. **Relance-le après chaque modification de narration.** Écoute 2 ou 3 fichiers si tu peux, et vérifie surtout que les nombres et les noms propres sont bien prononcés. Sinon, reformule la narration (par exemple « sept » au lieu de « 7 » si besoin) et régénère. Un fournisseur cloud (`TTS_PROVIDER=openai`) existe pour plus tard : ne l'utilise que si l'utilisateur le demande.

**Voix Gemini (seulement sur demande de l'utilisateur, payant)** : Piper sert aux brouillons ; une fois le texte validé, l'utilisateur peut demander la voix Gemini :

```
bin/rdj npm run tts -- <slug> --gemini [--lang fr]
```

Il faut la clé `GEMINI_API_KEY` dans l'environnement (c'est l'utilisateur qui l'exporte ; ne la lis ni ne l'affiche jamais). Voix et ton : `scripts/voix-gemini.json` (la voix est créée sur le compte de la clé au premier usage). Le jeu entier est lu **d'un seul tenant** (un appel par langue, 11 min d'audio au plus), puis recoupé par étape avec Whisper (`scripts/align.py`) : repères des temps et pause d'origine entre étapes dans le manifest. L'audio brut reste dans `.cache/tts-whole/` : relancer ne rappelle Gemini que si le texte a changé. Le bilan liste les étapes douteuses (souvent Whisper qui entend mal, pas la voix : titre de chapitre isolé, mot murmuré ou fusionné), chacune avec ses commandes `ffplay` ciblées qui annoncent dans le terminal l'extrait et le texte attendu (transition fin d'étape → début de la suivante, temps, ou toute l'étape) ; sans doute, 5 commandes d'étalonnage. **Donne ces commandes à l'utilisateur pour qu'il écoute** (préfixe `!`). Un texte reconnu très bas (0 %, fichier de moins d'une seconde) veut dire que la voix a **sauté** l'étape : seule une nouvelle génération de la langue répare. Pour recouper sans rappeler Gemini (`--audio .cache/tts-whole/<slug>-<lang>-….wav`), repasse les **mêmes** `TTS_VOICE_*` / `TTS_STYLE_*` qu'à la génération : ils entrent dans l'empreinte du manifest, sinon l'audio passe pour périmé.

Après une retouche de narration, `npm run tts` (Piper) **n'écrase pas** l'audio Gemini : il signale les étapes dont le texte a changé. Demande alors à l'utilisateur s'il faut refaire la voix Gemini (`--gemini`, un nouvel appel pour toute la langue) ou repasser le jeu en Piper (`--remplacer`).

## 7. Compte rendu

Termine par : chemin du dossier, nombre de chapitres/étapes, sources utilisées, visuels (verdict de licence ; avec `--art`, images posées et manquantes), points incertains restants, avertissements non résolus (avec la raison), remarques du relecteur naïf laissées de côté (avec la raison), extensions du moteur faites ou souhaitées, commande pour lancer le lecteur.

## Règles absolues

- **Droits** : reformule toujours ; cite les sources (`game.sources` + `sourceRefs` par étape). Visuels abstraits par défaut (`image: null`). Visuels officiels seulement avec `--art` (ou à la demande de l'utilisateur) **et** si une **licence libre** (ex. CC BY, lue dans la règle ou sur la page officielle) ou un **accord éditeur** l'autorise : licence et source dans `sources.md`, `game.credits` rempli (voir § Visuels officiels).
- **Fidélité** : n'invente aucune règle. En cas de doute, choisis la lecture de la règle officielle et note le doute dans `rules.md`. Quand l'utilisateur décrit une règle différente (souvent une règle « maison »), ne la suis pas sans vérifier : fais recouper le point par `lecteur-regles` dans **plusieurs éditions et langues** (une traduction peut abréger), montre-lui ce que dit la règle officielle avec les pages, garde le tutoriel officiel et note sa façon de jouer dans `rules.md` (section « Variante maison », avec ses effets réels).
- **Ponctuation orale et langue** : relis toutes les narrations à voix haute avant l'audio ; aucune ne doit contenir de deux-points. Troisième personne partout (joueurs fictifs, « chaque joueur », « on »), jamais « tu » ni « vous » ; langue soignée pour la voix de synthèse (voir [writing-guide.md](references/writing-guide.md#langue-soignée-pour-la-voix-de-synthèse)).
- **Titres non lus** : la voix lit le titre du chapitre en tête de sa première étape, jamais les titres de section ni d'étape. Relis chaque narration en cachant le menu : si elle parle de « ce rôle » ou de « la colonne » sans dire lequel, nomme le sujet dans la première phrase.
- **Langues** : chaque texte existe en `fr` **et** `en` (`game.languages: ["fr", "en"]`). L'anglais est une vraie rédaction, pas un calque ; utilise le nom officiel anglais du jeu et du vocabulaire si tu le connais (ex. *6 qui prend!* = *Take 5* / *6 nimmt!*).
- **Données seulement** : ne modifie pas `player/`, `schema/` ni `scripts/` pendant la production d'un jeu. Si le format ne permet pas de montrer une règle secondaire, contourne au mieux (zone `info`, bulle) et signale le manque dans le compte rendu. Si c'est la mécanique centrale, arrête-toi et demande (voir § 3) : l'extension du lecteur se fait avec le skill `moteur-rdj`, avec l'accord de l'utilisateur.
- **Vocabulaire** : nomme le matériel comme les joueurs le nomment (demande en cas de doute) ; la règle officielle peut employer un terme moins parlant (ex. « pions » pour des cartes terrain). Une fois un terme introduit, utilise-le **partout** au lieu de synonymes vagues (ex. « un colon sur son cercle » plutôt que « occupé », « place », « staffed »).
- **Gros scénarios → générateur dans le dépôt** : au-delà d'une trentaine d'étapes ou de composants répétitifs, écris le `scenario.json` avec un script Python **`games/<slug>/gen.py`** (sans dépendance, `python3 games/<slug>/gen.py` réécrit `scenario.json` à côté de lui) qui déclare le matériel, rejoue la partie d'exemple, vérifie les règles par des assertions, calcule les deltas, places fixes, `sequence`, temps et sections. Il fait partie des données du jeu et se commite avec lui (le build ne le publie pas). **Si `games/<slug>/gen.py` existe, toute retouche passe par lui**, jamais par le JSON à la main (il serait écrasé) : modifie le script, relance-le, puis `validate`. **Pars des briques communes de `scripts/rdjgen.py`** (`Builder` : `Z`, `C`, `step` avec les temps, l'annonce des gestes, la fusion des temps simultanés, `dedupe` et les contrôles de narration ; `T`, `nz`, `H`, `D`, `CO`, `diff` ; `write`), comme `games/colt-express/gen.py` : n'en recopie pas les fonctions dans le jeu. Ce qui manque et sert à plusieurs jeux s'ajoute dans `rdjgen.py`, avec un défaut qui ne change pas les jeux existants. Un changement de comportement oblige à relancer les `gen.py` qui l'utilisent et à vérifier que leurs `scenario.json` ne bougent pas, sauf voulu (`git diff`). Les anciens générateurs (Puerto Rico, Wingspan, Catan, La guerre des moutons, Pepper&Carrot, Les Aventuriers du Rail) ont encore leur propre copie : migre-les seulement quand on les retouche, en vérifiant que le JSON reste identique. Écris le générateur pour qu'il reste lisible : constantes et fonctions de la mécanique en haut, puis la partie étape par étape dans l'ordre du tutoriel. Les scripts de patch ou d'essai restent hors du dépôt.
