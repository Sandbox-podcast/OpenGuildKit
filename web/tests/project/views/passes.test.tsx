// @vitest-environment happy-dom
import { afterEach, describe, expect, it } from 'vitest';
import { Passes, Revoke } from '@/project/views/CouncilPasses';
import type { TaskRecord } from '@/project/types';
import { button, cleanup, click, fakeApi, mount, wait } from './harness';

afterEach(cleanup);

const task = (status: string) => ({ id: 'status-labels', status, brief: 'Agree on the labels.', rounds: [] }) as unknown as TaskRecord;

describe('board passes and a withdrawn approval', () => {
  /** Issue #618: the Council said to run a pass again, and only showed it. */
  it('redoes a submitted pass with task pass --again', async () => {
    const api = await fakeApi({
      'brains --json': {},
      'task progress': [{ board: 'qa', status: 'done', mode: 'sequential', attempts: 1 }],
      'task pass': 'Pass of qa',
    });
    const { container } = await mount(<Passes task={task('consulting')} />);
    await wait();
    await click(button(container, 'Refaire la passe'));
    await wait();
    expect(api.sent('task pass')).toEqual(['task pass status-labels qa --mode sequential --again']);
  });

  /** Issue #618: withdrawing an approval is the person's act at a terminal, and the page did not give its command. */
  it('gives the command that withdraws an approval, for the terminal', async () => {
    await fakeApi({});
    const { container } = await mount(<Revoke task={task('approved')} />);
    expect(container.querySelector('[aria-label="Commande pour retirer l’approbation"]')!.textContent).toContain(
      "task revoke status-labels --by TES_INITIALES --reason 'Motif du retrait'",
    );
  });
});
