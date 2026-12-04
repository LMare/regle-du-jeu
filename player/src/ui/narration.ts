// Panneau de narration : chapitre, compteur, titre, texte et sources de l'étape.
import { type Scenario, t } from '../scenario.ts';
import { ui } from './i18n.ts';

const $ = (id: string) => document.getElementById(id)!;

export function renderNarration(sc: Scenario, index: number, lang: string) {
  const step = sc.steps[index];
  const fb = sc.game.languages[0];
  const chapter = sc.chapters.find((c) => c.id === step.chapter);
  $('chapter-name').textContent = t(chapter?.title, lang, fb);
  $('step-count').textContent = `${index + 1} / ${sc.steps.length}`;
  $('step-title').textContent = t(step.title, lang, fb);
  $('narration-text').textContent = t(step.narration, lang, fb);
  $('board-desc').textContent = t(step.narration, lang, fb);

  const src = $('step-sources');
  src.replaceChildren();
  const refs = step.sourceRefs ?? [];
  if (refs.length) {
    const colon = lang === 'fr' ? ' : ' : ': '; // espace fine insécable en français
    src.append(`${ui(lang, refs.length > 1 ? 'sources' : 'source')}${colon}`);
    refs.forEach((ref, i) => {
      const [sid, anchor] = ref.split('#');
      const s = sc.game.sources.find((x) => x.id === sid);
      if (!s) return;
      if (i) src.append(' · ');
      const label = anchor ? `${s.label} (${anchor})` : s.label;
      if (s.url) {
        const a = document.createElement('a');
        a.href = s.url;
        a.target = '_blank';
        a.rel = 'noopener';
        a.textContent = label;
        src.append(a);
      } else {
        src.append(label);
      }
    });
  }
}
