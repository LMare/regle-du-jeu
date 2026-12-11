---
name: video-rdj
description: Enregistre le tutoriel d'un jeu de Règle du jeu en vidéo mp4 (plateau animé + narration, 1920×1080 ou 1080×1920 pour les Shorts), avec un .txt de titre et de chapitres pour YouTube. Utiliser quand l'utilisateur veut « faire la vidéo de <jeu> », exporter un tutoriel pour YouTube, TikTok ou un éditeur, ou lance /video-rdj.
argument-hint: <slug> [--lang fr|en|all] [--portrait] [--from <stepId>] [--to <stepId>]
---

# Vidéo d'un tutoriel

Arguments reçus : `$ARGUMENTS`

`scripts/video.ts` fait jouer le tutoriel au lecteur en temps réel (`?video=1` : plein écran, sans contrôles), capture l'écran et note quand chaque mp3 démarre, puis ffmpeg monte l'image et la voix. La vidéo dure donc autant que le tutoriel, et la synchro est celle du lecteur.

## 1. Préparer

1. `games/<slug>/scenario.json` doit valider : `bin/rdj npm run validate -- games/<slug>`.
2. L'audio doit être à jour dans chaque langue demandée : `RDJ_IMAGE=tts bin/rdj npm run tts -- <slug>` (incrémental, ne refait que ce qui a changé). Le script refuse de démarrer s'il manque un mp3. Si l'audio est en voix Gemini, `tts` le garde et signale les étapes dont le texte a changé : ne lance pas `--gemini` (payant) de toi-même, demande à l'utilisateur.

## 2. Enregistrer

```
RDJ_IMAGE=video bin/rdj npm run video -- <slug> [--lang fr|en|all] [--portrait]
```

- Sans `--lang` : français. `--lang all` : une vidéo par langue du scénario.
- `--portrait` : 1080×1920 pour les Shorts, Reels et TikTok. Seule la narration reste sous le plateau.
- `--test-art` : garde les visuels d'un jeu en test privé (`game.artRights: "test"`, masqués par défaut). Vidéo pour soi, à ne pas publier.
- `--from <stepId> --to <stepId>` : un extrait. Pour tester vite, ou pour un Short d'un seul chapitre (un Short dure moins de 60 s).
- La première fois, l'image Docker `rdj-video` (Playwright + ffmpeg) est construite.

Sortie : `videos/<slug>-<lang>[-portrait][-extrait].mp4` (ignoré par git) et un `.txt` à côté : titre, accroche, chapitres YouTube (`0:00 But du jeu`…).

## 3. Vérifier

Extrais quelques images et regarde-les (outil Read) : début, une étape par chapitre, fin.

```
ffmpeg -v error -ss <s> -i videos/<fichier>.mp4 -frames:v 1 -vf scale=960:-1 <tmp>/f<s>.jpg
ffmpeg -i videos/<fichier>.mp4 -af silencedetect=n=-40dB:d=0.4 -f null - 2>&1 | grep silence_
```

- Pas de contrôles ni de curseur, panneau de narration lisible, plateau entier.
- Les blancs entre les voix restent courts (environ 1 s). Un long silence signale une étape sans voix : regarde « Problèmes détectés » dans la sortie du script.
- En `--portrait`, un plateau très large devient petit. Préfère alors un extrait où la caméra suit l'action.

## 4. Compte rendu

Chemins des vidéos, durée, contenu du `.txt`, problèmes vus. Ne publie rien toi-même.
