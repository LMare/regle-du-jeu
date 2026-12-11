// Point d'entrée du lecteur.
//   ./                         → liste des jeux
//   ./?game=<slug>&lang=fr     → lecteur, étape via #step=<id>
//   &snap=1                    → sans animation (captures d'écran)
//   &video=1                   → plein écran sans contrôles, lecture pilotée par scripts/video.ts
//   &art=0                     → dessin abstrait seul, sans les visuels officiels du scénario
import { type Scenario, type ResolvedStep, resolveSteps, t, beatView, beatOffsets, spokenText, scenarioImages } from './scenario.ts';
import { NO_ART, loadArt } from './render/art.ts';
import { BoardView, MOVE_MS, BEAT_MS } from './render/board.ts';
import { Narrator } from './audio.ts';
import { Stepper } from './ui/stepper.ts';
import { renderNarration } from './ui/narration.ts';
import { applyUi, ui } from './ui/i18n.ts';

const params = new URLSearchParams(location.search);
const slug = params.get('game');
const snap = params.has('snap');
const video = params.has('video');
if (snap) document.body.classList.add('snap');
if (video) document.body.classList.add('fs', 'fs-idle', 'video');

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;

declare global {
  interface Window {
    __rdj?: {
      ready: boolean; steps: string[]; go: (i: number, beat?: number) => void; beats?: number[]; error?: string;
      /** Lecture continue de l'étape `from` à l'étape `to` (incluses), puis arrêt. */
      play?: (from: number, to: number) => void;
      playing?: () => boolean;
      /** Défauts de mise en scène du dernier rendu (bulle qui couvre sa cible…). */
      issues?: () => string[];
    }
  }
}

function pickLang(available: string[]): string {
  const q = params.get('lang');
  if (q && available.includes(q)) return q;
  const nav = navigator.language.slice(0, 2);
  return available.includes(nav) ? nav : available[0];
}

function renderLangSwitch(langs: string[], current: string, onPick: (l: string) => void) {
  const box = $('lang-switch');
  box.replaceChildren();
  for (const l of langs) {
    const b = document.createElement('button');
    b.textContent = l.toUpperCase();
    b.setAttribute('aria-pressed', String(l === current));
    b.lang = l;
    b.addEventListener('click', () => onPick(l));
    box.append(b);
  }
}

function setUrlParam(key: string, value: string) {
  const u = new URL(location.href);
  u.searchParams.set(key, value);
  history.replaceState(null, '', u);
}

// ---------------------------------------------------------------- Accueil
async function home() {
  const langs = ['fr', 'en'];
  let lang = pickLang(langs);
  const main = $('home');
  main.hidden = false;

  let games: { slug: string; title: Record<string, string>; tagline?: Record<string, string>; players?: [number, number]; durationMin?: number; age?: number }[] = [];
  try {
    games = await (await fetch('games/index.json', { cache: 'no-cache' })).json();
  } catch { /* liste vide */ }

  const draw = () => {
    document.documentElement.lang = lang;
    renderLangSwitch(langs, lang, (l) => { lang = l; setUrlParam('lang', l); draw(); });
    main.replaceChildren();
    const h = document.createElement('h2');
    h.textContent = ui(lang, 'homeTitle');
    const p = document.createElement('p');
    p.textContent = ui(lang, 'homeSub');
    const grid = document.createElement('div');
    grid.className = 'game-grid';
    if (!games.length) grid.textContent = ui(lang, 'noGames');
    for (const g of games) {
      const a = document.createElement('a');
      a.className = 'game-card';
      a.href = `?game=${encodeURIComponent(g.slug)}&lang=${lang}`;
      const h3 = document.createElement('h3');
      h3.textContent = t(g.title, lang);
      const desc = document.createElement('p');
      desc.textContent = t(g.tagline, lang);
      const meta = document.createElement('div');
      meta.className = 'game-meta';
      const chips = [
        g.players && `${g.players[0]}–${g.players[1]} ${ui(lang, 'players')}`,
        g.durationMin && `${g.durationMin} ${ui(lang, 'minutes')}`,
        g.age && `${g.age} ${ui(lang, 'age')}`,
      ].filter(Boolean) as string[];
      for (const c of chips) {
        const s = document.createElement('span');
        s.className = 'chip';
        s.textContent = c;
        meta.append(s);
      }
      a.append(h3, desc, meta);
      grid.append(a);
    }
    main.append(h, p, grid);
  };
  draw();
}

// ---------------------------------------------------------------- Lecteur
async function player(slug: string) {
  const base = `games/${encodeURIComponent(slug)}/`;
  let sc: Scenario;
  try {
    const res = await fetch(`${base}scenario.json`, { cache: 'no-cache' });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    sc = await res.json();
  } catch (e) {
    const main = $('home');
    main.hidden = false;
    main.innerHTML = `<h2></h2><p><a href="./"></a></p>`;
    main.querySelector('h2')!.textContent = ui(pickLang(['fr', 'en']), 'loadError');
    main.querySelector('a')!.textContent = ui(pickLang(['fr', 'en']), 'back');
    window.__rdj = { ready: false, steps: [], go: () => {}, error: String(e) };
    return;
  }

  $('player').hidden = false;
  const resolved: ResolvedStep[] = resolveSteps(sc);
  // Visuels officiels : préchargés avant le premier dessin ; une image qui ne charge pas laisse le dessin abstrait.
  const images = params.get('art') === '0' ? [] : scenarioImages(sc);
  const art = images.length ? await loadArt(base, images) : NO_ART;
  const board = new BoardView($('board') as unknown as SVGSVGElement, sc, art);
  const narrator = await Narrator.load(base);
  let lang = pickLang(sc.game.languages);
  let index = 0;
  let shownIndex: number | null = null;
  let playing = false;
  let once = false;      // lecture d'une seule étape (bouton « recommencer »), sans enchaîner
  let stepDone = false;  // la narration de l'étape affichée est allée au bout
  let loopId = 0;
  let last = sc.steps.length - 1; // réduit par __rdj.play(from, to) pour un extrait

  const stepper = new Stepper(sc, (i) => goUser(i));

  function applyLang() {
    document.documentElement.lang = lang;
    document.title = `${t(sc.game.title, lang)} — ${ui(lang, 'homeTitle')}`;
    $('game-title').textContent = t(sc.game.title, lang);
    applyUi(document, lang);
    renderLangSwitch(sc.game.languages, lang, (l) => {
      lang = l;
      setUrlParam('lang', l);
      applyLang();
      stopNarration();
      show(index, false);
      if (playing) startLoop();
    });
    stepper.build(lang);
    const credits = $('credits');
    credits.textContent = images.length ? t(sc.game.credits, lang) : '';
    credits.hidden = !credits.textContent;
    updatePlayButton();
    updateMuteButton();
    updateFsButton();
    updateSideButton();
    $('btn-speed').textContent = speedLabel();
  }

  // ---- Temps d'une étape (beats) : sous-états joués au fil de la voix.
  let beat = 0;              // temps affiché de l'étape courante
  let beatTimer: number | undefined;
  const nBeats = (i: number) => sc.steps[i].beats?.length ?? 0;
  const stateAt = (i: number, k: number) => resolved[i].beats?.[k] ?? resolved[i];
  const AUTO_BEAT_MS = MOVE_MS + 800; // sans lecture : écart entre deux temps

  /** Joue le temps k de l'étape affichée (depuis le temps affiché). */
  function playBeat(k: number, animate = !snap) {
    if (k === beat || k < 0 || k > nBeats(index)) return;
    board.render(stateAt(index, k), stateAt(index, beat), beatView(sc.steps[index], k), lang, animate, true);
    beat = k;
  }

  /** Sans lecture : les temps s'enchaînent seuls, assez vite pour voir l'ordre des gestes. */
  function autoBeats() {
    clearTimeout(beatTimer);
    if (playing || beat >= nBeats(index)) return;
    const seq = beatView(sc.steps[index], beat).sequence?.length ?? 1;
    beatTimer = window.setTimeout(() => { playBeat(beat + 1); autoBeats(); }, AUTO_BEAT_MS + (seq - 1) * BEAT_MS);
  }

  // ---- Pause : tout se fige (voix, pièces en route, gestes à venir, pulsations), pour relire tranquillement.
  let frozen: Animation[] = [];
  function freeze() {
    frozen = document.getAnimations().filter((a) => a.playState === 'running');
    frozen.forEach((a) => a.pause());
    document.body.classList.add('paused');
  }
  function thaw() {
    frozen.forEach((a) => { if (a.playState === 'paused') a.play(); });
    frozen = [];
    document.body.classList.remove('paused');
  }

  function show(i: number, animate = !snap, at?: number) {
    thaw();
    clearTimeout(beatTimer);
    index = Math.max(0, Math.min(last, i));
    const prev = shownIndex === null ? null : stateAt(shownIndex, beat);
    // Les allers-retours avec la banque (source) ne s'animent qu'entre deux étapes voisines.
    const flows = shownIndex !== null && Math.abs(index - shownIndex) === 1;
    const anim = animate && shownIndex !== null;
    // Étape à temps : on part du temps 0 si on anime, sinon on montre directement l'état final.
    beat = at ?? (anim && nBeats(index) ? 0 : nBeats(index));
    board.render(stateAt(index, beat), prev, beatView(sc.steps[index], beat), lang, anim, flows);
    shownIndex = index;
    if (anim) autoBeats();
    renderNarration(sc, index, lang);
    stepper.update(index);
    ($('btn-prev') as HTMLButtonElement).disabled = index === 0;
    ($('btn-next') as HTMLButtonElement).disabled = index === last;
    const hash = `#step=${sc.steps[index].id}`;
    if (location.hash !== hash) history.replaceState(null, '', hash);
  }

  /** Abandonne la narration en cours (et sa position de pause). */
  function stopNarration() {
    clearTimeout(beatTimer);
    loopId++;
    narrator.stop();
    stepDone = false;
  }

  function goUser(i: number) {
    stopNarration();
    show(i);
    if (playing) startLoop();
  }

  const speakCurrent = () => {
    const s = sc.steps[index];
    const fb = sc.game.languages[0];
    clearTimeout(beatTimer);
    const { text, shift } = spokenText(sc, index, lang, fb);
    const offsets = beatOffsets(s, lang, fb)?.map((o) => o + shift);
    // L'étape suivante se charge pendant celle-ci : pas d'attente du réseau à l'enchaînement.
    if (index < last) narrator.preload(sc.steps[index + 1].id, lang);
    if (!offsets?.length) return narrator.speak(s.id, text, lang);
    // La voix rejoue les temps depuis le début de l'étape.
    if (beat !== 0) playBeat(0);
    return narrator.speak(s.id, text, lang, { offsets, onBeat: (k) => playBeat(k) });
  };

  function startLoop() {
    const my = ++loopId;
    stepDone = false;
    (async () => {
      while (my === loopId) {
        const r = await speakCurrent();
        if (my !== loopId || r === 'cancelled') return;
        stepDone = true;
        // En pause (voix du navigateur qui n'a pas su s'interrompre) : la reprise passera à la suite.
        if (!playing) return;
        if (once || index >= last) { setPlaying(false); return; }
        // Un temps joué à la toute fin de la voix : on laisse son animation se finir avant l'étape suivante.
        const s = sc.steps[index];
        const lastBeat = s.beats?.[s.beats.length - 1];
        const tail = lastBeat?.end && beatOffsets(s, lang, sc.game.languages[0])?.at(-1) === t(s.narration, lang, sc.game.languages[0]).length
          ? MOVE_MS + 100 + BEAT_MS * ((lastBeat.sequence?.length ?? 1) - 1) : 0;
        // Pause d'origine de l'enregistrement (voix lue d'un seul tenant), sinon une respiration fixe ;
        // dans les deux cas, l'animation de fin a le temps de se finir.
        const pause = narrator.pauseAfter(s.id, lang);
        await new Promise((res) => setTimeout(res, pause === undefined ? 700 + tail : Math.max(pause, tail)));
        if (my !== loopId || !playing) return;
        show(index + 1);
        stepDone = false;
      }
    })();
  }

  function setPlaying(p: boolean) {
    playing = p;
    updatePlayButton();
  }

  function updatePlayButton() {
    $('play-icon').textContent = playing ? '❚❚' : '▶';
    const b = $('btn-play');
    const label = ui(lang, playing ? 'pause' : 'play');
    b.title = label;
    b.setAttribute('aria-label', label);
  }

  function updateMuteButton() {
    $('mute-icon').textContent = narrator.muted ? '🔇' : '🔊';
    const b = $('btn-mute');
    b.setAttribute('aria-pressed', String(narrator.muted));
    const label = ui(lang, narrator.muted ? 'unmute' : 'mute');
    b.title = label;
    b.setAttribute('aria-label', label);
  }

  function togglePlay() {
    if (playing) { narrator.pause(); setPlaying(false); freeze(); return; }
    once = false;
    setPlaying(true);
    thaw();
    if (narrator.paused) { narrator.resume(); return; } // reprend là où on s'était arrêté
    if (stepDone) { stopNarration(); show(index >= last ? 0 : index + 1); }
    startLoop();
  }

  /** Recommence la narration de l'étape depuis le début (son forcé). En pause : cette étape seulement. */
  function restartStep() {
    thaw();
    if (!playing) once = true;
    setPlaying(true);
    const was = narrator.muted;
    narrator.muted = false; // recommencer = forcer le son pour cette étape
    startLoop();            // speak() lit `muted` avant sa première attente
    narrator.muted = was;
  }

  $('btn-prev').addEventListener('click', () => goUser(index - 1));
  $('btn-next').addEventListener('click', () => goUser(index + 1));
  $('btn-play').addEventListener('click', togglePlay);
  $('btn-listen').addEventListener('click', restartStep);
  $('btn-mute').addEventListener('click', () => {
    if (narrator.setMuted(!narrator.muted)) { updateMuteButton(); return; } // fichier audio : continue sans couper
    updateMuteButton();
    if (playing) startLoop();
    else if (narrator.paused) stopNarration();
  });
  const speeds = [1, 1.25, 1.5, 1.75, 2, 0.75];
  const speedLabel = () => `${String(narrator.rate).replace('.', lang === 'fr' ? ',' : '.')}×`;
  $('btn-speed').addEventListener('click', () => {
    narrator.rate = speeds[(speeds.indexOf(narrator.rate) + 1) % speeds.length];
    $('btn-speed').textContent = speedLabel();
  });

  // ---- Plein écran : plateau + narration, barre de contrôle masquée après inactivité.
  const root = document.documentElement;
  const canFullscreen = !!root.requestFullscreen;
  let fs = false;
  let sideOpen = true; // panneau latéral (narration + étapes), masquable en plein écran
  let idleTimer: number | undefined;
  const controls = $('controls');
  const hoverable = matchMedia('(hover: hover)');

  function setFsClass(on: boolean) {
    fs = on;
    document.body.classList.toggle('fs', on);
    document.body.classList.remove('fs-idle');
    updateFsButton();
    if (on) wake();
    else {
      clearTimeout(idleTimer);
      // Le masquage du panneau ne vaut que pour le plein écran : en sortant, la narration revient.
      if (!sideOpen) { sideOpen = true; document.body.classList.remove('fs-noside'); updateSideButton(); }
    }
  }

  async function toggleFullscreen() {
    if (fs) {
      if (document.fullscreenElement) await document.exitFullscreen().catch(() => {});
      else setFsClass(false);
      return;
    }
    if (canFullscreen) {
      try {
        await root.requestFullscreen({ navigationUI: 'hide' });
      } catch { setFsClass(true); return; }
      // Téléphone : basculer en paysage (Android ; ignoré ailleurs).
      if (matchMedia('(pointer: coarse)').matches) {
        (screen.orientation as ScreenOrientation & { lock?: (o: string) => Promise<void> }).lock?.('landscape').catch(() => {});
      }
    } else setFsClass(true); // iPhone : pas d'API plein écran, on remplit la fenêtre
  }

  document.addEventListener('fullscreenchange', () => {
    const on = !!document.fullscreenElement;
    if (!on) screen.orientation?.unlock?.();
    setFsClass(on);
  });

  function wake() {
    if (!fs) return;
    document.body.classList.remove('fs-idle');
    clearTimeout(idleTimer);
    idleTimer = window.setTimeout(() => {
      // Reste visible sous la souris ou au clavier (pas après un simple tap : :hover colle sur tactile).
      const busy = (hoverable.matches && controls.matches(':hover')) || !!controls.querySelector(':focus-visible');
      if (fs && !busy) document.body.classList.add('fs-idle');
      else wake();
    }, 2500);
  }
  for (const ev of ['pointermove', 'pointerdown', 'keydown'] as const) document.addEventListener(ev, wake, { passive: true });

  function updateFsButton() {
    const b = $('btn-fs');
    b.innerHTML = fs ? ICON_FS_EXIT : ICON_FS_ENTER;
    const label = ui(lang, fs ? 'exitFullscreen' : 'fullscreen');
    b.title = label;
    b.setAttribute('aria-label', label);
  }
  $('btn-fs').addEventListener('click', toggleFullscreen);

  // Panneau latéral (narration + étapes), masquable en plein écran : le plateau prend la place.
  function updateSideButton() {
    const b = $('btn-side');
    b.innerHTML = sideOpen ? ICON_SIDE_HIDE : ICON_SIDE_SHOW;
    b.setAttribute('aria-pressed', String(sideOpen));
    const label = ui(lang, sideOpen ? 'hideSide' : 'showSide');
    b.title = label;
    b.setAttribute('aria-label', label);
  }
  $('btn-side').addEventListener('click', () => {
    sideOpen = !sideOpen;
    document.body.classList.toggle('fs-noside', !sideOpen);
    updateSideButton();
  });

  document.addEventListener('keydown', (e) => {
    if (e.target instanceof HTMLInputElement || e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.key === 'ArrowRight') { e.preventDefault(); goUser(index + 1); }
    else if (e.key === 'ArrowLeft') { e.preventDefault(); goUser(index - 1); }
    else if (e.key === 'Home') { e.preventDefault(); goUser(0); }
    else if (e.key === 'End') { e.preventDefault(); goUser(last); }
    else if (e.key === ' ' && !(e.target instanceof HTMLButtonElement)) { e.preventDefault(); togglePlay(); }
    else if (e.key === 'f' || e.key === 'F') { e.preventDefault(); toggleFullscreen(); }
    else if (e.key === 'Escape' && fs && !document.fullscreenElement) setFsClass(false);
  });

  const indexFromHash = () => {
    const m = /step=([^&]+)/.exec(location.hash);
    const i = m ? sc.steps.findIndex((s) => s.id === decodeURIComponent(m[1])) : -1;
    return i >= 0 ? i : null;
  };
  window.addEventListener('hashchange', () => {
    const i = indexFromHash();
    if (i !== null && i !== index) goUser(i);
  });

  // Taille du plateau changée (fenêtre, plein écran, panneau latéral) : recadrer sans animation.
  let resizeTimer: number | undefined;
  let lastWidth = 0;
  new ResizeObserver(([e]) => {
    const w = Math.round(e.contentRect.width);
    if (!w || w === lastWidth) return;
    const first = !lastWidth;
    lastWidth = w;
    if (first) return;
    clearTimeout(resizeTimer);
    resizeTimer = window.setTimeout(() => show(index, false), 150);
  }).observe(document.querySelector('.board-wrap')!);

  applyLang();
  show(indexFromHash() ?? 0, false);
  window.__rdj = {
    ready: true, steps: sc.steps.map((s) => s.id), go: (i, b) => show(i, false, b), beats: sc.steps.map((s) => s.beats?.length ?? 0),
    play: (from, to) => {
      last = Math.max(0, Math.min(sc.steps.length - 1, to));
      stopNarration();
      show(from, false);
      once = false;
      setPlaying(true);
      startLoop();
    },
    playing: () => playing,
    issues: () => board.overlayIssues,
  };
}

const svgIcon = (d: string) =>
  `<svg aria-hidden="true" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="${d}"/></svg>`;
const ICON_FS_ENTER = svgIcon('M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5');
const ICON_FS_EXIT = svgIcon('M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5');
const ICON_SIDE_HIDE = svgIcon('M4 5h16v14H4zM15 5v14M8 10l2 2-2 2');
const ICON_SIDE_SHOW = svgIcon('M4 5h16v14H4zM15 5v14M11 10l-2 2 2 2');

if (slug) player(slug);
else home();
