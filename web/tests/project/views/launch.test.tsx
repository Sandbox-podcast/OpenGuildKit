// @vitest-environment happy-dom
import { act } from 'react';
import { afterEach, describe, expect, it } from 'vitest';
import { Launch } from '@/project/onboarding/Launch';
import { invalidate } from '@/project/query';
import { button, cleanup, click, fails, fakeApi, field, mount, type, wait } from './harness';

afterEach(cleanup);

const deployment = {
  phase: 'ready',
  approval: 'approved',
  profile_sha256: 'a'.repeat(64),
  host: 'opencode',
  check: { passes: true, message: null, findings: [] },
  probe: { host: 'opencode', host_source: 'profile', skill: 'openguildkit', passes: true },
  seconds_to_first_check: 38,
};

describe('the launch after the guided setup (#622)', () => {
  it.each([true, false])('Issue #757: asks before accepting each changed host snapshot (express: %s)', async (express) => {
    const snapshot = (phase: string) => ({
      draft: {
        express,
        deployment: {
          ...deployment,
          phase,
          host: 'claude-code',
          host_check_passed: true,
          check: phase === 'verified' ? deployment.check : undefined,
          written: phase === 'installed' ? [] : ['Wrote .claude/settings.json'],
          probe: undefined,
        },
      },
    });
    const refusal = (token: string) =>
      fails(
        `OpenGuildKit [OGK-ONBOARDING-028]: .claude/settings.json changed since the approved preview, run openguildkit onboarding --connect ${token}`,
      );
    const api = await fakeApi({
      'onboarding --json': snapshot('installed'),
      'onboarding --connect': refusal('abcdef123456'),
      'onboarding --connect abcdef123456': refusal('000000000001'),
      'onboarding --connect 000000000001': snapshot('connected'),
      'onboarding --verify': snapshot('verified'),
    });
    const { container } = await mount(<Launch />);
    if (!express) await click(button(container, /Installer les réglages/));
    expect(container.textContent).toContain('.claude/settings.json');
    expect(api.sent('onboarding --connect')).toEqual(['onboarding --connect --json']);
    const confirm = () => button(container, /J’ai relu ces réglages/);
    await click(confirm());
    expect(container.textContent).toContain('000000000001');
    expect(api.sent('onboarding --verify')).toEqual([]);
    await click(confirm());
    expect(api.sent('onboarding --connect')).toEqual([
      'onboarding --connect --json',
      'onboarding --connect abcdef123456 --json',
      'onboarding --connect 000000000001 --json',
    ]);
    if (!express) {
      await click(button(container, 'Continuer'));
      await click(button(container, 'Lancer la vérification'));
    }
    expect(api.sent('onboarding --verify')).toHaveLength(1);
  });

  it('Issue #757: never treats an unrelated failure as a host approval request', async () => {
    const api = await fakeApi({
      'onboarding --json': { draft: { express: true, deployment: { ...deployment, phase: 'installed' } } },
      'onboarding --connect': fails('OpenGuildKit [OGK-ONBOARDING-017]: openguildkit onboarding --connect abcdef123456'),
    });
    const { container } = await mount(<Launch />);
    expect(container.textContent).not.toContain('J’ai relu ces réglages');
    await click(button(container, 'Réessayer la configuration'));
    expect(api.sent('onboarding --connect')).toEqual(['onboarding --connect --json', 'onboarding --connect --json']);
    expect(api.sent('onboarding --verify')).toEqual([]);
  });

  it('Issue #756: rechecks a repaired project without reconnecting a healthy host', async () => {
    const check = { passes: false, message: 'Drift', findings: [{ level: 'error', path: 'AGENTS.md', message: 'Drift' }] };
    const installed = { ...deployment, phase: 'connected', host_check_passed: true, probe: undefined, controls: [], check };
    const api = await fakeApi({
      'onboarding --json': { draft: { express: true, deployment: installed } },
      'onboarding --verify': { draft: { express: true, deployment: { ...deployment, host_check_passed: true } } },
    });
    const { container } = await mount(<Launch />);
    expect(container.textContent).toContain('AGENTS.md');
    expect(container.querySelector('#onb-request')).toBeNull();
    await click(button(container, 'Vérifier de nouveau'));
    expect(api.sent('onboarding --verify')).toHaveLength(1);
    expect(api.sent('onboarding --connect')).toEqual([]);
    expect(container.querySelector('#onb-request')).toBeTruthy();
  });

  it.each([false, true])('Issue #768: never reconnects from an invalidated installation (failed read: %s)', async (failed) => {
    const snapshot = (phase: string) => ({ draft: { express: true, deployment: { ...deployment, phase } } });
    const commands = {
      'onboarding --json': snapshot('installed') as unknown,
      'onboarding --connect': fails('Host unavailable'),
    };
    const api = await fakeApi(commands);
    const first = await mount(<Launch />);
    expect(api.sent('onboarding --connect')).toHaveLength(1);
    await first.unmount();
    invalidate('project');
    commands['onboarding --json'] = failed ? fails('Read unavailable') : snapshot('ready');
    const { container } = await mount(<Launch />);
    expect(api.sent('onboarding --connect')).toHaveLength(1);
    if (failed) {
      expect(container.textContent).toContain('Read unavailable');
      commands['onboarding --json'] = snapshot('ready');
      await click(button(container, 'Relire la configuration'));
    }
    expect(container.querySelector('#onb-request')).toBeTruthy();
    expect(api.sent('onboarding --verify')).toEqual([]);
    expect(api.sent('onboarding --connect')).toHaveLength(1);
  });

  it('Issue #664: keeps a first request typed before the verified deployment refresh arrives, only for this approval', async () => {
    const snapshot = (phase: string, approval = deployment.approval) => ({
      draft: { express: true, deployment: { ...deployment, host: 'codex', phase, approval } },
    });
    let server = snapshot('installed');
    const api = await fakeApi({
      'onboarding --json': () => server,
      'onboarding --connect': snapshot('connected'),
      'onboarding --verify': snapshot('verified'),
    });
    const { container } = await mount(<Launch />);
    await wait(50);
    const request = () => field(container, 'Que veux-tu changer en premier ?');
    await type(request(), 'Afficher le statut de la demande');
    expect(button(container, 'Copier le message').disabled).toBe(false);
    server = snapshot('verified');
    await act(async () => invalidate('project'));
    await wait(50);
    expect(request().value).toBe('Afficher le statut de la demande');
    expect(api.sent('onboarding --connect')).toHaveLength(1);
    expect(api.sent('onboarding --verify')).toHaveLength(1);
    server = snapshot('verified', 'another-approval');
    await act(async () => invalidate('project'));
    await wait(50);
    expect(request().value).toBe('');
    await type(request(), 'New profile');
    server.draft.deployment.profile_sha256 = 'f'.repeat(64);
    await act(async () => invalidate('project'));
    await wait(50);
    expect(request().value).toBe('');
    await type(request(), 'New host');
    server.draft.deployment.host = 'claude-code';
    await act(async () => invalidate('project'));
    await wait(50);
    expect(request().value).toBe('');
    expect(api.sent('onboarding --apply')).toEqual([]);
    expect(api.sent('onboarding --connect')).toHaveLength(1);
    expect(api.sent('onboarding --verify')).toHaveLength(1);
  });

  it('Issue #664: separates a verified harness from a missing agent and lists Git changes without staging commands', async () => {
    const installed = {
      ...deployment,
      host: 'other',
      phase: 'verified',
      probe: undefined,
      host_check_passed: true,
      written: ['.agents/skills/openguildkit/SKILL.md: installed', 'Wrote .agents/skills/openguildkit/references/onboarding.md'],
    };
    const api = await fakeApi({ 'onboarding --json': { draft: { express: true, deployment: installed } } });
    const { container } = await mount(<Launch />);
    await wait(50);
    expect(container.textContent).toContain('Configuration du projet vérifiée');
    expect(container.textContent).toContain('Agent non configuré');
    expect(container.textContent).toContain('Skill installée');
    expect(container.textContent).toContain('Aucun test du projet n’a été lancé');
    expect(container.querySelector('.onb-manual a.btn.primary')?.getAttribute('href')).toBe('#/quetes?nouvelle=1');
    expect(container.querySelector('.onb-manual a[href="#/blueprint/reglages/host"]')?.textContent).toContain('Choisir un agent');
    expect(container.querySelector('#onb-request')).toBeNull();
    expect(container.textContent).not.toMatch(/Vérifier la Skill|Ouvre une nouvelle session|Un autre agent, ou aucun/);
    expect(container.querySelector('.onb-files')?.textContent).toContain('.agents/skills/openguildkit/references/onboarding.md');
    expect(container.textContent).not.toMatch(/git add|git commit|C’est fait/);
    expect(api.sent('onboarding --apply')).toEqual([]);
    expect(api.sent('onboarding --connect')).toEqual([]);
    expect(api.sent('onboarding --verify')).toEqual([]);
  });

  it('Issue #664: does not infer a written Skill or an active hook from an OpenCode selection', async () => {
    await fakeApi({
      'onboarding --json': { draft: { express: true, deployment: { ...deployment, probe: undefined, phase: 'verified', written: [] } } },
    });
    const { container } = await mount(<Launch />);
    await wait(50);
    expect(container.textContent).toContain('Aucun hook d’édition intégré');
    expect(container.textContent).not.toMatch(/Skill installée|Réglages de l’hôte vérifiés/);
    expect(container.querySelector('#onb-request')).toBeTruthy();
    expect(container.querySelector('[aria-current="step"]')?.textContent).toContain('Mise en route');
  });

  it('Issue #664: identifies the file that failed before suggesting a first task', async () => {
    const check = { passes: false, message: 'Drift', findings: [{ level: 'error', path: 'AGENTS.md', message: 'Drift' }] };
    await fakeApi({ 'onboarding --json': { draft: { express: true, deployment: { ...deployment, phase: 'connected', check } } } });
    const { container } = await mount(<Launch />);
    await wait();
    expect(container.textContent).toContain('AGENTS.md');
    expect(container.textContent).toContain('Réessayer la configuration');
    expect(container.querySelector('#onb-request')).toBeNull();
  });

  it('shows the profile in force, not the one approved at setup, and says when its record names another', async () => {
    await fakeApi(
      {
        'onboarding --json': {
          initialized: true,
          draft: {
            revision: 4,
            answers: {},
            norms: {},
            edits: { added: [], removed: [] },
            express: true,
            step: 'review',
            deployment,
            source: { name: 'team-profile.json', sha256: 'c'.repeat(64) },
          },
          deployed: { profile_sha256: 'b'.repeat(64), record: { profile_sha256: 'd'.repeat(64), current: false, source: null } },
        },
      },
      { '.openguildkit/project.json': JSON.stringify({ name: 'Portail', host: 'opencode' }) },
    );
    const { container } = await mount(<Launch />);
    await wait(50);
    expect(container.textContent).toContain(`Profil en vigueur ${'b'.repeat(12)}`);
    expect(container.textContent).not.toContain(`Profil déployé ${'a'.repeat(12)}`);
    expect(container.textContent).toContain('ne nomme pas le profil en vigueur');
    expect(container.textContent).toContain('l’agent du profil');
    expect(container.textContent).toContain('premier contrôle réussi après 38 s');
    expect(container.querySelector('#onb-request')).toBeNull();
    expect(container.querySelector('a[href="#/intendance"]')?.textContent).toContain('Voir le diagnostic');
    expect(container.querySelector('a[href="#/blueprint/reglages/checks"]')).toBeTruthy();
  });
});

describe('Issue #664: checking a cloned project without a local deployment draft', () => {
  const drift = { passes: false, findings: [{ level: 'error', path: 'AGENTS.md', message: 'Profile drift' }] };
  const pass = { passes: true, findings: [] };
  const task = 'a[href="#/quetes?nouvelle=1"]';

  it.each([
    ['a failed check', drift, 'Profile drift'],
    ['a failed read', fails('Check unavailable'), 'Check unavailable'],
    ['a missing result', null, 'La vérification n’a renvoyé aucun résultat.'],
  ] as const)('retains %s across steps and offers the first task only after a successful retry', async (_, result, detail) => {
    const commands = {
      'onboarding --json': { initialized: true, draft: { deployment: null }, deployed: { profile_sha256: 'a'.repeat(64), record: null } },
      'check --json': pass as unknown,
    };
    const api = await fakeApi(commands, { '.openguildkit/project.json': JSON.stringify({ host: 'other' }) });
    const { container } = await mount(<Launch />);
    await click(button(container, 'Vérifier l’installation'));
    await click(button(container, 'Lancer la vérification'));
    expect(container.textContent).toContain('Tout est en ordre.');
    commands['check --json'] = result;
    await click(button(container, 'Vérifier de nouveau'));
    expect(container.textContent).toContain(detail);
    expect(container.querySelector('.onb-nav button:not(:disabled)')).toBeNull();
    await click(button(container, 'Ta première quête'));
    expect(container.querySelector(task)).toBeNull();
    expect(container.textContent).toContain(detail);
    await click(button(container, 'Partager avec l’équipe'));
    await click(button(container, 'Continuer'));
    expect(container.querySelector(task)).toBeNull();
    await click(button(container, 'Reprendre la vérification'));
    commands['check --json'] = pass;
    await click(button(container, /Lancer la vérification|Vérifier de nouveau/));
    await click(button(container, 'Continuer'));
    await click(button(container, 'Continuer'));
    expect(container.querySelector(task)?.textContent).toBe('Ouvrir ma première tâche');
    expect(container.textContent).not.toContain(detail);
    expect(api.sent('check --json')).toHaveLength(3);
    expect(api.sent('onboarding --verify')).toEqual([]);
  });
});

it('Issue #664: a failed second verification clears the previous success and does not let the user continue', async () => {
  const snapshot = (d: object) => ({ draft: { express: false, deployment: d } });
  const commands = {
    'onboarding --json': snapshot({ ...deployment, phase: 'connected', host_check_passed: true, check: undefined }),
    'onboarding --verify': snapshot(deployment) as unknown,
  };
  await fakeApi(commands);
  const { container } = await mount(<Launch />);
  await click(button(container, 'Lancer la vérification'));
  expect(container.textContent).toContain('Tout est en ordre.');
  commands['onboarding --verify'] = fails('Check unavailable');
  await click(button(container, 'Vérifier de nouveau'));
  expect(container.textContent).toContain('Le contrôle n’a pas abouti');
  expect(container.textContent).not.toContain('Tout est en ordre.');
  expect(container.querySelector('.onb-nav button:not(:disabled)')).toBeNull();
  await click(button(container, 'Ta première quête'));
  expect(container.querySelector('#onb-request')).toBeNull();
  expect(container.textContent).not.toContain('Configuration du projet vérifiée');
  await click(button(container, 'Reprendre la vérification'));
  expect(container.querySelector('h1')?.textContent).toBe('Vérifier l’installation');
});

it('Issue #664: the personalised last step shows the check that just passed', async () => {
  const snapshot = (d: object) => ({ draft: { express: false, deployment: d } });
  await fakeApi({
    'onboarding --json': snapshot({ ...deployment, phase: 'connected', host_check_passed: true, check: undefined }),
    'onboarding --verify': snapshot(deployment),
  });
  const { container } = await mount(<Launch />);
  await click(button(container, 'Lancer la vérification'));
  await click(button(container, 'Continuer'));
  await click(button(container, 'Continuer'));
  expect(container.textContent).toContain('Configuration du projet vérifiée');
  const request = () => field(container, 'Que veux-tu changer en premier ?');
  await type(request(), 'Conserver le brouillon de la première demande');
  await click(button(container, 'Partager avec l’équipe'));
  await click(button(container, 'Continuer'));
  expect(request().value).toBe('Conserver le brouillon de la première demande');
});

describe('Issue #660: recovering an installed host when the CLI is off the PATH', () => {
  const path = { id: 'board', status: 'missing', cause: 'path', title: 'Board', detail: 'Command not found' };
  const connected = {
    ...deployment,
    host: 'codex',
    phase: 'connected',
    written: ['Wrote .codex/config.toml'],
    host_check_passed: false,
    controls: [path],
    check: { passes: false, findings: [], message: 'Command not found' },
  };
  it.each([true, false])('checks again without reinstalling the kit or rewriting the host (express: %s)', async (express) => {
    const snapshot = (d: object) => ({ draft: { express, deployment: d } });
    const api = await fakeApi({
      'onboarding --json': snapshot(connected),
      'onboarding --verify': snapshot({ ...deployment, host: 'codex', host_check_passed: true, controls: [] }),
    });
    const { container } = await mount(<Launch />);
    expect(container.querySelector('.command-line code')?.textContent).toBe('openguildkit --version');
    expect(container.textContent).not.toMatch(/releases\/latest|Installer les réglages/);
    expect(container.querySelector('a[href*="README.md#1-installer-openguildkit"]')?.getAttribute('rel')).toContain('noreferrer');
    if (!express) await click(button(container, 'Passer à la vérification'));
    await click(button(container, express ? 'Vérifier de nouveau' : 'Lancer la vérification'));
    expect(api.sent('onboarding --verify')).toHaveLength(1);
    expect(api.sent('onboarding --connect')).toEqual([]);
    expect(api.sent('host apply')).toEqual([]);
    expect(container.textContent).not.toContain('openguildkit --version');
  });

  /** Issue #660: a same-phase refresh can remove the need to rewrite host settings. */
  it('uses the refreshed PATH-only retry when Express remains connected', async () => {
    const settings = { id: 'approval', title: 'Approval', status: 'missing', detail: 'Missing setting', cause: 'settings' };
    const snapshot = (d: object) => ({ draft: { express: true, deployment: d } });
    let server = snapshot({ ...connected, controls: [path, settings] });
    const api = await fakeApi({
      'onboarding --json': () => server,
      'onboarding --verify': snapshot({ ...deployment, host: 'codex', host_check_passed: true, controls: [] }),
    });
    const { container } = await mount(<Launch />);
    await wait();
    expect(container.textContent).toContain('Réessayer la configuration');
    server = snapshot(connected);
    await act(async () => invalidate('project'));
    await wait();
    await click(button(container, 'Vérifier de nouveau'));
    expect(api.sent('onboarding --verify')).toHaveLength(1);
    expect(api.sent('onboarding --connect')).toEqual([]);
  });

  it('keeps the settings action when another control also needs it', async () => {
    const controls = [path];
    await fakeApi({ 'onboarding --json': () => ({ draft: { express: false, deployment: { ...connected, controls } } }) });
    const { container } = await mount(<Launch />);
    expect(container.textContent).not.toContain('Installer les réglages');
    controls.push({ id: 'approval', title: 'Approval', status: 'missing', detail: 'Missing setting', cause: 'settings' });
    await act(async () => invalidate('project'));
    expect(button(container, /Installer les réglages/).disabled).toBe(false);
    expect(container.textContent).toContain('openguildkit --version');
  });
});
