// @vitest-environment happy-dom
import { act } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { adoptServerPrefs } from '@/project/prefs';
import { toolRecommendations } from '@/project/recommendations';
import type { TaskListItem } from '@/project/types';
import { Recommendations, SuggestionAnswers } from '@/project/views/Recommendations';
import type { Feature } from '@/shared/featureCards';
import { button, cleanup, click, fakeApi, mount } from './harness';

afterEach(async () => {
  await cleanup();
  vi.unstubAllGlobals();
  act(() => adoptServerPrefs({ suggestions: {} }));
});

const option = (tool: string, title: string, enabled = false) => ({ tool, title, tool_title: title, vendor: 'v', servers: 1, enabled });
const tracking = (enabled = false, other = false): Feature => ({
  id: 'issue-tracking',
  purpose: 'Issue tracking',
  enabled: enabled || other,
  options: [option('jira', 'Jira', enabled), option('linear', 'Linear', other)],
});
const task = (id: string, brief: string, status = 'draft'): TaskListItem => ({
  id,
  brief,
  status: status as TaskListItem['status'],
  next: '',
});
const fresh = [task('t1', 'Relier les tickets Jira au export CSV')];

/** The page with the project's own storage: the preferences a launch brings, and the ones the page sends back. */
async function page(
  tasks: TaskListItem[],
  features: Feature[],
  kept: Record<string, string> = {},
  view = <Recommendations tasks={tasks} />,
) {
  await fakeApi({ 'features list': features });
  const real = globalThis.fetch;
  const saved: Record<string, string>[] = [];
  vi.stubGlobal('fetch', async (input: string, init?: RequestInit) => {
    if (!input.endsWith('/api/prefs')) return real(input, init);
    saved.push(JSON.parse(String(init?.body)).prefs.suggestions);
    return new Response(JSON.stringify({ prefs: {} }), { status: 200, headers: { 'Content-Type': 'application/json' } });
  });
  act(() => adoptServerPrefs({ suggestions: kept }));
  const mounted = await mount(view);
  return { ...mounted, saved };
}

describe('recommendation of a tool at the moment of need', () => {
  it('Issue #666: appears when an open task names a tool no enabled feature covers, with the tools row of the settings as destination', async () => {
    const { container } = await page(fresh, [tracking()]);
    expect(container.textContent).toContain('La tâche t1 parle de Jira');
    expect(container.textContent).toContain('Rien n’est activé d’ici');
    expect(container.querySelector('a.btn')!.getAttribute('href')).toBe('#/blueprint/reglages/tools');
  });

  it('Issue #666: « Plus tard » hides it, and a new open task naming the tool brings it back', async () => {
    const { container, saved, unmount } = await page(fresh, [tracking()]);
    await click(button(container, 'Plus tard'));
    expect(saved).toEqual([{ 'tool:jira': 'later:1' }]);
    expect(container.textContent).not.toContain('Suggestion');
    expect(toolRecommendations(fresh, [tracking()], { 'tool:jira': 'later:1' })).toEqual([]);
    const again = [...fresh, task('t2', 'Ajouter un lien vers Jira dans le rapport')];
    expect(toolRecommendations(again, [tracking()], { 'tool:jira': 'later:1' }).map((r) => r.tasks.length)).toEqual([2]);
    await unmount();
    const back = await page(again, [tracking()], { 'tool:jira': 'later:1' });
    expect(back.container.textContent).toContain('Les tâches t1, t2 parlent de Jira');
  });

  it('Issue #666: « Ne plus me le proposer » is kept by the project and hides it at the next launch', async () => {
    const { container, saved, unmount } = await page(fresh, [tracking()]);
    await click(button(container, 'Ne plus me le proposer'));
    expect(saved).toEqual([{ 'tool:jira': 'dismissed' }]);
    expect(container.textContent).not.toContain('Suggestion');
    await unmount();
    const next = await page([...fresh, task('t2', 'Jira encore'), task('t3', 'Jira toujours')], [tracking()], { 'tool:jira': 'dismissed' });
    expect(next.container.textContent).toBe('');
  });

  it('Issue #666: stays silent where it has no object', async () => {
    const quiet = async (tasks: TaskListItem[], features: Feature[]) => (await page(tasks, features)).container.textContent;
    expect(await quiet(fresh, [tracking(true)])).toBe('');
    expect(await quiet(fresh, [tracking(false, true)])).toBe('');
    expect(await quiet([task('t1', 'Relier les tickets Jira', 'done')], [tracking()])).toBe('');
    expect(await quiet([task('t1', 'Corriger le export CSV')], [tracking()])).toBe('');
    expect(await quiet([task('t1', 'Migrer Jiraiya')], [tracking()])).toBe('');
  });

  it('Issue #666: the settings list the answered recommendations, and « Proposer à nouveau » brings a dismissed one back', async () => {
    const settings = await page(fresh, [tracking()], { 'tool:jira': 'dismissed', 'tool:other': 'later:2' }, <SuggestionAnswers />);
    expect(settings.container.textContent).toContain('Jira : ne plus me le proposer');
    expect(settings.container.textContent).toContain('other : reportée');
    await click(button(settings.container, 'Proposer à nouveau'));
    expect(settings.saved).toEqual([{ 'tool:other': 'later:2' }]);
    expect(settings.container.textContent).not.toContain('Jira');
    await settings.unmount();
    const royaume = await page(fresh, [tracking()], { 'tool:other': 'later:2' });
    expect(royaume.container.textContent).toContain('La tâche t1 parle de Jira');
  });

  it('Issue #666: the settings show nothing while no recommendation was answered', async () => {
    expect((await page(fresh, [tracking()], {}, <SuggestionAnswers />)).container.textContent).toBe('');
  });
});
