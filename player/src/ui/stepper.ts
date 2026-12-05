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

      // Menu des chapitres : chapitre ▸ section ▸ étapes, chaque niveau se déplie / se replie.
      const li = document.createElement('li');
      li.className = 'chapter';
      const det = document.createElement('details');
      det.dataset.chapter = ch.id;
      const head = document.createElement('summary');
      head.innerHTML = `<span class="chapter-num">${String(ci + 1).padStart(2, '0')}</span>`;
      head.append(title);
      const sub = document.createElement('ol');
      sub.className = 'chapter-steps';
      let secList: HTMLOListElement | null = null;
      let secId = '';
      for (const i of idx) {
        const s = sc.steps[i];
        const sec = s.section ? ch.sections?.find((x) => x.id === s.section) : undefined;
        if (!sec) { secList = null; secId = ''; sub.append(this.stepItem(i, lang)); continue; }
        if (sec.id !== secId) {
          secId = sec.id;
          const sli = document.createElement('li');
          sli.className = 'section';
          const sd = document.createElement('details');
          sd.dataset.section = `${ch.id}/${sec.id}`;
          const sh = document.createElement('summary');
          sh.textContent = t(sec.title, lang, fb);
          secList = document.createElement('ol');
          secList.className = 'section-steps';
          sd.append(sh, secList);
          sli.append(sd);
          sub.append(sli);
        }
        secList!.append(this.stepItem(i, lang));
      }
      det.append(head, sub);
      li.append(det);
      ol.append(li);
    });
    this.openKey = '';
  }

  private openKey = '';

  private stepItem(i: number, lang: string) {
    const fb = this.sc.game.languages[0];
    const s = this.sc.steps[i];
    const b = document.createElement('button');
    b.dataset.index = String(i);
    b.textContent = t(s.title, lang, fb) || firstWords(t(s.narration, lang, fb));
    b.addEventListener('click', () => { this.onGo(i); this.setOpen(false); });
    const li = document.createElement('li');
    li.append(b);
    return li;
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
    // Déplie le chapitre et la section en cours (et replie les autres) quand on en change.
    const step = this.sc.steps[index];
    const key = `${chapter}/${step.section ?? ''}`;
    if (key !== this.openKey) {
      this.openKey = key;
      this.chapters.querySelectorAll<HTMLDetailsElement>('details[data-chapter]').forEach((d) => { d.open = d.dataset.chapter === chapter; });
      this.chapters.querySelectorAll<HTMLDetailsElement>('details[data-section]').forEach((d) => { d.open = d.dataset.section === key; });
    }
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
