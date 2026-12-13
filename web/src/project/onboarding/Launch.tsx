/**
 * The launch after the guided setup (#559): connect the agent (`host apply`, `integrations`, then `host check` read
 * control by control), check the installation (`check`), share the files with the team, and write the first request
 * to give the agent, with the four steps of a task and who does each.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { Brand } from '@/shared/Brand';
import { Button, Notice } from '@/shared/ui/core';
import { Icon, type PixelIconName } from '@/shared/pixel/icons';
import { ApiError, cliMessage, run, type CliResult } from '../api';
import { useProfile } from '../data';
import { CommandLine, En, ErrorNotice, Q, copyText } from '../parts';
import { invalidate, useCli } from '../query';
import { HOST_CARDS } from './copy';
import type { CheckFinding, Deployment, HostControl, SetupState } from './draft';
import { CheckFindings, ControlGroups } from './harness';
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
        return draft.express && draft.deployment ? (
          <ExpressLaunch
            key={JSON.stringify([draft.deployment.approval, draft.deployment.profile_sha256, draft.deployment.host])}
            initial={draft.deployment}
            source={source}
            deployed={deployed}
          />
        ) : (
          <LaunchJourney deployment={draft.deployment} source={source} deployed={deployed} />
        );
      }}
    </Q>
  );
}

function ExpressLaunch({
  initial,
  source,
  deployed,
}: {
  initial: Deployment;
  source: SetupState['draft']['source'];
  deployed?: SetupState['deployed'];
}) {
  // Verification refreshes the project in the background. Update the phase without remounting
  // a first request the person may already be typing. A different approval, profile or host still starts afresh.
  const [deployment, setDeployment] = useState(initial);
  const [readPhase, setReadPhase] = useState(initial.phase);
  if (readPhase !== initial.phase) {
    setReadPhase(initial.phase);
    setDeployment(initial);
  }
  const [busy, setBusy] = useState(() => canResumeLaunch(initial));
  const [error, setError] = useState<ApiError | null>(null);
  const started = useRef(false);
  const ready = deployment.phase === 'verified' || deployment.phase === 'ready';
  const connectAndVerify = useCallback(async (connect: boolean) => {
    setBusy(true);
    setError(null);
    try {
      if (connect) {
        const { json: connected } = await run<SetupState>(['onboarding', '--connect', '--json']);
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
    if (started.current || !canResumeLaunch(initial)) return;
    started.current = true;
    void connectAndVerify(initial.phase === 'installed');
  }, [initial, connectAndVerify]);

  return (
    <div className="onb">
      <header className="onb-top">
        <Brand />
      </header>
      <main className="onb-stage onb-express-stage" id="main">
        <section className="onb-card stack">
          <p className="onb-counter tiny muted">Étape 3 sur 3</p>
          {ready && !busy ? (
            <QuestStage deployment={deployment} source={source} deployed={deployed} express />
          ) : (
            <>
              <h1 className="onb-title">Lancer ta première demande</h1>
              {busy ? (
                <p role="status">Installation des réglages de l’agent et vérification du projet…</p>
              ) : (
                <>
                  <ErrorNotice error={error} title="La mise en route est interrompue" />
                  {deployment.check?.passes === false && (
                    <Notice tone="warn" title="Des réglages restent à corriger">
                      {deployment.check.findings?.length ? (
                        <CheckFindings findings={deployment.check.findings} />
                      ) : (
                        <En block>{deployment.check.message}</En>
                      )}
                    </Notice>
                  )}
                  <Button variant="primary" onClick={() => void connectAndVerify(true)}>
                    Réessayer la configuration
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

function SetupControls({ controls }: { controls?: HostControl[] }) {
  const missing = controls?.filter((control) => control.status === 'missing') ?? [];
  if (!missing.length) return null;
  return (
    <div className="stack">
      {missing.some((control) => control.cause === 'path') && (
        <p>
          Ton agent doit pouvoir lancer <code>openguildkit</code>. Ajoute la commande au PATH, puis réessaie.
        </p>
      )}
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
  const [stage, setStage] = useState<StageId>(
    deployment?.phase === 'ready' || deployment?.phase === 'verified'
      ? 'quest'
      : deployment?.phase === 'connected' && deployment.host_check_passed
        ? 'check'
        : 'agent',
  );
  const [written, setWritten] = useState<string[]>(deployment?.written ?? []);
  const host = String((profile.data as { host?: string } | null | undefined)?.host ?? 'other');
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
          Passer, entrer dans le royaume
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
            {stage === 'agent' && <AgentStage host={host} written={written} onWritten={setWritten} onNext={next} deployment={deployment} />}
            {stage === 'check' && <CheckStage onNext={next} shared={!!deployment} />}
            {stage === 'share' && <ShareStage host={host} written={written} onNext={next} />}
            {stage === 'quest' && <QuestStage deployment={deployment} source={source} deployed={deployed} />}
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
  const [controls, setControls] = useState<HostControl[] | null>(deployment?.controls ?? null);
  const hooks = HOOK_HOSTS.includes(host);
  const name = HOST_CARDS[host]?.title ?? host;
  // Host settings changed since the preview: the refusal names them and the value that accepts them as they are.
  const accept = error ? /--connect ([0-9a-f]{12})/.exec(error.message)?.[1] : undefined;
  const connect = async (accepted?: string) => {
    setBusy(true);
    setError(null);
    try {
      if (deployment) {
        if (deployment.phase === 'applying') await run(['onboarding', '--apply', deployment.approval, '--json']);
        const { json } = await run<SetupState>(['onboarding', '--connect', ...(accepted ? [accepted] : []), '--json']);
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
  const path = controls?.some((c) => c.cause === 'path');
  return (
    <div className="stack">
      <Notice tone="success" title="La guilde est installée.">
        Le profil, le verrou du catalogue et AGENTS.md sont écrits. Il reste à brancher ton agent.
      </Notice>
      <h1 className="onb-title">Brancher {name}</h1>
      <p className="onb-detail">
        {hooks
          ? `La guilde écrit les réglages et les hooks de ${name} dans le projet, et installe la Skill OpenGuildKit : ton agent saura cadrer une tâche et consulter le conseil.`
          : 'Ton agent lit les règles dans AGENTS.md. La guilde installe aussi la Skill OpenGuildKit dans le dossier Agent Skills, .agents/skills/.'}
      </p>
      {(!written.length || !!error || Boolean(controls?.some((control) => control.status === 'missing'))) && (
        <Button variant="primary" icon="tower" busy={busy} onClick={() => void connect()} className="onb-start">
          {hooks ? `Installer les réglages de ${name}` : 'Installer la Skill'}
        </Button>
      )}
      <ErrorNotice error={error} title="Le branchement a échoué" />
      {accept && (
        <Button size="small" onClick={() => void connect(accept)} busy={busy}>
          J’ai relu ces réglages : les garder tels quels et brancher
        </Button>
      )}
      {written.length > 0 && (
        <details className="onb-more">
          <summary>{writtenFolders(written).length} fichier(s) écrit(s)</summary>
          <pre className="code-block pre-wrap">{written.join('\n')}</pre>
        </details>
      )}
      {controls && (
        <div>
          <h2 className="onb-section-title">Ce que {name} fait respecter</h2>
          <ControlGroups controls={controls} host={name} />
          {path && (
            <Notice tone="warn" title="Les hooks ne trouvent pas openguildkit.">
              Installe-le sur ce poste pour que {name} puisse le lancer, avec la ligne de la dernière version publiée :
              <CommandLine
                command="curl --proto '=https' --tlsv1.2 -fsSL https://github.com/Sandbox-podcast/OpenGuildKit/releases/latest/download/install.sh | sh"
                label="Installation de openguildkit"
              />
              Puis relance cette vérification.
              <Button size="small" icon="replace" onClick={() => void connect()} busy={busy}>
                Vérifier de nouveau
              </Button>
            </Notice>
          )}
        </div>
      )}
      {(written.length > 0 || error) && (
        <div className="onb-nav">
          <span className="grow" />
          <Button variant="primary" onClick={onNext}>
            Continuer
          </Button>
        </div>
      )}
    </div>
  );
}

/** openguildkit check: the instructions match the profile, the host settings are in place. */
function CheckStage({ onNext, shared }: { onNext: () => void; shared: boolean }) {
  const [result, setResult] = useState<CliResult<{ passes: boolean; findings: CheckFinding[] }> | null>(null);
  const [deployment, setDeployment] = useState<Deployment | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const check = async () => {
    setBusy(true);
    setError(null);
    try {
      if (shared) {
        const { json } = await run<SetupState>(['onboarding', '--verify', '--json']);
        setDeployment(json?.draft.deployment ?? null);
      } else {
        setResult(await run<{ passes: boolean; findings: CheckFinding[] }>(['check', '--json'], undefined, { allowFailure: true }));
      }
    } catch (error) {
      setError(error as ApiError);
    } finally {
      setBusy(false);
    }
  };
  const verdict = deployment?.check
    ? {
        passes: deployment.phase === 'verified' || deployment.phase === 'ready',
        findings:
          deployment.check.findings ??
          (deployment.check.message ? [{ code: 'check', level: 'error', message: deployment.check.message }] : []),
      }
    : result?.json;
  const hostMissing = deployment?.check?.passes && !deployment.host_check_passed;
  return (
    <div className="stack">
      <h1 className="onb-title">Vérifier l’installation</h1>
      <p className="onb-detail">
        <code>openguildkit check</code> vérifie que les règles d’AGENTS.md suivent le profil et que les réglages de l’agent sont en place.
      </p>
      <Button variant="primary" icon="check" busy={busy} onClick={() => void check()} className="onb-start">
        {result || deployment ? 'Vérifier de nouveau' : 'Lancer la vérification'}
      </Button>
      <ErrorNotice error={error} title="Le contrôle n’a pas abouti" />
      {verdict?.passes && (
        <Notice tone="success" title="Tout est en ordre.">
          Les règles, le profil et les réglages de l’agent concordent.
        </Notice>
      )}
      {verdict && !verdict.passes && (
        <Notice tone="warn" title={`${verdict.findings.filter((f) => f.level === 'error').length || 1} point(s) à reprendre :`}>
          <CheckFindings findings={verdict.findings} />
          {hostMissing && <p>Les réglages de l’agent ne sont pas tous en place : reviens à l’étape précédente pour les brancher.</p>}
          Corrige chaque point, puis relance la vérification d’ici ou avec <code>openguildkit onboarding --verify</code> : le parcours
          reprend à cette étape.
        </Notice>
      )}
      {verdict?.passes && verdict.findings.length > 0 && <CheckFindings findings={verdict.findings} />}
      {deployment?.controls && (
        <div>
          <h2 className="onb-section-title">Les contrôles en place</h2>
          <ControlGroups controls={deployment.controls} host={HOST_CARDS[deployment.host ?? '']?.title ?? deployment.host ?? 'l’agent'} />
        </div>
      )}
      {result && !verdict && <pre className="code-block pre-wrap">{result.stderr || result.stdout}</pre>}
      {(result || deployment) && (
        <div className="onb-nav">
          <span className="grow" />
          <Button variant="primary" onClick={onNext} disabled={shared && !verdict?.passes}>
            Continuer
          </Button>
        </div>
      )}
    </div>
  );
}

/** The top folders of the files `host apply` ("Wrote PATH") and `integrations` ("PATH: installed") wrote. */
export function writtenFolders(lines: string[]) {
  return lines
    .map((line) => /^Wrote (\S+)/.exec(line)?.[1] ?? /^(\S+): installed/.exec(line)?.[1])
    .filter((path): path is string => !!path)
    .map((path) => path.split('/')[0]!);
}

/** The files to commit, so every person and every agent of the project follows the same rules. */
function ShareStage({ host, written, onNext }: { host: string; written: string[]; onNext: () => void }) {
  return (
    <div className="stack">
      <h1 className="onb-title">Partager avec l’équipe</h1>
      <ShareFiles host={host} written={written} />
      <div className="onb-nav">
        <span className="grow" />
        <Button variant="ghost" onClick={onNext}>
          Partager plus tard
        </Button>
        <Button variant="primary" onClick={onNext}>
          C’est fait
        </Button>
      </div>
    </div>
  );
}

function ShareFiles({ host, written }: { host: string; written: string[] }) {
  const files = [
    ...new Set(['.openguildkit', 'AGENTS.md', 'CLAUDE.md', ...(host === 'gemini-cli' ? ['GEMINI.md'] : []), ...writtenFolders(written)]),
  ];
  return (
    <div className="stack">
      <p className="onb-detail">
        Le profil, le verrou du catalogue et les règles vivent dans le dépôt. Commite-les : chaque personne et chaque agent qui clone le
        projet suit alors les mêmes règles. Le dossier <code>.openguildkit/work/</code> reste hors de Git.
      </p>
      <CommandLine command={`git add ${files.join(' ')}`} label="Ajouter les fichiers" />
      <CommandLine command={'git commit -m "Set up OpenGuildKit"'} label="Commit" />
      <p className="small muted">
        Pour installer un second dépôt avec les mêmes réponses : <code>openguildkit profile export &gt; answers.json</code> ici, puis{' '}
        <code>openguildkit onboarding --import answers.json --revision 0</code> là-bas, ou « Importer un profil d’équipe » dans sa page
        d’installation : le second dépôt garde la trace du profil d’équipe d’origine.
      </p>
    </div>
  );
}

const CYCLE: { title: string; who: string; text: string; icon: PixelIconName }[] = [
  {
    title: 'Cadrer',
    who: 'L’agent et toi',
    text: 'L’agent ouvre la tâche et te pose les questions : le genre de travail, les données, ce qui est touché.',
    icon: 'question',
  },
  {
    title: 'Consulter',
    who: 'L’agent',
    text: 'Chaque cerveau concerné relit la tâche à part, puis ils répondent à leurs objections.',
    icon: 'council',
  },
  {
    title: 'Décider',
    who: 'Toi, dans ton terminal',
    text: 'Tu lis les verdicts et tu approuves, ou tu demandes des changements. L’agent ne le fait jamais pour toi.',
    icon: 'crown',
  },
  {
    title: 'Livrer',
    who: 'L’agent, puis toi',
    text: 'L’agent code le périmètre approuvé, lance les vérifications et rend le résultat ; tu fermes la tâche.',
    icon: 'anvil',
  },
];

/** The four steps of a task, and the first request to give the agent. */
function QuestStage({
  deployment,
  source,
  deployed,
  express = false,
}: {
  deployment?: Deployment | null;
  source?: SetupState['draft']['source'];
  deployed?: SetupState['deployed'];
  express?: boolean;
}) {
  const [request, setRequest] = useState('');
  const [probe, setProbe] = useState(deployment?.probe);
  const probeMessage = 'Charge la skill OpenGuildKit et lance la vérification de référence de l’onboarding dans ce dépôt.';
  const message = `Avec OpenGuildKit, cadre cette demande avec moi, consulte le conseil, puis attends ma décision avant de modifier le code : ${request.trim() || '…'}`;
  const host = deployment?.host ?? 'other';
  const agent = HOST_CARDS[host]?.title ?? 'ton agent';
  return (
    <div className="stack">
      <h1 className="onb-title">{express ? 'Lancer ta première demande' : 'Ta première quête'}</h1>
      {express && (
        <>
          <Notice tone="success" title="Configuration du projet vérifiée">
            Les règles et les réglages de l’agent sont en place.
          </Notice>
          <p>Ouvre une nouvelle session de {agent} à la racine du dépôt et colle le message ci-dessous.</p>
          {host === 'codex' && (
            <p className="small">Dans Codex, confirme la confiance du dépôt et examine les hooks OpenGuildKit si Codex te le demande.</p>
          )}
        </>
      )}
      {!express && deployment && (
        <div className="stack">
          <h2 className="onb-section-title">Vérifie la skill dans ton agent</h2>
          <p>{probe?.passes ? 'La vérification de référence a réussi.' : probeMessage}</p>
          <ProbeDetails probe={probe} seconds={deployment.seconds_to_first_check} />
          <InstalledProfile deployment={deployment} deployed={deployed} source={source} />
          <div className="row">
            <Button size="small" icon="copy" onClick={() => void copyText(probeMessage)}>
              Copier la demande
            </Button>
            <Button
              size="small"
              icon="replace"
              onClick={async () => {
                const { json } = await run<SetupState>(['onboarding', '--json']);
                setProbe(json?.draft.deployment?.probe);
              }}
            >
              Relire le résultat
            </Button>
          </div>
        </div>
      )}
      {!express && <p className="onb-detail">Chaque changement suit le même chemin, de la demande à la fermeture.</p>}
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
      <p className="small">
        Le moment venu, l’agent te donne la commande d’approbation à taper toi-même, par exemple{' '}
        <code>openguildkit task decide ID --approve --by TES-INITIALES --reason "…"</code>.
      </p>
      <p className="small">
        Retrouve la tâche dans <a href="#/quetes">Quêtes</a>. Ouvre son contrat pour comparer les critères et les preuves. Le contrôle de
        l’installation ne lance pas tes tests. <a href="#/blueprint/reglages/checks">Voir les vérifications du projet</a>
      </p>
      {express && (
        <>
          <details className="onb-more">
            <summary>Vérifier la Skill dans {agent} (facultatif)</summary>
            <p>{probe?.passes ? 'La vérification de référence a réussi.' : probeMessage}</p>
            <ProbeDetails probe={probe} seconds={deployment?.seconds_to_first_check} />
            {deployment && <InstalledProfile deployment={deployment} deployed={deployed} source={source} />}
            <Button size="small" icon="copy" onClick={() => void copyText(probeMessage)}>
              Copier la commande à demander
            </Button>
            <Button
              size="small"
              icon="replace"
              onClick={async () => {
                const { json } = await run<SetupState>(['onboarding', '--json'], undefined, { allowFailure: true });
                setProbe(json?.draft.deployment?.probe);
              }}
            >
              Relire le résultat
            </Button>
          </details>
          <details className="onb-more">
            <summary>Partager avec l’équipe (facultatif)</summary>
            <ShareFiles host={host} written={deployment?.written ?? []} />
          </details>
        </>
      )}
      <div className="onb-nav">
        <span className="grow" />
        <a className="btn primary" href="#/royaume">
          <Icon name="crown" size={16} /> Entrer dans le royaume
        </a>
      </div>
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
