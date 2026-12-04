// Navigation : barre de progression segmentée par chapitre + menu des chapitres.
import { type Scenario, t } from '../scenario.ts';
import { ui } from './i18n.ts';

export class Stepper {
  private progress = document.getElementById('progress')!;
  private chapters = document.getElementById('chapters')!;
  private toggleBtn = document.getElementById('btn-chapters') as HTMLButtonElement;

  constructor(private sc: Scenario, private onGo: (index: number) => void) {
    this.toggleBtn.hidden = false;
    this.toggleBtn.addEventListener('click', () => this.setOpen(!this.chapters.classList.contains('open')));
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape') this.setOpen(false); });
  }

  private setOpen(open: boolean) {
    this.chapters.classList.toggle('open', open);
    this.toggleBtn.setAttribute('aria-expanded', String(open));
  }

  /** Reconstruit la barre et le menu (à l'init et au changement de langue). */
  build(lang: string) {
    const sc = this.sc;
    const fb = sc.game.languages[0];
    this.progress.replaceChildren();
    this.chapters.replaceChildren();
    this.chapters.setAttribute('aria-label', ui(lang, 'chapters'));
    const ol = document.createElement('ol');
    this.chapters.append(ol);

    sc.chapters.forEach((ch, ci) => {
      const idx = sc.steps.map((s, i) => (s.chapter === ch.id ? i : -1)).filter((i) => i >= 0);
      if (!idx.length) return;
      const title = t(ch.title, lang, fb);

      // Barre de progression
      const seg = document.createElement('div');
      seg.className = 'progress-chapter';
      seg.style.flexGrow = String(idx.length);
      seg.dataset.chapter = ch.id;
      const bar = document.createElement('div');
      bar.className = 'progress-steps';
      for (const i of idx) {
        const b = document.createElement('button');
        b.className = 'progress-step';
        b.dataset.index = String(i);
        b.title = `${title} — ${ui(lang, 'step')} ${i + 1}`;
        b.setAttribute('aria-label', b.title);
        b.addEventListener('click', () => this.onGo(i));
        bar.append(b);
      }
      const lbl = document.createElement('button');
      lbl.className = 'progress-label';
      lbl.textContent = title;
      lbl.tabIndex = -1;
      lbl.addEventListener('click', () => this.onGo(idx[0]));
      seg.append(bar, lbl);
      this.progress.append(seg);

      // Menu des chapitres
      const li = document.createElement('li');
      li.className = 'chapter';
      li.dataset.chapter = ch.id;
      const head = document.createElement('button');
      head.innerHTML = `<span class="chapter-num">${String(ci + 1).padStart(2, '0')}</span>`;
      head.append(title);
      head.addEventListener('click', () => { this.onGo(idx[0]); this.setOpen(false); });
      const sub = document.createElement('ol');
      sub.className = 'chapter-steps';
      for (const i of idx) {
        const s = sc.steps[i];
        const b = document.createElement('button');
        b.dataset.index = String(i);
        b.textContent = t(s.title, lang, fb) || firstWords(t(s.narration, lang, fb));
        b.addEventListener('click', () => { this.onGo(i); this.setOpen(false); });
        const sli = document.createElement('li');
        sli.append(b);
        sub.append(sli);
      }
      li.append(head, sub);
      ol.append(li);
    });
  }

  update(index: number) {
    const chapter = this.sc.steps[index].chapter;
    this.progress.querySelectorAll<HTMLElement>('.progress-step').forEach((b) => {
      const i = Number(b.dataset.index);
      b.dataset.done = String(i < index);
      if (i === index) b.setAttribute('aria-current', 'step'); else b.removeAttribute('aria-current');
    });
    this.progress.querySelectorAll<HTMLElement>('.progress-chapter').forEach((seg) => {
      seg.querySelector<HTMLElement>('.progress-label')!.dataset.active = String(seg.dataset.chapter === chapter);
    });
    this.chapters.querySelectorAll<HTMLElement>('.chapter-steps button').forEach((b) => {
      const cur = Number(b.dataset.index) === index;
      if (cur) {
        b.setAttribute('aria-current', 'step');
        // Défile uniquement le menu (pas la page).
        const cr = this.chapters.getBoundingClientRect(), br = b.getBoundingClientRect();
        if (br.top < cr.top) this.chapters.scrollTop -= cr.top - br.top + 8;
        else if (br.bottom > cr.bottom) this.chapters.scrollTop += br.bottom - cr.bottom + 8;
      } else b.removeAttribute('aria-current');
    });
  }
}

function firstWords(s: string, n = 7) {
  const w = s.split(/\s+/);
  return w.length > n ? w.slice(0, n).join(' ') + '…' : s;
}
