# Règle du jeu

Rendre les règles de jeux de société accessibles : un **scénario JSON** par jeu (`games/<slug>/scenario.json`) est joué par un **lecteur web commun** (`player/`) — plateau SVG abstrait animé pas-à-pas, menu de chapitres, texte FR/EN, narration audio.

## Organisation

- `skills/regle-du-jeu/` — le skill de production (aussi exposé via `.claude/skills/` et le plugin `.claude-plugin/`). Il produit **uniquement des données** dans `games/<slug>/` : `sources.md`, `rules.md`, `storyboard.md` (plan des étapes, besoins moteur), `scenario.json`, `audio/`, et pour les gros jeux `gen.py` (générateur Python qui écrit `scenario.json` et vérifie la partie d'exemple : on retouche le script, jamais le JSON à la main).
- `agents/` — sous-agents appelés par ce skill (exposés via `.claude/agents/`) : `lecteur-regles` (PDF/web → `sources.md` + `rules.md`, anatomie des composants, droits et inventaire des visuels), `extracteur-visuels` (avec `--art` : découpe, redresse, mesure les empreintes → `images/*.webp`, `images/mesures.json`, `art.md`), `relecteur-naif` (relit les captures sans connaître la règle) et `relecteur-langue` (relit tous les textes FR/EN pour la voix de synthèse, avant l'audio).
- `skills/video-rdj/` — skill pour exporter un tutoriel en vidéo mp4 (YouTube, Shorts), via `scripts/video.ts`.
- `skills/moteur-rdj/` — skill pour étendre le lecteur (`player/`, schéma, validateur) quand un storyboard liste des besoins moteur ; carte du code dans `references/architecture.md`.
- `schema/scenario.schema.json` — source de vérité du format. Types miroirs : `player/src/scenario.ts` (garder synchronisés).
- `player/` — Vite + TypeScript sans framework. `render/board.ts` (zones, composants, tuiles hexagonales, animations WAAPI, caméra mobile) ; géométrie du plateau d'hexagones (`layout: "hex"`, intersections, côtés) dans `scenario.ts`, `render/design.ts` (cartes dessinées : terrains, quarts/diagonales, clôtures, moutons), `render/highlight.ts` (anneaux, parties de carte, flèches, bulles), `render/scenery.ts` (zones en relief, décor de fond, décor qui roule), `audio.ts` (mp3 du manifest sinon Web Speech).
- `scripts/` — `validate.ts` (schéma + sémantique, rythme des temps d'après l'audio), `snapshot.ts` (Playwright ; liste aussi les bulles sans place libre), `beats.ts` (tableau des temps, pour relire les mises en valeur), `video.ts` (enregistrement mp4 en temps réel : capture CDP du lecteur en `?video=1` + mp3 posés à leur instant, montage ffmpeg), `art-tools.py` (visuels officiels sans IA, Pillow + poppler : images d'un PDF, planches contact, redressement, mesure des empreintes `slots`, webp), `rdjgen.py` (briques communes des `gen.py` : `Builder`, étapes et temps, écriture du scénario ; utilisé par Colt Express), `tts.ts` (audio incrémental et parallèle, fournisseur via `TTS_PROVIDER`, défaut `piper` servi par `piper-server.py`).
- `games/demo/` — mini-scénario de référence pour développer le lecteur.

## Commandes

Pas de Node sur l'hôte : `bin/rdj` utilise Node local s'il existe, sinon Docker.

```
bin/rdj npm install
bin/rdj npm run validate [-- games/<slug>]
bin/rdj npm run typecheck
RDJ_PORT=5173 bin/rdj npm run dev          # http://localhost:5173/?game=demo
RDJ_IMAGE=playwright bin/rdj npm run snapshot -- <slug> [--mobile] [--lang en] [--scale 3]   # --scale : haute définition pour un détail de dessin
bin/rdj npm run -s beats -- <slug> [--lang en] [--steps a,b]   # tableau des temps : phrase ↔ mises en valeur, à relire
bin/rdj npm run -s texts -- <slug>          # tous les textes FR/EN, pour le sous-agent relecteur-langue
bin/rdj npm run build                      # dist/ statique (games/ copié)
python3 games/<slug>/gen.py                # réécrit scenario.json (jeux avec générateur : puerto-rico, wingspan, catan, la-guerre-des-moutons, pepper-carrot…, les-aventuriers-du-rail, colt-express)
RDJ_IMAGE=tts bin/rdj npm run tts -- <slug>  # audio Piper (image docker/tts.Dockerfile, voix dans .cache/piper-voices)
RDJ_IMAGE=tts bin/rdj npm run tts -- --sample fr "Texte"   # comparer des voix (TTS_VOICE_FR=…)
bin/rdj npm run tts -- <slug> --gemini [--lang fr]   # texte validé : voix Gemini (scripts/voix-gemini.json, créée au 1er usage sur le compte de GEMINI_API_KEY), un seul audio par langue recoupé par étape (Whisper, scripts/align.py)
RDJ_IMAGE=video bin/rdj npm run video -- <slug> [--lang fr|en|all] [--portrait] [--from id --to id]  # videos/<slug>-<lang>.mp4 + .txt (chapitres YouTube)
python3 scripts/art-tools.py <pdf|contact|corners|rectify|circle|trim|grid|slots|webp> …   # visuels officiels (-h pour l'aide)
```

Audio : Piper par défaut (siwis FR, lessac EN, choisies par l'utilisateur), OpenAI (`TTS_PROVIDER=openai`) et Gemini (`--gemini`, clé `GEMINI_API_KEY`, voix et ton dans `scripts/voix-gemini.json` ; Piper pour les brouillons, Gemini une fois le texte validé) disponibles, payants : seulement si l'utilisateur le demande. Le lecteur ne retombe sur Web Speech que si le navigateur a une voix de la bonne langue. Piper tourne dans des processus Python persistants (`scripts/piper-server.py`, voix chargées une fois) et les étapes sont synthétisées en parallèle : `TTS_WORKERS` (défaut 2) processus, `PIPER_THREADS` threads ONNX chacun (défaut cœurs / processus).

`playwright` est épinglé dans `package.json` : sa version doit correspondre à l'image Docker `mcr.microsoft.com/playwright:v<version>-noble`.

## Conventions

- Tout texte visible est `{ "fr": …, "en": … }`. UI du lecteur : `player/src/ui/i18n.ts`.
- Licences des outils, voix et visuels, et ce qu'elles impliquent : `docs/licences.md` (la voix EN `lessac` est réservée à la recherche).
- Visuels abstraits par défaut (`image: null`). Visuels officiels (`image`, par-dessus le dessin abstrait, `game.credits` obligatoire, `?art=0` pour les masquer) seulement avec une licence libre vérifiée ou un accord éditeur ; fichiers webp dans `games/<slug>/images/`.
- Le site public (Next/Vite, affiliation, QR codes) est hors de ce dépôt pour l'instant ; le lecteur supporte déjà les liens profonds `?game=<slug>&lang=<l>#step=<id>`.
