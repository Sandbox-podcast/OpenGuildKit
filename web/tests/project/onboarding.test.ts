import { describe, expect, it } from 'vitest';
import {
  answersFile,
  blocker,
  buildSteps,
  defaults,
  firstBlocked,
  keptPatterns,
  sectorNorms,
  togglePattern,
  topicQuestions,
  NO_EDITS,
  type SetupQuestion,
} from '@/project/onboarding/journey';
import { writtenFiles } from '@/project/onboarding/Launch';

// The questions of `init --questions`, in its order, reduced to what the guided setup reads.
const QUESTIONS: SetupQuestion[] = [
  { id: 'name', type: 'text', prompt: 'Project name', default: 'portal' },
  { id: 'sector', type: 'select', prompt: 'Sector', default: 'general', choices: [{ id: 'general', label: 'General' }] },
  { id: 'stack', type: 'list', prompt: 'Stack', default: [] },
  { id: 'components', type: 'components', prompt: 'Components', default: [] },
  { id: 'roles', type: 'multi-select', prompt: 'Roles', default: [] },
  { id: 'personal_data', type: 'select', prompt: 'Personal data', default: null, required: true },
  { id: 'people_decisions', type: 'select', prompt: 'People', default: 'no', when: { personal_data: true } },
  {
    id: 'norms',
    type: 'norms',
    prompt: 'Norms',
    default: 'yes',
    norms: [
      { id: 'gdpr-personal-data', title: 'GDPR', prompt: 'GDPR?', when: { personal_data: true } },
      { id: 'dora-financial-entity', title: 'DORA', prompt: 'DORA?', when: { sectors: ['financial-services', 'insurance'] } },
    ],
  },
  { id: 'patterns', type: 'multi-select', prompt: 'Patterns', default: null },
  { id: 'packs', type: 'multi-select', prompt: 'Packs', default: [] },
  { id: 'boards', type: 'multi-select', prompt: 'Boards', default: [] },
  { id: 'tools', type: 'list', prompt: 'Tools', default: ['github'] },
  { id: 'host', type: 'select', prompt: 'Host', default: 'other' },
  { id: 'guard', type: 'select', prompt: 'Guard', default: 'observe' },
  { id: 'research', type: 'select', prompt: 'Research', default: 'local-only' },
  { id: 'conventions', type: 'list', prompt: 'Conventions', default: [] },
  { id: 'checks', type: 'list', prompt: 'Checks', default: [] },
];
const keys = (steps: { key: string }[]) => steps.map((s) => s.key);

describe('the steps of the guided setup', () => {
  it('asks one question per screen, chapter by chapter, without an opening screen, and ends on the seal', () => {
    const steps = buildSteps(QUESTIONS, [], {}, false);
    expect(keys(steps)).toEqual([
      'q:name',
      'q:sector',
      'q:stack',
      'q:roles',
      'q:personal_data',
      'q:patterns',
      'q:packs',
      'q:boards',
      'q:research',
      'q:host',
      'q:guard',
      'q:tools',
      'q:conventions',
      'q:checks',
      'review',
    ]);
  });

  it('asks a personalised setup the essential questions and those of the themes it chose, in the chapters’ order', () => {
    expect(keys(buildSteps(QUESTIONS, [], {}, false, ['agent', 'regles']))).toEqual([
      'q:name',
      'q:sector',
      'q:personal_data',
      'q:patterns',
      'q:packs',
      'q:host',
      'q:guard',
      'review',
    ]);
    // Only Express folds a detected name into the review.
    expect(keys(buildSteps(QUESTIONS, [], {}, false, []))).toEqual(['q:name', ...keys(buildSteps(QUESTIONS, [], {}, true))]);
    // Express asks the essential questions whatever themes a personalised setup chose before.
    expect(keys(buildSteps(QUESTIONS, [], {}, true, ['habitudes']))).toEqual(keys(buildSteps(QUESTIONS, [], {}, true)));
  });

  it('names the optional questions each theme adds, never an essential one', () => {
    expect(topicQuestions(QUESTIONS, 'projet').map((q) => q.id)).toEqual(['stack', 'components']);
    expect(topicQuestions(QUESTIONS, 'agent').map((q) => q.id)).toEqual(['guard']);
    expect(topicQuestions(QUESTIONS, 'habitudes').map((q) => q.id)).toEqual(['tools', 'conventions', 'checks']);
  });

  it('asks about decisions on people only with personal data, and each proposed norm on its own screen', () => {
    const steps = buildSteps(QUESTIONS, ['gdpr-personal-data'], { personal_data: 'unsure' }, false);
    expect(keys(steps).filter((k) => k.includes('people') || k.startsWith('norm:'))).toEqual([
      'q:people_decisions',
      'norm:gdpr-personal-data',
    ]);
    expect(keys(buildSteps(QUESTIONS, [], { personal_data: 'no' }, false))).not.toContain('q:people_decisions');
  });

  it('shows the components the repository holds in place of the stack', () => {
    const detected = QUESTIONS.map((q) => (q.id === 'components' ? { ...q, default: [{ id: 'web', path: 'web', stack: ['React'] }] } : q));
    const steps = keys(buildSteps(detected, [], {}, false));
    expect(steps).toContain('q:components');
    expect(steps).not.toContain('q:stack');
  });

  it('keeps on the short path only what has no safe default, the sector and the norms', () => {
    const steps = buildSteps(QUESTIONS, ['gdpr-personal-data'], { personal_data: 'yes' }, true);
    expect(keys(steps)).toEqual(['q:sector', 'q:personal_data', 'q:people_decisions', 'norm:gdpr-personal-data', 'q:host', 'review']);
  });

  it('puts a question it does not know with the team habits, so none is out of reach', () => {
    const steps = buildSteps([...QUESTIONS, { id: 'future', type: 'text', prompt: 'A new question' }], [], {}, false);
    expect(steps.find((s) => s.key === 'q:future')?.chapter).toBe('habitudes');
  });
});

describe('what stops a step', () => {
  const [norm] = buildSteps(QUESTIONS, ['gdpr-personal-data'], { personal_data: 'yes' }, true).filter((s) => s.kind === 'norm');
  const personal = buildSteps(QUESTIONS, [], {}, true).find((s) => s.key === 'q:personal_data')!;

  it('waits for the required question and for a decision on each proposed norm', () => {
    expect(blocker(personal, {}, {})).toMatch(/pas de réponse par défaut/);
    expect(blocker(personal, { personal_data: 'no' }, {})).toBeNull();
    expect(blocker(norm!, {}, {})).toMatch(/décision d’une personne/);
    expect(blocker(norm!, {}, { 'gdpr-personal-data': { answer: 'yes' } })).toBeNull();
  });

  it('takes a no only with who and why', () => {
    expect(blocker(norm!, {}, { 'gdpr-personal-data': { answer: 'no', by: 'CM', reason: ' ' } })).toMatch(/qui décide/);
    expect(blocker(norm!, {}, { 'gdpr-personal-data': { answer: 'no', by: 'CM', reason: 'Company accounts only' } })).toBeNull();
  });

  it('sends the seal back to the first step still open', () => {
    const steps = buildSteps(QUESTIONS, ['gdpr-personal-data'], { personal_data: 'yes' }, true);
    expect(steps[firstBlocked(steps, { name: 'Portal', personal_data: 'yes' }, {})]?.key).toBe('norm:gdpr-personal-data');
  });
});

describe('the answers sent to init', () => {
  it('starts from the defaults, leaving out the norms, the components and the patterns', () => {
    expect(defaults(QUESTIONS)).toEqual({
      name: 'portal',
      sector: 'general',
      stack: [],
      roles: [],
      people_decisions: 'no',
      packs: [],
      boards: [],
      tools: ['github'],
      host: 'other',
      guard: 'observe',
      research: 'local-only',
      conventions: [],
      checks: [],
    });
  });

  it('sends the norms decided and the patterns only once the person changed the preselection', () => {
    const answers = { name: 'Portal', personal_data: 'yes' };
    const norms = { 'gdpr-personal-data': { answer: 'yes' as const }, 'dora-financial-entity': { answer: 'no' as const, by: 'CM' } };
    expect(answersFile(answers, norms, NO_EDITS, ['react-web'])).toEqual({
      name: 'Portal',
      personal_data: 'yes',
      norms: { 'gdpr-personal-data': 'yes' },
    });
    const edits = togglePattern(togglePattern(NO_EDITS, 'react-web', true, false), 'a-b-testing', false, true);
    expect(answersFile(answers, {}, edits, ['react-web', 'nextjs-react']).patterns).toEqual(['nextjs-react', 'a-b-testing']);
  });

  it('drops the answer on decisions about people once there is no personal data', () => {
    expect(answersFile({ personal_data: 'no', people_decisions: 'yes' }, {}, NO_EDITS, [])).toEqual({ personal_data: 'no' });
  });

  it('keeps a removed pattern removed when the preselection moves', () => {
    const edits = togglePattern(NO_EDITS, 'react-web', true, false);
    expect(keptPatterns(['react-web', 'python-development'], edits)).toEqual(['python-development']);
    expect(keptPatterns(['python-development'], togglePattern(edits, 'react-web', true, true))).toEqual(['python-development']);
  });

  it('names the laws a sector proposes, from the catalog', () => {
    expect(sectorNorms(QUESTIONS.find((q) => q.id === 'norms')!.norms!, 'insurance')).toEqual(['dora-financial-entity']);
  });
});

describe('the launch', () => {
  it('Issue #664: preserves whole paths in the manual Git checklist, ignoring unchanged files and unrelated control text', () => {
    const lines = [
      'Wrote .codex/hooks.json',
      'Wrote .codex/hooks.json',
      'Wrote .agents\\some folder\\reference.md',
      'other/file.md: unchanged',
      'other/dossier.md: kept: edited',
      '[enforced] Public research',
      '.agents/skills/openguildkit/SKILL.md: installed (openguildkit 0.17.1)',
    ];
    expect(writtenFiles(lines)).toEqual(['.codex/hooks.json', '.agents/some folder/reference.md', '.agents/skills/openguildkit/SKILL.md']);
  });
});
