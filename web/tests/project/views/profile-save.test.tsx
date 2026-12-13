// @vitest-environment happy-dom
import { afterEach, describe, expect, it, vi } from 'vitest';
import { forget, invalidate } from '@/project/query';
import { Blueprint } from '@/project/views/Blueprint';
import { button, cleanup, click, fakeApi, field, mount, type, wait } from './harness';

afterEach(cleanup);

const commands = { 'brains --json': {}, 'recommend --json': { matched: [], suggested: [] } };
const files = { '.openguildkit/project.json': JSON.stringify({ name: 'Portail support', boards: [] }) };
const SAVE = 'Enregistrer et synchroniser';

describe('profile saved from Blueprint', () => {
  /** Issue #689: deleting the file must evict the last cached profile. */
  it.each(['profil', 'json'])('drops the missing profile from %s on refresh', async (tab) => {
    const path = '.openguildkit/project.json';
    const projectFiles: Record<string, string> = { ...files };
    await fakeApi(commands, projectFiles);
    const { container } = await mount(<Blueprint tab={tab} />);
    await wait();
    const label = tab === 'profil' ? 'Nom du projet' : 'Profil (JSON)';
    expect(field(container, label).value).toContain('Portail support');
    delete projectFiles[path];
    invalidate();
    await wait();
    expect(container.querySelector('input, textarea')).toBeNull();
    projectFiles[path] = JSON.stringify({ name: 'Autre projet', boards: [] });
    invalidate();
    await wait();
    expect(field(container, label).value).toContain('Autre projet');
  });

  /** Issue #689: the server normalizes defaults and key order after saving. */
  it('clears a reverted edit when the normalized profile arrives', async () => {
    const path = '.openguildkit/project.json';
    const projectFiles = { ...files };
    const saved = { research: 'local-only', boards: [], name: 'Enregistré' };
    await fakeApi(commands, projectFiles, () => saved);
    const { container } = await mount(<Blueprint tab="profil" />);
    await wait();
    const name = field(container, 'Nom du projet');
    await type(name, saved.name);
    await type(field(container, 'Tes initiales'), 'CM');
    await type(field(container, 'Raison du changement'), 'Rename');
    await click(button(container, SAVE));
    await wait();
    await type(name, 'Autre nom');
    await type(name, saved.name);
    projectFiles[path] = JSON.stringify({ ...saved, changes: [] });
    invalidate();
    await wait();
    expect(name.value).toBe(saved.name);
    expect(container.textContent).not.toContain('Modifications non enregistrées');
    expect(button(container, SAVE).disabled).toBe(true);
  });

  /** Issue #689: deleting the file should not hide unsaved edits. */
  it.each(['profil', 'json'])('keeps the %s draft visible when the profile is deleted', async (tab) => {
    const path = '.openguildkit/project.json';
    const projectFiles: Record<string, string> = { ...files };
    await fakeApi(commands, projectFiles);
    const { container } = await mount(<Blueprint tab={tab} />);
    await wait();
    const label = tab === 'profil' ? 'Nom du projet' : 'Profil (JSON)';
    const draft = tab === 'profil' ? 'Local' : '{"name":"Local"';
    await type(field(container, label), draft);
    delete projectFiles[path];
    invalidate();
    await wait();
    expect(field(container, label).value).toBe(draft);
    expect(container.textContent).toContain('Impossible de relire le profil');
    expect(container.textContent).toContain('Le profil a changé depuis le début de la saisie');
    expect(button(container, SAVE).disabled).toBe(true);
    await click(button(container, 'Annuler les modifications'));
    expect(container.querySelector('input, textarea')).toBeNull();
  });

  /** Issue #689: a server refusal while the profile is missing must preserve the draft. */
  it('keeps the JSON draft after a 409 and resumes after the file is restored', async () => {
    const path = '.openguildkit/project.json';
    const projectFiles: Record<string, string> = { ...files };
    const api = await fakeApi(commands, projectFiles, (text) => {
      projectFiles[path] = text;
      return JSON.parse(text);
    });
    const upstream = globalThis.fetch;
    let refused = 0;
    vi.stubGlobal('fetch', async (input: string, init?: RequestInit) => {
      if (input.endsWith('/api/profile/save') && !projectFiles[path]) {
        refused++;
        return Response.json({ error: 'Project not initialized.', reason: 'not-initialized' }, { status: 409 });
      }
      return upstream(input, init);
    });
    const { container } = await mount(<Blueprint tab="json" />);
    await wait();
    const label = 'Profil (JSON)';
    const draft = '{"name":"Local","boards":[]}';
    await type(field(container, label), draft);
    await type(field(container, 'Tes initiales'), 'CM');
    await type(field(container, 'Raison du changement'), 'Restore the profile');
    delete projectFiles[path];
    await click(button(container, SAVE));
    await wait();
    expect(refused).toBe(1);
    expect(api.profiles).toHaveLength(0);
    await click(button(container, 'Garder mon brouillon'));
    expect(field(container, label).value).toBe(draft);
    expect(button(container, SAVE).disabled).toBe(true);
    projectFiles[path] = files[path];
    await click(button(container, 'Réessayer la lecture du profil'));
    await wait();
    await click(button(container, 'Garder mon brouillon'));
    await click(button(container, SAVE));
    await wait();
    expect(api.profiles).toHaveLength(1);
    expect(JSON.parse(api.profiles[0]!.text)).toEqual(JSON.parse(draft));
    expect(container.textContent).not.toContain('Impossible de relire');
  });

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
    expect(field(container, 'Nom du projet').value).toBe('Portail client');
  });

  /** Issue #689: a kept draft must send the latest recorded history after a refresh. */
  it('keeps form edits and saves with the refreshed history', async () => {
    const path = '.openguildkit/project.json';
    const projectFiles = { ...files };
    const api = await fakeApi(commands, projectFiles);
    const { container } = await mount(<Blueprint tab="profil" />);
    await wait();
    await type(field(container, 'Nom du projet'), 'Brouillon');
    const changes = [{ on: '2026-12-12', change: 'Name', by: 'CM', reason: 'External edit' }];
    projectFiles[path] = JSON.stringify({ ...JSON.parse(files[path]), name: 'External', changes });
    invalidate();
    await wait();
    await click(button(container, 'Garder mon brouillon'));
    await type(field(container, 'Tes initiales'), 'CM');
    await type(field(container, 'Raison du changement'), 'Keep the local name');
    await click(button(container, SAVE));
    expect(JSON.parse(api.profiles[0]!.text)).toMatchObject({ name: 'Brouillon', changes });
  });

  /** Issue #689: restoring the exact old file after an accepted save must not lock later edits. */
  it.each(['profil', 'json'])('recovers the %s draft after a successful read of the restored original', async (tab) => {
    const path = '.openguildkit/project.json';
    const projectFiles = { ...files };
    const api = await fakeApi(commands, projectFiles, (text) => {
      projectFiles[path] = text;
      const accepted = JSON.parse(text);
      projectFiles[path] = files[path];
      return accepted;
    });
    const { container } = await mount(<Blueprint tab={tab} />);
    await wait();
    const label = tab === 'profil' ? 'Nom du projet' : 'Profil (JSON)';
    const input = field(container, label);
    const original = input.value;
    await type(input, original.replace('Portail support', 'Saved'));
    await type(field(container, 'Tes initiales'), 'CM');
    await type(field(container, 'Raison du changement'), 'Save the first edit');
    await click(button(container, SAVE));
    await wait();
    const next = original.replace('Portail support', 'Next edit');
    await type(input, next);
    invalidate();
    await wait();
    expect(input.value).toBe(next);
    expect(container.textContent).toContain('Le profil a changé depuis le début de la saisie');
    expect(button(container, SAVE).disabled).toBe(true);
    await click(button(container, 'Garder mon brouillon'));
    await type(field(container, 'Raison du changement'), 'Keep the next edit');
    expect(button(container, SAVE).disabled).toBe(false);
    await click(button(container, SAVE));
    expect(JSON.parse(api.profiles[1]!.text).name).toBe('Next edit');
  });

  /** Issue #689: a second edit before the save refresh does not conflict with its own save. */
  it.each(['Modification suivante', 'Portail support'])('keeps %s after the save refresh', async (nextName) => {
    const path = '.openguildkit/project.json';
    const projectFiles = { ...files };
    const normalized = (text: string) => ({ ...JSON.parse(text), research: 'local-only' });
    const api = await fakeApi(commands, projectFiles, normalized);
    const { container } = await mount(<Blueprint tab="profil" />);
    await wait();
    await type(field(container, 'Nom du projet'), 'Premier enregistrement');
    await type(field(container, 'Tes initiales'), 'CM');
    await type(field(container, 'Raison du changement'), 'Save the first edit');
    await click(button(container, SAVE));
    await wait();
    await type(field(container, 'Nom du projet'), nextName);
    expect(container.textContent).toContain('Modifications non enregistrées');
    const changes = [{ on: '2026-12-12', change: 'Name', by: 'CM', reason: 'Save the first edit' }];
    projectFiles[path] = 'invalid JSON';
    invalidate();
    await wait();
    expect(field(container, 'Nom du projet').value).toBe(nextName);
    expect(button(container, SAVE).disabled).toBe(true);
    projectFiles[path] = JSON.stringify({ ...normalized(api.profiles[0]!.text), changes });
    await click(button(container, 'Réessayer la lecture du profil'));
    invalidate();
    await wait();
    expect(field(container, 'Nom du projet').value).toBe(nextName);
    expect(container.textContent).not.toContain('Le profil a changé depuis le début de la saisie');
    await type(field(container, 'Raison du changement'), 'Save the next edit');
    await click(button(container, SAVE));
    expect(JSON.parse(api.profiles[1]!.text)).toMatchObject({ name: nextName, changes });
  });

  /** Issue #689: JSON repaired after a save refresh still gets the updated history. */
  it('rebases raw history once an incomplete JSON draft becomes valid', async () => {
    const path = '.openguildkit/project.json';
    const projectFiles = { ...files };
    const api = await fakeApi(commands, projectFiles);
    const { container } = await mount(<Blueprint tab="json" />);
    await wait();
    const raw = field(container, 'Profil (JSON)');
    const profile = JSON.parse(raw.value);
    await type(raw, JSON.stringify({ ...profile, name: 'Saved' }));
    await type(field(container, 'Tes initiales'), 'CM');
    await type(field(container, 'Raison du changement'), 'Save the first edit');
    await click(button(container, SAVE));
    await wait();
    await type(raw, '{');
    const changes = [{ on: '2026-12-12', change: 'Name', by: 'CM', reason: 'Save the first edit' }];
    projectFiles[path] = JSON.stringify({ ...profile, name: 'Saved', changes });
    invalidate();
    await wait();
    expect(raw.value).toBe('{');
    await type(raw, JSON.stringify({ ...profile, name: 'Next edit' }));
    await type(field(container, 'Raison du changement'), 'Save the next edit');
    await click(button(container, SAVE));
    expect(JSON.parse(api.profiles[1]!.text)).toMatchObject({ name: 'Next edit', changes });
  });

  /** Issue #689: there is no raw draft until the current profile has loaded. */
  it('only opens the JSON editor after loading the saved profile', async () => {
    const path = '.openguildkit/project.json';
    forget('file:profile');
    const projectFiles: Record<string, string> = {};
    await fakeApi(commands, projectFiles);
    const { container } = await mount(<Blueprint tab="json" />);
    await wait();
    expect(container.querySelector('textarea')).toBeNull();
    projectFiles[path] = files[path];
    invalidate();
    await wait();
    expect(JSON.parse(field(container, 'Profil (JSON)').value)).toMatchObject({ name: 'Portail support' });
  });

  /** Issue #689: returning to the original value before the save response arrives is a new edit. */
  it.each(['profil', 'json'])('keeps new %s edits while saving the previous draft', async (tab) => {
    const path = '.openguildkit/project.json';
    const projectFiles = { ...files };
    let finish!: () => void;
    const pending = new Promise<void>((resolve) => (finish = resolve));
    const api = await fakeApi(commands, projectFiles, async (text) => {
      await pending;
      projectFiles[path] = text;
      return JSON.parse(text);
    });
    const { container } = await mount(<Blueprint tab={tab} />);
    await wait();
    const label = tab === 'profil' ? 'Nom du projet' : 'Profil (JSON)';
    const original = field(container, label).value;
    await type(field(container, label), original.replace('Portail support', 'Saved name'));
    await type(field(container, 'Tes initiales'), 'CM');
    await type(field(container, 'Raison du changement'), 'Save the first edit');
    await click(button(container, SAVE));
    await type(field(container, label), original);
    expect(button(container, SAVE).disabled).toBe(true);
    expect(button(container, 'Annuler les modifications').disabled).toBe(true);
    expect(api.profiles).toHaveLength(1);
    finish();
    await wait();
    expect(field(container, label).value).toBe(original);
    await type(field(container, 'Raison du changement'), 'Restore the original name');
    await click(button(container, SAVE));
    expect(JSON.parse(api.profiles[1]!.text).name).toBe('Portail support');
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
    expect(button(container, SAVE).disabled).toBe(true);
    const raw = field(container, 'Profil (JSON)');
    const changed = { ...JSON.parse(raw.value), components: [{ path: 'web', stack: ['React'] }] };
    await type(raw, JSON.stringify(changed));
    expect(button(container, SAVE).disabled).toBe(false);
    await click(button(container, SAVE));
    await wait();
    expect(api.profiles[0]).toMatchObject({ by: 'CM', reason: 'Add the components' });
    expect(JSON.parse(api.profiles[0]!.text)).toEqual(changed);
  });
});
