// @vitest-environment happy-dom
import { act } from 'react';
import { afterEach, describe, expect, it } from 'vitest';
import { Blueprint } from '@/project/views/Blueprint';
import { button, cleanup, click, fakeApi, field, mount, type, wait } from './harness';

afterEach(cleanup);

const profile = {
  name: 'Portail support',
  guard: 'observe',
  research: 'local-only',
  personal_data: true,
  checks: ['npm test'],
  boards: [],
  changes: [{ change: 'set guard observe', by: 'AB', on: '2026-11-01', reason: 'Start with warnings' }],
};
const files = (p: object) => ({ '.openguildkit/project.json': JSON.stringify(p) });
const commands = (policy: unknown = null) => ({
  'org-catalog policy': { policy, problems: [] },
  'brains --json': {},
  'recommend --json': {},
});
const organization = (minimum: object) => ({ commit: 'b'.repeat(40), minimum, packs: [], frozen: null });
const choose = (element: HTMLSelectElement, value: string) =>
  act(async () => {
    element.value = value;
    element.dispatchEvent(new Event('change', { bubbles: true }));
  });
const row = (container: HTMLElement, id: string) => container.querySelector(`#reglage-${id}`) as HTMLElement;

describe('the settings list of an existing profile', () => {
  /** Issue #665: a setting the setup left for later is found, changed, reviewed and saved with who and why. */
  it('leads to a deferred setting, shows the change, and saves it through the profile path', async () => {
    const api = await fakeApi(commands(), files(profile));
    const { container } = await mount(<Blueprint tab="reglages" focus="host" />);
    await wait();
    await wait();
    expect(container.textContent).toContain('attendent une décision');
    const host = row(container, 'host');
    expect(host.className).toContain('focused');
    expect(host.textContent).toContain('À configurer');
    await click(button(host, 'Modifier'));
    await choose(field(host, 'Nouveau réglage'), 'codex');
    expect(host.textContent).toContain('→');
    expect(host.textContent).toContain('Codex');
    await type(field(host, 'Tes initiales'), 'CM');
    await type(field(host, 'Raison du changement'), 'The team uses Codex');
    await click(button(host, 'Enregistrer et synchroniser'));
    await wait();
    expect(api.profiles).toHaveLength(1);
    expect(JSON.parse(api.profiles[0]!.text)).toMatchObject({ host: 'codex', guard: 'observe' });
    expect(api.profiles[0]).toMatchObject({ by: 'CM', reason: 'The team uses Codex' });
  });

  /** Issue #665: lowering a protection keeps its approval circuit: the page gives the command and saves nothing. */
  it('sends a lower guard to the terminal and never saves it', async () => {
    const api = await fakeApi(commands(), files({ ...profile, guard: 'enforce', host: 'codex' }));
    const { container } = await mount(<Blueprint tab="reglages" />);
    await wait();
    await wait();
    const guard = row(container, 'guard');
    await click(button(guard, 'Rétablir le défaut'));
    expect(guard.textContent).toContain('Appliqué → Observation');
    expect(guard.textContent).toContain('affaiblit une protection');
    expect(guard.textContent).toContain('openguildkit profile set guard observe --by NOM --reason RAISON');
    expect(() => button(guard, 'Enregistrer et synchroniser')).toThrow();
    expect(api.profiles).toHaveLength(0);
  });

  /** Issue #665: a setting the organization imposes shows the constraint and offers no change that goes below it. */
  it('shows a locked setting with its constraint and no way to lower it', async () => {
    await fakeApi(commands(organization({ guard: 'enforce' })), files({ ...profile, guard: 'enforce', host: 'codex' }));
    const { container } = await mount(<Blueprint tab="reglages" />);
    await wait();
    await wait();
    const guard = row(container, 'guard');
    expect(guard.textContent).toContain('Imposé par l’organisation');
    expect(guard.textContent).toContain('Défini par ton organisation');
    expect(() => button(guard, 'Modifier')).toThrow();
    expect(() => button(guard, 'Rétablir le défaut')).toThrow();
  });

  /** Issue #665: a profile under the organization minimum asks for an action, and only offers to raise it. */
  it('asks for an action when the profile is under the minimum', async () => {
    await fakeApi(commands(organization({ guard: 'enforce' })), files({ ...profile, host: 'codex' }));
    const { container } = await mount(<Blueprint tab="reglages" />);
    await wait();
    await wait();
    const guard = row(container, 'guard');
    expect(guard.textContent).toContain('Action requise');
    await click(button(guard, 'Modifier'));
    const options = [...field(guard, 'Nouveau réglage').querySelectorAll('option')].filter((o) => !o.disabled).map((o) => o.value);
    expect(options).toEqual(['enforce']);
  });
});
