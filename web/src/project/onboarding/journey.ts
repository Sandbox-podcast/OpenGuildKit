/**
 * The guided setup (#559): the questions of `init --questions` grouped in chapters, one step per screen, and the
 * answers file that `init --answers` reads. Nothing here talks to the server: the page gives it the questions, the
 * norms `recommend` proposes and what the person answered, and gets back the steps to show and the answers to send.
 */
import { normAnswers, type NormDraft } from '../setup';
import type { Question } from '../types';

export type Answers = Record<string, unknown>;
export type SetupQuestion = Question & {
  type: string;
  chapter?: ChapterId;
  essential?: boolean;
  when?: Record<string, unknown>;
  detected?: { tool: string; signals: string[] }[];
  proposed?: { command: string; evidence: string }[];
  examples?: unknown[];
  norms?: CatalogNorm[];
};
export interface CatalogNorm {
  id: string;
  title: string;
  prompt: string;
  help?: string;
  when?: { sectors?: string[]; personal_data?: boolean; people_decisions?: boolean; stack?: string[][] };
  sources?: { title: string; url: string }[];
}

export type ChapterId = 'projet' | 'equipe' | 'donnees' | 'regles' | 'conseil' | 'agent' | 'habitudes' | 'sceau';
export interface Chapter {
  id: ChapterId;
  title: string;
  /** What the chapter sets up, in one sentence. */
  lead: string;
  /** The picture of the place (web/public/assets/rooms). */
  room: string;
}

export const CHAPTERS: Chapter[] = [
  {
    id: 'projet',
    title: 'Ton projet',
    lead: 'Son nom, son secteur et ses technologies : de quoi choisir les bonnes règles.',
    room: 'blueprint',
  },
  { id: 'equipe', title: 'Ton équipe', lead: 'Les métiers qui travaillent sur le projet. Chacun apporte sa méthode.', room: 'guilde' },
  {
    id: 'donnees',
    title: 'Données et lois',
    lead: 'Tu choisis les consignes de l’agent, pas les lois qui s’appliquent.',
    room: 'bibliotheque',
  },
  { id: 'regles', title: 'Les règles', lead: 'Les modèles de travail et les packs de règles que l’agent suivra.', room: 'forge' },
  { id: 'conseil', title: 'Le conseil', lead: 'Les expertises de revue et les sources autorisées.', room: 'conseil' },
  { id: 'agent', title: 'Ton agent', lead: 'Ton agent de code et les contrôles sur ses modifications.', room: 'tour' },
  { id: 'habitudes', title: 'Les habitudes', lead: 'Les outils, les vérifications et les conventions du projet.', room: 'intendance' },
  {
    id: 'sceau',
    title: 'Le sceau',
    lead: 'Relis les fichiers et les contrôles proposés. Seul ton brouillon est enregistré avant ta confirmation.',
    room: 'chroniques',
  },
];

/** The chapter of each question of `init --questions`; a question the page does not know goes to the team's habits. */
const CHAPTER_OF: Record<string, ChapterId> = {
  name: 'projet',
  sector: 'projet',
  stack: 'projet',
  components: 'projet',
  roles: 'equipe',
  personal_data: 'donnees',
  people_decisions: 'donnees',
  norms: 'donnees',
  patterns: 'regles',
  packs: 'regles',
  boards: 'conseil',
  research: 'conseil',
  host: 'agent',
  guard: 'agent',
  tools: 'habitudes',
  checks: 'habitudes',
  conventions: 'habitudes',
};

/** The questions every path asks: those without a safe default, and the sector, which decides the laws proposed. */
const ESSENTIAL = new Set(['name', 'sector', 'personal_data', 'people_decisions', 'norms', 'host']);

/**
 * The chapters a personalised setup chooses (TOPICS of onboarding_draft.py): each adds its optional questions, and a
 * chapter left out keeps their recommended defaults. `null` chooses every chapter, as a draft saved before them does.
 */
export const TOPIC_IDS: ChapterId[] = ['projet', 'equipe', 'regles', 'conseil', 'agent', 'habitudes'];
export type Topics = ChapterId[] | null;
export type Usage = 'individual' | 'team' | 'enterprise';
export type UsagePaths = Record<Usage, { express: boolean; topics: Topics }>;

const essential = (q: SetupQuestion) => q.essential ?? ESSENTIAL.has(q.id);

/** Whether a path asks a question: always an essential one; express no other; a personalised setup its chapters'. */
const asked = (q: SetupQuestion, chapter: ChapterId, express: boolean, topics: Topics) =>
  essential(q) || (!express && (topics === null || topics.includes(chapter)));

/** The optional questions of a chapter, which choosing it adds. */
export const topicQuestions = (questions: SetupQuestion[], topic: ChapterId) =>
  questions.filter((q) => (q.chapter ?? chapterOf(q.id)) === topic && !essential(q));

export type StepKind = 'question' | 'norm' | 'review';
export interface Step {
  /** Stable across renders: `q:sector`, `norm:gdpr-personal-data`, `review`. */
  key: string;
  kind: StepKind;
  chapter: ChapterId;
  question?: SetupQuestion;
  norm?: string;
}

export const chapterOf = (id: string): ChapterId => CHAPTER_OF[id] ?? 'habitudes';
export const chapter = (id: ChapterId) => CHAPTERS.find((c) => c.id === id)!;

/** Display the CLI's aliases without changing the saved answer. Only uncertainty accepts spaces and mixed case. */
export function personalDataChoice(value: unknown) {
  if (value === true || value === 'yes') return 'yes';
  if (value === false || value === 'no') return 'no';
  if (typeof value === 'string' && ['?', 'UNSURE'].includes(value.trim().toUpperCase())) return 'unsure';
}

/** Personal data answered yes, or unsure, which the CLI treats as the protective yes. */
export const handlesPersonalData = (answers: Answers) => {
  const choice = personalDataChoice(answers.personal_data);
  return choice === 'yes' || choice === 'unsure';
};

/** Whether a question's `when` holds for these answers. Only `personal_data` is known; another condition shows the question. */
export function applies(question: SetupQuestion, answers: Answers) {
  const when = question.when;
  if (!when) return true;
  if ('personal_data' in when) return handlesPersonalData(answers) === !!when.personal_data;
  return true;
}

/** Components detected in the repository: the `components` question replaces `stack` when there is one. */
export const detectedComponents = (questions: SetupQuestion[]) => {
  const q = questions.find((x) => x.id === 'components');
  return Array.isArray(q?.default) ? (q.default as Component[]) : [];
};
/** Before applying the plan, distinguish what the repository showed from any stack the person entered. */
export function detectedTechnologies(questions: SetupQuestion[]): string[] {
  const found = detectedComponents(questions).flatMap((c) => c.stack);
  const stack = questions.find((q) => q.id === 'stack')?.default;
  const values = found.length ? found : Array.isArray(stack) ? stack : [];
  return [...new Set(values.filter((v): v is string => typeof v === 'string'))];
}

export interface Component {
  id: string;
  path: string;
  stack: string[];
}

/**
 * The steps to show, in order: one step per question the path asks and that applies, chapter by chapter, the norms
 * question becoming one step per norm `recommend` proposes, then the review. The same as onboarding_steps of the CLI.
 */
export function buildSteps(
  questions: SetupQuestion[],
  proposedNorms: string[],
  answers: Answers,
  express: boolean,
  topics: Topics = null,
): Step[] {
  const components = detectedComponents(questions).length > 0;
  const byChapter = new Map<ChapterId, Step[]>(CHAPTERS.map((c) => [c.id, []]));
  for (const question of questions) {
    const chapter = question.chapter ?? chapterOf(question.id);
    if (!applies(question, answers) || !asked(question, chapter, express, topics)) continue;
    if (express && question.id === 'name' && String(answers.name ?? question.default ?? '').trim()) continue;
    if (question.id === 'stack' && components) continue;
    if (question.id === 'components' && !components) continue;
    const list = byChapter.get(chapter)!;
    if (question.type === 'norms') {
      for (const id of proposedNorms) list.push({ key: `norm:${id}`, kind: 'norm', chapter: 'donnees', norm: id, question });
    } else list.push({ key: `q:${question.id}`, kind: 'question', chapter, question });
  }
  return [...CHAPTERS.flatMap((c) => byChapter.get(c.id)!), { key: 'review', kind: 'review', chapter: 'sceau' }];
}

/** What still stops a step: a required answer missing, a norm without a yes or a complete no. Null when it can be left. */
export function blocker(step: Step, answers: Answers, norms: Record<string, NormDraft>): string | null {
  if (step.kind === 'norm') {
    const draft = norms[step.norm!];
    if (!draft) return 'Indique si tu inclus ces règles : il faut une décision d’une personne.';
    if (draft.answer === 'no' && (!draft.by?.trim() || !draft.reason?.trim())) return 'Un refus nomme la personne qui décide, et pourquoi.';
    return null;
  }
  const q = step.question;
  if (!q) return null;
  if (q.id === 'name' && !String(answers.name ?? '').trim()) return 'Donne un nom au projet.';
  if (q.required && (answers[q.id] === undefined || answers[q.id] === ''))
    return 'Cette question attend ta réponse : elle n’a pas de réponse par défaut.';
  return null;
}

/** The first step that still stops the setup, from the start: the review sends the person back to it. */
export const firstBlocked = (steps: Step[], answers: Answers, norms: Record<string, NormDraft>) =>
  steps.findIndex((s) => s.kind !== 'review' && blocker(s, answers, norms) !== null);

/** The patterns the person changed against the preselection, kept apart so that a later answer can move the preselection. */
export interface PatternEdits {
  added: string[];
  removed: string[];
}
export const NO_EDITS: PatternEdits = { added: [], removed: [] };

export function patternIds(value: unknown, fallback: string[]): string[] {
  if (!Array.isArray(value)) return fallback;
  return value.map((entry) => (typeof entry === 'string' ? entry : entry?.id)).filter((id): id is string => typeof id === 'string');
}

/** The patterns kept: the preselection minus those removed, plus those added. */
export const keptPatterns = (preselected: string[], edits: PatternEdits) => [
  ...preselected.filter((id) => !edits.removed.includes(id)),
  ...edits.added.filter((id) => !preselected.includes(id)),
];

export function togglePattern(edits: PatternEdits, id: string, preselected: boolean, keep: boolean): PatternEdits {
  const added = edits.added.filter((x) => x !== id);
  const removed = edits.removed.filter((x) => x !== id);
  if (preselected && !keep) removed.push(id);
  if (!preselected && keep) added.push(id);
  return { added, removed };
}

/**
 * The answers file for `recommend`, `preview` and `init`: what the person answered (a question left out keeps its
 * default in the CLI), the norms with a yes or a complete no, and the patterns only when they changed the
 * preselection (left out, `init` keeps it).
 */
export function answersFile(answers: Answers, norms: Record<string, NormDraft>, edits: PatternEdits, preselected: string[]) {
  const out: Answers = { ...answers };
  if (!handlesPersonalData(answers)) delete out.people_decisions;
  const decided = normAnswers(norms);
  if (Object.keys(decided).length) out.norms = decided;
  if (edits.added.length || edits.removed.length) {
    const original = Array.isArray(answers.patterns) ? answers.patterns : [];
    out.patterns = keptPatterns(patternIds(answers.patterns, preselected), edits).map(
      (id) => original.find((entry) => entry?.id === id) ?? id,
    );
  }
  return out;
}

/** What the page keeps in the browser between two visits, per project folder. */
export interface Draft {
  answers: Answers;
  norms: Record<string, NormDraft>;
  edits: PatternEdits;
  express: boolean;
  /** The chapters of a personalised setup; null asks every chapter. */
  topics: Topics;
  step: string | null;
}

/** The topics of a saved draft: a list of known chapters, or null for every chapter. */
export const savedTopics = (value: unknown): Topics =>
  Array.isArray(value) ? TOPIC_IDS.filter((id) => (value as unknown[]).includes(id)) : null;
const draftKey = (root: string) => `ogk:onboarding:${root}`;

export function loadDraft(root: string): Draft | null {
  try {
    const raw = window.localStorage.getItem(draftKey(root));
    const draft = raw ? (JSON.parse(raw) as Partial<Draft>) : null;
    if (!draft || typeof draft.answers !== 'object' || draft.answers === null) return null;
    return {
      answers: draft.answers,
      norms: draft.norms ?? {},
      edits: { added: draft.edits?.added ?? [], removed: draft.edits?.removed ?? [] },
      express: !!draft.express,
      topics: savedTopics(draft.topics),
      step: typeof draft.step === 'string' ? draft.step : null,
    };
  } catch {
    return null;
  }
}

export function saveDraft(root: string, draft: Draft | null) {
  try {
    if (draft) window.localStorage.setItem(draftKey(root), JSON.stringify(draft));
    else window.localStorage.removeItem(draftKey(root));
  } catch {
    // Older versions kept drafts here. The project now owns the saved state.
  }
}

/** What the page shows before an answer: each question's default, except the norms, answered one by one. It is never
 * sent: the CLI applies the same defaults to the questions left out, and detects the stack when `stack` is absent. */
export function defaults(questions: SetupQuestion[]): Answers {
  const out: Answers = {};
  for (const q of questions) {
    if (q.type === 'norms' || q.id === 'components' || q.id === 'patterns') continue;
    if (q.default !== undefined && q.default !== null) out[q.id] = q.default;
  }
  return out;
}

/** The laws a sector card announces: the catalog norms whose condition names that sector. */
export const sectorNorms = (norms: CatalogNorm[], sector: string) =>
  norms.filter((n) => n.when?.sectors?.includes(sector)).map((n) => n.id);
