// @vitest-environment happy-dom
import { afterEach, describe, expect, it } from 'vitest';
import { Chronicles } from '@/project/views/Chronicles';
import { Quests, QuestSheet } from '@/project/views/Quests';
import { cleanup, click, fakeApi, fails, mount, wait } from './harness';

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
