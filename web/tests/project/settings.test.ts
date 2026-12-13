import { describe, expect, it } from 'vitest';
import { applyChoice, settingRows, weakens, type OrgPolicy, type SettingState } from '@/project/settings';
import type { Profile } from '@/project/types';

const policy = (minimum: OrgPolicy['minimum'], frozen: OrgPolicy['frozen'] = null): OrgPolicy => ({
  commit: 'a'.repeat(40),
  minimum,
  packs: [],
  frozen,
});
const states = (profile: Profile, org: OrgPolicy | null = null) =>
  Object.fromEntries(settingRows(profile, org).map((r) => [r.id, r.state])) as Record<string, SettingState>;

describe('the settings of a repository (#665)', () => {
  /** Issue #665: every state the wireframes of docs/settings-access.md show comes from the profile or the policy. */
  it('reads each state from the profile', () => {
    const profile: Profile = {
      name: 'Portail',
      guard: 'enforce',
      host: 'codex',
      research: 'local-only',
      personal_data: false,
      separate_requester: true,
      checks: [],
    };
    expect(states(profile)).toMatchObject({
      guard: 'custom', // enforce is above the setup's default, observe
      research: 'default',
      host: 'custom',
      checks: 'todo',
      separate_requester: 'active',
      people_decisions: 'irrelevant', // asked only with personal data
      waivers: 'default',
    });
    expect(states({ name: 'P' })).toMatchObject({ guard: 'disabled', host: 'todo' }); // the setup left the host for later
    expect(states({ name: 'P', guard: 'observe', host: 'other' }).guard).toBe('action'); // no hook can warn
  });

  /** Issue #660: the setup plan reports no edit hook for OpenCode, but Settings showed the usual local control. */
  it('distinguishes a selected guard from a local edit hook on all five setup hosts', () => {
    for (const host of ['claude-code', 'codex', 'gemini-cli', 'opencode', 'other']) {
      const noHook = host === 'opencode' || host === 'other';
      for (const guard of ['observe', 'enforce', 'off'] as const) {
        const row = settingRows({ name: 'P', host, guard }, null).find((r) => r.id === 'guard')!;
        expect(row.state, host + ':' + guard).toBe(
          guard === 'off' ? 'disabled' : noHook ? 'action' : guard === 'observe' ? 'default' : 'custom',
        );
        if (noHook && guard !== 'off') {
          expect(row.note).toContain('CI');
          expect(row.effects).toContain('hook');
        }
      }
    }
  });

  it('only describes local effects for an enabled guard on a supported host', () => {
    for (const host of ['claude-code', 'codex', 'gemini-cli', 'opencode', 'other', 'unknown', undefined]) {
      for (const guard of ['off', 'observe', 'enforce'] as const) {
        const rows = settingRows({ name: 'P', host, guard }, null);
        const noHook = guard === 'off' || !['claude-code', 'codex', 'gemini-cli'].includes(host ?? '');
        for (const id of ['restricted_paths', 'frozen']) {
          const effects = rows.find((row) => row.id === id)!.effects;
          expect(effects.includes('Sans hook actif'), String(host) + ':' + guard + ':' + id).toBe(noHook);
          expect(effects.includes('host apply')).toBe(id === 'restricted_paths' && host === 'claude-code');
        }
      }
    }
  });

  it('keeps the organization decision and its allowed choices on a host without edit hooks', () => {
    const org = policy({ guard: 'enforce' });
    const guard = (mode: 'observe' | 'enforce') =>
      settingRows({ name: 'P', host: 'opencode', guard: mode }, org).find((r) => r.id === 'guard')!;
    const locked = guard('enforce');
    expect(locked.state).toBe('imposed');
    expect(locked.note).toContain('CI');
    expect(locked.choices).toBeUndefined();
    expect(locked.restore).toBeUndefined();
    const under = guard('observe');
    expect(under.note).toContain('minimum');
    expect(under.effects).toContain('hook');
    expect(under.choices?.map((c) => c.value)).toEqual(['enforce']);
  });

  /** Issue #665: an organization minimum is shown as a constraint; under it, the row asks for an action. */
  it('marks what the organization imposes, and what falls under it', () => {
    const minimum = policy({ guard: 'enforce', separate_requester: true });
    const met = settingRows({ name: 'P', guard: 'enforce', host: 'codex', separate_requester: true }, minimum);
    const guard = met.find((r) => r.id === 'guard')!;
    expect(guard.state).toBe('imposed');
    expect(guard.constraint).toContain('Défini par ton organisation');
    expect(guard.restore).toBeUndefined();
    expect(guard.choices).toBeUndefined();
    const under = settingRows({ name: 'P', guard: 'observe', host: 'codex' }, minimum);
    expect(under.find((r) => r.id === 'guard')).toMatchObject({ state: 'action', choices: [{ value: 'enforce' }] });
    expect(under.find((r) => r.id === 'separate_requester')).toMatchObject({ state: 'action', choices: [{ value: 'on' }] });
  });

  /** Issue #665: the origin is the last change of the profile history that names the setting. */
  it('names who changed a setting and why', () => {
    const row = settingRows(
      {
        name: 'P',
        guard: 'enforce',
        changes: [
          { change: 'set guard observe', by: 'AB', on: '2026-11-01', reason: 'Start' },
          { change: 'set guard enforce', by: 'CM', on: '2026-12-02', reason: 'Team ready' },
          { change: 'add check npm test', by: 'ZZ', on: '2026-12-03', reason: 'Other' },
        ],
      },
      null,
    ).find((r) => r.id === 'guard')!;
    expect(row.origin).toBe('Modifié par CM le 2026-12-02');
    expect(row.history?.reason).toBe('Team ready');
  });

  /** Issue #665: a lower guard and public research go to the terminal; a higher guard does not. */
  it('knows which choices weaken a protection', () => {
    expect(weakens('guard', 'enforce', 'observe')).toBe(true);
    expect(weakens('guard', 'observe', 'enforce')).toBe(false);
    expect(weakens('research', 'local-only', 'public-sources')).toBe(true);
    expect(weakens('research', 'public-sources', 'local-only')).toBe(false);
    expect(applyChoice({ name: 'P', guard: 'off' }, 'guard', 'observe').guard).toBe('observe');
    expect(applyChoice({ name: 'P', separate_requester: true }, 'separate_requester', 'off').separate_requester).toBeUndefined();
  });
});
