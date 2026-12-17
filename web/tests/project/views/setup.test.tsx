// @vitest-environment happy-dom
import { act } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { Onboarding } from '@/project/onboarding/Onboarding';
import { PatternsField } from '@/project/onboarding/fields';
import { answersFile, type PatternEdits } from '@/project/onboarding/journey';
import { invalidate } from '@/project/query';
import { button, cleanup, click, fails, fakeApi, field, mount, type, wait } from './harness';

afterEach(async () => {
  await cleanup();
  window.localStorage.clear();
  savedDraft = emptyDraft();
});

const usages = {
  individual: { express: true, topics: [] },
  team: { express: false, topics: ['projet', 'equipe', 'agent', 'habitudes'] },
  enterprise: { express: false, topics: null },
};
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
  {
    id: 'guard',
    prompt: 'Guard',
    type: 'select',
    default: 'observe',
    choices: [
      { id: 'off', label: 'Off' },
      { id: 'observe', label: 'Observe' },
      { id: 'enforce', label: 'Enforce' },
    ],
  },
  {
    id: 'research',
    prompt: 'Research',
    type: 'select',
    default: 'local-only',
    choices: [
      { id: 'local-only', label: 'Local only' },
      { id: 'public-sources', label: 'Public sources' },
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
  host: 'claude-code',
  weakens: [],
  needs_terminal: false,
  terminal_command: null,
  controls: [
    { id: 'approval', title: 'The agent cannot run the approval command', status: 'enforced', detail: 'Deny rules.', relies_on: 'host' },
    { id: 'external-actions', title: 'External actions need a recorded decision', status: 'human', detail: 'Ask.', relies_on: 'person' },
  ],
  human_actions: [{ id: 'new-session', text: 'Start a new agent session once the host is connected.' }],
};
const installed: Record<string, unknown>[] = [];
const emptyDraft = () => ({
  revision: 0,
  answers: {} as Record<string, unknown>,
  norms: {},
  edits: { added: [], removed: [] },
  express: false,
  topics: null as string[] | null,
  step: null as string | null,
  deployment: null,
  source: null,
});
let savedDraft = emptyDraft();
const commands = {
  'onboarding --questions': () => ({ usages, questions, draft: savedDraft, initialized: false }),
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
// Titles keep a non-breaking space before ? and :, as French typography wants.
const title = (container: HTMLElement) => container.querySelector('h1')?.textContent?.replace(/\u00a0/g, ' ');

describe('the guided setup of a project without a profile', () => {
  it('Issue #759: keeps a chosen method removable when its role no longer suggests it', async () => {
    const ab = { id: 'a-b-testing', title: 'A/B testing' };
    const keep = { id: 'react-web', title: 'React' };
    const choices = [ab, keep].map(({ id, title }) => ({ id, label: title }));
    let edits: PatternEdits = { added: [], removed: ['nextjs-react'] };
    const methods = (product: boolean) => (
      <PatternsField
        q={{ id: 'patterns', prompt: 'Patterns', type: 'multi-select', choices }}
        recommendation={{ matched: [keep], suggested: product ? [ab] : [], recommended_packs: [], rule_count: 1 }}
        norms={[]}
        selected={[keep.id, 'nextjs-react']}
        edits={edits}
        onEdits={(next) => (edits = next)}
      />
    );
    const { container, root } = await mount(methods(true));
    const abChoice = () => container.querySelector<HTMLInputElement>('input[value="a-b-testing"]');
    await choose(container, 'patterns-suggested', ab.id);
    await act(() => root.render(methods(false)));
    expect(abChoice()?.checked).toBe(true);
    expect(abChoice()?.closest('details')?.open).toBe(true);
    expect(answersFile({}, {}, edits, [keep.id, 'nextjs-react']).patterns).toEqual([keep.id, ab.id]);
    await choose(container, 'patterns-suggested', ab.id);
    await act(() => root.render(methods(false)));
    expect(abChoice()).toBeNull();
    expect(answersFile({}, {}, edits, [keep.id, 'nextjs-react']).patterns).toEqual([keep.id]);
    expect(edits).toEqual({ added: [], removed: ['nextjs-react'] });
  });

  it('offers three usages before asking any project questions', async () => {
    await fakeApi(commands);
    const { container } = await mount(<Onboarding />);
    await wait();
    expect(title(container)).toBe('Pour qui configures-tu OpenGuildKit ?');
    expect([...container.querySelectorAll('.onb-path strong')].map((x) => x.textContent)).toEqual(['Individuel', 'Équipe', 'Entreprise']);
    expect(container.querySelector('[data-question]')).toBeNull();
    expect(savedDraft.revision).toBe(0);
    expect(button(container, 'Personnaliser')).toBeTruthy();
  });

  it('changes the actual questions without erasing answers or applying a plan', async () => {
    vi.useFakeTimers();
    const api = await fakeApi(commands);
    const { container } = await mount(<Onboarding />);
    await click(button(container, /Entreprise/));
    expect(container.textContent).toContain('Le conseil');
    await type(field(container, 'Nom du projet'), 'Portail');
    await click(button(container, 'Changer d’usage'));
    await click(button(container, /Équipe/));
    expect(container.textContent).not.toContain('Le conseil');
    expect(field(container, 'Nom du projet').value).toBe('Portail');
    expect(savedDraft.topics).toEqual(usages.team.topics);
    await click(button(container, 'Changer d’usage'));
    await click(button(container, /Individuel/));
    expect(savedDraft.express).toBe(true);
    expect(container.textContent).toContain('Portail');
    expect(container.querySelector('[data-question="guard"]')).toBeNull();
    expect(container.querySelector('[data-question="personal_data"]')).not.toBeNull();
    expect(api.sent('onboarding --apply')).toEqual([]);
  });

  it.each([true, false])('Issue #660: clears the imported profile label only after an acknowledged reset (saved: %s)', async (saved) => {
    vi.useFakeTimers();
    const source = { name: 'team-profile.json', sha256: 'a'.repeat(64) };
    const imported = { ...emptyDraft(), revision: 1, step: 'q:name', answers: { name: 'Client', host: 'claude-code' }, source };
    const api = await fakeApi({
      ...commands,
      'onboarding --questions': { usages, questions, draft: imported, initialized: false },
      'onboarding --save': saved ? commands['onboarding --save'] : fails('Draft changed in another session'),
    });
    const { container } = await mount(<Onboarding />);
    await click(button(container, 'Effacer mes réponses'));
    await click(button(container, 'Annuler'));
    expect(container.textContent).toContain(source.name);
    expect(api.sent('onboarding --save')).toEqual([]);
    await click(button(container, 'Effacer mes réponses'));
    await click(button(container, 'Confirmer l’effacement'));
    await wait(250);
    expect(api.sent('onboarding --save')).toHaveLength(1);
    if (!saved) {
      expect(container.textContent).toContain('Draft changed in another session');
      expect(container.textContent).toContain(source.name);
      expect(button(container, 'Effacer mes réponses').disabled).toBe(false);
      expect(container.querySelector('[role="alert"] a[target="_blank"]')).toBeNull();
      await click(button(container, 'Reprendre'));
      expect(field(container, 'Nom du projet').value).toBe('Client');
      return;
    }
    expect(savedDraft.answers).toEqual({});
    expect(container.textContent).not.toContain(source.name);
    await click(button(container, /Individuel/));
    await click(button(container, 'Retour'));
    expect(container.textContent).not.toContain(source.name);
  });

  it('Issue #771: returning to the last saved value cannot clear a conflict with another session', async () => {
    const responses: Record<string, unknown> = { ...commands };
    await fakeApi(responses);
    const { container } = await mount(<Onboarding />);
    await click(button(container, /Individuel/));
    await click(button(container, 'Modifier le nom'));
    const name = field(container, 'Nom du projet');
    await type(name, 'Alpha');
    await wait(250);
    expect(savedDraft.answers.name).toBe('Alpha');

    savedDraft = { ...savedDraft, answers: { ...savedDraft.answers, name: 'Bravo' }, revision: savedDraft.revision + 1 };
    responses['onboarding --save'] = fails('[OGK-ONBOARDING-004] Draft changed in another session');
    await type(name, 'Charlie');
    await wait(250);
    expect(container.querySelector('[role="alert"] a')).not.toBeNull();

    await type(name, 'Alpha');
    await wait(250);
    expect(container.querySelector('[role="alert"] a')).not.toBeNull();
    expect(container.textContent).not.toContain('Brouillon enregistré dans le projet.');
    expect(name.value).toBe('Alpha');
    expect(savedDraft.answers.name).toBe('Bravo');
  });

  it('Issue #771: an uncertain save keeps the local input without offering to abandon it', async () => {
    await fakeApi(commands);
    const send = globalThis.fetch;
    vi.stubGlobal('fetch', (input: string, init?: RequestInit) => {
      const body = JSON.parse(String(init?.body ?? '{}'));
      if (body.argv?.includes('--save')) return Promise.reject(new TypeError('Connection lost'));
      return send(input, init);
    });
    const { container } = await mount(<Onboarding />);
    await click(button(container, /Individuel/));
    await click(button(container, 'Modifier le nom'));
    const name = field(container, 'Nom du projet');
    await type(name, 'Réponses locales');
    await wait(250);
    const alert = container.querySelector('[role="alert"]');
    expect(alert?.textContent).toContain('Résultat inconnu');
    expect(alert?.textContent).toContain('Vérifie le projet');
    expect(alert?.querySelector('a, button')).toBeNull();
    expect(name.value).toBe('Réponses locales');
  });

  it('Issue #660: double confirmation waits for one reset, preserves the cache on 409 and allows an explicit retry', async () => {
    vi.useFakeTimers();
    const cache = 'ogk:onboarding:/tmp/portal';
    const imported = { ...emptyDraft(), revision: 2, step: 'q:name', answers: { name: 'Client' } };
    window.localStorage.setItem(cache, JSON.stringify(imported));
    await fakeApi({ ...commands, 'onboarding --questions': { usages, questions, draft: imported, initialized: false } });
    const send = globalThis.fetch;
    let refuse!: (response: Response) => void;
    const pending = new Promise<Response>((resolve) => (refuse = resolve));
    let writes = 0;
    vi.stubGlobal('fetch', (input: string, init?: RequestInit) => {
      const body = JSON.parse(String(init?.body ?? '{}'));
      if (body.argv?.includes('--save') && ++writes === 1) return pending;
      return send(input, init);
    });
    const { container } = await mount(<Onboarding />);
    await click(button(container, 'Effacer mes réponses'));
    const confirm = button(container, 'Confirmer l’effacement');
    await act(async () => {
      confirm.click();
      confirm.click();
    });
    await wait(250);
    expect(writes).toBe(1);
    expect(window.localStorage.getItem(cache)).toBe(JSON.stringify(imported));
    expect(button(container, 'Reprendre').disabled).toBe(true);
    expect(button(container, /Individuel/).disabled).toBe(true);
    expect(container.querySelector<HTMLInputElement>('#onb-team-profile')?.disabled).toBe(true);
    await act(async () => refuse(new Response(JSON.stringify({ error: 'Conflict' }), { status: 409 })));
    await wait(500);
    expect(writes).toBe(1);
    expect(container.querySelector('[role="alert"]')?.textContent).toContain('Conflict');
    expect(window.localStorage.getItem(cache)).toBe(JSON.stringify(imported));
    expect(button(container, 'Reprendre').disabled).toBe(false);
    await click(button(container, 'Effacer mes réponses'));
    await click(button(container, 'Confirmer l’effacement'));
    await wait(250);
    expect(writes).toBe(2);
    expect(window.localStorage.getItem(cache)).toBeNull();
    expect(container.querySelector('.onb-resume')).toBeNull();
    expect(container.querySelector('[role="alert"]')).toBeNull();
  });

  it('Issue #720: explains local solo setup and keeps manual integration available without a team', async () => {
    const api = await fakeApi(commands);
    const { container } = await mount(<Onboarding />);
    await wait();
    await click(button(container, /Individuel/));
    expect(container.textContent).toContain('Ton dépôt local suffit');
    expect(container.textContent).toContain('Le partage en équipe et les connecteurs sont facultatifs');
    expect(container.textContent).toContain('sans connexion');
    expect(container.querySelector<HTMLInputElement>('[data-question="host"] input:checked')?.value).toBe('other');
    expect(api.sent('onboarding --apply')).toEqual([]);
  });

  it.each([
    ['codex', 'off', 'Tu as désactivé le contrôle automatique', 'Aucun contrôle d’édition intégré'],
    ['opencode', 'observe', 'Aucun contrôle d’édition intégré', 'Tu as désactivé'],
    ['other', 'observe', 'Sans intégration d’agent', 'nouvelle session'],
  ])('Issue #663: distinguishes %s / %s on the preview without applying a plan', async (host, guard, expected, unexpected) => {
    vi.useFakeTimers();
    const api = await fakeApi({ ...commands, 'onboarding --preview': { ...plan, host, guard, hook_available: false, controls: [] } });
    const { container } = await mount(<Onboarding />);
    await wait();
    await click(button(container, /Individuel/));
    expect(container.querySelector('[aria-current="step"]')?.textContent).toContain('Configuration');
    await choose(container, 'personal_data', 'no');
    await wait(450);
    await click(button(container, 'Voir le plan'));
    await wait(50);
    expect(container.querySelector('[aria-current="step"]')?.textContent).toContain('Plan');
    expect(container.querySelector('.onb-impact')?.textContent).toContain(expected);
    expect(container.querySelector('.onb-review')?.textContent).not.toContain(unexpected);
    expect(api.sent('onboarding --apply')).toEqual([]);
  });

  it('Issue #663: returns focus when switching paths on the same sector question', async () => {
    vi.useFakeTimers();
    const api = await fakeApi(commands);
    const { container } = await mount(<Onboarding />);
    await wait();
    await click(button(container, 'Personnaliser'));
    await click(button(container, 'Commencer'));
    await wait(450);
    await click(button(container, 'Continuer'));
    expect(title(container)).toContain('secteur');
    await click(button(container, 'Passer en express'));
    expect(document.activeElement === container.querySelector('h1')).toBe(true);
    expect(api.sent('onboarding --apply')).toEqual([]);
  });

  it('Issue #663: does not label a missing agent as an unsupported integration', async () => {
    vi.useFakeTimers();
    const missingHost = questions.map((q) => (q.id === 'host' ? { ...q, default: null } : q));
    await fakeApi({
      ...commands,
      'onboarding --questions': () => ({ usages, questions: missingHost, draft: savedDraft, initialized: false }),
    });
    const { container } = await mount(<Onboarding />);
    await wait();
    await click(button(container, /Individuel/));
    const panel = container.querySelector('.onb-live')!;
    expect(panel.textContent).toContain('Agent à choisir');
    await choose(container, 'host', 'claude-code');
    expect(panel.textContent).toContain('Observation demandée');
    await choose(container, 'host', 'other');
    expect(panel.textContent).toContain('Pas de contrôle intégré');
    expect(panel.textContent).not.toContain('Observation demandée');
  });

  it('Issue #663: counts proposed rules without implying an active guard or retaining a stale suggestion', async () => {
    vi.useFakeTimers();
    const api = await fakeApi(commands);
    const { container } = await mount(<Onboarding />);
    await wait();
    await click(button(container, /Individuel/));
    const panel = container.querySelector('.onb-live')!;
    await choose(container, 'personal_data', 'yes');
    await wait(450);
    await wait(450);
    expect(panel.querySelectorAll('[aria-live]')).toHaveLength(1);
    expect(panel.textContent).toContain('règles estimées');
    expect(panel.textContent).toContain('À décider');
    expect(panel.textContent).toContain('Pas de contrôle intégré');
    await choose(container, 'norm-gdpr-personal-data', 'yes');
    expect(panel.textContent).toContain('Retenue');
    await choose(container, 'personal_data', 'no');
    expect(panel.textContent).toContain('Mise à jour');
    expect(panel.textContent).not.toContain('RGPD');
    expect(panel.querySelector('.onb-live-number')).toBeNull();
    await wait(450);
    await wait(450);
    expect(panel.textContent).toContain('règles prévues');
    expect(panel.textContent).not.toContain('RGPD');
    expect(api.sent('onboarding --apply')).toEqual([]);
  });

  it('Issue #663: focuses the invalid express field, then preserves edits across Back and a cancelled reset', async () => {
    vi.useFakeTimers();
    const api = await fakeApi(commands);
    const { container } = await mount(<Onboarding />);
    await wait();
    await click(button(container, /Individuel/));
    await click(button(container, 'Modifier le nom'));
    const name = field(container, 'Nom du projet');
    await type(name, '');
    await click(button(container, 'Voir le plan'));
    expect(document.activeElement).toBe(name);
    expect(name.getAttribute('aria-invalid')).toBe('true');
    expect(name.getAttribute('aria-describedby')).toContain('onb-problem');
    await type(name, 'Portail en cours');
    expect(name.hasAttribute('aria-invalid')).toBe(false);
    await wait(450);
    expect(container.querySelector('[role="status"]')?.textContent).toContain('Brouillon enregistré');
    await click(button(container, 'Retour'));
    expect(container.querySelector('.onb-resume')?.textContent).toContain('données personnelles');
    await click(button(container, 'Effacer mes réponses'));
    expect(button(container, 'Confirmer l’effacement')).toBeTruthy();
    await click(button(container, 'Annuler'));
    await click(button(container, 'Reprendre'));
    expect(container.textContent).toContain('Nom du projet · Portail en cours');
    expect(api.sent('onboarding --apply')).toEqual([]);
  });

  it('Issue #663: separates changed files from new or kept files and never applies a terminal-only plan in the browser', async () => {
    vi.useFakeTimers();
    const api = await fakeApi({
      ...commands,
      'onboarding --preview': {
        ...plan,
        guard: 'observe',
        needs_terminal: true,
        terminal_command: null,
        files: [
          { path: 'AGENTS.md', action: 'merge' },
          { path: 'policy.json', action: 'replace' },
          { path: 'new.json', action: 'create' },
          { path: 'keep.json', action: 'keep' },
          { path: 'installed.json', action: 'unchanged' },
        ],
      },
    });
    const { container } = await mount(<Onboarding />);
    await wait();
    await click(button(container, /Individuel/));
    await choose(container, 'personal_data', 'no');
    await wait(450);
    await click(button(container, 'Voir le plan'));
    await wait(50);
    expect(Array.from(container.querySelectorAll('.onb-impact dd'), (node) => node.textContent)).toEqual(['3', '1', '2', '0']);
    expect(container.querySelector('.onb-impact')?.textContent).toContain('sans blocage');
    expect(Array.from(container.querySelectorAll('.onb-touched code'), (node) => node.textContent)).toEqual(['AGENTS.md', 'policy.json']);
    expect(container.querySelectorAll('.onb-seal details .onb-files li')).toHaveLength(3);
    expect(container.textContent).toContain('La commande manque');
    expect(container.textContent).not.toContain('Confirmer et installer');
    expect(api.sent('onboarding --apply')).toEqual([]);
  });

  it('Issue #721: points to the manual technology field when no manifest is recognised', async () => {
    const stack = { id: 'stack', type: 'list', default: [], prompt: 'Stack' };
    const api = await fakeApi({
      ...commands,
      'onboarding --questions': () => ({ usages, questions: [...questions, stack], draft: savedDraft, initialized: false }),
    });
    const { container } = await mount(<Onboarding />);
    await wait();
    await click(button(container, /Individuel/));
    expect(container.textContent).toContain('Aucune technologie détectée');
    expect(container.textContent).toContain('« Personnaliser des thèmes », puis « Technologies et composants »');
    await click(button(container, 'Personnaliser des thèmes'));
    expect(container.textContent).toContain('Technologies et composants');
    expect(api.sent('onboarding --apply')).toEqual([]);
  });

  it('Issues #663 and #721: distinguishes detected technologies and opt-in commands from tests that ran', async () => {
    const components = { id: 'components', type: 'components', default: [{ id: 'web', path: 'web', stack: ['React 19'] }] };
    const checks = { id: 'checks', type: 'list', default: [], proposed: [{ command: 'npm test', evidence: 'package.json' }] };
    const api = await fakeApi({
      ...commands,
      'onboarding --questions': () => ({ usages, questions: [...questions, checks, components], draft: savedDraft, initialized: false }),
      'onboarding --preview': () => ({ ...plan, checks: savedDraft.answers.checks, organization_policy: 'a'.repeat(40), guard: 'observe' }),
    });
    const { container } = await mount(<Onboarding />);
    await wait();
    await click(button(container, /Individuel/));
    expect(container.textContent).toContain('Technologies détectées : React 19');
    expect(container.textContent).not.toContain('Aucune technologie détectée');
    const input = container.querySelector<HTMLInputElement>('[data-question="checks-proposed"] input')!;
    expect(input.checked).toBe(false);
    await click(input);
    await choose(container, 'personal_data', 'no');
    await wait(450);
    await click(button(container, 'Voir le plan'));
    await wait(50);
    expect(container.querySelector('.rule-checks')?.textContent).toContain('npm test');
    expect(container.querySelector('.rule-checks')?.textContent).toContain('non exécutées à l’installation');
    expect(container.textContent).toContain('Politique de l’organisation · aaaaaaaaaaaa');
    expect(api.sent('onboarding --apply')).toEqual([]);
  });

  it('walks the short path, asks each proposed law, and installs only once the plan is shown', async () => {
    vi.useFakeTimers();
    installed.length = 0;
    const api = await fakeApi(commands);
    const { container } = await mount(<Onboarding />);
    await wait();
    await click(button(container, /Individuel/));
    expect(title(container)).toBe('Configurer le harnais');
    const preview = () => click(button(container, 'Voir le plan'));
    expect(container.textContent).toContain('Nom du projet · portal');
    expect(container.textContent).toContain('3 questions à choix');
    await click(button(container, 'Modifier le nom'));
    await type(field(container, 'Nom du projet'), 'Portail');
    expect(container.textContent).toContain('Dans quel secteur travaille le projet ?');

    // Personal data has no default: the page says so and stays.
    await preview();
    expect(container.querySelector('[role="alert"]')?.textContent).toContain('pas de réponse par défaut');
    await choose(container, 'personal_data', 'yes');
    await wait(400);
    expect(container.textContent).toContain('Le logiciel note-t-il, classe-t-il ou choisit-il des personnes ?');
    await choose(container, 'host', 'claude-code');

    // The GDPR, proposed by the answer, waits for a decision; a no names who and why.
    expect(container.textContent).toContain('RGPD : traitement de données personnelles');
    expect(container.textContent).toContain('Suggestion liée à : données personnelles');
    await preview();
    expect(container.querySelector('[role="alert"]')?.textContent).toContain('décision d’une personne');
    expect(container.textContent).toContain('Inclure les règles proposées');
    expect(container.textContent).toContain('Ne pas les inclure');
    await choose(container, 'norm-gdpr-personal-data', 'no');
    await preview();
    expect(container.querySelector('[role="alert"]')?.textContent).toContain('qui décide');
    expect(document.activeElement).toBe(field(container, 'Responsable de la décision'));
    await type(field(container, 'Responsable de la décision'), 'CM');
    await type(field(container, 'Pourquoi'), 'The pilot stores company accounts only');
    await preview();

    expect(title(container)).toBe('Confirmer l’installation');
    expect(container.textContent).toContain('Nom du projet · Portail');
    expect(api.sent('onboarding --apply')).toEqual([]);
    await wait(50);
    expect(container.textContent).toContain('Core rules');
    expect(container.textContent).toContain('Aucune commande de test choisie');
    expect(container.textContent).toContain('règles écartées (CM)');
    // A plan with many rules says so in the CLI's words.
    expect(container.textContent).toContain('Beaucoup de règles : 120 rules in force.');
    await click(button(container, 'Confirmer et installer'));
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
    await click(button(first.container, 'Personnaliser'));
    await click(button(first.container, 'Commencer'));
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

  it('ties the error of a step to its field, with what to do next, and takes the focus there', async () => {
    await fakeApi(commands);
    const { container } = await mount(<Onboarding />);
    await wait();
    await click(button(container, 'Personnaliser'));
    await click(button(container, 'Commencer'));
    const next = () => click(button(container, 'Continuer'));
    await type(field(container, 'Nom du projet'), '   ');
    await next();
    const name = field(container, 'Nom du projet');
    const message = container.querySelector('[role="alert"]')!;
    expect(name.getAttribute('aria-invalid')).toBe('true');
    expect(name.getAttribute('aria-describedby')).toBe(message.id);
    expect(message.textContent).toContain('Donne un nom au projet.');
    expect(message.textContent).toContain('Corrige le champ signalé, puis appuie sur Entrée');
    expect(document.activeElement).toBe(name);
    await type(name, 'Portail');
    await next();
    await next();
    await next();
    const radios = [...container.querySelectorAll<HTMLInputElement>('[data-question="personal_data"] input')];
    expect(radios.every((radio) => radio.getAttribute('aria-describedby') === 'onb-problem')).toBe(true);
    expect(document.activeElement).toBe(radios[0]);
  });

  it('hands a plan that weakens a protection to the person’s terminal instead of installing it', async () => {
    const weakening = {
      ...plan,
      weakens: ['guard observe -> off', 'regulation gdpr-personal-data no longer active'],
      needs_terminal: true,
      terminal_command: 'openguildkit --project /p onboarding --apply confirmed-preview',
    };
    const api = await fakeApi({ ...commands, 'onboarding --preview': weakening, preview: weakening });
    savedDraft = {
      ...emptyDraft(),
      revision: 3,
      step: 'review',
      express: true,
      answers: { name: 'Portail', personal_data: 'no', host: 'claude-code', guard: 'off' },
    };
    const { container } = await mount(<Onboarding />);
    await wait();
    await click(button(container, 'Reprendre'));
    await wait(50);
    expect(container.textContent).toContain('Ce plan affaiblit une protection');
    expect(container.textContent).toContain('Règles écartées : RGPD');
    expect(container.querySelector('.command-line code')?.textContent).toContain('onboarding --apply confirmed-preview');
    expect(
      [...container.querySelectorAll('button')].some((b) =>
        ['Installer la guilde', 'Confirmer et installer'].includes(b.textContent ?? ''),
      ),
    ).toBe(false);
    expect(container.textContent).toContain('Réglages · Claude Code');
    expect(container.textContent).toContain('Contrôle prévu via l’hôte');
    expect(container.textContent).not.toContain('Appliquée par l’hôte');
    expect(container.textContent).toContain('Décision humaine');
    expect(container.textContent).toContain('Ce qui demande ton intervention');
    expect(api.sent('onboarding --apply')).toEqual([]);
  });

  it('abandons an approved install that wrote nothing, and says what to do when it did', async () => {
    const draft = { ...emptyDraft(), deployment: { phase: 'applying', approval: 'approved-before-interruption' } };
    const refusal =
      'OpenGuildKit [OGK-ONBOARDING-030]: The approved setup already wrote .openguildkit/project.json. Resume it with openguildkit onboarding --apply approved-before-interruption.';
    const api = await fakeApi({
      ...commands,
      'onboarding --questions': { initialized: false, draft },
      'onboarding --abandon': fails(refusal),
    });
    const { container } = await mount(<Onboarding />);
    await wait();
    await click(button(container, 'Abandonner l’installation'));
    expect(api.sent('onboarding --abandon')).toEqual(['onboarding --abandon --json']);
    expect(container.textContent).toContain('already wrote .openguildkit/project.json');
  });

  it('says why a question is asked and what "I don’t know" keeps', async () => {
    await fakeApi(commands);
    const { container } = await mount(<Onboarding />);
    await wait();
    await click(button(container, 'Personnaliser'));
    await click(button(container, 'Commencer'));
    await click(button(container, 'Continuer'));
    expect(container.textContent).toContain('Pourquoi on te le demande.');
    expect(container.textContent).toContain('Si tu ne sais pas.');
    await click(button(container, 'Je ne sais pas'));
    expect(title(container)).toBe('Le logiciel traite-t-il des données personnelles ?');
  });

  it('explains each answer in a bubble a click, a tap or the keyboard opens', async () => {
    await fakeApi(commands);
    const { container } = await mount(<Onboarding />);
    await wait();
    await click(button(container, /Individuel/));
    const tip = container.querySelector<HTMLButtonElement>('[data-question="personal_data"] [aria-label="Ce que change : Oui"]')!;
    const bubble = document.getElementById(tip.getAttribute('aria-describedby')!)!;
    expect(bubble.getAttribute('role')).toBe('tooltip');
    expect(bubble.hidden).toBe(true);
    await click(tip);
    expect(bubble.hidden).toBe(false);
    expect(bubble.textContent).toContain('Le RGPD t’est proposé ensuite');
    // The bubble is outside the card's label: opening it chooses nothing.
    expect(container.querySelector<HTMLInputElement>('input[name="personal_data"][value="yes"]')!.checked).toBe(false);
    await act(async () => {
      document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    });
    expect(bubble.hidden).toBe(true);
    // Each express question says why it is asked, in the bubble next to its title.
    expect(container.querySelector('[aria-label="Pourquoi cette question : Dans quel secteur travaille le projet ?"]')).toBeTruthy();
  });

  it('asks a personalised setup only the themes it chose, and offers the others from the plan', async () => {
    vi.useFakeTimers();
    await fakeApi(commands);
    const { container } = await mount(<Onboarding />);
    await wait();
    await click(button(container, 'Personnaliser'));
    expect(title(container)).toBe('Que veux-tu régler toi-même ?');
    // Only the themes this questionnaire holds, none checked: the essential questions alone.
    expect([...container.querySelectorAll('[data-question="topics"] input')].map((i) => (i as HTMLInputElement).value)).toEqual([
      'conseil',
      'agent',
    ]);
    expect(container.textContent).toContain('4 questions prévues à ce stade. Le nombre évolue selon tes réponses.');
    await choose(container, 'topics', 'agent');
    expect(container.textContent).toContain('5 questions prévues à ce stade.');
    await click(button(container, 'Commencer'));
    expect(container.textContent).toContain('parcours personnalisé, 1 thème');
    expect(title(container)).toBe('Comment s’appelle ton projet ?');
    const next = () => click(button(container, 'Continuer'));
    await next();
    await next();
    await choose(container, 'personal_data', 'no');
    await wait(400);
    await next();
    expect(title(container)).toBe('Quel agent de code veux-tu utiliser ?');
    await next();
    expect(title(container)).toBe('Quel garde-fou pour l’agent ?');
    expect(container.querySelector('[data-choice="observe"]')?.textContent).toContain('Recommandé');
    await next();
    expect(title(container)).toBe('Relis, puis scelle');
    expect(container.textContent).toContain('Réglages recommandés, gardés sans question');
    expect(container.textContent).toContain('Gardé : toutes les expertises, les sources du projet seulement.');
    await click(button(container, 'Régler'));
    expect(title(container)).toBe('L’agent peut-il consulter des sources publiques ?');
    expect(savedDraft.topics).toEqual(['conseil', 'agent']);
  });
});
