// Narration : fichier audio pré-généré (games/<slug>/audio/manifest.json) sinon Web Speech API.
// Muet : on attend un temps de lecture estimé, pour que la lecture auto reste utilisable.

/** manifest.json : { "fr": { "<stepId>": { "file": "fr/<stepId>.mp3", "hash": "…", "marks": [2.4], "pause": 0.3 } }, "en": … }
 *  marks : début (en secondes) de chaque temps de l'étape, après le temps 0.
 *  pause : silence (s) avant l'étape suivante, quand l'audio vient d'un enregistrement d'un seul tenant recoupé
 *  par étape (la pause que faisait la voix à cet endroit). */
export type AudioManifest = Record<string, Record<string, { file: string; hash?: string; marks?: number[]; pause?: number }>>;

/** Temps d'une étape : position (caractères) du début de chaque temps, et rappel quand la voix y arrive (k = 1, 2…). */
export interface BeatCues { offsets: number[]; onBeat: (k: number) => void }

export type SpeakResult = 'ended' | 'cancelled';

const BCP47: Record<string, string> = { fr: 'fr-FR', en: 'en-US', de: 'de-DE', es: 'es-ES', it: 'it-IT', nl: 'nl-NL' };

export class Narrator {
  muted = false;
  /** Une narration est en pause (reprise possible avec resume()). */
  paused = false;
  private _rate = 1;
  private token = 0;
  private audio: HTMLAudioElement | null = null;
  /** Fichiers de l'étape suivante, chargés pendant la lecture de l'étape en cours (url → élément prêt). */
  private preloaded = new Map<string, HTMLAudioElement>();
  private utter: SpeechSynthesisUtterance | null = null; // référence gardée (bug Chrome : onend perdu si GC)
  private utters: SpeechSynthesisUtterance[] = [];
  private beatTimer: number | undefined;
  private timer: number | undefined;
  private voices: SpeechSynthesisVoice[] = [];
  /** Attente muette en cours : temps restant et déclencheur, pour pouvoir la suspendre. */
  private waitLeft = 0;
  private waitStart = 0;
  private waitFire: (() => void) | undefined;
  private cancelWait: (() => void) | undefined;

  private constructor(private baseUrl: string, private manifest: AudioManifest | null) {
    if ('speechSynthesis' in window) {
      const load = () => { this.voices = speechSynthesis.getVoices(); };
      load();
      speechSynthesis.addEventListener?.('voiceschanged', load);
    }
  }

  static async load(baseUrl: string): Promise<Narrator> {
    let manifest: AudioManifest | null = null;
    try {
      const res = await fetch(`${baseUrl}audio/manifest.json`, { cache: 'no-cache' });
      if (res.ok && res.headers.get('content-type')?.includes('json')) manifest = await res.json();
    } catch { /* pas d'audio pré-généré : Web Speech */ }
    return new Narrator(baseUrl, manifest);
  }

  get hasRecorded() { return !!this.manifest; }

  get rate() { return this._rate; }
  /** S'applique aussitôt au fichier en cours ; la voix du navigateur, elle, change à l'étape suivante. */
  set rate(r: number) {
    this._rate = r;
    if (this.audio) this.audio.playbackRate = r;
  }

  /** Coupe/rétablit le son. Renvoie true si la lecture en cours a suivi sans redémarrer (fichier audio). */
  setMuted(m: boolean): boolean {
    this.muted = m;
    if (this.audio) { this.audio.muted = m; return true; }
    return false;
  }

  stop() {
    this.token++;
    if (this.audio) { this.audio.pause(); this.audio = null; }
    if ('speechSynthesis' in window) {
      if (this.paused) speechSynthesis.resume(); // Chrome : sinon la file reste en pause après cancel()
      speechSynthesis.cancel();
    }
    this.utter = null;
    this.utters = [];
    clearInterval(this.beatTimer);
    clearTimeout(this.timer);
    this.waitFire = undefined;
    this.cancelWait?.();
    this.cancelWait = undefined;
    this.paused = false;
  }

  /** Suspend la narration en cours sans perdre la position. Sans effet si rien ne joue. */
  pause() {
    if (this.paused) return;
    if (this.audio) this.audio.pause();
    else if (this.utter) speechSynthesis.pause();
    else if (this.waitFire) {
      clearTimeout(this.timer);
      this.waitLeft -= performance.now() - this.waitStart;
    } else return;
    this.paused = true;
  }

  /** Reprend là où pause() s'est arrêtée. */
  resume() {
    if (!this.paused) return;
    this.paused = false;
    if (this.audio) this.audio.play().catch(() => {});
    else if (this.utter) speechSynthesis.resume();
    else if (this.waitFire) this.armWait();
  }

  /** Pause (ms, à la vitesse de lecture) après une étape lue depuis son fichier, si l'enregistrement la donne. */
  pauseAfter(stepId: string, lang: string): number | undefined {
    const p = this.muted ? undefined : this.manifest?.[lang]?.[stepId]?.pause;
    return p === undefined ? undefined : (p * 1000) / this.rate;
  }

  /** Charge à l'avance le fichier d'une étape : l'enchaînement n'attend plus le réseau ni le décodage. */
  preload(stepId: string, lang: string) {
    const entry = this.manifest?.[lang]?.[stepId];
    if (!entry) return;
    const url = this.baseUrl + 'audio/' + entry.file;
    if (this.preloaded.has(url)) return;
    const a = new Audio();
    a.preload = 'auto';
    a.src = url;
    a.load();
    this.preloaded.set(url, a);
    // Quelques fichiers au plus (navigation rapide d'une étape à l'autre).
    while (this.preloaded.size > 3) this.preloaded.delete(this.preloaded.keys().next().value!);
  }

  async speak(stepId: string, text: string, lang: string, cues?: BeatCues): Promise<SpeakResult> {
    this.stop();
    const my = this.token;
    const offsets = cues?.offsets ?? [];
    let fired = 0;
    const fire = (k: number) => { while (fired < k && my === this.token) cues!.onBeat(++fired); };
    const finish = (r: SpeakResult) => { if (r === 'ended') fire(offsets.length); return r; };
    if (this.muted) return finish(await this.waitBeats(text, offsets, fire, my));

    const entry = this.manifest?.[lang]?.[stepId];
    if (entry) {
      const r = await this.playFile(this.baseUrl + 'audio/' + entry.file, my, offsets, text.length, entry.marks, fire);
      if (r !== 'error') return finish(r);
    }
    // Voix du navigateur seulement s'il en a une dans la bonne langue : sinon un français lu par
    // une voix étrangère est pire que le silence (le texte reste affiché).
    if ('speechSynthesis' in window && (this.voices.length === 0 || this.pickVoice(lang))) return finish(await this.tts(text, lang, my, offsets, fire));
    return finish(await this.waitBeats(text, offsets, fire, my));
  }

  /** Attente muette, découpée aux temps (temps de lecture estimé de chaque morceau). */
  private async waitBeats(text: string, offsets: number[], fire: (k: number) => void, my: number): Promise<SpeakResult> {
    const total = readingMs(text) / this.rate;
    const cuts = [0, ...offsets, text.length];
    for (let j = 0; j + 1 < cuts.length; j++) {
      if (j > 0) fire(j);
      const r = await this.wait(total * (cuts[j + 1] - cuts[j]) / Math.max(1, text.length), my);
      if (r !== 'ended') return r;
    }
    return 'ended';
  }

  private playFile(url: string, my: number, offsets: number[] = [], len = 1, marks?: number[], fire?: (k: number) => void): Promise<SpeakResult | 'error'> {
    return new Promise((resolve) => {
      const a = this.preloaded.get(url) ?? new Audio(url);
      this.preloaded.delete(url);                       // un élément ne sert qu'une fois (rejouer = recharger, en cache)
      this.audio = a;
      a.playbackRate = this.rate;
      if (offsets.length && fire) {
        // Temps : marques du manifest, sinon au prorata du texte.
        const at = () => (marks?.length === offsets.length ? marks : offsets.map((o) => (o / len) * (a.duration || 0)));
        clearInterval(this.beatTimer);
        this.beatTimer = window.setInterval(() => {
          if (my !== this.token || !a.duration) return;
          const m = at();
          let k = 0;
          while (k < m.length && a.currentTime >= m[k]) k++;
          fire(k);
        }, 50);
      }
      const done = (r: SpeakResult | 'error') => {
        if (my === this.token) clearInterval(this.beatTimer);
        if (my === this.token) { this.audio = null; this.paused = false; resolve(r); }
        else resolve('cancelled');
      };
      a.onended = () => done('ended');
      a.onerror = () => done('error');
      a.onpause = () => { if (my !== this.token) resolve('cancelled'); };
      a.play().catch(() => { if (!this.paused) done('error'); });
    });
  }

  private pickVoice(lang: string) {
    const tag = BCP47[lang] ?? lang;
    const cands = this.voices.filter((v) => v.lang.replace('_', '-').toLowerCase().startsWith(lang));
    const score = (v: SpeechSynthesisVoice) =>
      (v.lang.replace('_', '-') === tag ? 4 : 0) +
      (/natural|neural|premium|enhanced|google/i.test(v.name) ? 2 : 0) +
      (v.localService ? 0 : 1);
    return cands.sort((a, b) => score(b) - score(a))[0];
  }

  /** Voix du navigateur : un énoncé par temps, mis en file (pas de blanc) ; le temps se joue au début de son énoncé. */
  private tts(text: string, lang: string, my: number, offsets: number[] = [], fire?: (k: number) => void): Promise<SpeakResult> {
    return new Promise((resolve) => {
      const cuts = [0, ...offsets, text.length];
      const v = this.pickVoice(lang);
      // Un morceau vide (temps calé sur la fin du texte) n'est pas lu : ce temps se joue à la fin.
      const us = cuts.slice(0, -1).flatMap((c, j) => {
        const part = text.slice(c, cuts[j + 1]).trim();
        if (!part) return [];
        const u = new SpeechSynthesisUtterance(part);
        u.lang = BCP47[lang] ?? lang;
        if (v) u.voice = v;
        u.rate = this.rate;
        if (j > 0 && fire) u.onstart = () => fire(j);
        return [u];
      });
      const last = us[us.length - 1];
      const done = () => {
        if (my === this.token) { this.utter = null; this.utters = []; this.paused = false; resolve('ended'); }
        else resolve('cancelled');
      };
      last.onend = done;
      for (const u of us) u.onerror = done;
      this.utters = us;
      this.utter = last;
      for (const u of us) speechSynthesis.speak(u);
    });
  }

  private wait(ms: number, my: number): Promise<SpeakResult> {
    return new Promise((resolve) => {
      this.cancelWait = () => resolve('cancelled');
      this.waitLeft = ms;
      this.waitFire = () => {
        this.waitFire = undefined;
        this.cancelWait = undefined;
        resolve(my === this.token ? 'ended' : 'cancelled');
      };
      this.armWait();
    });
  }

  private armWait() {
    this.waitStart = performance.now();
    this.timer = window.setTimeout(() => this.waitFire?.(), Math.max(0, this.waitLeft));
  }
}

/** Durée de lecture estimée (≈ 2,7 mots/s), minimum 2,5 s. */
export function readingMs(text: string) {
  const words = text.trim().split(/\s+/).length;
  return Math.max(2500, (words / 2.7) * 1000);
}
