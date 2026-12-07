# Licences des outils, voix et visuels

État vérifié le 2026-12-06 (fiches des modèles, `package.json` des dépendances). Ce n'est pas un avis juridique : à faire relire avant un lancement commercial.

## À régler avant tout usage commercial

**Voix anglaise `en_US-lessac-medium`** (défaut de `scripts/tts.ts`).
Le modèle est entraîné sur les données Blizzard 2013 de Lessac Technologies, dont la licence est réservée à la recherche. Elle exclut tout usage commercial, y compris les services de synthèse vocale, et interdit de redistribuer sans accord écrit.

- *Ce que ça implique :* les mp3 anglais ne doivent pas servir sur un site qui rapporte de l'argent (affiliation, éditeurs, SaaS) ni sur une chaîne YouTube monétisée. Pour un site perso non commercial, le risque est très faible, mais la licence ne le couvre pas non plus au sens strict.
- *À faire :* choisir une autre voix anglaise sous licence libre (piste : `en_US-ljspeech`, données dans le domaine public, à vérifier sur sa fiche), avec `npm run tts -- --sample en "…"`, puis régénérer l'audio anglais.

## À respecter

| Élément | Licence | Ce que ça implique |
|---|---|---|
| Voix française `fr_FR-siwis-medium` | données CC BY 4.0 (base SIWIS, université d'Édimbourg) | Citer la source : page de crédits du site, description des vidéos. |
| `piper-tts` 1.9 | GPL-3.0 (à cause d'espeak-ng) | Aucune contrainte sur l'audio produit. Il faudrait publier le code seulement en distribuant Piper lui-même modifié. |
| Visuels officiels d'un jeu (`image`) | celle du jeu (ex. Pepper&Carrot : CC BY 4.0) | Crédits obligatoires dans `game.credits` ; licence notée dans `games/<slug>/sources.md`. |

## À éviter

| Élément | Licence | Pourquoi |
|---|---|---|
| Voix `fr_FR-tom` | AGPL | Contraignant si on redistribue ou sert l'audio depuis un service. |
| PyMuPDF / pymupdf4llm | AGPL | Un SaaS qui l'utilise côté serveur devrait publier son code ou payer la licence commerciale d'Artifex. Poppler (`pdftotext`, `pdfimages`) suffit. |

## Sans souci

- Dépendances du lecteur et des scripts (Vite, TypeScript, ajv, tsx, esbuild) : MIT ou Apache-2.0, usage commercial libre.
- Playwright (Apache-2.0), onnxruntime (MIT).
- Outils en ligne de commande (ffmpeg, poppler, ImageMagick, Pillow) : ce qu'ils produisent n'est pas soumis à leur licence.
- Polices : le lecteur n'en embarque aucune ; les captures et vidéos dans Docker utilisent Noto et DejaVu (OFL).

## Hébergement

GitHub Pages convient pour un site perso ou de démonstration. Ses conditions excluent un site dont le but principal est commercial (boutique, SaaS) : prévoir un autre hébergeur le jour où le site porte de l'affiliation ou des offres payantes.

## Vérifier une nouvelle dépendance ou voix

- Voix Piper : fichier `MODEL_CARD` du modèle sur `huggingface.co/rhasspy/piper-voices`, ligne *License* des données d'entraînement.
- Paquet npm : champ `license` de `node_modules/<paquet>/package.json`.
- Paquet Python : `pip show <paquet>`.
