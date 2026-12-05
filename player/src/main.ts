// Point d'entrée du lecteur.
//   ./                         → liste des jeux
//   ./?game=<slug>&lang=fr     → lecteur, étape via #step=<id>
//   &snap=1                    → sans animation (captures d'écran)
import { type Scenario, type ResolvedStep, resolveSteps, t } from './scenario.ts';
import { BoardView } from './render/board.ts';
import { Narrator } from './audio.ts';
import { Stepper } from './ui/stepper.ts';
import { renderNarration } from './ui/narration.ts';
import { applyUi, ui } from './ui/i18n.ts';

const params = new URLSearchParams(location.search);
const slug = params.get('game');
const snap = params.has('snap');
if (snap) document.body.classList.add('snap');

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;

declare global {
  interface Window { __rdj?: { ready: boolean; steps: string[]; go: (i: number) => void; error?: string } }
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
  const board = new BoardView($('board') as unknown as SVGSVGElement, sc);
  const narrator = await Narrator.load(base);
  let lang = pickLang(sc.game.languages);
  let index = 0;
  let shownIndex: number | null = null;
  let playing = false;
  let loopId = 0;
  const last = sc.steps.length - 1;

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
      show(index, false);
      if (playing) startLoop();
    });
    stepper.build(lang);
    updatePlayButton();
    updateMuteButton();
  }

  function show(i: number, animate = !snap) {
    index = Math.max(0, Math.min(last, i));
    const prev = shownIndex === null ? null : resolved[shownIndex];
    // Les allers-retours avec la banque (source) ne s'animent qu'entre deux étapes voisines.
    const flows = shownIndex !== null && Math.abs(index - shownIndex) === 1;
    board.render(resolved[index], prev, sc.steps[index], lang, animate && shownIndex !== null, flows);
    shownIndex = index;
    renderNarration(sc, index, lang);
    stepper.update(index);
    ($('btn-prev') as HTMLButtonElement).disabled = index === 0;
    ($('btn-next') as HTMLButtonElement).disabled = index === last;
    const hash = `#step=${sc.steps[index].id}`;
    if (location.hash !== hash) history.replaceState(null, '', hash);
  }

  function goUser(i: number) {
    narrator.stop();
    show(i);
    if (playing) startLoop();
  }

  const speakCurrent = () => {
    const s = sc.steps[index];
    return narrator.speak(s.id, t(s.narration, lang, sc.game.languages[0]), lang);
  };

  function startLoop() {
    const my = ++loopId;
    (async () => {
      while (playing && my === loopId) {
        const r = await speakCurrent();
        if (my !== loopId || !playing || r === 'cancelled') return;
        if (index >= last) { setPlaying(false); return; }
        await new Promise((res) => setTimeout(res, 700));
        if (my !== loopId || !playing) return;
        show(index + 1);
      }
    })();
  }

  function setPlaying(p: boolean) {
    playing = p;
    if (!p) { loopId++; narrator.stop(); }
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
    if (playing) { setPlaying(false); return; }
    if (index === last) show(0);
    setPlaying(true);
    startLoop();
  }

  $('btn-prev').addEventListener('click', () => goUser(index - 1));
  $('btn-next').addEventListener('click', () => goUser(index + 1));
  $('btn-play').addEventListener('click', togglePlay);
  $('btn-listen').addEventListener('click', () => {
    setPlaying(false);
    const was = narrator.muted;
    narrator.muted = false; // écouter = forcer le son
    speakCurrent();
    narrator.muted = was;
  });
  $('btn-mute').addEventListener('click', () => {
    narrator.muted = !narrator.muted;
    updateMuteButton();
    if (playing) { narrator.stop(); startLoop(); }
  });
  const speeds = [1, 1.25, 0.85];
  $('btn-speed').addEventListener('click', () => {
    narrator.rate = speeds[(speeds.indexOf(narrator.rate) + 1) % speeds.length];
    $('btn-speed').textContent = `${narrator.rate}×`;
  });

  document.addEventListener('keydown', (e) => {
    if (e.target instanceof HTMLInputElement || e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.key === 'ArrowRight') { e.preventDefault(); goUser(index + 1); }
    else if (e.key === 'ArrowLeft') { e.preventDefault(); goUser(index - 1); }
    else if (e.key === 'Home') { e.preventDefault(); goUser(0); }
    else if (e.key === 'End') { e.preventDefault(); goUser(last); }
    else if (e.key === ' ' && !(e.target instanceof HTMLButtonElement)) { e.preventDefault(); togglePlay(); }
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

  let resizeTimer: number | undefined;
  window.addEventListener('resize', () => {
    clearTimeout(resizeTimer);
    resizeTimer = window.setTimeout(() => show(index, false), 150);
  });

  applyLang();
  show(indexFromHash() ?? 0, false);
  window.__rdj = { ready: true, steps: sc.steps.map((s) => s.id), go: (i) => show(i, false) };
}

if (slug) player(slug);
else home();
