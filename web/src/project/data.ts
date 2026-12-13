/** Project data every place reads, loaded in one batch and kept in the shared cache. */
import { useCallback } from 'react';
import { batch, cliError, readJson, type CliResult } from './api';
import { peek, useCli, useQuery, type Query } from './query';
import type { AlertRegister, Brain, Guard, HostControl, MarketDue, Profile, Share, StaleTask, TaskListItem, Update } from './types';
import type { PlaceKey } from '@/shared/pixel/buildings';
import type { ProfileRecord } from './onboarding/draft';
import { brainName, isBlocked, needsReconsult, shareState } from './labels';

export const ARGV = {
  tasks: ['task', 'list', '--json'],
  check: ['check'],
  alerts: ['alerts', 'list', '--json'],
  shares: ['docs', 'share', 'list', '--json'],
  due: ['market', 'due', '--all', '--json'],
  update: ['update', '--json'],
  host: ['host', 'check', '--json'],
  guard: ['guard', '--json'],
  brains: ['brains', '--json'],
} as const satisfies Record<string, string[]>;

/** One part of the overview batch: its JSON, or the command's failure. */
function useOverviewPart<T>(name: OverviewPart): Query<T> {
  const overview = useOverview();
  const r = overview.data?.[name];
  // host check exits 1 with a usable list when a control is missing.
  const diagnostic = name === 'host' && r?.code === 1 && Array.isArray(r.json);
  const failed = r && !diagnostic && (r.code !== 0 || r.json == null);
  return {
    data: r && !failed ? (r.json as T) : undefined,
    error: failed ? cliError(r) : overview.error,
    loading: overview.data === undefined && !overview.error,
    reload: overview.reload,
  };
}

export const useTasks = () => useOverviewPart<TaskListItem[]>('tasks');
export const useAlerts = () => useOverviewPart<AlertRegister>('alerts');
export const useShares = () => useOverviewPart<Share[]>('shares');
export const useMarketDue = () => useOverviewPart<MarketDue>('due');
export const useUpdate = () => useOverviewPart<Update>('update');
export const useHost = () => useOverviewPart<HostControl[]>('host');
/** The brains only change with the catalog: kept out of the overview, which reloads after each action. */
export const useBrains = () => useCli<Record<string, Brain>>([...ARGV.brains]);
/**
 * Titles and descriptions only: the lenses, triggers, sources and questions of each brain are 97 % of its 146 KB, and
 * only the Guilde and the reviews show them. `enabled` false loads nothing, for a search that is closed.
 */
export const BRAIN_TITLES_OMIT = ['review', 'triggers', 'sources', 'questions', 'expertises'];
export const useBrainTitles = (enabled = true) =>
  useCli<Record<string, Pick<Brain, 'id' | 'title' | 'description'>>>(enabled ? [...ARGV.brains] : null, { omit: BRAIN_TITLES_OMIT });
export const useGuard = () => useCli<Guard>([...ARGV.guard]);
/** `check` answers through its exit code: the full result, success or not. */
export function useCheck(): Query<CliResult> {
  const overview = useOverview();
  return {
    data: overview.data?.check,
    error: overview.error,
    loading: overview.data === undefined && !overview.error,
    reload: overview.reload,
  };
}

/** The onboarding record: the profile in force, the team profile it came from and the first check (#622). */
export function useProfileRecord() {
  return useQuery<ProfileRecord | null>(
    'file:onboarding-profile',
    useCallback(async () => {
      try {
        return await readJson<ProfileRecord>('.openguildkit/onboarding-profile.json');
      } catch {
        return null;
      }
    }, []),
  );
}

export function useProfile() {
  return useQuery<Profile | null>(
    'file:profile',
    useCallback(async () => {
      const profile = await readJson<Profile>('.openguildkit/project.json').catch((error: unknown) => {
        if (peek('file:profile')?.data) throw error;
        return null;
      });
      if (!profile && peek('file:profile')?.data) throw new Error('Impossible de relire le profil du projet.');
      return profile;
    }, []),
  );
}

/** The French name of a brain, or the catalog's title for a brain the page does not know. */
export const boardTitle = (brains: Record<string, { title: string }> | undefined, id: string) => brainName(id, brains?.[id]?.title);

const OVERVIEW = ['tasks', 'check', 'alerts', 'shares', 'due', 'update', 'host'] as const;
type OverviewPart = (typeof OVERVIEW)[number];

/**
 * One request for what the shell and most places read: after an action, it is the only one to reload them.
 * Failures stay per command (an empty project has no market dossier).
 */
export function useOverview() {
  return useQuery<Record<string, CliResult>>(
    'overview',
    useCallback(() => batch(Object.fromEntries(OVERVIEW.map((name) => [name, [...ARGV[name]]]))), []),
  );
}

type Count = { n: number; tone: 'danger' | 'warning' | 'info'; label: string };
const count = (n: number, tone: Count['tone'], one: string, many = one): Count | null =>
  n > 0 ? { n, tone, label: n === 1 ? one : many } : null;

export interface ProjectSignals {
  /** A failed overview command must not pass for an empty list or a completed first step. */
  incomplete?: 'check' | 'host' | 'tasks';
  tasks: TaskListItem[];
  /** check fails because AGENTS.md, the host settings or the catalog lock drifted from the profile: sync fixes it. */
  instructionsDrift: boolean;
  /** check fails because openguildkit is not on this workstation's PATH, so the hooks cannot run it: neither sync nor
   * host apply fixes that, only installing it with pipx or uv, or activating its environment. */
  offPath: boolean;
  /** Approved tasks whose approval no longer holds: check fails for them, and only a new consultation fixes it. */
  reconsult: TaskListItem[];
  /** Task records the CLI cannot read, such as a file left with merge conflict markers. */
  unreadable: TaskListItem[];
  alertsOpen: number;
  sharesExpired: number;
  marketDue: number;
  updates: number;
  staleTasks: StaleTask[];
  hostMissing: number;
  blocked: TaskListItem[];
  awaitingDecision: TaskListItem[];
  toBuild: TaskListItem[];
}

export function signalsOf(overview: Record<string, CliResult> | undefined): ProjectSignals {
  const json = <T>(key: string, fallback: T): T =>
    overview?.[key]?.code === 0 && overview[key].json != null ? (overview[key].json as T) : fallback;
  const taskList = overview?.tasks;
  const hasTasks =
    taskList?.code === 0 &&
    Array.isArray(taskList.json) &&
    taskList.json.every((t) => typeof t?.id === 'string' && typeof t.status === 'string' && typeof t.next === 'string');
  const tasks = hasTasks ? (taskList.json as TaskListItem[]) : [];
  // host check exits 1 with a readable list when a control is missing.
  const host = overview?.host;
  const controls =
    (host?.code === 0 || host?.code === 1) && Array.isArray(host.json) && host.json.every((c) => typeof c?.status === 'string')
      ? (host.json as Pick<HostControl, 'status'>[])
      : null;
  const hostMissing = controls?.filter((c) => c.status === 'missing').length ?? 0;
  const hasHost = controls && (host?.code === 0 || hostMissing > 0);
  const alerts = json<AlertRegister | null>('alerts', null);
  const update = json<Update | null>('update', null);
  const result = overview?.check;
  const check =
    (result?.code === 0 || result?.code === 1) && typeof result.stdout === 'string' && typeof result.stderr === 'string' ? result : null;
  return {
    incomplete: !check ? 'check' : !hasHost ? 'host' : !hasTasks ? 'tasks' : undefined,
    tasks,
    instructionsDrift: !!check && check.code !== 0 && !onlyTasksFail(check) && !offPath(check),
    offPath: !!check && check.code !== 0 && offPath(check),
    reconsult: tasks.filter(needsReconsult),
    unreadable: tasks.filter((t) => t.status === 'unreadable'),
    // A confirmed alert linked to a fix task waits for that task, not for a person's review (#618).
    alertsOpen:
      (alerts?.summary.by_status.open ?? 0) +
      (alerts?.summary.by_status.confirmed ?? 0) -
      (alerts?.alerts ?? []).filter((a) => a.status === 'confirmed' && a.tasks?.length).length,
    sharesExpired: json<Share[]>('shares', []).filter((s) => shareState(s.state) === 'expired').length,
    marketDue: json<MarketDue | null>('due', null)?.due.length ?? 0,
    updates: update?.changes.length ?? 0,
    staleTasks: update?.stale_tasks ?? [],
    hostMissing,
    blocked: tasks.filter((t) => isBlocked(t.next)),
    awaitingDecision: tasks.filter((t) => t.status === 'reviewed' && !isBlocked(t.next)),
    toBuild: tasks.filter((t) => t.status === 'approved' && !needsReconsult(t)),
  };
}

/** check found the instructions in line with the profile and fails only for tasks (approvals, unreadable records). */
export const onlyTasksFail = (check: CliResult) => /instructions match the project profile/i.test(`${check.stdout}\n${check.stderr}`);
/** check fails because the command the hooks call is not on this workstation's PATH (a CLI started from an inactive
 * virtual environment): installing it fixes that, synchronizing does not. */
export const offPath = (check: CliResult) => /not on this workstation's PATH/i.test(`${check.stdout}\n${check.stderr}`);
/** Whether synchronizing can fix what check reports. */
export const syncFixes = (check: CliResult | undefined) => !check || check.code === 0 || (!onlyTasksFail(check) && !offPath(check));

export function placeCounts(s: ProjectSignals): Partial<Record<PlaceKey, Count | null>> {
  const consulting = s.tasks.filter((t) => t.status === 'consulting' || t.status === 'changes-requested').length;
  const stuck = s.blocked.length + s.reconsult.length + s.unreadable.length;
  return {
    blueprint: s.offPath
      ? count(1, 'danger', 'commande absente du PATH')
      : count(s.instructionsDrift ? 1 : 0, 'danger', 'instructions à synchroniser'),
    conseil: count(consulting + s.awaitingDecision.length, 'info', 'à arbitrer'),
    quetes:
      stuck === s.blocked.length ? count(stuck, 'danger', 'bloquée', 'bloquées') : count(stuck, 'danger', 'à reprendre par une personne'),
    forge: count(s.toBuild.length, 'info', 'tâche à réaliser', 'tâches à réaliser'),
    tour: count(s.alertsOpen, 'danger', 'alerte à revoir', 'alertes à revoir'),
    observatoire: count(s.marketDue, 'info', 'source à relire', 'sources à relire'),
    documentation: count(s.sharesExpired, 'danger', 'partage expiré', 'partages expirés'),
    intendance: count(s.updates + s.hostMissing, 'warning', 'réglage à revoir', 'réglages à revoir'),
  };
}

export function profileContent(value: unknown): string | undefined {
  const profile = typeof value === 'string' ? (JSON.parse(value || '{}') as unknown) : value;
  if (!profile || typeof profile !== 'object' || Array.isArray(profile)) return JSON.stringify(profile);
  const entries = Object.entries(profile).filter(([key]) => key !== 'changes');
  return JSON.stringify(Object.fromEntries(entries.sort(([a], [b]) => a.localeCompare(b))));
}
