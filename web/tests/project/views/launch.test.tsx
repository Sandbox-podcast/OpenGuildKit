// @vitest-environment happy-dom
import { afterEach, describe, expect, it } from 'vitest';
import { Launch } from '@/project/onboarding/Launch';
import { button, cleanup, click, fakeApi, mount, wait } from './harness';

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
    await click(button(container, 'Essayer avec le README'));
    expect(container.querySelector('.onb-message')?.textContent).toContain('lance openguildkit check');
    expect(container.querySelector('a[href="#/blueprint/reglages/checks"]')).toBeTruthy();
  });
});
