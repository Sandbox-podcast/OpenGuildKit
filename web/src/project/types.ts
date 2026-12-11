/** Shapes of the JSON the OpenGuildKit CLI prints. Only the fields the interface reads are typed. */

export type TaskStatus =
  'draft' | 'consulting' | 'reviewed' | 'approved' | 'changes-requested' | 'done' | 'done-with-reservations' | 'abandoned' | 'unreadable';

/** A row of `task list --json`. approval_problem and severity say that the task's approval no longer holds (error) or
 * that a completed task was approved under other rules (note); closed_by names who closed it with reservations.
 * A record the CLI cannot read (a merge conflict) has the status unreadable, its ID and the error as next, nothing else. */
export interface TaskListItem {
  id: string;
  status: TaskStatus;
  created?: string;
  owner?: string | null;
  brief?: string;
  next: string;
  follows?: string;
  approval_problem?: string;
  severity?: 'error' | 'note';
  closed_by?: string;
  /** The tasks it waits for (task new --after), and those not done yet with their status; a task gone is "unknown". */
  after?: string[];
  waiting_for?: { task: string; status: string }[];
}

export interface Evidence {
  source: string;
  ref: string;
  supports: string;
}
export interface Specialist {
  id: string;
  finding: string;
  basis: string;
  evidence_refs: number[];
}
export interface Blocker {
  finding: string;
  owner: string;
  clears_when: string;
  phase?: 'approval' | 'verification';
}
export interface Challenge {
  specialists: Specialist[];
  verdict: string;
  confidence: string;
  alternative: string;
  failure_mode: string;
  verification: string;
  blockers: (Blocker | string)[];
}
export interface BoardReview {
  id: string;
  recommendation: string;
  evidence: Evidence[];
  open_questions: string[];
  challenge?: Challenge;
  reviewer?: string;
}
export interface Review {
  consultation_id: string;
  summary: string;
  boards: BoardReview[];
  execution?: string;
}

export interface Decision {
  outcome: 'approved' | 'changes-requested';
  by: string;
  reason: string;
  at: string;
  base_revision?: string | null;
  seal?: string;
  signature?: { signer: string };
}
/** cannot_run: a person declared at a terminal that this check command cannot run here (task verify --cannot-run). */
export interface CheckResult {
  check: string;
  status: 'passed' | 'failed' | 'skipped' | 'not-applicable';
  evidence?: string;
  reason?: string;
  owner?: string;
  exit_code?: number | null;
  seconds?: number;
  message?: string;
  cannot_run?: boolean;
}
/** What a completion left open, grouped (result.closing), and what the task was not asked, with the reason. */
export interface Closing {
  open_points: { group: string; points: string[] }[];
  not_concerned: { pack?: string; check?: string; reason: string; checks: number }[];
  by?: string;
  verification?: string;
}
/** Named evidence that must be supplied and is not yet (result.waiting_for). */
export interface WaitingEvidence {
  check: string;
  title: string;
  owner: string;
  why: string;
}
export interface TaskResult {
  revision?: string;
  pull_request?: string;
  criteria: { criterion: string; status: 'met' | 'not-met'; evidence: string; verified_by?: string }[];
  checks: CheckResult[];
  waiting_for?: WaitingEvidence[];
  warnings?: string[];
  closing?: Closing;
}
export interface Answers {
  kind?: string;
  surface?: string | string[];
  data?: string;
  research?: string;
  concerns?: string | string[];
  context?: string;
  outcome?: string;
  affected?: string;
  options?: string;
}

export interface Consultation {
  id: string;
  boards: string[];
  routing: Record<string, string[]>;
  adjustments?: { action: string; board: string; reason: string }[];
  delegations?: Record<string, string>;
  /** Boards the brief mentions as excluded ("no payments"), with the passages, not consulted. */
  excluded?: Record<string, string[]>;
  scope: { open_points?: string[]; packs?: { id: string; title?: string }[]; checks?: string[]; research?: string; market?: unknown };
  markdown: string;
}

export interface TaskRecord {
  id: string;
  brief: string;
  created_at: string;
  status: TaskStatus;
  /** Earlier rounds, archived by a new consultation after a request for changes, each with the brief it had. */
  rounds: { brief?: string; answers?: Answers; consultation?: Consultation; review?: Review; decision?: Decision; archived_at?: string }[];
  answers?: Answers;
  follows?: { task: string; brief: string; status: string; decision?: Decision };
  /** The tasks this one waits for (task new --after). */
  after?: string[];
  consultation?: Consultation;
  review?: Review;
  decision?: Decision;
  result?: TaskResult;
  completed_at?: string;
  deliverables?: { deliverable: string; path: string; tool?: string; created_at: string }[];
  authorizations?: { action: string; target: string; decision: 'allow' | 'deny'; by: string; reason: string; at: string }[];
  passes?: Record<string, unknown>;
  /** task abandon (#618): who ended the task before any approval, why, when, and the status it left. */
  abandoned?: { by: string; reason: string; at: string; from: string };
}

/** A question of `init --questions` or `task questions`. help: one line in plain words; unsure: what a "don't know"
 * answer applies; required: the CLI asks it until answered; norms: the norms a setup proposes, each with its condition. */
export interface Question {
  id: string;
  prompt: string;
  type?: string;
  choices?: { id: string; label: string }[];
  default?: unknown;
  help?: string;
  unsure?: string;
  required?: boolean;
  norms?: { id: string; title: string; prompt: string }[];
}
/** `task questions`, with or without answers: the questions, the follow-ups still to ask with their prompt, the open points. */
export interface QuestionSet {
  questions: Question[];
  follow_ups: (Question | { id: string; prompt: string })[];
  open_points: string[];
}
/** `task route --json`: the boards selected with their reasons; those the brief mentions as excluded, with the
 * passages; the enabled boards left out; and, among them, those the team expects (declared roles, a listed board). */
export interface Route {
  routing: Record<string, string[]>;
  adjustments: { action: string; board: string; reason: string }[];
  delegations: Record<string, string>;
  patterns: { id: string; reason: string }[];
  excluded: Record<string, string[]>;
  not_selected: string[];
  expected_not_selected: Record<string, string>;
}
export interface PassProgress {
  board: string;
  status: 'done' | 'failed' | 'started' | 'missing';
  mode?: string;
  attempts?: number;
  started_at?: string;
  environment_problems?: string[];
  error?: string;
  in?: string;
}
/** phase verification: a condition of approval, cleared by a person after implementation and before completion. */
export interface BlockerItem {
  id: string;
  board: string;
  finding: string;
  owner?: string;
  clears_when?: string;
  phase?: 'approval' | 'verification';
  resolution: null | { kind: string; by: string; evidence?: string; supports?: string; reason?: string; scope?: string; until?: string };
}
/** A check of `task checks --json`. concerned false: not asked of this task, for the reason given. A named evidence
 * (kind evidence) is a document its owner provides (owner_role); must_supply says why it cannot be declared not applicable. */
export interface ExpectedCheck {
  id: string;
  kind: 'command' | 'rule' | 'machine' | 'evidence' | 'scenario';
  command?: string;
  pack?: string;
  rule?: string;
  instruction?: string;
  verification?: string;
  title?: string;
  owner_role?: string;
  must_supply?: string | null;
  mandatory: boolean;
  concerned?: boolean;
  selected?: boolean;
  reason?: string;
  result: CheckResult | null;
}
/** `task deliberate`: each objection with the words where the two boards' domains meet, the rules of the answers,
 * and a template with one response per board and side; a response answers a list of objections. */
export interface Deliberation {
  objections: { id: string; from: string; to: string; point: string; meets?: string[]; from_position: string; to_position: string }[];
  rules: { positions: Record<string, string>; resolution: string } & Record<string, unknown>;
  template: {
    consultation_id: string;
    responses: { objections: string[]; board: string; position: string; response: string; evidence_refs: number[] }[];
    decision_needed: string;
  };
  example?: unknown;
}

export interface Profile {
  schema_version?: number;
  name: string;
  sector?: string;
  stack?: string[];
  components?: { id?: string; path: string; stack?: string[] }[];
  roles?: string[];
  patterns?: (string | { id: string; components?: string[] })[];
  packs?: string[];
  boards?: string[];
  required_boards?: string[];
  required_rules?: string[];
  research?: 'local-only' | 'public-sources';
  host?: string;
  guard?: 'off' | 'observe' | 'enforce';
  waivers?: { allowed_by: string[]; max_days: number };
  approval?: { mode: 'local' | 'signed'; allowed_signers?: string; approvers?: string[] };
  tools?: string[];
  conventions?: string[];
  checks?: string[];
  /** Patterns or regulations a person declined with `profile decline`: not active and not proposed again. */
  declined?: (string | { id: string; by: string; on: string; reason: string })[];
  /** Every change made with the `profile` commands: what, by whom, when and why. */
  changes?: { change: string; by: string; on: string; reason: string }[];
  personal_data?: boolean;
  people_decisions?: boolean;
  /** `profile set separate-requester on`: task new names its requester, who cannot approve it. */
  separate_requester?: boolean;
  /** `profile set freeze on`: who froze the project, when and why. */
  frozen?: { by: string; on: string; reason: string };
  light_paths?: string[];
  restricted_paths?: { paths: string[]; class?: string; boards?: string[] }[];
  ask_every_rule?: boolean;
}

export interface Rule {
  id: string;
  instruction: string;
  verification: string;
}
export interface Pack {
  id: string;
  title: string;
  version: string;
  description: string;
  sources: { title: string; url: string }[];
  rules: Rule[];
  requires?: string[];
  applies_to?: unknown;
}
export interface Lens {
  id: string;
  title: string;
  focus: string;
}
export interface Brain {
  id: string;
  title: string;
  description: string;
  expertises: string[];
  triggers: string[];
  questions: string[];
  sources: { title: string; url: string }[];
  review?: { specialists: Lens[]; evidence: string[]; challenge: string[]; decision_criteria: string[] };
  knowledge?: { methods?: { id: string; title: string }[]; references?: { id: string; title: string }[] } & Record<string, unknown>;
}
export interface Sector {
  id: string;
  title: string;
  description: string;
  context: string[];
  sources: { title: string; url: string }[];
}
export interface Catalog {
  packs: Record<string, Pack>;
  boards: Record<string, Brain>;
  sectors: Record<string, Sector>;
}
export interface PlanPack {
  id: string;
  title: string;
  version: string;
  provenance: string[];
  scope: unknown;
  rules: string[];
}
/** rule_warning: set when many rules are in force, with the command to decline a pattern; declined: what a person declined. */
export interface RulePlan {
  packs: PlanPack[];
  excluded: unknown[];
  conflicts: unknown[];
  conventions: string[];
  checks: string[];
  rule_count?: number;
  rule_warning?: string | null;
  declined?: { id: string; by?: string; on?: string; reason?: string }[];
}

export interface Reference {
  id: string;
  aliases?: string[];
  title: string;
  category: string;
  kind: string;
  brains?: string[];
  summary: string;
  applies_when: string;
  sources: { url: string; title: string }[];
  status: string;
  family: string;
  family_title: string;
}
export interface Pattern {
  id: string;
  title: string;
  description: string;
  sources: { title: string; url: string }[];
  roles: string[];
  packs: string[];
  match?: unknown;
  matched_stack?: string[];
}
export interface Recommendation {
  matched: Pattern[];
  suggested: Pattern[];
  excluded: Pattern[];
  recommended_packs: string[];
  review: { id: string; reasons: string[] }[];
}

export interface Alert {
  id: string;
  ecosystem: string;
  package: string;
  version: string;
  advisory: string;
  aliases: string[];
  severity: string;
  summary: string;
  fix?: string;
  url?: string;
  status: 'open' | 'confirmed' | 'dismissed' | 'resolved';
  scanners: string[];
  tasks: string[];
  first_seen: string;
  last_seen: string;
  by?: string;
  reason?: string;
  decided_at?: string;
  accepted?: { by: string; reason: string; at: string };
}
export interface AlertRegister {
  summary: {
    total: number;
    by_status: Record<string, number>;
    by_severity: Record<string, number>;
    imports: { tool: string; file: string; sha256: string; at?: string }[];
  };
  alerts: Alert[];
}
/** space: the Documentalist space the share opens; a share covers the whole space, not only the page named. */
export interface Share {
  id: string;
  deliverable: string;
  recipients: string[];
  until: string;
  portal: string;
  space?: string;
  also_in_space?: string[];
  by: string;
  created_at: string;
  revoked_at: string | null;
  state: 'active' | 'expired' | 'revoked' | string;
}
export interface HostControl {
  id: string;
  title: string;
  status: 'enforced' | 'instruction' | 'missing' | string;
  detail: string;
}
/** stale_tasks: the open tasks consulted under other rules than the new ones, each with what to do (update names
 * them before --apply). */
export interface StaleTask {
  id: string;
  status: string;
  step: string;
}
export interface Update {
  changes: { collection?: string; id?: string; status?: string; fields?: string[]; rules?: unknown }[];
  conflicts: unknown[];
  applied: boolean;
  stale_tasks: StaleTask[];
  note?: string;
  catalog_date?: string;
}
export interface Guard {
  mode: string;
  covered_by: string[];
}
export interface Tool {
  id: string;
  title: string;
  vendor: string;
  summary: string;
  homepage: string;
  brains: string[];
  servers: { name?: string; id?: string; kind?: string; maintainer?: string; transport?: string }[];
  api?: { kind: string; docs: string };
  notes?: string;
  category: string;
  mock: boolean;
}
/** `tools call ID --json`: the tools of a mock, each with its arguments and an example that works. */
export interface MockListing {
  tool: string;
  instructions: string;
  generic: boolean;
  tools: { name: string; read_only: boolean; description: string; arguments: string; example: Record<string, unknown> }[];
}

/**
 * A server of `tools instructions --json`, with the sections of its instructions file (#572). `changed`: the file of a
 * live server is no longer the one a person accepted at a terminal (#589).
 */
export interface McpServer {
  key: string;
  connection: 'live' | 'mock' | 'by-hand' | 'none';
  required: boolean;
  usable: boolean;
  hosts: string[];
  covers: string[];
  files: string[];
  path: string | null;
  state: 'ready' | 'changed' | 'incomplete' | 'missing';
  problems: string[];
  purpose: string;
  allowed: string[];
  forbidden: string[];
  /** Exact names of the server's tools that host apply makes the host refuse (#588). */
  forbidden_tools: string[];
  ask_first: string[];
  notes: string;
  /** With one server: for each host, the forbidden tools it refuses and those that stay instructions. */
  host_rules?: McpHostRule[];
}
export interface McpHostRule {
  host: string;
  refused: string[];
  not_refused: string[];
  next: string;
}
export interface McpVault {
  folder: string;
  servers: McpServer[];
}

/** market archive (#618): who archived a dossier or one of its entries, why and on which day; it stays in the file. */
export interface Archived {
  by: string;
  reason: string;
  date: string;
}
export interface Dossier {
  id: string;
  title: string;
  market: string;
  audience: string;
  feature: string;
  competitors: { id: string; name: string; kind: 'direct' | 'substitute'; segment?: string; url?: string; archived?: Archived }[];
  observations: {
    id: string;
    competitor: string;
    claim: string;
    feature?: string;
    source: { ref: string; date: string };
    archived?: Archived;
  }[];
  unknowns: string[];
  archived?: Archived;
  watch?: {
    every_days: number;
    paused: boolean;
    sources: { competitor: string; url: string; kind: string; last_checked?: string }[];
    changes: { competitor: string; what: string; date: string; source: string; verified_by: string }[];
  };
}
export interface MarketDue {
  dossiers: { dossier: string; due: { competitor: string; url: string; kind: string; dossier: string }[]; paused: boolean }[];
  due: { competitor: string; url: string; kind: string; dossier: string }[];
  /** The archived dossiers, out of the watch and of the list of dossiers (#618). */
  archived?: string[];
}

/** One proposal of `.openguildkit/storybook/proposals.json`: a component, a variant or a token, and its decision. */
export type ProposalStatus = 'proposed' | 'validated' | 'rejected';
export interface ProposalItem {
  key: string;
  name: string;
  status: ProposalStatus;
  kind?: string;
  confidence?: string;
  basis?: string;
  observed?: boolean;
  file?: string;
  line?: number;
  component?: string;
  props?: Record<string, unknown>;
  value?: string;
  occurrences?: number;
  usages?: number;
  origins?: string[];
}
export interface StorybookProposals {
  components: ProposalItem[];
  variants: ProposalItem[];
  tokens: ProposalItem[];
  [key: string]: unknown;
}
