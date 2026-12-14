// @vitest-environment happy-dom
import { afterEach, describe, expect, it, vi } from 'vitest';
import { Chronicles } from '@/project/views/Chronicles';
import { Quests, QuestSheet } from '@/project/views/Quests';
import { act } from 'react';
import { forget, invalidate, jsonKey } from '@/project/query';
import { button, cleanup, click, fails, fakeApi, mount, wait } from './harness';

afterEach(cleanup);

const row = (id: string, status: string, brief: string) => ({ id, status, created: '2026-12-01', owner: null, brief, next: '' });
const record = (id: string, status: string, brief: string, extra: Record<string, unknown> = {}) => ({
  id,
  status,
  brief,
  created_at: '2026-12-01T09:00:00+00:00',
  rounds: [],
  ...extra,
});
const abandoned = { by: 'CM', reason: 'Ouverte deux fois par erreur', at: '2026-12-09T10:00:00+00:00', from: 'draft' };
const decision = { outcome: 'approved', by: 'CM', reason: 'Accord', at: '2026-12-05T10:00:00+00:00' };
/** What the CLI answers: task list leaves the abandoned task out, task list --status abandoned lists it (#618). */
const commands = {
  'task list --status abandoned': [row('doublon', 'abandoned', 'Exporter le statut, en double.')],
  'task list': [row('export-pdf', 'draft', 'Exporter les factures en PDF.'), row('portail', 'approved', 'Ouvrir le portail.')],
  'task show doublon': record('doublon', 'abandoned', 'Exporter le statut, en double.', { abandoned }),
  'task show export-pdf': record('export-pdf', 'draft', 'Exporter les factures en PDF.'),
  'task show portail': record('portail', 'approved', 'Ouvrir le portail.', { decision }),
  check: {},
  'alerts list': {},
  'docs share list': [],
  'market due': { dossiers: [], archived: [], due: [] },
  update: {},
  'host check': [],
  brains: {},
};

it('Issue #637: groups each criterion with its own proof and lets the user reread changes from the terminal', async () => {
  let verdict = 'failed';
  const api = await fakeApi({
    ...commands,
    'task obligations portail': () => ({
      intent: {
        goal: 'Ouvrir le portail',
        scope: [],
        criteria: [
          { id: 'c1', text: 'Afficher le bon titre', status: `command:1 proof is ${verdict}` },
          { id: 'c2', text: 'Respecter le libellé convenu', status: 'met, declared only' },
          { id: 'c3', text: 'Afficher la description', status: 'command:2 proof is inaccessible' },
          { id: 'c4', text: 'Expliquer le bouton', status: 'command:3 proof is missing' },
          { id: 'c5', text: 'Nommer le projet', status: 'command:4 proof is unavailable' },
          { id: 'c6', text: 'Exporter en PDF', status: 'not met' },
        ],
      },
      renew: [{ obligation: 'approval', because: 'intent revision 2 changed criteria: tighten the scope' }],
      obligations: [],
      next: null,
      criterion_proofs: [
        {
          criterion: 'c1',
          status: verdict,
          revision: verdict === 'passed' ? 'aaaaaaaaaaaaffff' : '0123456789abcdef',
          check: 'command:1',
          ...(verdict === 'failed' ? { message: 'Unexpected page title' } : {}),
        },
        { criterion: 'c3', status: 'inaccessible', revision: null, check: 'command:2' },
        { criterion: 'c4', status: 'missing', revision: null, check: 'command:3' },
        { criterion: 'c5', status: 'unavailable', revision: null, check: 'command:4' },
        { criterion: 'c6', status: 'passed', revision: 'bbbbbbbbbbbbabcd', check: 'command:5' },
      ],
    }),
  });
  const { container } = await mount(<QuestSheet id="portail" />);
  await wait();
  expect(api.sent('task obligations')).toHaveLength(0);
  const summary = [...container.querySelectorAll('summary')].find((s) => s.textContent === 'Consulter le contrat de la tâche')!;
  await click(summary);
  await wait(50);
  const rows = () => [...container.querySelectorAll('[aria-label="Critères et preuves"] > li')].map((row) => row.textContent);
  const refresh = [...container.querySelectorAll('button')].find((button) => button.textContent === 'Actualiser le contrat')!;
  const [failed, declared, inaccessible, missing, unavailable, unmet] = rows();
  expect(failed).toContain('Afficher le bon titre');
  expect(failed).toContain('Contrôle en échec');
  expect(failed).toContain('command:1 · Révision 0123456789ab');
  expect(failed).toContain('Unexpected page title');
  expect(declared).toContain('Atteint sur déclaration, sans contrôle lié.');
  expect(declared).not.toContain('command:1');
  expect(inaccessible).toContain('Contrôle impossible ici');
  expect(missing).toContain('Preuve manquante');
  expect(unavailable).toContain('Contrôle indisponible');
  // Issue #637: even a passing command does not override an explicitly unmet criterion.
  expect(unmet).toContain('Critère non atteint');
  expect(unmet).toContain('Contrôle réussi');
  expect(unmet).toContain('command:5 · Révision bbbbbbbbbbbb');
  expect(unmet).not.toContain('Preuve valide');
  expect(container.textContent).toContain('À renouveler : approval · intent revision 2 changed criteria: tighten the scope');
  verdict = 'stale';
  await click(refresh);
  await wait();
  expect(rows()[0]).toContain('Preuve à renouveler');
  expect(rows()[0]).not.toContain('Unexpected page title');
  verdict = 'passed';
  await click(refresh);
  await wait();
  expect(rows()[0]).toContain('Preuve valide');
  expect(rows()[0]).toContain('aaaaaaaaaaaa');
  expect(rows()[0]).not.toContain('0123456789ab');
  expect(api.sent('task obligations')).toEqual(Array(3).fill('task obligations portail --json'));
  expect(api.sent('task verify')).toEqual([]);
});

it('Issue #637: exposes a failed contract refresh instead of silently showing stale data', async () => {
  // A fresh tab with a readable draft can lose access to the project before the next reread.
  const readable = {
    intent: { goal: 'Titre du contrat', scope: [], criteria: [] },
    renew: [],
    obligations: [],
    next: null,
  };
  await fakeApi({ ...commands, 'task obligations export-pdf': readable });
  const { container } = await mount(<QuestSheet id="export-pdf" />);
  const summary = [...container.querySelectorAll('summary')].find((s) => s.textContent === 'Consulter le contrat de la tâche')!;
  await click(summary);
  await wait(50);
  expect(container.textContent).toContain('Titre du contrat');
  await fakeApi({ ...commands, 'task obligations export-pdf': fails('Project is not readable') });
  const refresh = [...container.querySelectorAll('button')].find((button) => button.textContent === 'Actualiser le contrat')!;
  await click(refresh);
  await wait();
  expect(container.textContent).toContain('Dernière lecture conservée : actualisation en échec');
  expect(container.textContent).toContain('Titre du contrat');
});

it('Issue #695: keeps the first page when reopening Chronicles and retries a missing record after refresh', async () => {
  const rows = Array.from({ length: 41 }, (_, i) => row('page-' + i, 'draft', 'Draft'));
  const fixtures: Record<string, unknown> = {
    ...commands,
    'task list': rows,
    'task list --status abandoned': [],
    'task show page-': (argv: string[]) => record(argv[2]!, 'draft', 'Original'),
    'task show page-40 ': fails('Cannot read this task'),
  };
  const api = await fakeApi(fixtures);
  const first = await mount(<Chronicles />);
  await wait();
  expect(first.container.querySelectorAll('.chronicle-item')).toHaveLength(40);
  await first.unmount();
  const { container } = await mount(<Chronicles />);
  await click(button(container, 'Lire la tâche précédente'));
  await wait();
  expect(api.sent('task show page-')).toHaveLength(41);
  expect(container.querySelectorAll('.chronicle-item')).toHaveLength(40);
  fixtures['task show page-40 '] = record('page-40', 'draft', 'Recovered');
  await act(async () => invalidate('project'));
  await wait();
  expect(container.querySelectorAll('.chronicle-item')).toHaveLength(41);
  expect(container.textContent).toContain('Recovered');
  expect(api.sent('task show page-')).toHaveLength(82);
});

it('Issue #695: waits for both lists before loading the first Chronicle records', async () => {
  const active = Array.from({ length: 39 }, (_, i) => row('cold-' + i, 'draft', 'Draft'));
  const api = await fakeApi({
    ...commands,
    'task list': active,
    'task list --status abandoned': [row('cold-39', 'abandoned', 'Abandoned')],
    'task show cold-': (argv: string[]) => record(argv[2]!, 'draft', 'Record'),
  });
  const abandonedArgs = ['task', 'list', '--status', 'abandoned', '--json'];
  forget(jsonKey(abandonedArgs));
  const upstream = globalThis.fetch;
  let release!: () => void;
  const delayedList = new Promise<void>((resolve) => {
    release = resolve;
  });
  vi.stubGlobal('fetch', async (input: string, init?: RequestInit) => {
    const body = JSON.parse(String(init?.body ?? '{}'));
    if (JSON.stringify(body.argv) === JSON.stringify(abandonedArgs)) await delayedList;
    return upstream(input, init);
  });
  invalidate('project');
  const { container } = await mount(<Chronicles />);
  await wait();
  expect(api.sent('task show cold-')).toHaveLength(0);
  release();
  await wait();
  expect(container.querySelectorAll('.chronicle-item')).toHaveLength(40);
  expect(api.sent('task show cold-')).toHaveLength(40);
});

describe('an abandoned quest', () => {
  /** Issue #618: a quest opened by mistake stayed on the board for ever; abandoned, it leaves it and stays in the history. */
  it('leaves the board of the quests and stays in the Chronicles with who abandoned it and why', async () => {
    await fakeApi(commands);
    const board = await mount(<Quests />);
    await wait();
    expect(board.container.textContent).toContain('export-pdf');
    expect(board.container.textContent).not.toContain('doublon');
    const history = await mount(<Chronicles />);
    await wait();
    await wait();
    expect(history.container.textContent).toContain('Tâche abandonnée par CM');
    expect(history.container.textContent).toContain('Ouverte deux fois par erreur');
    expect(history.container.querySelector('a[href="#/quetes/doublon"]')).not.toBeNull();
  });

  /** Issue #618: abandoning is the person's act at a terminal; the sheet gives the command, only before any approval. */
  it('gives the command to type on a quest without approval, and none on an approved or abandoned one', async () => {
    await fakeApi(commands);
    const draft = await mount(<QuestSheet id="export-pdf" />);
    await wait();
    expect(draft.container.textContent).toContain('Abandonner la quête');
    expect(draft.container.textContent).toContain('task abandon export-pdf --by TES_INITIALES --reason');
    const approved = await mount(<QuestSheet id="portail" />);
    await wait();
    expect(approved.container.textContent).not.toContain('task abandon');
    const gone = await mount(<QuestSheet id="doublon" />);
    await wait();
    expect(gone.container.textContent).not.toContain('task abandon');
    expect(gone.container.textContent).toContain('Abandonnée par CM');
    expect(gone.container.textContent).toContain('Ouverte deux fois par erreur');
  });
});
it('Issue #695: reads exactly one batch per page and reuses a selected record', async () => {
  const rows = Array.from({ length: 120 }, (_, i) => row('bulk-' + i, 'draft', 'Draft'));
  const api = await fakeApi({
    ...commands,
    'task list': rows,
    'task list --status abandoned': [],
    'task show bulk-': (argv: string[]) =>
      record(argv[2]!, 'draft', 'Record', {
        created_at: new Date(1700000000000 + Number(argv[2]!.slice(5)) * 1000).toISOString(),
      }),
  });
  const upstream = globalThis.fetch;
  const batches: number[] = [];
  vi.stubGlobal('fetch', async (input: string, init?: RequestInit) => {
    const body = JSON.parse(String(init?.body ?? '{}'));
    if (body.batch && !body.batch.tasks) batches.push(Object.keys(body.batch).length);
    return upstream(input, init);
  });
  const { container } = await mount(<Chronicles />);
  await wait();
  for (const n of [40, 80, 120]) {
    if (n !== 40) await click(button(container, 'Lire les 40 tâches précédentes'));
    await wait();
    expect(api.sent('task show bulk-')).toHaveLength(n);
    expect(container.querySelectorAll('.chronicle-item')).toHaveLength(n);
    expect(container.querySelector('.chronicle-item a')?.textContent).toBe('bulk-' + (n - 1));
  }
  const select = container.querySelector('select')!;
  for (const id of ['bulk-80', '']) {
    await act(async () => {
      select.value = id;
      select.dispatchEvent(new Event('change', { bubbles: true }));
    });
    await wait();
    expect(container.querySelectorAll('.chronicle-item')).toHaveLength(id ? 1 : 120);
  }
  expect(batches).toEqual([40, 40, 40]);
  expect(new Set(api.sent('task show bulk-')).size).toBe(120);
});

it('Issue #695: selecting an in-flight record does not fetch it twice', async () => {
  const api = await fakeApi({
    ...commands,
    'task list': [row('busy-a', 'draft', 'Draft'), row('busy-b', 'draft', 'Draft')],
    'task list --status abandoned': [],
    'task show busy-': (argv: string[]) => record(argv[2]!, 'draft', 'Record'),
  });
  const upstream = globalThis.fetch;
  let release!: () => void;
  const delayed = new Promise<void>((resolve) => {
    release = resolve;
  });
  vi.stubGlobal('fetch', async (input: string, init?: RequestInit) => {
    const body = JSON.parse(String(init?.body ?? '{}'));
    if (body.batch && Object.keys(body.batch).length === 2) await delayed;
    return upstream(input, init);
  });
  const { container } = await mount(<Chronicles />);
  await wait();
  const select = container.querySelector('select')!;
  await act(async () => {
    select.value = 'busy-b';
    select.dispatchEvent(new Event('change', { bubbles: true }));
  });
  await wait();
  release();
  await wait();
  expect(container.querySelector('.chronicle-item a')?.textContent).toBe('busy-b');
  expect(api.sent('task show busy-')).toHaveLength(2);
});
