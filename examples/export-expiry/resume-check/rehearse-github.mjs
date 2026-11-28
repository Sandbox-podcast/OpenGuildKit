#!/usr/bin/env node
// Replays the coordinator resume checks of issue #261 on real private GitHub repositories, with the real `gh`,
// the recheck workflow shipped in the archive and GitHub-hosted runners. rehearse.mjs does the same against a local stand-in.
// Usage: node rehearse-github.mjs --archive openguildkit-X.Y.Z.tgz --owner OWNER --prefix NAME --work DIR --phase setup|s1|s2
// `setup` creates OWNER/NAME-portal (scenario 1) and OWNER/NAME-service (scenario 2), private, and refuses existing ones.
// Each repository holds its own rule on a `policies` branch, so the workflow reads it with its own token: a private
// policy repository would need a deploy key or a token, which this script does not create. It never deletes anything.
// The archive name must be openguildkit-X.Y.Z.tgz, as the workflow requires. `gh` needs the repo and workflow scopes.
// It appends to DIR/timeline.jsonl and DIR/gh-calls.jsonl (the coordinator's gh calls, never a credential).
import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { appendFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, join, resolve } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import { parseArgs } from 'node:util';

const { values } = parseArgs({ options: { archive: { type: 'string' }, owner: { type: 'string' }, prefix: { type: 'string' },
  work: { type: 'string' }, phase: { type: 'string' } } });
if (!values.archive || !values.owner || !values.prefix || !values.work || !['setup', 's1', 's2'].includes(values.phase)) {
  throw new Error('Usage: rehearse-github.mjs --archive FILE.tgz --owner OWNER --prefix NAME --work DIR --phase setup|s1|s2');
}
const archive = resolve(values.archive);
const work = resolve(values.work);
mkdirSync(work, { recursive: true });
const asset = basename(archive);
const digest = createHash('sha256').update(readFileSync(archive)).digest('hex');
const realGh = execFileSync('sh', ['-c', 'command -v gh'], { encoding: 'utf8' }).trim();
const kit = join(work, 'kit');
if (!existsSync(kit)) {
  mkdirSync(kit);
  execFileSync('tar', ['-xzf', archive, '-C', kit]);
}
const cli = join(kit, 'package', 'bin', 'openguildkit.mjs');
const version = execFileSync(process.execPath, [cli, '--version'], { encoding: 'utf8' }).trim();
assert.equal(asset, `openguildkit-${version}.tgz`, 'The workflow downloads openguildkit-X.Y.Z.tgz from release vX.Y.Z.');
const template = readFileSync(join(kit, 'package', 'pilot', 'recheck-workflow.yml'), 'utf8');

const note = (scenario, event, details = {}) => {
  const entry = { at: new Date().toISOString(), scenario, event, ...details };
  appendFileSync(join(work, 'timeline.jsonl'), JSON.stringify(entry) + '\n');
  console.log(JSON.stringify(entry));
  return entry;
};
const short = sha => sha?.slice(0, 12);
const json = value => JSON.stringify(value, null, 2) + '\n';
const gh = (...args) => execFileSync(realGh, args, { encoding: 'utf8', maxBuffer: 64 << 20 }).trim();
async function ghRead(...args) {
  for (let tries = 0; ; tries += 1) {
    try {
      return JSON.parse(gh(...args));
    } catch (error) {
      if (tries >= 4) throw error;
      await sleep(3000);
    }
  }
}
const credential = ['-c', 'credential.helper=', '-c', `credential.helper=!${realGh} auth git-credential`];
let tick = 0;
const gitEnv = () => {
  const date = `2026-11-28T08:${String(tick++).padStart(2, '0')}:00Z`;
  return { ...process.env, GIT_AUTHOR_NAME: 'pilot', GIT_AUTHOR_EMAIL: 'pilot@example.invalid',
    GIT_COMMITTER_NAME: 'pilot', GIT_COMMITTER_EMAIL: 'pilot@example.invalid',
    GIT_AUTHOR_DATE: date, GIT_COMMITTER_DATE: date, GIT_CONFIG_NOSYSTEM: '1', GIT_CONFIG_GLOBAL: '/dev/null' };
};
const git = (repo, ...args) => execFileSync('git', ['-C', repo, ...credential, ...args], { encoding: 'utf8', env: gitEnv() }).trim();
function commit(repo, files, message) {
  for (const [path, content] of Object.entries(files)) {
    mkdirSync(join(repo, path, '..'), { recursive: true });
    writeFileSync(join(repo, path), typeof content === 'string' ? content : json(content));
    git(repo, 'add', path);
  }
  git(repo, 'commit', '--quiet', '-m', message);
  return git(repo, 'rev-parse', 'HEAD');
}
const pack = maxMinutes => ({
  id: 'export-link-expiry', title: 'Download link expiry', version: '1.0.0', sources: [],
  rules: [{ id: 'export-link-expiry', check: { kind: 'field', path: 'export.json', field: 'downloadLinkMinutes',
    integer: true, min: 1, max: maxMinutes } }],
});
const contextPath = join(work, 'context.json');
const context = existsSync(contextPath) ? JSON.parse(readFileSync(contextPath, 'utf8')) : {};
const saveContext = () => writeFileSync(contextPath, json(context));

// The gh the coordinator finds first on PATH: it runs the real gh, logs the call and, on request, kills the
// coordinator with SIGKILL right after GitHub accepted a dispatch. `gh auth` calls carry a token: only their name is logged.
const shim = join(work, 'bin');
mkdirSync(shim, { recursive: true });
writeFileSync(join(shim, 'gh'), `#!${process.execPath}
import { spawnSync } from 'node:child_process';
import { appendFileSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
const args = process.argv.slice(2);
const shown = arg => arg.startsWith('query=') ? 'query=(open PRs)' : arg.startsWith(tmpdir()) ? '$TMPDIR' + arg.slice(tmpdir().length) : arg;
const input = process.stdin.isTTY ? undefined : readFileSync(0);
const at = new Date();
const child = spawnSync(process.env.OGK_REAL_GH, args, { input, maxBuffer: 64 << 20 });
process.stdout.write(child.stdout ?? '');
process.stderr.write(child.stderr ?? '');
const secret = args[0] === 'auth';
const entry = { at: at.toISOString(), ms: Date.now() - at, scenario: process.env.OGK_SCENARIO,
  args: secret ? args.slice(0, 2) : args.map(shown), exit: child.status };
if (!secret && args[0] === 'workflow') {
  entry.inputs = JSON.parse(String(input));
  entry.stdout = String(child.stdout).trim();
}
if (!secret && args[0] === 'run' && args[1] === 'view') entry.stdout = String(child.stdout).trim();
if (!secret && child.status !== 0) entry.stderr = String(child.stderr).trim().slice(0, 300);
const log = process.env.OGK_GH_LOG;
appendFileSync(log, JSON.stringify(entry) + '\\n');
if (!secret && args[0] === 'workflow' && args[1] === 'run' && child.status === 0) {
  const control = JSON.parse(readFileSync(process.env.OGK_CONTROL, 'utf8'));
  control.dispatches += 1;
  writeFileSync(process.env.OGK_CONTROL, JSON.stringify(control));
  if (control.killAfterDispatch.includes(control.dispatches)) {
    appendFileSync(log, JSON.stringify({ at: new Date().toISOString(), scenario: process.env.OGK_SCENARIO,
      event: 'coordinator-killed', afterDispatch: control.dispatches, pid: process.ppid }) + '\\n');
    process.kill(process.ppid, 'SIGKILL');
  }
}
process.exit(child.status ?? 1);
`, { mode: 0o755 });

function setupRepository(suffix, prs) {
  const repo = `${values.owner}/${values.prefix}-${suffix}`;
  if (spawnSync(realGh, ['repo', 'view', repo, '--json', 'name']).status === 0) {
    throw new Error(`${repo} already exists: this script only fills repositories it has just created.`);
  }
  gh('repo', 'create', repo, '--private', '--description',
    'Disposable acceptance repository for OpenGuildKit issue #261, created by rehearse-github.mjs. Synthetic data.');
  const remote = `https://github.com/${repo}.git`;
  const dir = join(work, suffix);
  const authoring = join(dir, 'authoring');
  mkdirSync(authoring, { recursive: true });
  git(authoring, 'init', '--quiet', '-b', 'main');
  const refs = { repo, pulls: {} };
  refs.profile = commit(authoring, {
    'openguildkit.json': { schemaVersion: 1, owner: '@platform', ruleId: 'export-link-expiry',
      policyPath: 'packs/export-link-expiry.json', targetPath: 'export.json' },
    'export.json': { downloadLinkMinutes: 60 },
    // GitHub dispatches a workflow by file name only if the default branch has it; its job runs on pilot/recheck-base only.
    '.github/workflows/openguildkit.yml': template,
  }, 'Profile, export and recheck workflow');
  git(authoring, 'checkout', '--quiet', '--orphan', 'policies');
  git(authoring, 'rm', '-r', '--quiet', '--cached', '.');
  rmSync(join(authoring, 'openguildkit.json'));
  rmSync(join(authoring, 'export.json'));
  rmSync(join(authoring, '.github'), { recursive: true });
  refs.policy = commit(authoring, { 'packs/export-link-expiry.json': pack(60) }, 'Export links expire after 60 minutes');
  git(authoring, 'checkout', '--quiet', 'main');
  git(authoring, 'checkout', '--quiet', '-b', 'pilot/recheck-base');
  refs.base = commit(authoring, {
    'pilot/recheck.json': { policyRepository: repo, policyRef: 'refs/heads/policies', profileRef: 'refs/heads/main' },
    'pilot/recheck-kit.sha256': `${digest}  ${asset}\n`,
  }, 'Recheck pins');
  const branches = ['main', 'policies', 'pilot/recheck-base'];
  for (const [number, minutes] of Object.entries(prs)) {
    git(authoring, 'checkout', '--quiet', '-B', `pr-${number}`, 'main');
    refs.pulls[number] = commit(authoring, { 'export.json': { downloadLinkMinutes: minutes } }, `Export link of ${minutes} minutes`);
    branches.push(`pr-${number}`);
  }
  git(authoring, 'push', '--quiet', remote, ...branches);
  gh('release', 'create', `v${version}`, archive, '-R', repo, '--target', 'main', '--title', `Recheck kit ${version}`,
    '--notes', `Kit for the #261 acceptance: ${asset}, SHA-256 ${digest}.`);
  refs.prUrls = {};
  for (const [number, minutes] of Object.entries(prs)) {
    const url = gh('pr', 'create', '-R', repo, '--base', 'main', '--head', `pr-${number}`,
      '--title', `Export link of ${minutes} minutes`, '--body', 'Synthetic pull request for the OpenGuildKit #261 acceptance.');
    assert.match(url, new RegExp(`/pull/${number}$`), `PR of pr-${number} got another number: ${url}`);
    refs.prUrls[number] = url;
  }
  // The Jenkins agent's full clones and configuration.
  const jenkins = join(dir, 'jenkins');
  mkdirSync(jenkins);
  git(jenkins, 'clone', '--quiet', remote, 'policies');
  git(jenkins, 'clone', '--quiet', remote, suffix);
  writeFileSync(join(jenkins, 'integration.json'), json({
    policyRepo: { id: repo, path: './policies', ref: 'refs/heads/policies' },
    projects: [{ id: repo, path: `./${suffix}`, profileRef: 'refs/heads/main', prNumbers: Object.keys(prs).map(Number),
      workflow: { file: 'openguildkit.yml', ref: 'pilot/recheck-base' } }],
  }));
  note('setup', 'repository ready', { repository: `https://github.com/${repo}`, ...refs });
  return refs;
}

function environment(name, suffix) {
  const refs = context[suffix];
  const jenkins = join(work, suffix, 'jenkins');
  const stateDir = join(jenkins, 'state');
  const control = join(work, `${name}-control.json`);
  writeFileSync(control, JSON.stringify({ dispatches: 0, killAfterDispatch: [] }));
  const env = { ...process.env, PATH: `${shim}:${process.env.PATH}`, OGK_REAL_GH: realGh, OGK_SCENARIO: name,
    OGK_GH_LOG: join(work, 'gh-calls.jsonl'), OGK_CONTROL: control };
  const watch = (label, ...extra) => {
    const child = spawnSync(process.execPath, [cli, 'watch', '--config', join(jenkins, 'integration.json'), '--state', stateDir,
      ...extra], { env, encoding: 'utf8', timeout: 300_000 });
    let report = null;
    try {
      report = JSON.parse(child.stdout);
    } catch {
      // A killed watcher prints nothing.
    }
    const targets = (report?.targets ?? []).map(row => ({
      check: `#${row.pullRequest}`, work: short(row.work), commit: short(row.commit), policyCommit: short(row.policyCommit),
      local: row.status, actions: row.actions?.state, run: row.actions?.id ?? null, url: row.actions?.url,
      attempt: row.actions?.attempt, recovered: row.actions?.recovered,
      proofPolicy: short(row.actions?.proof?.proof?.policyCommit), proofCommit: short(row.actions?.proof?.proof?.commit),
    }));
    note(name, `watch ${label}`, { exit: child.status, signal: child.signal, targets,
      errors: (report?.errors ?? []).map(error => error.message), stderr: child.stderr.trim().slice(0, 300) || undefined });
    return { child, report, targets, row: check => targets.find(target => target.check === check) };
  };
  const records = () => Object.fromEntries(readdirSync(join(stateDir, 'actions')).filter(file => file.endsWith('.json'))
    .map(file => [file.slice(0, 12), JSON.parse(readFileSync(join(stateDir, 'actions', file), 'utf8'))]));
  const runs = async () => (await ghRead('api', `repos/${refs.repo}/actions/workflows/openguildkit.yml/runs?per_page=100`))
    .workflow_runs.map(run => ({ id: String(run.id), url: run.html_url, title: run.display_title, status: run.status,
      conclusion: run.conclusion, createdAt: run.created_at, startedAt: run.run_started_at, updatedAt: run.updated_at }))
    .reverse();
  const completed = async (ids, label) => {
    for (const deadline = Date.now() + 20 * 60_000; Date.now() < deadline; await sleep(10_000)) {
      const all = await runs();
      const wanted = all.filter(run => ids.includes(run.id));
      if (wanted.length === ids.length && wanted.every(run => run.status === 'completed')) {
        note(name, `runs completed (${label})`, { runs: wanted });
        return wanted;
      }
    }
    throw new Error(`GitHub Actions runs ${ids.join(', ')} did not complete within 20 minutes.`);
  };
  const steps = async id => (await ghRead('api', `repos/${refs.repo}/actions/runs/${id}/jobs`)).jobs.flatMap(job => job.steps
    .map(step => ({ name: step.name, status: step.status, conclusion: step.conclusion, startedAt: step.started_at,
      completedAt: step.completed_at })));
  const stepDone = async (id, stepName) => {
    for (const deadline = Date.now() + 10 * 60_000; Date.now() < deadline; await sleep(1000)) {
      const step = (await steps(id)).find(item => item.name === stepName);
      if (step?.status === 'completed') return step;
    }
    throw new Error(`Run ${id} did not complete the step "${stepName}" within 10 minutes.`);
  };
  const proof = id => {
    const folder = mkdtempSync(join(tmpdir(), 'ogk-261-proof-'));
    try {
      gh('run', 'download', id, '-R', refs.repo, '-n', 'openguildkit-recheck', '-D', folder);
      const result = JSON.parse(readFileSync(join(folder, 'result.json'), 'utf8'));
      return { work: short(result.work), commit: short(result.proof.commit), policyCommit: short(result.proof.policyCommit),
        state: result.proof.state };
    } finally {
      rmSync(folder, { recursive: true, force: true });
    }
  };
  const failure = id => {
    const output = spawnSync(realGh, ['run', 'view', id, '-R', refs.repo, '--log-failed'], { encoding: 'utf8' }).stdout;
    return output.split('\n').filter(line => /##\[error\]/.test(line))
      .map(line => line.slice(line.lastIndexOf('\t') + 1).replace(/^\S+Z /, '').slice(0, 300));
  };
  const authoring = join(work, suffix, 'authoring');
  const push = (branch, files, message) => {
    git(authoring, 'checkout', '--quiet', branch);
    const sha = commit(authoring, files, message);
    git(authoring, 'push', '--quiet', `https://github.com/${refs.repo}.git`, branch);
    return sha;
  };
  // GitHub moves refs/pull/N/head a moment after the push of the head branch.
  const prHead = async (number, sha) => {
    for (const deadline = Date.now() + 120_000; Date.now() < deadline; await sleep(1000)) {
      const api = await ghRead('api', `repos/${refs.repo}/pulls/${number}`);
      const ref = git(authoring, 'ls-remote', `https://github.com/${refs.repo}.git`, `refs/pull/${number}/head`).split('\t')[0];
      if (api.head.sha === sha && ref === sha) return new Date().toISOString();
    }
    throw new Error(`PR #${number} did not move to ${sha} within 2 minutes.`);
  };
  return { refs, control, watch, records, runs, completed, steps, stepDone, proof, failure, push, prHead, stateDir,
    kill: dispatches => writeFileSync(control, JSON.stringify({ dispatches: 0, killAfterDispatch: dispatches })) };
}

async function scenarioOne() {
  const name = 's1-interruption';
  const s = environment(name, 'portal');
  note(name, 'references', { repository: s.refs.repo, policy: s.refs.policy, profile: s.refs.profile, pulls: s.refs.pulls });
  s.kill([2]);
  const first = s.watch('1 (killed after the 2nd dispatch accepted by GitHub)');
  assert.equal(first.child.signal, 'SIGKILL');
  assert.equal(existsSync(join(s.stateDir, 'watch.lock')), true);
  const atKill = s.records();
  const states = Object.values(atKill).map(run => run.state).sort();
  assert.deepEqual(states, ['dispatched', 'requesting']);
  const pending = Object.entries(atKill).find(([, run]) => run.state === 'requesting');
  // The run-name of the workflow is "OpenGuildKit recheck WORK ATTEMPT": the attempt names the dispatch the watcher lost.
  let accepted;
  for (const deadline = Date.now() + 120_000; !accepted && Date.now() < deadline; await sleep(2000)) {
    accepted = (await s.runs()).find(run => run.title.startsWith(`OpenGuildKit recheck ${pending[0]}`) &&
      run.title.endsWith(` ${pending[1].attempt}`));
  }
  assert.ok(accepted, 'GitHub lists the run of the interrupted dispatch');
  note(name, 'state after the interruption', {
    records: Object.fromEntries(Object.entries(atKill).map(([key, run]) => [key, { state: run.state, id: run.id ?? null,
      attempt: run.attempt }])),
    lock: 'watch.lock left by the killed process', localEvidence: readdirSync(join(s.stateDir, 'evidence')).length,
    acceptedButUnrecorded: { work: pending[0], attempt: pending[1].attempt, run: accepted.id, url: accepted.url },
    runs: await s.runs() });

  let second = s.watch('2 (restart on the same state)');
  for (let tries = 0; tries < 4 && second.targets.some(row => row.actions === 'requesting'); tries += 1) {
    await sleep(15_000);
    second = s.watch(`2.${tries + 1} (the interrupted dispatch is not listed yet)`);
  }
  assert.equal(second.child.status === 0 || second.child.status === 2, true);
  const recovered = second.targets.find(row => row.work === pending[0]);
  assert.equal(recovered.run, accepted.id);
  assert.equal(recovered.recovered, true);
  assert.equal(recovered.attempt, pending[1].attempt);
  const ids = second.targets.map(row => row.run);
  assert.equal(new Set(ids).size, 3);
  await s.completed(ids, 'scenario 1');
  const third = s.watch('3 (runs completed)');
  assert.deepEqual(third.targets.map(row => row.actions), ['verified', 'verified', 'verified']);
  const fourth = s.watch('4 (idle cycle)');
  assert.deepEqual(fourth.targets.map(row => row.actions), ['verified', 'verified', 'verified']);
  const all = await s.runs();
  assert.equal(all.length, 3);
  assert.equal(new Set(all.map(run => run.title.split(' ')[2])).size, 3);
  const evidence = readdirSync(join(s.stateDir, 'evidence'));
  assert.equal(evidence.length, 3);
  for (const key of evidence) assert.equal(readdirSync(join(s.stateDir, 'evidence', key)).length, 1);
  note(name, 'result', { runs: all, proofs: Object.fromEntries(ids.map(id => [id, s.proof(id)])), localEvidence: evidence.length,
    lockAfterRestart: existsSync(join(s.stateDir, 'watch.lock')) });
}

async function scenarioTwo() {
  const name = 's2-active-references';
  const s = environment(name, 'service');
  const p1 = s.refs.policy;
  const c1 = s.refs.pulls[1];
  note(name, 'references', { repository: s.refs.repo, policy: p1, profile: s.refs.profile, pr: c1 });
  const status = async id => (await s.runs()).find(run => run.id === id);

  // A. The rule changes while the run of the previous rule is in progress, after it read the rule.
  const a1 = s.watch('A1 (rule 60 min)');
  const r1 = a1.targets[0].run;
  const read1 = await s.stepDone(r1, 'Load the approved policy reference');
  const p2 = s.push('policies', { 'packs/export-link-expiry.json': pack(30) }, 'Export links expire after 30 minutes');
  note(name, 'rule changed after run r1 read it', { policy: p2, r1, r1ReadRuleAt: read1.completedAt, r1: await status(r1) });
  const a2 = s.watch('A2 (rule 30 min)');
  assert.equal(a2.targets[0].policyCommit, short(p2));
  assert.equal(a2.targets[0].local, 'failure');
  const r2 = a2.targets[0].run;
  assert.notEqual(r2, r1);
  const kept = Object.fromEntries(readdirSync(join(s.stateDir, 'evidence'))
    .map(key => [key.slice(0, 12), readdirSync(join(s.stateDir, 'evidence', key))]));
  assert.deepEqual(kept[a1.targets[0].work], ['success.json']);
  assert.deepEqual(kept[a2.targets[0].work], ['failure.json']);
  await s.completed([r1, r2], 'A');
  const a3 = s.watch('A3 (runs r1 and r2 completed)');
  assert.equal(a3.targets.length, 1);
  assert.equal(a3.targets[0].actions, 'verified');
  assert.equal(a3.targets[0].run, r2);
  assert.equal(a3.targets[0].proofPolicy, short(p2));
  const old = s.records()[a1.targets[0].work];
  assert.equal(old.state, 'dispatched');
  note(name, 'A result', { r1Proof: s.proof(r1), r2Proof: s.proof(r2), oldRecord: { work: a1.targets[0].work, state: old.state,
    run: old.id } });

  // B. The PR commit changes while a run is in progress, after it fetched the PR.
  const c2 = s.push('pr-1', { 'export.json': { downloadLinkMinutes: 30 } }, 'Export link of 30 minutes');
  await s.prHead(1, c2);
  const b1 = s.watch('B1 (PR commit c2)');
  assert.equal(b1.targets[0].commit, short(c2));
  const r3 = b1.targets[0].run;
  const read3 = await s.stepDone(r3, 'Load trusted code and the exact PR objects');
  const c3 = s.push('pr-1', { 'export.json': { downloadLinkMinutes: 25 } }, 'Export link of 25 minutes');
  const moved3 = await s.prHead(1, c3);
  note(name, 'PR commit changed after run r3 fetched it', { pr: c3, r3, r3FetchedAt: read3.completedAt, prMovedAt: moved3,
    r3: await status(r3) });
  const b2 = s.watch('B2 (PR commit c3)');
  assert.equal(b2.targets[0].commit, short(c3));
  const r4 = b2.targets[0].run;
  assert.notEqual(r4, r3);
  await s.completed([r3, r4], 'B');
  const b3 = s.watch('B3 (runs r3 and r4 completed)');
  assert.equal(b3.targets[0].actions, 'verified');
  assert.equal(b3.targets[0].proofCommit, short(c3));
  note(name, 'B result', { r3Proof: s.proof(r3), r4Proof: s.proof(r4) });

  // C. The rule changes after the dispatch, before the run reads it.
  const p3 = s.push('policies', { 'packs/export-link-expiry.json': pack(20) }, 'Export links expire after 20 minutes');
  const c1w = s.watch('C1 (rule 20 min)');
  assert.equal(c1w.targets[0].policyCommit, short(p3));
  const r5 = c1w.targets[0].run;
  const p4 = s.push('policies', { 'packs/export-link-expiry.json': pack(45) }, 'Export links expire after 45 minutes');
  note(name, 'rule changed right after the dispatch of r5', { policy: p4, r5: await status(r5) });
  const c2w = s.watch('C2 (rule 45 min)');
  const r6 = c2w.targets[0].run;
  assert.notEqual(r6, r5);
  await s.completed([r5, r6], 'C');
  const c3w = s.watch('C3 (runs r5 and r6 completed)');
  assert.equal(c3w.targets[0].actions, 'verified');
  assert.equal(c3w.targets[0].proofPolicy, short(p4));
  const r5Steps = await s.steps(r5);
  note(name, 'C result', { r5: await status(r5), r5ReadRuleAt: r5Steps.find(step => step.name === 'Load the approved policy reference'),
    r5Errors: s.failure(r5), r6Proof: s.proof(r6) });

  // D. The PR commit changes after the dispatch, before the run fetches it.
  const c4 = s.push('pr-1', { 'export.json': { downloadLinkMinutes: 40 } }, 'Export link of 40 minutes');
  await s.prHead(1, c4);
  const d1 = s.watch('D1 (PR commit c4)');
  const r7 = d1.targets[0].run;
  const c5 = s.push('pr-1', { 'export.json': { downloadLinkMinutes: 50 } }, 'Export link of 50 minutes');
  const moved5 = await s.prHead(1, c5);
  note(name, 'PR commit changed right after the dispatch of r7', { pr: c5, prMovedAt: moved5, r7: await status(r7) });
  const d2 = s.watch('D2 (PR commit c5)');
  const r8 = d2.targets[0].run;
  assert.notEqual(r8, r7);
  await s.completed([r7, r8], 'D');
  const d3 = s.watch('D3 (runs r7 and r8 completed)');
  assert.equal(d3.targets[0].actions, 'verified');
  assert.equal(d3.targets[0].proofCommit, short(c5));
  const r7Steps = await s.steps(r7);
  note(name, 'D result', { r7: await status(r7), r7FetchedAt: r7Steps.find(step => step.name === 'Load trusted code and the exact PR objects'),
    r7Errors: s.failure(r7), r8Proof: s.proof(r8) });
  note(name, 'result', { runs: await s.runs(), policies: { p1, p2, p3, p4 }, commits: { c1, c2, c3, c4, c5 } });
}

note('setup', `phase ${values.phase}`, { file: asset, sha256: digest, version, node: process.version,
  gh: gh('--version').split('\n')[0], git: execFileSync('git', ['--version'], { encoding: 'utf8' }).trim() });
try {
  if (values.phase === 'setup') {
    context.portal = setupRepository('portal', { 1: 45, 2: 30, 3: 20 });
    saveContext();
    context.service = setupRepository('service', { 1: 45 });
    saveContext();
  } else {
    await (values.phase === 's1' ? scenarioOne : scenarioTwo)();
    note(values.phase, 'passed');
  }
} catch (error) {
  note(values.phase, 'FAILED', { message: error.message });
  saveContext();
  process.exitCode = 1;
}
