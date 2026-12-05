// Narration : fichier audio pré-généré (games/<slug>/audio/manifest.json) sinon Web Speech API.
// Muet : on attend un temps de lecture estimé, pour que la lecture auto reste utilisable.

/** manifest.json : { "fr": { "<stepId>": { "file": "fr/<stepId>.mp3", "hash": "…" } }, "en": … } */
export type AudioManifest = Record<string, Record<string, { file: string; hash?: string }>>;

export type SpeakResult = 'ended' | 'cancelled';

const BCP47: Record<string, string> = { fr: 'fr-FR', en: 'en-US', de: 'de-DE', es: 'es-ES', it: 'it-IT', nl: 'nl-NL' };

export class Narrator {
  muted = false;
  /** Une narration est en pause (reprise possible avec resume()). */
  paused = false;
  private _rate = 1;
  private token = 0;
  private audio: HTMLAudioElement | null = null;
  private utter: SpeechSynthesisUtterance | null = null; // référence gardée (bug Chrome : onend perdu si GC)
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

  async speak(stepId: string, text: string, lang: string): Promise<SpeakResult> {
    this.stop();
    const my = this.token;
    if (this.muted) return this.wait(readingMs(text) / this.rate, my);

    const entry = this.manifest?.[lang]?.[stepId];
    if (entry) {
      const r = await this.playFile(this.baseUrl + 'audio/' + entry.file, my);
      if (r !== 'error') return r;
    }
    // Voix du navigateur seulement s'il en a une dans la bonne langue : sinon un français lu par
    // une voix étrangère est pire que le silence (le texte reste affiché).
    if ('speechSynthesis' in window && (this.voices.length === 0 || this.pickVoice(lang))) return this.tts(text, lang, my);
    return this.wait(readingMs(text) / this.rate, my);
  }

  private playFile(url: string, my: number): Promise<SpeakResult | 'error'> {
    return new Promise((resolve) => {
      const a = new Audio(url);
      this.audio = a;
      a.playbackRate = this.rate;
      const done = (r: SpeakResult | 'error') => {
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

  private tts(text: string, lang: string, my: number): Promise<SpeakResult> {
    return new Promise((resolve) => {
      const u = new SpeechSynthesisUtterance(text);
      u.lang = BCP47[lang] ?? lang;
      const v = this.pickVoice(lang);
      if (v) u.voice = v;
      u.rate = this.rate;
      const done = () => {
        if (my === this.token) { this.utter = null; this.paused = false; resolve('ended'); }
        else resolve('cancelled');
      };
      u.onend = done;
      u.onerror = done;
      this.utter = u;
      speechSynthesis.speak(u);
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
