// @vitest-environment happy-dom
import { act } from 'react';
import { afterEach, expect, it } from 'vitest';
import { setFirstSteps, adoptServerPrefs, initialProjectPrefs } from '@/project/prefs';
import { invalidate } from '@/project/query';
import type { TaskListItem } from '@/project/types';
import { Home } from '@/project/views/Home';
import { button, cleanup, click, fails, fakeApi, mount } from './harness';

afterEach(async () => {
  await cleanup();
  act(() => setFirstSteps(null, false));
});

const commands = () => ({
  'task list': [] as unknown,
  check: 'ok' as unknown,
  'host check': [] as unknown,
  'alerts list': null,
  'docs share list': [],
  'market due': null,
  update: null,
  'features list': [],
});
const files = { '.openguildkit/project.json': JSON.stringify({ name: 'Portail', host: 'codex' }) };

it.each([
  ['check', 'Contrôle du projet indisponible', '#/intendance', { ...fails('Cannot read'), code: 2 }],
  ['host check', 'Contrôle de l’hôte indisponible', '#/intendance/hote', fails('The command could not be read.')],
  ['host check', 'Contrôle de l’hôte indisponible', '#/intendance/hote', {}],
  ['host check', 'Contrôle de l’hôte indisponible', '#/intendance/hote', [null]],
  ['host check', 'Contrôle de l’hôte indisponible', '#/intendance/hote', { ...fails('Incomplete diagnostic'), json: [] }],
  ['task list', 'Liste des tâches indisponible', '#/quetes', fails('The command could not be read.')],
  ['task list', 'Liste des tâches indisponible', '#/quetes', {}],
  ['task list', 'Liste des tâches indisponible', '#/quetes', [null]],
] as const)('Issue #664: a failed or malformed %s is not a ready project with no tasks (%#)', async (part, title, href, response) => {
  adoptServerPrefs({ mode: 'focus' });
  const results = commands();
  results[part] = response;
  const api = await fakeApi(results, files);
  const { container } = await mount(<Home />);
  expect(container.querySelector('[role="alert"]')?.textContent).toContain(title);
  expect(container.querySelector('[role="alert"] a')?.getAttribute('href')).toBe(href);
  expect(container.querySelector('li.first-step')).toBeNull();
  expect(container.textContent).not.toContain('Aucune prochaine étape signalée');
  expect(container.textContent).not.toContain('Synchroniser');
  expect(container.querySelector('a[href="#/quetes?nouvelle=1"]')).toBeNull();
  results[part] = part === 'check' ? 'ok' : [];
  await click(button(container, 'Relire le projet'));
  expect(api.sent(part)).toHaveLength(2);
  expect(container.querySelector('[role="alert"]')).toBeNull();
  expect(container.querySelector('li.current a')?.getAttribute('href')).toBe('#/quetes?nouvelle=1');
  expect(api.sent('sync')).toEqual([]);
  expect(api.sent('host apply')).toEqual([]);
});

it.each(['hidden', 'shared'] as const)(
  'Issue #664: help and test settings stay reachable when first steps have gone (%s)',
  async (kept) => {
    adoptServerPrefs({ mode: 'focus' });
    setFirstSteps(kept, false);
    await fakeApi({ ...commands(), 'task list': [{ id: 't1', status: 'done', next: '' }] }, files);
    const { container } = await mount(<Home />);
    expect(container.querySelector('li.first-step')).toBeNull();
    expect(container.querySelector('a[href="#/accueil"]')).toBeTruthy();
    expect(container.querySelector('a[href="#/blueprint/reglages/checks"]')).toBeTruthy();
  },
);

it('Issue #664: a missing host control still has a readable diagnosis', async () => {
  adoptServerPrefs({ mode: 'focus' });
  await fakeApi(
    {
      ...commands(),
      'host check': { ...fails('Missing control'), json: [{ id: 'board', status: 'missing' }] },
    },
    files,
  );
  const { container } = await mount(<Home />);
  expect(container.querySelector('[role="alert"]')).toBeNull();
  expect(container.querySelector('li.first-step')).toBeTruthy();
  expect(container.textContent).toContain('1 réglage(s) d’hôte manquant(s)');
  expect(container.querySelector('li.current a')?.getAttribute('href')).toBe('#/intendance/hote');
});

it('Issue #664: an unreadable profile is not an invitation to configure a new agent', async () => {
  adoptServerPrefs({ mode: 'focus' });
  const copy = { '.openguildkit/project.json': '{' };
  const api = await fakeApi(commands(), copy);
  const { container } = await mount(<Home />);
  expect(container.querySelector('[role="alert"]')?.textContent).toContain('Profil du projet indisponible');
  expect(container.querySelector('.first-steps')).toBeNull();
  expect(container.textContent).not.toContain('Lecture du profil…');
  copy['.openguildkit/project.json'] = files['.openguildkit/project.json'];
  await click(button(container, 'Relire le projet'));
  expect(container.querySelector('[role="alert"]')).toBeNull();
  expect(container.querySelector('li.current a')?.getAttribute('href')).toBe('#/quetes?nouvelle=1');
  expect(api.sent('host apply')).toEqual([]);
});

it('Issue #664: a manual setup allows a first task without claiming that an agent is connected', async () => {
  adoptServerPrefs({ mode: 'focus' });
  await fakeApi(commands(), { '.openguildkit/project.json': JSON.stringify({ name: 'Portail', host: 'other' }) });
  const { container } = await mount(<Home />);
  expect(container.querySelector('.first-steps')?.textContent).not.toContain('Brancher ton agent');
  expect(container.querySelector('.first-steps')?.textContent).toContain('Intégration manuelle');
  expect(container.querySelector('li.current a')?.getAttribute('href')).toBe('#/quetes?nouvelle=1');
});

it('Issue #664: a manual draft opens its questionnaire until a decision takes priority', async () => {
  adoptServerPrefs({ mode: 'focus' });
  const tasks = [{ id: 'export-csv', status: 'draft', next: '' }];
  const api = await fakeApi(
    { ...commands(), 'task list': tasks },
    { '.openguildkit/project.json': JSON.stringify({ name: 'Portail', host: 'other' }) },
  );
  const { container } = await mount(<Home />);
  const step = () => container.querySelector('.first-step.current');
  expect(step()?.textContent).not.toContain('Demande à ton agent');
  expect(step()?.textContent).toContain('questionnaire');
  expect(step()?.querySelector('a')?.getAttribute('href')).toBe('#/conseil/export-csv');

  tasks.push({ id: 'review', status: 'reviewed', next: '' });
  await act(async () => invalidate());
  expect(step()?.querySelector('a')?.getAttribute('href')).toBe('#/conseil/review');
  expect(step()?.textContent).not.toContain('l’agent te donne');
  expect(api.sent('host apply')).toEqual([]);
  expect(api.sent('task decide')).toEqual([]);
});

it('Issue #664: manual delivery opens the approved task, then a stale approval sends it back to Council', async () => {
  adoptServerPrefs({ mode: 'focus' });
  const task: TaskListItem = { id: 'readme', status: 'approved', next: '' };
  const api = await fakeApi(
    { ...commands(), 'task list': [task] },
    { '.openguildkit/project.json': JSON.stringify({ name: 'Portail', host: 'other' }) },
  );
  const { container } = await mount(<Home />);
  const step = () => container.querySelector('.first-step.current');
  expect(step()?.textContent).not.toContain('L’agent réalise');
  expect(step()?.textContent).toContain('vérifications');
  expect(step()?.querySelector('a')?.getAttribute('href')).toBe('#/forge/tache/readme');
  task.severity = 'error';
  await act(async () => invalidate());
  expect(step()?.textContent).toContain('approbation');
  expect(step()?.querySelector('a')?.getAttribute('href')).toBe('#/conseil/readme');
  expect(container.querySelector('.first-step.current ~ .first-step.done')).toBeNull();
  expect(api.sent('task decide')).toEqual([]);
  expect(api.sent('task complete')).toEqual([]);
});

it.each([
  ['reviewed', 'Resolve blockers before approval', '#/conseil/portail#blocages'],
  ['changes-requested', '', '#/conseil/portail'],
  ['unreadable', '', '#/quetes/portail'],
])('Issue #664: direct the first %s task to recovery, not delivery or approval', async (status, next, destination) => {
  adoptServerPrefs({ mode: 'focus' });
  await fakeApi({ ...commands(), 'task list': [{ id: 'portail', status, next }] }, files);
  const { container } = await mount(<Home />);
  const step = container.querySelector('.first-step.current');
  expect(step?.querySelector('a')?.getAttribute('href')).toBe(destination);
  expect(step?.textContent).not.toContain('Toi seul approuves');
});

it('Issue #664: a connected agent can still be asked to consult the Council on a draft', async () => {
  adoptServerPrefs({ mode: 'focus' });
  await fakeApi({ ...commands(), 'task list': [{ id: 't1', status: 'draft', next: '' }] }, files);
  const { container } = await mount(<Home />);
  expect(container.querySelector('.first-step.current')?.textContent).toContain('Demande à ton agent');
  expect(container.querySelector('.first-step.current a')?.getAttribute('href')).toBe('#/conseil');
});

it.each([
  [null, 'focus'],
  ['{', 'focus'],
  ['{"mode":"invalid","motion":"invalid"}', 'focus'],
  ['{"mode":"explorer"}', 'explorer'],
] as const)('Issue #782: chooses Pro only when no valid RPG preference was saved (%s)', (value, mode) => {
  expect(initialProjectPrefs(value)).toEqual({ mode, motion: 'system' });
});

it('Issue #782: blockers, decisions, and creating a task remain visible while routine follow-ups are collapsed', async () => {
  adoptServerPrefs({ mode: 'focus' });
  const api = await fakeApi(
    {
      ...commands(),
      'task list': [
        { id: 'consultation-pending', status: 'consulting', next: '' },
        { id: 'review-pending', status: 'reviewed', next: '' },
        { id: 'export-blocked', status: 'reviewed', next: 'Resolve blockers before approval' },
      ],
    },
    files,
  );
  const { container } = await mount(<Home />);
  expect(container.querySelector('.home-next .primary')?.getAttribute('href')).toBe('#/conseil/export-blocked#blocages');
  expect(container.querySelector('.home-next')?.textContent).toContain('Action humaine');
  expect(container.querySelector('.home-next a[href="#/quetes?nouvelle=1"]')).toBeTruthy();
  expect(container.querySelector('.home-attention a')?.getAttribute('href')).toBe('#/conseil/review-pending#decision');
  expect(container.querySelector('details a[href="#/conseil/consultation-pending"]')?.closest('details')?.open).toBe(false);
  expect(api.sent('task decide')).toEqual([]);
  expect(api.sent('sync')).toEqual([]);
});

it('Issue #782: waiting on the agent is not presented as a task for the person', async () => {
  adoptServerPrefs({ mode: 'focus' });
  await fakeApi({ ...commands(), 'task list': [{ id: 'export', status: 'consulting', next: '' }] }, files);
  const { container } = await mount(<Home />);
  expect(container.querySelector('.home-next')?.textContent).toContain('En attente de l’agent');
  const action = container.querySelector('.home-next .primary');
  expect(action?.textContent).toBe('Voir le suivi');
  expect(action?.getAttribute('href')).toBe('#/conseil/export');
});
