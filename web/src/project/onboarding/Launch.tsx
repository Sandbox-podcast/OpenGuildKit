/**
 * The launch after the guided setup (#559): connect the agent (`host apply`, `integrations`, then `host check` read
 * control by control), check the installation (`check`), share the files with the team, and write the first request
 * to give the agent, with the four steps of a task and who does each.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { Brand } from '@/shared/Brand';
import { Button, Notice } from '@/shared/ui/core';
import { Icon, type PixelIconName } from '@/shared/pixel/icons';
import { ApiError, cliError, cliMessage, run } from '../api';
import { useProfile } from '../data';
import { CommandLine, En, ErrorNotice, ExternalLink, Q, copyText } from '../parts';
import { usePrefs } from '../prefs';
import { invalidate, useCli, type Query } from '../query';
import { HOST_CARDS } from './copy';
import type { CheckFinding, Deployment, HostControl, SetupState } from './draft';
import { CheckFindings, ControlGroups, SetupSteps } from './harness';
import { roomImage } from './panels';
import './onboarding.css';

const HOOK_HOSTS = ['claude-code', 'codex', 'gemini-cli'];
type StageId = 'agent' | 'check' | 'share' | 'quest';
const STAGES: { id: StageId; title: string; icon: PixelIconName }[] = [
  { id: 'agent', title: 'Brancher ton agent', icon: 'tower' },
  { id: 'check', title: 'Vérifier l’installation', icon: 'search' },
  { id: 'share', title: 'Partager avec l’équipe', icon: 'guild' },
  { id: 'quest', title: 'Ta première quête', icon: 'quest' },
];

export function Launch() {
  const setup = useCli<SetupState>(['onboarding', '--json']);
  return (
    <Q q={setup} label="Lecture de la mise en route">
      {({ draft, deployed }) => {
        const source = deployed?.record?.source ?? draft.source;
        const scope = JSON.stringify([
          draft.deployment?.approval,
          draft.deployment?.profile_sha256 ?? deployed?.profile_sha256,
          // Connecting writes the host for the first time. A late refresh must not reset the next screen.
          draft.deployment?.host ?? draft.answers?.host ?? 'other',
        ]);
        return draft.express && draft.deployment ? (
          <ExpressLaunch key={scope} initial={draft.deployment} source={source} deployed={deployed} setup={setup} />
        ) : (
          <LaunchJourney key={scope} deployment={draft.deployment} source={source} deployed={deployed} />
        );
      }}
    </Q>
  );
}

function ExpressLaunch({
  initial,
  source,
  deployed,
  setup,
}: {
  initial: Deployment;
  source: SetupState['draft']['source'];
  deployed?: SetupState['deployed'];
  setup: Query<SetupState>;
}) {
  // Refresh findings without remounting the first request. An unchanged snapshot must not undo a local retry.
  const [deployment, setDeployment] = useState(initial);
  const retryCheck = deployment.phase === 'connected' && (deployment.host_check_passed || onlyPathMissing(deployment.controls));
  const snapshot = JSON.stringify(initial);
  const [readSnapshot, setReadSnapshot] = useState(snapshot);
  if (readSnapshot !== snapshot) {
    setReadSnapshot(snapshot);
    setDeployment(initial);
  }
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const started = useRef(false);
  const ready = deployment.phase === 'verified' || deployment.phase === 'ready';
  const accept = settingsConfirmation(error);
  const connectAndVerify = useCallback(async (connect: boolean, accepted?: string) => {
    setBusy(true);
    setError(null);
    try {
      if (connect) {
        const { json: connected } = await run<SetupState>(connection(accepted));
        if (!connected?.draft.deployment) throw new ApiError('Le branchement n’a renvoyé aucun résultat.', 200);
        setDeployment(connected.draft.deployment);
      }
      const { json: verified } = await run<SetupState>(['onboarding', '--verify', '--json']);
      if (!verified?.draft.deployment) throw new ApiError('La vérification n’a renvoyé aucun résultat.', 200);
      setDeployment(verified.draft.deployment);
      invalidate('project');
    } catch (problem) {
      setError(problem as ApiError);
    } finally {
      setBusy(false);
    }
  }, []);
  useEffect(() => {
    // The query retains its last snapshot while reloading. Never write based on an invalidated snapshot.
    if (setup.refreshing || setup.error || started.current || !canResumeLaunch(initial)) return;
    started.current = true;
    void connectAndVerify(initial.phase === 'installed');
  }, [initial, setup.refreshing, setup.error, connectAndVerify]);

  return (
    <div className="onb">
      <header className="onb-top">
        <Brand />
      </header>
      <main className="onb-stage onb-express-stage" id="main">
        <section className="onb-card stack">
          <SetupSteps step={3} />
          <span className="onb-counter tiny">Étape 3 sur 3</span>
          {ready && !busy ? (
            <QuestStage deployment={deployment} source={source} deployed={deployed} express />
          ) : (
            <>
              <h1 className="onb-title">Vérification du harnais</h1>
              {busy || setup.refreshing ? (
                <p role="status">Vérification des fichiers et des réglages du projet…</p>
              ) : setup.error ? (
                <>
                  <ErrorNotice error={setup.error} />
                  <Button onClick={setup.reload}>Relire la configuration</Button>
                </>
              ) : (
                <>
                  <ErrorNotice error={error} title="La mise en route est interrompue" />
                  {accept && <Button onClick={() => void connectAndVerify(true, accept)}>{REVIEWED_SETTINGS}</Button>}
                  {deployment.check?.passes === false && (
                    <Notice tone="warn" title="Des réglages restent à corriger">
                      {deployment.check.findings?.length ? (
                        <CheckFindings findings={deployment.check.findings} />
                      ) : (
                        <En block>{deployment.check.message}</En>
                      )}
                    </Notice>
                  )}
                  <Button variant="primary" onClick={() => void connectAndVerify(!retryCheck)}>
                    {retryCheck ? 'Vérifier de nouveau' : 'Réessayer la configuration'}
                  </Button>
                </>
              )}
              <SetupControls controls={deployment.controls} />
            </>
          )}
        </section>
      </main>
    </div>
  );
}

function canResumeLaunch(deployment: Deployment) {
  return deployment.phase === 'installed' || (deployment.phase === 'connected' && !deployment.check);
}

const REVIEWED_SETTINGS = 'J’ai relu ces réglages : les garder tels quels et brancher';
const connection = (accepted?: string) => ['onboarding', '--connect', ...(accepted ? [accepted] : []), '--json'];
const settingsConfirmation = (error: ApiError | null) =>
  error?.result?.stderr.includes('[OGK-ONBOARDING-028]') ? /--connect ([0-9a-f]{12})$/.exec(error.message)?.[1] : undefined;

// Connecting again writes the host settings and a new probe, but cannot change the process's PATH.
function onlyPathMissing(controls?: HostControl[] | null) {
  const missing = controls?.filter((control) => control.status === 'missing') ?? [];
  return missing.length > 0 && missing.every((control) => control.cause === 'path');
}

function PathHelp() {
  return (
    <Notice tone="warn" title="Les hooks ne trouvent pas openguildkit.">
      Dans le terminal qui lance ton agent, vérifie que la commande est accessible :
      <CommandLine command="openguildkit --version" label="Vérifier la version d’OpenGuildKit" />
      Si elle est introuvable, active son environnement ou ajoute son dossier au PATH. Au besoin, consulte le{' '}
      <ExternalLink href="https://github.com/Sandbox-podcast/OpenGuildKit/blob/main/README.md#1-installer-openguildkit">
        guide d’installation
      </ExternalLink>
      . Relance l’interface et ton agent dans cet environnement, puis vérifie à nouveau.
    </Notice>
  );
}

function SetupControls({ controls }: { controls?: HostControl[] }) {
  const missing = controls?.filter((control) => control.status === 'missing') ?? [];
  if (!missing.length) return null;
  return (
    <div className="stack">
      {missing.some((control) => control.cause === 'path') && <PathHelp />}
      <ul>
        {missing.map((control) => (
          <li key={control.id}>
            <En>{control.detail}</En>
          </li>
        ))}
      </ul>
    </div>
  );
}

function LaunchJourney({
  deployment,
  source,
  deployed,
}: {
  deployment?: Deployment | null;
  source?: SetupState['draft']['source'];
  deployed?: SetupState['deployed'];
}) {
  const profile = useProfile();
  const pro = usePrefs().mode === 'focus';
  const [stage, setStage] = useState<StageId>(
    deployment?.phase === 'ready' || deployment?.phase === 'verified'
      ? 'quest'
      : deployment?.phase === 'connected' && deployment.host_check_passed
        ? 'check'
        : 'agent',
  );
  const [written, setWritten] = useState<string[]>(deployment?.written ?? []);
  const [checked, setChecked] = useState<Verification>();
  const requestDraft = useState('');
  // A new check supersedes the last successful receipt, even if the request fails.
  const report = checked && deployment ? (checked.deployment ?? { ...deployment, check: undefined, probe: undefined }) : deployment;
  const check = async () => {
    const pending = { busy: true };
    setChecked(pending);
    const result = await verifyInstallation(!!deployment);
    // A settings change or a more recent retry invalidates a late response.
    setChecked((current) => (current === pending ? result : current));
  };
  const host = deployment?.host ?? String((profile.data as { host?: string } | null | undefined)?.host ?? 'other');
  const index = STAGES.findIndex((s) => s.id === stage);
  const next = () => setStage(STAGES[index + 1]?.id ?? 'quest');
  return (
    <div className="onb onb-launch">
      <header className="onb-top">
        <Brand />
        <span className="onb-top-project">
          <strong>Mise en route</strong> : la guilde est installée
        </span>
        <span className="grow" />
        <a className="btn ghost small" href="#/royaume">
          {pro ? 'Passer, ouvrir l’espace projet' : 'Passer, entrer dans le royaume'}
        </a>
      </header>
      <div className="onb-launch-body">
        <nav aria-label="Étapes de la mise en route">
          <ol className="plain onb-launch-stages">
            {STAGES.map((s, i) => (
              <li key={s.id} className={s.id === stage ? 'current' : i < index ? 'done' : ''}>
                <button type="button" onClick={() => setStage(s.id)} aria-current={s.id === stage ? 'step' : undefined}>
                  <span className="onb-rail-dot">{i < index ? <Icon name="check" size={12} /> : <Icon name={s.icon} size={14} />}</span>
                  {s.title}
                </button>
              </li>
            ))}
          </ol>
        </nav>
        <main className="onb-stage" id="main">
          <div
            className="onb-banner"
            style={{ backgroundImage: `url(${roomImage(stage === 'quest' ? 'quetes' : stage === 'agent' ? 'tour' : 'royaume')})` }}
          >
            <span className="onb-banner-tag pixel-font">
              {index + 1}. {STAGES[index]!.title}
            </span>
          </div>
          <section className="onb-card">
            {stage === 'agent' && (
              <AgentStage
                host={host}
                written={written}
                onWritten={(lines) => {
                  setChecked(undefined);
                  setWritten(lines);
                }}
                onNext={next}
                deployment={deployment}
              />
            )}
            {stage === 'check' && <CheckStage onNext={next} checked={checked} check={check} />}
            {stage === 'share' && <ShareStage written={written} onNext={next} />}
            {stage === 'quest' && (
              <QuestStage
                deployment={report}
                checked={checked}
                requestDraft={requestDraft}
                profileHost={host}
                source={source}
                deployed={deployed}
                onCheck={() => setStage(report?.host_check_passed === false ? 'agent' : 'check')}
              />
            )}
          </section>
        </main>
      </div>
    </div>
  );
}

/** host apply and the agent files for the host, then host check: what the host enforces, control by control. */
function AgentStage({
  host,
  written,
  onWritten,
  onNext,
  deployment,
}: {
  host: string;
  written: string[];
  onWritten: (lines: string[]) => void;
  onNext: () => void;
  deployment?: Deployment | null;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  // A fresh deployment can add a missing control even when its phase and profile are unchanged.
  const [local, setLocal] = useState<{ source?: Deployment | null; controls: HostControl[] } | null>(null);
  const controls = local && local.source === deployment ? local.controls : deployment?.controls;
  const setControls = (controls: HostControl[]) => setLocal({ source: deployment, controls });
  const hooks = HOOK_HOSTS.includes(host);
  const name = host === 'other' ? '' : HOST_CARDS[host]?.title;
  // Host settings changed since the preview: the refusal names them and the value that accepts them as they are.
  const accept = settingsConfirmation(error);
  const connect = async (accepted?: string) => {
    setBusy(true);
    setError(null);
    try {
      if (deployment) {
        if (deployment.phase === 'applying') await run(['onboarding', '--apply', deployment.approval, '--json']);
        const { json } = await run<SetupState>(connection(accepted));
        const connected = json?.draft.deployment;
        onWritten(connected?.written ?? []);
        setControls(connected?.controls ?? []);
        invalidate('project');
        return;
      }
      const lines: string[] = [];
      // host apply writes the settings, then reports each control: a control still missing (openguildkit off the PATH)
      // makes it exit 1 after writing. Only a run that wrote nothing failed.
      if (hooks) {
        const applied = await run(['host', 'apply'], undefined, { allowFailure: true });
        if (applied.code !== 0 && !/^Wrote /m.test(applied.stdout))
          throw new ApiError(cliMessage(applied), 200, { result: applied, lang: 'en' });
        lines.push(...applied.stdout.trim().split('\n'));
      }
      lines.push(...(await run(['integrations', '--host', hooks || host === 'opencode' ? host : 'other'])).stdout.trim().split('\n'));
      onWritten(lines.filter(Boolean));
      if (hooks) setControls((await run<HostControl[]>(['host', 'check', '--json'], undefined, { allowFailure: true })).json ?? []);
      invalidate('project');
    } catch (e) {
      setError(e as ApiError);
    } finally {
      setBusy(false);
    }
  };
  const path = controls?.some((c) => c.status === 'missing' && c.cause === 'path');
  return (
    <div className="stack">
      <Notice tone="success" title="Harnais installé">
        Le profil, le verrou du catalogue et AGENTS.md sont écrits.
      </Notice>
      <h1 className="onb-title">{name ? `Préparer ${name}` : 'Intégration manuelle'}</h1>
      <p className="onb-detail">
        {hooks
          ? `Installe la Skill et les réglages de ${name} prévus par le plan. Le niveau de contrôle dépend du garde-fou choisi.`
          : 'La Skill est proposée dans .agents/skills. Aucun hook d’édition intégré. Configure le contrôle de CI séparément.'}
      </p>
      {(!written.length || !!error || controls?.some((control) => control.status === 'missing' && control.cause !== 'path')) && (
        <Button variant="primary" icon="tower" busy={busy} onClick={() => void connect()} className="onb-start">
          {hooks ? `Installer les réglages de ${name}` : 'Installer la Skill'}
        </Button>
      )}
      <ErrorNotice error={error} title="Le branchement a échoué" />
      {accept && (
        <Button size="small" onClick={() => void connect(accept)} busy={busy}>
          {REVIEWED_SETTINGS}
        </Button>
      )}
      {written.length > 0 && (
        <details className="onb-more">
          <summary>{writtenFiles(written).length} fichier(s) écrit(s)</summary>
          <pre className="code-block pre-wrap">{written.join('\n')}</pre>
        </details>
      )}
      {controls && (
        <div>
          <h2 className="onb-section-title">Contrôles du projet</h2>
          <ControlGroups controls={controls} host={name ?? 'Intégration manuelle'} />
          {path && <PathHelp />}
        </div>
      )}
      {(written.length > 0 || error) && (
        <div className="onb-nav">
          <span className="grow" />
          <Button variant="primary" onClick={onNext}>
            {onlyPathMissing(controls) ? 'Passer à la vérification' : 'Continuer'}
          </Button>
        </div>
      )}
    </div>
  );
}

interface Verification {
  busy?: boolean;
  deployment?: Deployment;
  manual?: { passes: boolean; findings: CheckFinding[] };
  error?: ApiError;
}

/** A clone may have a profile but no local deployment to verify. Keep its verdict without inventing a receipt. */
async function verifyInstallation(shared: boolean): Promise<Verification> {
  try {
    if (shared) {
      const { json } = await run<SetupState>(['onboarding', '--verify', '--json']);
      if (json?.draft.deployment?.check) return { deployment: json.draft.deployment };
    } else {
      const result = await run<Verification['manual']>(['check', '--json'], undefined, { allowFailure: true });
      const manual = result.json;
      if (typeof manual?.passes === 'boolean' && Array.isArray(manual.findings) && (!manual.passes || result.code === 0)) return { manual };
      if (result.code !== 0) throw cliError(result);
    }
    throw new ApiError('La vérification n’a renvoyé aucun résultat.', 200);
  } catch (error) {
    return { error: error as ApiError };
  }
}

function CheckStage({ onNext, checked, check }: { onNext: () => void; checked?: Verification; check: () => Promise<void> }) {
  const { deployment, manual, busy, error } = checked ?? {};
  const verdict = deployment?.check
    ? {
        passes: deployment.check.passes && (deployment.phase === 'verified' || deployment.phase === 'ready'),
        findings:
          deployment.check.findings ??
          (deployment.check.message ? [{ code: 'check', level: 'error', message: deployment.check.message }] : []),
      }
    : manual;
  const hostMissing = deployment?.check?.passes && !deployment.host_check_passed;
  return (
    <div className="stack">
      <h1 className="onb-title">Vérifier l’installation</h1>
      <p className="onb-detail">
        <code>openguildkit check</code> compare les règles d’AGENTS.md et les réglages prévus au profil.
      </p>
      <Button variant="primary" icon="check" disabled={busy} busy={busy} onClick={() => void check()} className="onb-start">
        {checked ? 'Vérifier de nouveau' : 'Lancer la vérification'}
      </Button>
      <ErrorNotice error={error} title="Le contrôle n’a pas abouti" />
      {verdict?.passes && (
        <Notice tone="success" title="Tout est en ordre.">
          Les contrôles de configuration ont réussi. Aucun test du projet n’a été lancé.
        </Notice>
      )}
      {manual && !manual.passes && (
        <Notice tone="warn" title="Corrige les écarts, puis relance la vérification.">
          <CheckFindings findings={manual.findings} />
        </Notice>
      )}
      {deployment && verdict && !verdict.passes && (
        <Notice tone="warn" title={`${verdict.findings.filter((f) => f.level === 'error').length || 1} point(s) à reprendre :`}>
          <CheckFindings findings={verdict.findings} />
          {hostMissing && !onlyPathMissing(deployment?.controls) && (
            <p>Les réglages de l’agent ne sont pas tous en place : reviens à l’étape précédente pour les brancher.</p>
          )}
          Corrige chaque point, puis relance la vérification d’ici ou avec <code>openguildkit onboarding --verify</code> : le parcours
          reprend à cette étape.
        </Notice>
      )}
      {verdict?.passes && verdict.findings.length > 0 && <CheckFindings findings={verdict.findings} />}
      {onlyPathMissing(deployment?.controls) && <PathHelp />}
      {deployment?.controls && (
        <div>
          <h2 className="onb-section-title">Les contrôles en place</h2>
          <ControlGroups
            controls={deployment.controls}
            host={
              deployment.host && deployment.host !== 'other'
                ? (HOST_CARDS[deployment.host]?.title ?? deployment.host)
                : 'Intégration manuelle'
            }
          />
        </div>
      )}
      {verdict && (
        <div className="onb-nav">
          <span className="grow" />
          <Button variant="primary" onClick={onNext} disabled={!verdict.passes}>
            Continuer
          </Button>
        </div>
      )}
    </div>
  );
}

/** Preserve full paths, including spaces, for manual review. A kept file is not a write. */
export function writtenFiles(lines: string[]) {
  return [
    ...new Set(
      lines.flatMap((line) => {
        const path = /^Wrote (.+)$/.exec(line)?.[1] ?? /^(.+): (?:installed|replaced)\b/.exec(line)?.[1];
        return path ? [path.replaceAll('\\', '/')] : [];
      }),
    ),
  ];
}

function ShareStage({ written, onNext }: { written: string[]; onNext: () => void }) {
  return (
    <div className="stack">
      <h1 className="onb-title">Partager avec l’équipe</h1>
      <ShareFiles written={written} />
      <div className="onb-nav">
        <span className="grow" />
        <Button variant="primary" onClick={onNext}>
          Continuer
        </Button>
      </div>
    </div>
  );
}

function ShareFiles({ written }: { written: string[] }) {
  const files = writtenFiles(written);
  return (
    <div className="stack">
      <p>
        Relis les fichiers proposés. Ajoute seulement ceux de l’installation à ton commit, puis partage-le selon le processus de ton équipe.
      </p>
      <p className="small muted">
        Vérifie aussi le profil et les règles dans ton diff Git. Garde <code>.openguildkit/work/</code> hors du commit.
      </p>
      {files.length > 0 && (
        <details className="onb-more">
          <summary>Fichiers écrits lors de l’intégration ({files.length})</summary>
          <ul className="plain onb-files">
            {files.map((file) => (
              <li key={file}>
                <code>{file}</code>
              </li>
            ))}
          </ul>
        </details>
      )}
      <p className="small muted">
        Pour réutiliser ces réponses ailleurs : <code>openguildkit profile export &gt; answers.json</code>, puis « Importer un profil
        d’équipe » dans l’autre dépôt.
      </p>
    </div>
  );
}

const CYCLE: { title: string; who: string; text: string; icon: PixelIconName }[] = [
  {
    title: 'Cadrer',
    who: 'L’agent et toi',
    text: 'L’agent ouvre la tâche et précise les données et le périmètre.',
    icon: 'question',
  },
  {
    title: 'Consulter',
    who: 'L’agent',
    text: 'L’agent prépare les avis des expertises concernées et répond aux objections.',
    icon: 'council',
  },
  {
    title: 'Décider',
    who: 'Toi, dans ton terminal',
    text: 'Tu approuves les verdicts ou demandes des changements.',
    icon: 'crown',
  },
  {
    title: 'Livrer',
    who: 'L’agent, puis toi',
    text: 'L’agent réalise le périmètre approuvé et lance les contrôles. Tu clôtures.',
    icon: 'anvil',
  },
];

/** The four steps of a task, and the first request to give the agent. */
function QuestStage({
  deployment,
  checked,
  source,
  deployed,
  express = false,
  profileHost,
  requestDraft,
  onCheck,
}: {
  checked?: Verification;
  onCheck?: () => void;
  requestDraft?: [string, (value: string) => void];
  profileHost?: string;
  deployment?: Deployment | null;
  source?: SetupState['draft']['source'];
  deployed?: SetupState['deployed'];
  express?: boolean;
}) {
  const pro = usePrefs().mode === 'focus';
  const localDraft = useState('');
  const [request, setRequest] = requestDraft ?? localDraft;
  const [probe, setProbe] = useState(deployment?.probe);
  const probeMessage = 'Charge la skill OpenGuildKit et lance la vérification de référence de l’onboarding dans ce dépôt.';
  const message = `Avec OpenGuildKit, cadre cette demande avec moi, consulte le conseil, puis attends ma décision avant de modifier le code : ${request.trim() || '…'}`;
  const host = deployment?.host ?? profileHost ?? 'other';
  const agent = host !== 'other' ? HOST_CARDS[host]?.title : undefined;
  const written = deployment?.written ?? [];
  const skill = writtenFiles(written).find((file) => file.endsWith('/skills/openguildkit/SKILL.md'));
  const currentProfile =
    deployed?.record?.current !== false && (!deployed?.profile_sha256 || deployed.profile_sha256 === deployment?.profile_sha256);
  const verified = !!deployment?.check?.passes && currentProfile;
  const needsCheck = deployment ? !verified || deployment.host_check_passed === false : !checked?.manual?.passes;
  const findings = deployment?.check?.findings ?? checked?.manual?.findings;
  const currentProbe = agent && probe?.host === host ? probe : undefined;
  const recheck = async () => {
    const { json } = await run<SetupState>(['onboarding', '--json'], undefined, { allowFailure: true });
    const updated = json?.draft.deployment;
    if (
      updated &&
      updated.approval === deployment?.approval &&
      updated.profile_sha256 === deployment.profile_sha256 &&
      updated.host === host
    )
      setProbe(updated.probe);
  };
  return (
    <div className={express ? 'onb-finish' : 'stack'}>
      <div className="stack">
        <h1 className="onb-title">{agent ? 'Préparer ma première demande' : 'Intégration manuelle'}</h1>
        {needsCheck ? (
          <Notice tone="warn" title="Vérifie la configuration avant ta première tâche">
            <ErrorNotice error={checked?.error} title="Le contrôle n’a pas abouti" />
            {findings?.length ? <CheckFindings findings={findings} /> : null}
            {(!deployment || currentProfile) && onCheck ? (
              <Button size="small" onClick={onCheck}>
                Reprendre la vérification
              </Button>
            ) : (
              <a href="#/intendance">Voir le diagnostic</a>
            )}
          </Notice>
        ) : !agent ? (
          <div className="stack onb-manual">
            <p>
              Les consignes sont dans <code>AGENTS.md</code>. Aucun agent n’est configuré pour ce dépôt.
            </p>
            <p className="onb-detail">Tu peux ouvrir une tâche et répondre au questionnaire du Conseil sans connecter d’agent.</p>
            <a className="btn primary onb-start" href="#/quetes?nouvelle=1">
              Ouvrir ma première tâche
            </a>
            <a className="btn ghost onb-start" href="#/blueprint/reglages/host">
              Choisir un agent
            </a>
          </div>
        ) : (
          <>
            <p>Ouvre une nouvelle session de {agent} à la racine du dépôt. Copie le message, puis colle-le dans la session.</p>
            {host === 'codex' && (
              <p className="small">Dans Codex, confirme la confiance du dépôt et examine les hooks OpenGuildKit si Codex te le demande.</p>
            )}
            {!express && (
              <ol className="plain onb-cycle">
                {CYCLE.map((s, i) => (
                  <li key={s.title}>
                    <span className="onb-cycle-icon">
                      <Icon name={s.icon} size={20} />
                    </span>
                    <strong>
                      {i + 1}. {s.title}
                    </strong>
                    <span className="tiny onb-cycle-who">{s.who}</span>
                    <span className="small">{s.text}</span>
                  </li>
                ))}
              </ol>
            )}
            <div className="field">
              <label htmlFor="onb-request">Que veux-tu changer en premier ?</label>
              <textarea
                id="onb-request"
                value={request}
                onChange={(e) => setRequest(e.target.value)}
                placeholder="Montrer aux clients connectés l’état de leurs demandes de support"
              />
              <p className="hint">Choisis un résultat que tu pourras vérifier dans le projet, sans service externe.</p>
              {!request.trim() && (
                <Button
                  size="small"
                  onClick={() =>
                    setRequest(
                      'Ajoute au README la commande locale de vérification du projet. Après mon accord, lance openguildkit check et indique son verdict avec la règle vérifiée.',
                    )
                  }
                >
                  Essayer avec le README
                </Button>
              )}
            </div>
            <div className="onb-message">
              <p className="tiny muted">À envoyer à ton agent :</p>
              <p>{message}</p>
              <Button size="small" icon="copy" disabled={!request.trim()} onClick={() => void copyText(message)}>
                Copier le message
              </Button>
            </div>
            <details className="onb-more">
              <summary>Comment approuver la tâche ?</summary>
              <p>
                Relis le périmètre dans <a href="#/quetes">Quêtes</a>. Si tu es d’accord, confirme toi-même dans ton terminal avec la
                commande de la tâche.
              </p>
            </details>
          </>
        )}
        {express && (
          <details className="onb-more">
            <summary>Partager avec l’équipe (facultatif)</summary>
            <ShareFiles written={written} />
          </details>
        )}
        <a className={agent && !needsCheck ? 'btn primary onb-start' : 'btn ghost onb-start'} href="#/royaume">
          {pro ? (
            'Ouvrir l’espace projet'
          ) : (
            <>
              <Icon name="crown" size={16} /> Entrer dans le royaume
            </>
          )}
        </a>
      </div>
      {deployment && (
        <aside className="stack onb-report" aria-label="État de l’installation">
          <h2 className="onb-section-title">{verified ? 'Configuration du projet vérifiée' : 'Configuration à vérifier'}</h2>
          <InstalledProfile deployment={deployment} deployed={deployed} source={source} />
          <div>
            <strong>{agent ?? 'Agent non configuré'}</strong>
            <p className="small">
              {!agent || host === 'opencode'
                ? 'Aucun hook d’édition intégré.'
                : deployment.host_check_passed
                  ? 'Réglages de l’hôte vérifiés.'
                  : 'Réglages de l’hôte à vérifier.'}
            </p>
          </div>
          {(skill || (agent && currentProbe)) && (
            <div>
              <strong>{skill ? 'Skill installée' : 'Skill OpenGuildKit'}</strong>
              {skill && (
                <p className="tiny">
                  <code>{skill}</code>
                </p>
              )}
              {agent && (
                <p className="small">{currentProbe?.passes ? 'La vérification de référence a réussi.' : 'Chargement non vérifié.'}</p>
              )}
              {currentProbe && <ProbeDetails probe={currentProbe} seconds={deployment.seconds_to_first_check} />}
            </div>
          )}
          {agent && (
            <details className="onb-more">
              <summary>Vérifier la Skill dans {agent} (facultatif)</summary>
              <p>{probeMessage}</p>
              <div className="row">
                <Button size="small" icon="copy" onClick={() => void copyText(probeMessage)}>
                  Copier la demande
                </Button>
                <Button size="small" icon="replace" onClick={() => void recheck()}>
                  Relire le résultat
                </Button>
              </div>
            </details>
          )}
          <div>
            <strong>Tests et CI</strong>
            <p className="small">Aucun test du projet n’a été lancé. Le contrôle CI se configure séparément.</p>
            <a className="small" href="#/blueprint/reglages/checks">
              Voir les vérifications du projet
            </a>
          </div>
        </aside>
      )}
    </div>
  );
}

function InstalledProfile({
  deployment,
  deployed,
  source,
}: {
  deployment: Deployment;
  deployed?: SetupState['deployed'];
  source?: SetupState['draft']['source'];
}) {
  return (
    <>
      <p className="tiny muted">
        Profil en vigueur <code>{(deployed?.profile_sha256 ?? deployment.profile_sha256).slice(0, 12)}</code>
      </p>
      {deployed?.record && !deployed.record.current && (
        <Notice tone="warn" title="Le relevé de l’installation ne nomme pas le profil en vigueur.">
          <code>.openguildkit/project.json</code> a été modifié hors d’OpenGuildKit. Lance <code>openguildkit profile</code> pour un
          changement, ou rétablis le fichier.
        </Notice>
      )}
      {source && (
        <p className="tiny muted">
          Profil d’équipe <code>{source.sha256.slice(0, 12)}</code> · {source.name}
        </p>
      )}
    </>
  );
}

function ProbeDetails({ probe, seconds }: { probe: Deployment['probe']; seconds?: number }) {
  if (!probe?.passes) return null;
  return (
    <p className="tiny muted">
      Lancée par <strong>{HOST_CARDS[probe.host]?.title ?? probe.host}</strong>
      {probe.agent_version ? ` ${probe.agent_version}` : ''}
      {probe.host_source === 'environment' ? ', détecté dans la session' : ', l’agent du profil : la session ne s’est pas nommée'}
      {seconds !== undefined && ` · premier contrôle réussi après ${seconds} s`}
    </p>
  );
}
