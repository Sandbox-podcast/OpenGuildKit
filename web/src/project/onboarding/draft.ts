/** Le brouillon appartient au projet et se reprend depuis le navigateur ou un agent. */
import { useCallback, useRef } from 'react';
import { run } from '../api';
import type { Draft, SetupQuestion } from './journey';

/** A control of `host check`, with what it relies on once the host is connected: the host, the CI or a person. */
export interface HostControl {
  id: string;
  title: string;
  status: string;
  detail: string;
  cause?: string;
  relies_on?: 'host' | 'ci' | 'person';
}

/** A finding of `check --json`: its code, its level, its message and the file it concerns. */
export interface CheckFinding {
  code: string | null;
  level: string;
  message: string;
  path?: string | null;
}

export interface Deployment {
  phase: 'applying' | 'installed' | 'connected' | 'verified' | 'ready';
  approval: string;
  profile_sha256: string;
  host?: string;
  written?: string[];
  controls?: HostControl[];
  host_check_passed?: boolean;
  check?: { passes: boolean; message: string | null; findings?: CheckFinding[] };
  probe?: { host: string; host_source?: 'environment' | 'profile'; agent_version?: string; skill: string; passes: boolean };
  seconds_to_first_check?: number;
}

/** A rule, tool or setting the repository already holds, with the file and the keys it comes from. */
export interface Provenance {
  kind: 'instructions' | 'settings' | 'skills' | 'tool' | 'check' | 'host';
  path: string;
  keys: string[];
  id?: string;
}

export interface SharedDraft extends Draft {
  revision: number;
  deployment: Deployment | null;
  source: { name: string; sha256: string } | null;
}

export interface SetupState {
  draft: SharedDraft;
  initialized: boolean;
  questions?: SetupQuestion[];
  existing?: string[];
  provenance?: Provenance[];
  next?: { key: string };
  blocked?: string | null;
}

const fields = ({ answers, norms, edits, express, step }: Draft): Draft => ({ answers, norms, edits, express, step });

export function useDraftWriter(saved: SharedDraft) {
  const revision = useRef(saved.revision);
  const last = useRef(JSON.stringify(fields(saved)));
  const queue = useRef(Promise.resolve());
  const persist = useCallback((draft: Draft) => {
    const body = JSON.stringify(fields(draft));
    const request = queue.current
      .catch(() => undefined)
      .then(async () => {
        if (body === last.current) return;
        const { json } = await run<SetupState>(['onboarding', '--save', '@upload:draft.json', '--json'], {
          'draft.json': JSON.stringify({ ...fields(draft), revision: revision.current }),
        });
        if (!json) throw new Error('Le serveur n’a pas confirmé le brouillon.');
        revision.current = json.draft.revision;
        last.current = body;
      });
    queue.current = request;
    return request;
  }, []);
  return { persist, revision };
}
