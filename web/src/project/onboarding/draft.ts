/** Le brouillon appartient au projet et se reprend depuis le navigateur ou un agent. */
import { useCallback, useRef, useState } from 'react';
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

/** .openguildkit/onboarding-profile.json: the profile it names, the team profile it came from, the first check. */
export interface ProfileRecord {
  profile_sha256: string;
  current?: boolean;
  source: { name: string; sha256: string } | null;
  first_check?: { seconds: number; host: string; at: string; openguildkit: string };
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
  /** The chapters a personalised setup can choose, before the path is chosen (`onboarding --json`). */
  topics?: { id: string; questions: string[]; help: string }[];
  /** The profile in force and the onboarding record, which follows every profile change. */
  deployed?: { profile_sha256: string; record: ProfileRecord | null };
}

const fields = ({ answers, norms, edits, express, topics, step }: Draft): Draft => ({ answers, norms, edits, express, topics, step });

export function useDraftWriter(saved: SharedDraft) {
  // Only an acknowledged reset removes the imported profile from the shared draft.
  const [source, setSource] = useState(saved.source?.name);
  const revision = useRef(saved.revision);
  const last = useRef<string | null>(JSON.stringify(fields(saved)));
  const queue = useRef(Promise.resolve());
  const persist = useCallback((draft: Draft) => {
    const body = JSON.stringify(fields(draft));
    const request = queue.current
      .catch(() => undefined)
      .then(async () => {
        if (body === last.current) return;
        // Après un conflit ou une réponse perdue, seule une nouvelle confirmation permet de dédupliquer.
        last.current = null;
        const { json } = await run<SetupState>(['onboarding', '--save', '@upload:draft.json', '--json'], {
          'draft.json': JSON.stringify({ ...fields(draft), revision: revision.current }),
        });
        if (!json) throw new Error('Le serveur n’a pas confirmé le brouillon.');
        revision.current = json.draft.revision;
        setSource(json.draft.source?.name);
        last.current = body;
      });
    queue.current = request;
    return request;
  }, []);
  return { persist, revision, source };
}
