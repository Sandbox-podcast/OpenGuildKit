// @vitest-environment happy-dom
import { act } from 'react';
import { afterEach, expect, it } from 'vitest';
import { setFirstSteps, adoptServerPrefs } from '@/project/prefs';
import { Home } from '@/project/views/Home';
import { button, cleanup, click, fails, fakeApi, mount } from './harness';

afterEach(async () => {
  await cleanup();
  act(() => setFirstSteps(null, false));
});

const commands = () => ({
  'task list': [] as unknown,
  check: 'ok',
  'host check': [] as unknown,
  'alerts list': null,
  'docs share list': [],
  'market due': null,
  update: null,
  'features list': [],
});
const files = { '.openguildkit/project.json': JSON.stringify({ name: 'Portail', host: 'codex' }) };

it.each([
  ['host check', 'Contrôle de l’hôte indisponible', '#/intendance/hote'],
  ['task list', 'Liste des tâches indisponible', '#/quetes'],
] as const)('Issue #664: a failed %s is not a ready project with no tasks', async (part, title, href) => {
  adoptServerPrefs({ mode: 'focus' });
  const results = commands();
  results[part] = fails('The command could not be read.');
  const api = await fakeApi(results, files);
  const { container } = await mount(<Home />);
  expect(container.querySelector('[role="alert"]')?.textContent).toContain(title);
  expect(container.querySelector('[role="alert"] a')?.getAttribute('href')).toBe(href);
  expect(container.querySelector('li.first-step')).toBeNull();
  expect(container.textContent).not.toContain('Rien n’attend');
  expect(container.querySelector('a[href="#/quetes?nouvelle=1"]')).toBeNull();
  results[part] = [];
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
});
