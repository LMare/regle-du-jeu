# Voix Gemini

La voix et le ton utilisés par `npm run tts -- <slug> --gemini` sont dans `scripts/voix-gemini.json` (description de la voix et style de lecture, par langue). La voix est créée à partir de sa description sur le projet Google de la clé `GEMINI_API_KEY` au premier usage, puis réutilisée (`.cache/gemini-voices.json`). Une même description ne redonne pas exactement la même voix d'un compte à l'autre.

## Historique des essais

- 11/12/2026 — voix féminine retenue (description et style actuels de `voix-gemini.json`, FR). Créée d'abord sur un compte de test.
- 11/12/2026 — voix masculine (« Animateur de soirées jeux d'une trentaine d'années, voix chaleureuse et souriante, diction très claire, accent français de France, rythme posé. ») : trop lente ; à refaire avec « rythme dynamique » si besoin d'une voix d'homme.
- Généré d'un bloc, l'audio sonne mieux que coupé phrase par phrase (intonation suivie entre action et conséquence) : d'où le mode un seul audio par langue.
