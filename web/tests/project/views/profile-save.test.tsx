// @vitest-environment happy-dom
import { afterEach, describe, expect, it } from 'vitest';
import { Blueprint } from '@/project/views/Blueprint';
import { button, cleanup, click, fakeApi, field, mount, type, wait } from './harness';

afterEach(cleanup);

const commands = { 'brains --json': {}, 'recommend --json': { matched: [], suggested: [] } };
const files = { '.openguildkit/project.json': JSON.stringify({ name: 'Portail support', boards: [] }) };
const SAVE = 'Enregistrer et synchroniser';

describe('profile saved from Blueprint', () => {
  /** Issue #614: the history of the profile said "web interface" for every change saved from the page. */
  it('asks who decides and why before saving, and sends both with the profile', async () => {
    const api = await fakeApi(commands, files);
    const { container } = await mount(<Blueprint tab="profil" />);
    await wait();
    await type(field(container, 'Nom du projet'), 'Portail client');
    await type(field(container, 'Tes initiales'), '');
    expect(button(container, SAVE).disabled).toBe(true);
    await type(field(container, 'Tes initiales'), 'CM');
    await type(field(container, 'Raison du changement'), 'The product is renamed');
    expect(button(container, SAVE).disabled).toBe(false);
    await click(button(container, SAVE));
    await wait();
    expect(api.profiles).toHaveLength(1);
    expect(api.profiles[0]).toMatchObject({ by: 'CM', reason: 'The product is renamed' });
    expect(JSON.parse(api.profiles[0]!.text).name).toBe('Portail client');
  });

  /** Issue #614: the raw project.json tab saves with who and why too. */
  it('asks who decides and why before saving the raw profile', async () => {
    const api = await fakeApi(commands, files);
    const { container } = await mount(<Blueprint tab="json" />);
    await wait();
    await type(field(container, 'Tes initiales'), '');
    expect(button(container, SAVE).disabled).toBe(true);
    await type(field(container, 'Tes initiales'), 'CM');
    await type(field(container, 'Raison du changement'), 'Add the components');
    await click(button(container, SAVE));
    await wait();
    expect(api.profiles[0]).toMatchObject({ by: 'CM', reason: 'Add the components' });
  });
});
