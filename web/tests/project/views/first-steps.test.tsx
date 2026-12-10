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
    expect(done(['draft'], true)).toEqual(['agent', 'share', 'task']);
    expect(done(['reviewed'])).toEqual(['agent', 'task', 'council']);
    expect(done(['approved'])).toEqual(['agent', 'task', 'council', 'decision']);
    expect(done(['done'], true)).toEqual(['agent', 'share', 'task', 'council', 'decision', 'delivery']);
    expect(firstSteps(tasks(), { name: 'Portal' } as Profile, false)[0]!.done).toBe(false);
  });

  it('shows the current step with its action and leaves once the person marks the share done', async () => {
    const { container } = await mount(<FirstSteps signals={tasks('done')} profile={profile} />);
    expect(states(container)).toEqual(['done', 'current', 'done', 'done', 'done', 'done']);
    expect(container.textContent).toContain('5 sur 6 faits');
    await click(button(container, 'C’est fait'));
    expect(container.querySelector('li.first-step')).toBeNull();
  });

  it('opens the page of the current step and hides on request', async () => {
    const { container } = await mount(<FirstSteps signals={tasks()} profile={profile} />);
    expect(states(container)).toEqual(['done', 'current', 'todo', 'todo', 'todo', 'todo']);
    act(() => setFirstSteps('shared', false));
    expect(container.querySelector('li.current a')!.getAttribute('href')).toBe('#/quetes?nouvelle=1');
    await click(button(container, 'Masquer'));
    expect(container.textContent).not.toContain('Premiers pas');
  });
});
