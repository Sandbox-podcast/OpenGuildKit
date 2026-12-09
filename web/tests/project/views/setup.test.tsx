// @vitest-environment happy-dom
import { afterEach, describe, expect, it, vi } from 'vitest';
import { Onboarding } from '@/project/onboarding/Onboarding';
import { invalidate } from '@/project/query';
import { button, cleanup, click, fakeApi, field, mount, type, wait } from './harness';

afterEach(async () => {
  await cleanup();
  window.localStorage.clear();
  savedDraft = emptyDraft();
});

const questions = [
  { id: 'name', prompt: 'Project name', type: 'text', default: 'portal' },
  { id: 'sector', prompt: 'Sector', type: 'select', default: 'general', choices: [{ id: 'general', label: 'General' }] },
  {
    id: 'personal_data',
    prompt: 'Personal data?',
    type: 'select',
    required: true,
    default: null,
    choices: [
      { id: 'yes', label: 'Yes' },
      { id: 'no', label: 'No' },
    ],
  },
  {
    id: 'people_decisions',
    prompt: 'People?',
    type: 'select',
    default: 'no',
    when: { personal_data: true },
    choices: [
      { id: 'yes', label: 'Yes' },
      { id: 'no', label: 'No' },
    ],
  },
  {
    id: 'norms',
    prompt: 'Norms',
    type: 'norms',
    default: 'yes',
    norms: [
      {
        id: 'gdpr-personal-data',
        title: 'GDPR personal data processing',
        prompt: 'GDPR?',
        help: 'Keep it when the project processes personal data.',
        when: { personal_data: true },
      },
    ],
  },
  {
    id: 'host',
    prompt: 'Host',
    type: 'select',
    default: 'other',
    choices: [
      { id: 'claude-code', label: 'Claude Code' },
      { id: 'other', label: 'Other' },
    ],
  },
];
const plan = {
  packs: [{ id: 'core', title: 'Core rules', version: '1.2.0', provenance: ['OpenGuildKit'], scope: null, rules: ['a', 'b', 'c'] }],
  excluded: [],
  conflicts: [],
  conventions: [],
  checks: [],
  rule_count: 3,
  rule_warning: '120 rules in force. Decline the patterns that do not concern the project.',
  patterns: [],
  regulations: [{ id: 'gdpr-personal-data', title: 'GDPR personal data processing', asks: '17 rules' }],
  files: [{ path: 'AGENTS.md', action: 'create' }],
  hook_available: true,
  confirm: 'confirmed-preview',
};
const installed: Record<string, unknown>[] = [];
const emptyDraft = () => ({
  revision: 0,
  answers: {},
  norms: {},
  edits: { added: [], removed: [] },
  express: false,
  step: null,
  deployment: null,
  source: null,
});
let savedDraft = emptyDraft();
const commands = {
  'onboarding --questions': () => ({ questions, draft: savedDraft, initialized: false }),
  'onboarding --save': (_argv: string[], uploads: Record<string, string>) => {
    savedDraft = { ...savedDraft, ...JSON.parse(uploads['draft.json'] ?? '{}'), revision: savedDraft.revision + 1 };
    return { draft: savedDraft, initialized: false };
  },
  // Personal data brings the GDPR, as recommend does.
  recommend: (_argv: string[], uploads: Record<string, string>) => {
    const answers = JSON.parse(uploads['answers.json'] ?? '{}');
    const gdpr = answers.personal_data === 'yes' || answers.personal_data === 'unsure';
    return {
      matched: gdpr ? [{ id: 'gdpr-personal-data', title: 'GDPR', reasons: ['personal data'], rules: 17 }] : [],
      suggested: [],
      recommended_packs: ['agent-workflow'],
      rule_count: gdpr ? 21 : 4,
    };
  },
  preview: plan,
  'onboarding --preview': plan,
  'onboarding --apply': () => {
    installed.push({ ...savedDraft.answers, norms: savedDraft.norms });
    return {};
  },
};
const choose = (container: HTMLElement, question: string, choice: string) =>
  click(
    container.querySelector<HTMLInputElement>(
      `[data-question="${question}"] input[value="${choice}"], input[name="${question}"][value="${choice}"]`,
    )!,
  );
const next = (container: HTMLElement) => click(button(container, 'Continuer'));
// Titles keep a non-breaking space before ? and :, as French typography wants.
const title = (container: HTMLElement) => container.querySelector('h1')?.textContent?.replace(/\u00a0/g, ' ');

describe('the guided setup of a project without a profile', () => {
  it('welcomes the person and offers the full and the short path', async () => {
    await fakeApi(commands);
    const { container } = await mount(<Onboarding />);
    await wait();
    expect(title(container)).toBe('Bienvenue dans la guilde');
    expect(container.textContent).toContain('quels fichiers de configuration seront modifiés après ton accord');
    expect(button(container, /Parcours complet/)).toBeTruthy();
    expect(button(container, /Parcours express/)).toBeTruthy();
  });

  it('walks the short path, asks each proposed law, and installs only once the plan is shown', async () => {
    vi.useFakeTimers();
    installed.length = 0;
    const api = await fakeApi(commands);
    const { container } = await mount(<Onboarding />);
    await wait();
    await click(button(container, /Parcours express/));
    expect(title(container)).toBe('Comment s’appelle ton projet ?');
    await type(field(container, 'Nom du projet'), 'Portail');
    await next(container);
    expect(title(container)).toBe('Dans quel secteur travaille le projet ?');
    await next(container);

    // Personal data has no default: the page says so and stays.
    expect(title(container)).toBe('Le logiciel traite-t-il des données personnelles ?');
    await next(container);
    expect(container.querySelector('[role="alert"]')?.textContent).toContain('pas de réponse par défaut');
    await choose(container, 'personal_data', 'yes');
    await wait(400);
    await next(container);
    expect(title(container)).toBe('Le logiciel note-t-il, classe-t-il ou choisit-il des personnes ?');
    await next(container);

    // The GDPR, proposed by the answer, waits for a decision; a no names who and why.
    expect(title(container)).toBe('RGPD : traitement de données personnelles');
    expect(container.textContent).toContain('Proposée à cause de : données personnelles');
    await next(container);
    expect(container.querySelector('[role="alert"]')?.textContent).toContain('décision d’une personne');
    await choose(container, 'norm-gdpr-personal-data', 'no');
    await next(container);
    expect(container.querySelector('[role="alert"]')?.textContent).toContain('qui décide');
    await type(field(container, 'Personne qui refuse'), 'CM');
    await type(field(container, 'Pourquoi'), 'The pilot stores company accounts only');
    await next(container);

    expect(title(container)).toBe('Quel agent de code utilise l’équipe ?');
    await choose(container, 'host', 'claude-code');
    await next(container);

    expect(title(container)).toBe('Relis, puis scelle');
    expect(api.sent('onboarding --apply')).toEqual([]);
    await wait(50);
    expect(container.textContent).toContain('Core rules');
    expect(container.textContent).toContain('refusée (CM)');
    // A plan with many rules says so in the CLI's words.
    expect(container.textContent).toContain('Beaucoup de règles : 120 rules in force.');
    await click(button(container, 'Installer la guilde'));
    expect(api.sent('onboarding --apply')).toEqual(['onboarding --apply confirmed-preview --json']);
    expect(installed[0]).toMatchObject({
      name: 'Portail',
      personal_data: 'yes',
      host: 'claude-code',
      norms: { 'gdpr-personal-data': { answer: 'no', by: 'CM', reason: 'The pilot stores company accounts only' } },
    });
    // Only what the person answered: a question left out keeps its default in the CLI, which detects the stack itself.
    expect(Object.keys(installed[0]!).sort()).toEqual(['host', 'name', 'norms', 'personal_data']);
  });

  it('resumes after a reload where the person was', async () => {
    await fakeApi(commands);
    const first = await mount(<Onboarding />);
    await wait();
    await click(button(first.container, /Parcours complet/));
    await click(button(first.container, 'C’est parti'));
    await type(field(first.container, 'Nom du projet'), 'Portail repris');
    await wait(250);
    await first.unmount();
    window.localStorage.clear();
    invalidate();

    const { container } = await mount(<Onboarding />);
    await wait();
    expect(container.textContent).toContain('Tu avais commencé');
    await click(button(container, 'Reprendre'));
    expect((field(container, 'Nom du projet') as HTMLInputElement).value).toBe('Portail repris');
  });

  it('resumes the approved apply when the project profile has yet to be written', async () => {
    const api = await fakeApi({
      ...commands,
      'onboarding --questions': {
        initialized: false,
        draft: { ...emptyDraft(), deployment: { phase: 'applying', approval: 'approved-before-interruption' } },
      },
    });
    const { container } = await mount(<Onboarding />);
    await wait();
    expect(title(container)).toBe('Reprendre l’installation');
    await click(button(container, 'Reprendre l’installation'));
    expect(api.sent('onboarding --apply')).toEqual(['onboarding --apply approved-before-interruption --json']);
  });

  it('says why a question is asked and what "I don’t know" keeps', async () => {
    await fakeApi(commands);
    const { container } = await mount(<Onboarding />);
    await wait();
    await click(button(container, /Parcours express/));
    await next(container);
    expect(container.textContent).toContain('Pourquoi on te le demande.');
    expect(container.textContent).toContain('Si tu ne sais pas.');
    await click(button(container, 'Je ne sais pas'));
    expect(title(container)).toBe('Le logiciel traite-t-il des données personnelles ?');
  });
});
