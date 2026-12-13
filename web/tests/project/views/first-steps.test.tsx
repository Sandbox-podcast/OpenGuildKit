// @vitest-environment happy-dom
import { act } from 'react';
import { afterEach, describe, expect, it } from 'vitest';
import { signalsOf } from '@/project/data';
import { setFirstSteps } from '@/project/prefs';
import type { Profile } from '@/project/types';
import { FirstSteps, firstSteps } from '@/project/views/FirstSteps';
import { button, cleanup, click, mount, ok } from './harness';

afterEach(async () => {
  await cleanup();
  act(() => setFirstSteps(null, false));
});

const profile = { name: 'Portal', host: 'claude-code' } as Profile;
const tasks = (...statuses: string[]) => signalsOf({ tasks: ok(statuses.map((status, i) => ({ id: `t${i}`, status, next: '' }))) });
const states = (container: HTMLElement) =>
  [...container.querySelectorAll('li.first-step')].map((li) => (li.className.match(/\b(done|current)\b/) ?? ['', 'todo'])[1]);

describe('first steps after setup', () => {
  it('Issue #622: after setup the Royaume did not say what to do next; it reads each step from the project', () => {
    const done = (statuses: string[], shared = false) =>
      firstSteps(tasks(...statuses), profile, shared)
        .filter((s) => s.done)
        .map((s) => s.id);
    expect(done([])).toEqual(['agent']);
    expect(done(['draft'], true)).toEqual(['agent', 'task', 'share']);
    expect(done(['reviewed'])).toEqual(['agent', 'task', 'council']);
    expect(done(['approved'])).toEqual(['agent', 'task', 'council', 'decision']);
    expect(done(['done'], true)).toEqual(['agent', 'task', 'council', 'decision', 'delivery', 'share']);
    expect(firstSteps(tasks(), { name: 'Portal' } as Profile, false)[0]!.done).toBe(false);
  });

  it('Issue #664: a missing host control returns exit 1 and must lead to the diagnostic', async () => {
    const signals = signalsOf({ host: { ...ok([{ status: 'missing' }]), code: 1 } });
    const { container } = await mount(<FirstSteps signals={signals} profile={profile} />);
    const action = container.querySelector('li.current a')!;
    expect(action.textContent).toBe('Voir le diagnostic');
    expect(action.getAttribute('href')).toBe('#/intendance/hote');
    expect(container.querySelector('a[href="#/blueprint/reglages"]')).toBeTruthy();
  });

  it.each(['AGENTS.md no longer matches the profile', "not on this workstation's PATH"])(
    'Issue #664: a failed project check opens the project diagnostic (%s)',
    async (stderr) => {
      const signals = signalsOf({ check: { ...ok({}), code: 1, stderr }, host: ok([{ status: 'missing' }]) });
      const { container } = await mount(<FirstSteps signals={signals} profile={profile} />);
      expect(container.querySelector('li.current a')?.getAttribute('href')).toBe('#/intendance');
    },
  );

  it('Issue #664: an earlier delivery must not hide a new decision awaiting the person', async () => {
    const { container } = await mount(<FirstSteps signals={tasks('done', 'reviewed')} profile={profile} />);
    const action = container.querySelector('li.current a')!;
    expect(action.textContent).toBe('Voir la décision attendue');
    expect(action.getAttribute('href')).toBe('#/conseil/t1');
  });

  it.each([
    ['reviewed', 'Resolve blockers before approval', '#/conseil/active#blocages'],
    ['reviewed', '', '#/conseil/active'],
    ['approved', '', '#/forge/tache/active'],
    ['draft', '', '#/conseil'],
    ['consulting', '', '#/conseil'],
  ])('Issue #664: an earlier delivery cannot finish the active task (%s %s)', async (status, next, destination) => {
    const signals = signalsOf({
      tasks: ok([
        { id: 'old', status: 'done', next: '' },
        { id: 'active', status, next },
      ]),
    });
    const { container } = await mount(<FirstSteps signals={signals} profile={profile} />);
    expect(container.querySelector('li.current a')?.getAttribute('href')).toBe(destination);
    expect(states(container)[4]).toBe(status === 'approved' ? 'current' : 'todo');
  });

  it('Issue #664: archived tasks do not reopen an earlier delivery or count as one', () => {
    const delivered = (...statuses: string[]) => firstSteps(tasks(...statuses), profile, false).find((s) => s.id === 'delivery')!.done;
    expect(delivered('done-with-reservations', 'abandoned')).toBe(true);
    expect(delivered('abandoned')).toBe(false);
  });

  it('shows the current step with its action and leaves once the person marks the share done', async () => {
    const { container } = await mount(<FirstSteps signals={tasks('done')} profile={profile} />);
    expect(states(container)).toEqual(['done', 'done', 'done', 'done', 'done', 'current']);
    expect(container.textContent).toContain('5 sur 6 faits');
    await click(button(container, 'C’est fait'));
    expect(container.querySelector('li.first-step')).toBeNull();
  });

  it('Issue #664: opens the first task without requiring a team share', async () => {
    const { container } = await mount(<FirstSteps signals={tasks()} profile={profile} />);
    expect(states(container)).toEqual(['done', 'current', 'todo', 'todo', 'todo', 'todo']);
    expect(container.querySelector('li.current a')!.getAttribute('href')).toBe('#/quetes?nouvelle=1');
    await click(button(container, 'Masquer'));
    expect(container.textContent).not.toContain('Premiers pas');
  });
});
