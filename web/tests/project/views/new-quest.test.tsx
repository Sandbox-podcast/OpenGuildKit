// @vitest-environment happy-dom
import { afterEach, describe, expect, it, vi } from 'vitest';
import { NewQuestDialog } from '@/project/views/Quests';
import { button, cleanup, click, fakeApi, field, mount, type, wait } from './harness';

afterEach(cleanup);

const OPEN = /^Ouvrir la (quête|tâche)$/;

const overview = {
  'task list': [],
  'task new': 'export-pdf',
  check: {},
  'alerts list': {},
  'docs share list': [],
  'market due': [],
  update: {},
  'host check': {},
  guard: {},
  brains: {},
};
const profile = (extra: Record<string, unknown> = {}) => ({
  '.openguildkit/project.json': JSON.stringify({ name: 'Portail support', boards: [], ...extra }),
});
const open = async () => {
  const mounted = await mount(<NewQuestDialog open onClose={vi.fn()} />);
  await wait();
  return mounted;
};

describe('new task', () => {
  /** Issue #612: a project that separates who requests a task from who approves it needs the requester at task new. */
  it('asks who requested the work when the profile separates requester and approver, and sends it', async () => {
    const api = await fakeApi(overview, profile({ separate_requester: true }));
    const { container } = await open();
    await type(field(container, 'Ce que l’équipe doit faire'), 'Export the invoices as PDF.');
    expect(button(container, OPEN).disabled).toBe(true);
    await type(field(container, /^Demandé par/), 'CM');
    expect(button(container, OPEN).disabled).toBe(false);
    await click(button(container, OPEN));
    expect(api.sent('task new')).toEqual(['task new --file @upload:brief.md --requested-by CM']);
  });

  /** Issue #612: without the option, the form and the command stay as they were. */
  it('leaves the requester out when the profile does not separate requester and approver', async () => {
    const api = await fakeApi(overview, profile());
    const { container } = await open();
    expect(() => field(container, /^Demandé par/)).toThrow();
    await type(field(container, 'Ce que l’équipe doit faire'), 'Export the invoices as PDF.');
    await click(button(container, OPEN));
    expect(api.sent('task new')).toEqual(['task new --file @upload:brief.md']);
  });

  it('passes each acceptance criterion separately to the task contract (#637)', async () => {
    const api = await fakeApi(overview, profile());
    const { container } = await open();
    await type(field(container, 'Ce que l’équipe doit faire'), 'Export the invoices as PDF.');
    await type(field(container, 'Critères d’acceptation (facultatif)'), 'A PDF downloads\n\nOnly the owner can download it');
    await click(button(container, OPEN));
    expect(api.sent('task new')).toEqual([
      'task new --file @upload:brief.md --criterion A PDF downloads --criterion Only the owner can download it',
    ]);
  });
});
