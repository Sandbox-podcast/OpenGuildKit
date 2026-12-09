/** Le brouillon appartient au projet et se reprend depuis le navigateur ou un agent. */
import { useCallback, useRef } from 'react';
import { run } from '../api';
import type { Draft, SetupQuestion } from './journey';

export interface Deployment {
  phase: 'applying' | 'installed' | 'connected' | 'verified' | 'ready';
  approval: string;
  profile_sha256: string;
  host?: string;
  written?: string[];
  controls?: { id: string; title: string; status: string; detail: string; cause?: string }[];
  host_check_passed?: boolean;
  check?: { passes: boolean; message: string | null };
  probe?: { host: string; skill: string; passes: boolean };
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
  next?: { key: string };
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
