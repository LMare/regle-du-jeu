# Règle du jeu

Des règles de jeux de société rendues accessibles : un tutoriel interactif pas-à-pas pour chaque jeu, avec un plateau animé, des chapitres, le texte en français et en anglais, et une narration audio.

Jeux disponibles : **6 qui prend !**, **Catan**, **La guerre des moutons** (plus `demo`, un mini-scénario de test).

## Installation

Il faut **Git**, puis **l'un des deux** :

- **Node.js 22 ou plus récent** ([nodejs.org](https://nodejs.org/)) : le plus simple ;
- **ou Docker** : rien d'autre à installer, le script `bin/rdj` lance Node dans un conteneur.

```bash
git clone <url-du-depot> regle-du-jeu
cd regle-du-jeu
bin/rdj npm install
```

> `bin/rdj` utilise Node s'il est installé, sinon Docker. Avec Node installé, on peut aussi taper directement `npm install`, `npm run dev`, etc.
>
> Sous Windows, passer par WSL (ou Git Bash), ou utiliser directement `npm` avec Node installé.

## Lancer le lecteur

```bash
RDJ_PORT=5173 bin/rdj npm run dev
```

Puis ouvrir <http://localhost:5173/> : la page d'accueil liste les jeux. Liens directs possibles :

- `http://localhost:5173/?game=catan`
- `http://localhost:5173/?game=catan&lang=en` (en anglais)
- `http://localhost:5173/?game=catan#step=<id>` (directement à une étape)

Arrêter avec `Ctrl+C`.

Les fichiers audio sont déjà dans le dépôt : pas besoin de les générer pour écouter la narration.

## Version statique (à héberger ou partager)

```bash
bin/rdj npm run build      # produit dist/
bin/rdj npm run preview    # la sert sur http://localhost:4173/
```

Le dossier `dist/` peut être déposé tel quel sur n'importe quel hébergement statique (GitHub Pages, Netlify…).

### Publier sur GitHub Pages

Le workflow `.github/workflows/pages.yml` valide les scénarios, construit `dist/` et le déploie à chaque push sur `master`. Une seule étape manuelle, une fois : sur GitHub, **Settings → Pages → Build and deployment → Source : GitHub Actions**.

Le site est ensuite disponible sur `https://<utilisateur>.github.io/<dépôt>/`, et les liens profonds fonctionnent tels quels (`?game=<slug>&lang=fr#step=<id>`). Les mp3 de `games/<slug>/audio/` doivent être commités : la CI ne les génère pas.

## Pour aller plus loin

### Ajouter un jeu

Chaque jeu est un fichier de données : `games/<slug>/scenario.json` (format décrit dans `schema/scenario.schema.json`). Le lecteur commun dans `player/` le joue.

Les scénarios sont produits avec le skill Claude Code `regle-du-jeu` (dans `skills/regle-du-jeu/`, disponible automatiquement en ouvrant le dossier avec [Claude Code](https://claude.com/claude-code)) : lancer `/regle-du-jeu` et donner le nom du jeu ou le PDF des règles. Il délègue la lecture des règles au sous-agent `lecteur-regles`, écrit un `storyboard.md` à valider, puis fait relire les captures par le sous-agent `relecteur-naif`. Quand le format ne suffit pas, `/moteur-rdj` étend le lecteur.

### Commandes utiles

```bash
bin/rdj npm run validate                    # vérifie tous les scénarios
bin/rdj npm run validate -- games/catan     # un seul jeu
bin/rdj npm run typecheck                   # vérifie le code TypeScript
RDJ_IMAGE=playwright bin/rdj npm run snapshot -- catan [--mobile] [--lang en]   # captures d'écran (Docker requis)
```

### Générer la narration audio

Nécessite **Docker**. Utilise [Piper](https://github.com/rhasspy/piper) (synthèse vocale locale et gratuite) ; l'image et les voix se téléchargent automatiquement au premier lancement.

```bash
RDJ_IMAGE=tts bin/rdj npm run tts -- catan
```

Seules les phrases nouvelles ou modifiées sont régénérées.

## Organisation du dépôt

| Dossier | Contenu |
|---|---|
| `games/` | un dossier par jeu : scénario, audio, règles sources |
| `player/` | le lecteur web (Vite + TypeScript, sans framework) |
| `schema/` | le format des scénarios (JSON Schema) |
| `scripts/` | validation, captures d'écran, génération audio |
| `skills/` | le skill Claude Code de production des scénarios |
| `bin/rdj` | lanceur Node local ou Docker |

## Dépannage

- **`permission denied: bin/rdj`** : `chmod +x bin/rdj`.
- **Docker demande `sudo`** : ajouter son utilisateur au groupe `docker` (`sudo usermod -aG docker $USER`, puis se reconnecter).
- **Port 5173 déjà utilisé** : choisir un autre port, ex. `RDJ_PORT=5174 bin/rdj npm run dev`.
- **Pas de son** : vérifier que le navigateur n'est pas en muet et cliquer une fois dans la page (les navigateurs bloquent l'audio avant une interaction).

## Licences

Licences des outils, des voix de synthèse et des visuels, et ce qu'elles impliquent : [docs/licences.md](docs/licences.md).
