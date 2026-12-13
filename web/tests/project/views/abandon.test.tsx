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

it('Issue #637: links a failed criterion to its check, revision and diagnostic on the quest sheet', async () => {
  await fakeApi({
    ...commands,
    'task obligations portail': {
      intent: { goal: 'Ouvrir le portail', scope: [], criteria: [{ id: 'c1', text: 'Exporter', status: 'command:1 proof is failed' }] },
      renew: [],
      obligations: [],
      next: null,
      criterion_proofs: [
        { criterion: 'c1', status: 'failed', revision: '0123456789abcdef', check: 'command:1', message: 'Expected one request' },
      ],
    },
  });
  const { container } = await mount(<QuestSheet id="portail" />);
  await wait();
  const summary = [...container.querySelectorAll('summary')].find((s) => s.textContent === 'Consulter le contrat de la tâche')!;
  await click(summary);
  await wait(50);
  expect(container.textContent).toContain('Preuve de c1 · command:1 · failed · 0123456789ab');
  expect(container.textContent).toContain('Expected one request');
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
