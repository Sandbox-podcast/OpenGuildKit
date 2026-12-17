/**
 * The seal of the guided setup: every answer by chapter, with a way back to change it, the plan `preview` computes from
 * them (patterns and why, laws, packs, conflicts), the files `init` will write, and the button that writes them.
 */
import { useCallback, useEffect, useState } from 'react';
import { Badge, Button, Checkbox, Notice, TextField } from '@/shared/ui/core';
import { Icon } from '@/shared/pixel/icons';
import { run, type ApiError } from '../api';
import { NORM_FR, SECTOR_FR } from '../labels';
import { CommandLine, En, ErrorNotice, Q, RulePlanPacks } from '../parts';
import { useQuery } from '../query';
import { setupChoice, type NormDraft } from '../setup';
import type { RulePlan } from '../types';
import { GUARD_CARDS, HOST_CARDS, RESEARCH_CARDS, TOPIC_CARDS, reasonText, stepCopy } from './copy';
import type { HostControl } from './draft';
import { ControlGroups, HumanActions, WeakeningNotice } from './harness';
import { CHAPTERS, chapterOf, type Answers, type ChapterId, type SetupQuestion, type Step } from './journey';

/** `preview --json`: the plan with the patterns and laws it brings. */
type Plan = RulePlan & {
  confirm: string;
  name?: string;
  organization_policy?: string;
  guard?: string;
  host: string;
  hook_available: boolean;
  host_issue?: string | null;
  /** What the plan weakens against the protective defaults: then the person applies it at their terminal. */
  weakens: string[];
  needs_terminal: boolean;
  terminal_command: string | null;
  controls: HostControl[];
  human_actions: { id: string; text: string }[];
  files: { path: string; action: 'create' | 'merge' | 'replace' | 'keep' | 'unchanged' }[];
  patterns?: { id: string; title: string; reason: string; rules: number }[];
  regulations?: { id: string; title: string; asks: string }[];
};
/** Two packs that contradict each other on a shared scope, and the team's choice once recorded in `resolutions`. */
export interface Conflict {
  packs: string[];
  resolution: { packs: string[]; keep: string[]; reason: string } | null;
}
const openConflicts = (plan: Plan) => (plan.conflicts as Conflict[]).filter((c) => !c.resolution);

const CARD_TITLES: Record<string, Record<string, { title: string }>> = { host: HOST_CARDS, guard: GUARD_CARDS, research: RESEARCH_CARDS };
const YES_NO: Record<string, string> = { yes: 'Oui', no: 'Non', unsure: 'Je ne sais pas (compté comme oui)' };

/** An answer in a few words, in French when the page knows it. */
function answerText(q: SetupQuestion, value: unknown): string {
  if (value === undefined || value === null) return q.id === 'patterns' ? 'la présélection' : 'par défaut';
  if (Array.isArray(value)) {
    if (!value.length) return q.id === 'boards' ? 'tous' : 'aucun';
    if (q.id === 'components') return `${value.length} composant(s)`;
    return value
      .map((v) => {
        const c = q.choices?.find((x) => x.id === v);
        return c ? setupChoice(q.id, c, SECTOR_FR).text : String(v);
      })
      .join(', ');
  }
  const id = String(value);
  if (q.id === 'personal_data' || q.id === 'people_decisions') return YES_NO[id] ?? id;
  const card = CARD_TITLES[q.id]?.[id];
  if (card) return card.title;
  const c = q.choices?.find((x) => x.id === id);
  return c ? setupChoice(q.id, c, SECTOR_FR).text : id;
}

export function Review({
  steps,
  answers,
  norms,
  file,
  prepare,
  draftFailed,
  blocked,
  summaries,
  kept,
  retained,
  onTopic,
  onGo,
  onAnswer,
  onInstall,
  busy,
  error,
  express,
}: {
  steps: Step[];
  answers: Answers;
  norms: Record<string, NormDraft>;
  file: string;
  prepare: () => Promise<void>;
  draftFailed: boolean;
  blocked: Step | null;
  /** The words of an answer the page keeps apart from the answers: the patterns kept, the components detected. */
  summaries: Record<string, string>;
  /** The themes the path did not ask, which keep their recommended settings. */
  kept: ChapterId[];
  retained: SetupQuestion[];
  /** Asks a kept theme's questions after all. */
  onTopic: (id: ChapterId) => void;
  onGo: (key: string) => void;
  onAnswer: (id: string, value: unknown) => void;
  onInstall: (confirmation: string) => void;
  busy: boolean;
  error: ApiError | null;
  express: boolean;
}) {
  const preserved = retained.filter((q) => kept.includes(q.chapter ?? chapterOf(q.id)));
  const plan = useQuery<Plan | null>(
    blocked ? null : `onboarding-plan:${file}`,
    useCallback(async () => {
      await prepare();
      return (await run<Plan>(['onboarding', '--preview', '--json'])).json;
    }, [prepare]),
    { transient: true },
  );
  // A fast keyboard jump can precede the asynchronous preview; keep its heading in sight when the plan fills in.
  useEffect(() => {
    if (document.activeElement?.id === 'onb-files') document.activeElement.scrollIntoView({ block: 'start' });
  }, [plan.data]);
  const resolutions = Array.isArray(answers.resolutions) ? (answers.resolutions as Conflict['resolution'][]) : [];
  const conflicted = !!plan.data && openConflicts(plan.data).length > 0;
  const approvedPlan = blocked || draftFailed || plan.error || conflicted || plan.data?.host_issue ? null : plan.data;
  return (
    <div className="stack onb-review">
      {express && (
        <p className="small">
          Nom du projet · <strong>{plan.data?.name ?? String(answers.name ?? '')}</strong>
        </p>
      )}
      {plan.data && !plan.error && <Impact plan={plan.data} />}
      <details className="onb-more onb-answers" open={!express || !!plan.error || preserved.length > 0}>
        <summary>Tes réponses · revoir ou modifier</summary>
        <div className="onb-recap">
          {CHAPTERS.filter((c) => c.id !== 'sceau').map((c) => (
            <RecapCard key={c.id} id={c.id} steps={steps} answers={answers} norms={norms} summaries={summaries} onGo={onGo} />
          ))}
        </div>
        {kept.length > 0 && (
          <KeptTopics
            kept={kept}
            custom={preserved.map((q) => ({
              topic: q.chapter ?? chapterOf(q.id),
              value: shortTitle(q) + ' : ' + (summaries[q.id] ?? answerText(q, answers[q.id])),
            }))}
            onTopic={onTopic}
          />
        )}
      </details>

      <section aria-labelledby="onb-plan">
        <h2 id="onb-plan" className="onb-section-title">
          Le plan des règles
        </h2>
        {blocked ? (
          <Notice tone="warn" title="Il reste une réponse.">
            Le plan se calcule quand chaque question obligatoire et chaque proposition ont leur réponse.{' '}
            <button type="button" className="linklike" onClick={() => onGo(blocked.key)}>
              Y aller
            </button>
          </Notice>
        ) : plan.error ? (
          <>
            <ErrorNotice error={plan.error} title="Le profil n’est pas encore valide" />
            <Button size="small" icon="replace" onClick={plan.reload}>
              Recalculer le plan
            </Button>
          </>
        ) : (
          <Q q={plan} label="Calcul du plan">
            {(p) =>
              p ? (
                <>
                  <PlanSummary plan={p} onPatterns={steps.some((s) => s.key === 'q:patterns') ? () => onGo('q:patterns') : undefined} />
                  {openConflicts(p).map((c) => (
                    <ConflictChoice key={c.packs.join('+')} conflict={c} onResolve={(r) => onAnswer('resolutions', [...resolutions, r])} />
                  ))}
                </>
              ) : null
            }
          </Q>
        )}
      </section>

      <section aria-labelledby="onb-files" className="onb-seal">
        <h2 id="onb-files" tabIndex={-1} className="onb-section-title">
          Fichiers et contrôles du harnais
        </h2>
        {plan.data && !plan.error && <FileChanges plan={plan.data} />}
        {plan.data?.host_issue && (
          <Notice tone="warn" title="Un réglage de l’agent demande ton intervention">
            <En>{plan.data.host_issue}</En>
            <Button size="small" onClick={plan.reload}>
              Relire les réglages
            </Button>
          </Notice>
        )}
        {plan.data && !plan.error && (
          <>
            <ControlGroups
              compact
              controls={plan.data.controls ?? []}
              host={plan.data.host === 'other' ? 'Intégration manuelle' : (HOST_CARDS[plan.data.host]?.title ?? plan.data.host)}
            />
            <HumanActions actions={plan.data.human_actions ?? []} manual={plan.data.host === 'other'} />
          </>
        )}
        <ErrorNotice error={error} title="Installation refusée" />
        {error?.command && <CommandLine command={error.command} label="Commande à taper dans ton terminal" />}
        {error && (
          <Button size="small" onClick={plan.reload}>
            Actualiser le plan
          </Button>
        )}
        {approvedPlan?.needs_terminal ? (
          approvedPlan.terminal_command ? (
            <WeakeningNotice
              weakens={approvedPlan.weakens}
              command={approvedPlan.terminal_command}
              onApplied={() => window.location.reload()}
            />
          ) : (
            <Notice tone="warn" title="Confirmation au terminal requise.">
              La commande manque.{' '}
              <Button size="small" onClick={plan.reload}>
                Recalculer le plan
              </Button>
            </Notice>
          )
        ) : (
          <div className="row">
            <Button
              variant="primary"
              icon="flag"
              busy={busy}
              disabled={busy || !approvedPlan?.confirm}
              onClick={() => approvedPlan?.confirm && !busy && onInstall(approvedPlan.confirm)}
            >
              {express ? 'Confirmer et installer' : 'Installer la guilde'}
            </Button>
            <span className="tiny muted">
              {plan.data?.host === 'other'
                ? 'Les consignes et la Skill restent dans le dépôt. Aucun agent configuré.'
                : express
                  ? 'Ensuite : vérification de la configuration, sans lancer les tests du projet.'
                  : 'Ensuite : intégrer ton agent et vérifier la configuration.'}
            </span>
          </div>
        )}
      </section>
    </div>
  );
}

const modified = (f: Plan['files'][number]) => f.action === 'replace' || f.action === 'merge';

/** Only the server plan describes the files and host controls that this particular setup proposes. */
function Impact({ plan }: { plan: Plan }) {
  const agent = plan.host === 'other' ? 'Sans intégration d’agent' : (HOST_CARDS[plan.host]?.title ?? plan.host);
  const rules = plan.rule_count ?? plan.packs.reduce((n, p) => n + p.rules.length, 0);
  return (
    <section className="onb-impact" aria-label="Impact du plan">
      <div className="row between">
        <strong>{agent}</strong>
        <span className="small">{plan.needs_terminal ? 'Confirmation au terminal' : 'Plan non appliqué'}</span>
      </div>
      <dl>
        <div>
          <dt>Règles prévues</dt>
          <dd>{rules}</dd>
        </div>
        <div>
          <dt>Fichiers à créer</dt>
          <dd>{plan.files.filter((f) => f.action === 'create').length}</dd>
        </div>
        <div>
          <dt>À modifier</dt>
          <dd>{plan.files.filter(modified).length}</dd>
        </div>
        <div>
          <dt>Tests choisis</dt>
          <dd>{plan.checks.length}</dd>
        </div>
      </dl>
      {plan.organization_policy && (
        <p className="small">
          Politique de l’organisation · <code>{plan.organization_policy.slice(0, 12)}</code>
        </p>
      )}
      <p className="small">
        {plan.guard && <strong>Garde-fou · {GUARD_CARDS[plan.guard]?.title ?? plan.guard}. </strong>}
        {plan.guard === 'off'
          ? 'Tu as désactivé le contrôle automatique des modifications.'
          : !plan.hook_available
            ? 'Aucun contrôle d’édition intégré. Configure le contrôle de CI séparément.'
            : plan.guard === 'observe'
              ? 'Une modification sans tâche approuvée déclenche un rappel, sans blocage.'
              : plan.guard === 'enforce'
                ? 'Sans tâche approuvée, les outils d’édition couverts refusent la modification.'
                : 'Vérifie les contrôles de ton agent après installation.'}
      </p>
    </section>
  );
}

function FileChanges({ plan }: { plan: Plan }) {
  const changes = plan.files.filter(modified);
  const rest = plan.files.filter((f) => !modified(f));
  return (
    <>
      {changes.length > 0 && (
        <>
          <p className="small">Avant de confirmer, conserve une copie ou un commit des fichiers qui vont changer.</p>
          <ul className="plain onb-files onb-touched">
            {changes.map((f) => (
              <li key={f.path}>
                <code>{f.path}</code> <strong>{f.action === 'replace' ? 'à remplacer' : 'à compléter'}</strong>
              </li>
            ))}
          </ul>
        </>
      )}
      {rest.length > 0 && (
        <details className="onb-more">
          <summary>Fichiers créés ou conservés ({rest.length})</summary>
          <ul className="plain onb-files">
            {rest.map((f) => (
              <li key={f.path}>
                <code>{f.path}</code>{' '}
                {f.action === 'create' ? 'à créer' : f.action === 'keep' ? 'version de l’équipe conservée' : 'déjà installé'}
              </li>
            ))}
          </ul>
        </details>
      )}
    </>
  );
}

function RecapCard({
  id,
  steps,
  answers,
  norms,
  summaries,
  onGo,
}: {
  id: ChapterId;
  steps: Step[];
  answers: Answers;
  norms: Record<string, NormDraft>;
  summaries: Record<string, string>;
  onGo: (key: string) => void;
}) {
  const c = CHAPTERS.find((x) => x.id === id)!;
  const own = steps.filter((s) => s.chapter === id);
  if (!own.length) return null;
  return (
    <article className="onb-recap-card">
      <header className="row between">
        <h3>{c.title}</h3>
        <Button size="small" variant="ghost" icon="edit" onClick={() => onGo(own[0]!.key)} aria-label={`Modifier : ${c.title}`}>
          Modifier
        </Button>
      </header>
      <dl>
        {own.map((s) =>
          s.kind === 'norm' ? (
            <div key={s.key} className="onb-recap-row">
              <dt>{NORM_FR[s.norm!] ?? s.norm}</dt>
              <dd>
                {norms[s.norm!]?.answer === 'yes'
                  ? 'règles incluses'
                  : norms[s.norm!]?.answer === 'no'
                    ? `règles écartées (${norms[s.norm!]?.by})`
                    : 'sans réponse'}
              </dd>
            </div>
          ) : (
            <div key={s.key} className="onb-recap-row">
              <dt lang={stepCopy(s.question!).lang}>{shortTitle(s.question!)}</dt>
              <dd>{summaries[s.question!.id] ?? answerText(s.question!, answers[s.question!.id])}</dd>
            </div>
          ),
        )}
      </dl>
    </article>
  );
}

/** The themes left to their recommended settings, each with what it keeps and a way to set it after all. */
function KeptTopics({
  kept,
  custom,
  onTopic,
}: {
  kept: ChapterId[];
  custom: { topic: ChapterId; value: string }[];
  onTopic: (id: ChapterId) => void;
}) {
  return (
    <article className="onb-recap-card onb-kept-topics" aria-labelledby="onb-kept-topics">
      <h3 id="onb-kept-topics">
        {custom.length > 0 ? 'Réglages conservés dans le brouillon' : 'Réglages recommandés, gardés sans question'}
      </h3>
      <p className="tiny muted">
        Tu peux régler un thème maintenant, ou plus tard avec <code>openguildkit profile</code>.
      </p>
      <ul className="plain stack tight">
        {kept.map((id) => (
          <li key={id} className="row onb-kept-topic">
            <span className="grow">
              <strong>{TOPIC_CARDS[id]!.title}</strong>
              <span className="tiny muted block">
                {custom
                  .filter((q) => q.topic === id)
                  .map((q) => q.value)
                  .join(' · ') || `Gardé : ${TOPIC_CARDS[id]!.keeps}.`}
              </span>
            </span>
            <Button size="small" variant="ghost" icon="edit" onClick={() => onTopic(id)} aria-label={`Régler : ${TOPIC_CARDS[id]!.title}`}>
              Régler
            </Button>
          </li>
        ))}
      </ul>
    </article>
  );
}

const SHORT: Record<string, string> = {
  name: 'Nom',
  sector: 'Secteur',
  stack: 'Technologies',
  components: 'Composants',
  roles: 'Métiers',
  personal_data: 'Données personnelles',
  people_decisions: 'Décisions sur des personnes',
  patterns: 'Modèles',
  packs: 'Packs en plus',
  boards: 'Expertises',
  research: 'Recherche',
  host: 'Agent',
  guard: 'Garde-fou',
  tools: 'Outils',
  checks: 'Vérifications',
  conventions: 'Règles maison',
};
const shortTitle = (q: SetupQuestion) => SHORT[q.id] ?? stepCopy(q).title;

/** Which of two contradicting packs to keep, and why: the `resolutions` entry `init` requires. */
function ConflictChoice({ conflict, onResolve }: { conflict: Conflict; onResolve: (r: NonNullable<Conflict['resolution']>) => void }) {
  const [keep, setKeep] = useState<string[]>([]);
  const [reason, setReason] = useState('');
  const name = conflict.packs.join(' / ');
  return (
    <fieldset className="card onb-conflict" data-conflict={conflict.packs.join('+')}>
      <legend>
        <strong>{name}</strong>
      </legend>
      <div className="row">
        {conflict.packs.map((p) => (
          <Checkbox
            key={p}
            label={<span className="mono">{p}</span>}
            checked={keep.includes(p)}
            onChange={() => setKeep(keep.includes(p) ? keep.filter((x) => x !== p) : [...keep, p])}
          />
        ))}
      </div>
      <TextField label="Pourquoi" value={reason} onChange={(e) => setReason(e.target.value)} />
      <Button
        size="small"
        disabled={!keep.length || !reason.trim()}
        onClick={() => onResolve({ packs: conflict.packs, keep, reason: reason.trim() })}
      >
        Garder {keep.length ? keep.join(' et ') : '…'}
      </Button>
    </fieldset>
  );
}

function PlanSummary({ plan, onPatterns }: { plan: Plan; onPatterns?: () => void }) {
  return (
    <div className="stack">
      {plan.rule_warning && (
        <Notice tone="warn" title="Beaucoup de règles :">
          <En>{plan.rule_warning}</En>{' '}
          {onPatterns && (
            <button type="button" className="linklike" onClick={onPatterns}>
              Revoir les modèles
            </button>
          )}
        </Notice>
      )}
      {!!plan.regulations?.length && (
        <details className="onb-more">
          <summary>Références incluses ({plan.regulations.length})</summary>
          <ul className="plain stack tight">
            {plan.regulations.map((r) => (
              <li key={r.id} className="onb-plan-row">
                <Icon name="shield" size={14} /> <strong>{NORM_FR[r.id] ?? r.title}</strong> <En className="tiny muted block">{r.asks}</En>
              </li>
            ))}
          </ul>
        </details>
      )}
      {!!plan.patterns?.length && (
        <details className="onb-more">
          <summary>Modèles de travail ({plan.patterns.length})</summary>
          <ul className="plain onb-plan-patterns">
            {plan.patterns.map((p) => (
              <li key={p.id}>
                <strong lang="en">{p.title}</strong> <Badge>{p.rules} règle(s)</Badge>
                <span className="tiny muted block">{reasonText(p.reason)}</span>
              </li>
            ))}
          </ul>
        </details>
      )}
      {!!plan.declined?.length && (
        <p className="small">
          <strong>Règles écartées :</strong>{' '}
          {plan.declined.map((d) => `${NORM_FR[d.id] ?? d.id}${d.by ? ` (${d.by} : ${d.reason})` : ''}`).join(' · ')}
        </p>
      )}
      <details className="onb-more">
        <summary>Les {plan.packs.length} packs de règles et leur origine</summary>
        <RulePlanPacks packs={plan.packs} />
      </details>
      {openConflicts(plan).length > 0 && (
        <Notice tone="danger" title="Des packs se contredisent.">
          Choisis ci-dessous lesquels garder : la guilde n’installe pas un profil dont les packs se contredisent.
        </Notice>
      )}
      {plan.checks.length === 0 && (
        <p className="small">
          Aucune commande de test choisie. <code>task verify</code> ne lancera aucun test du projet.
        </p>
      )}
      {plan.checks.length > 0 && (
        <p className="small rule-checks">
          <strong>
            Commandes retenues pour <code>task verify</code>, non exécutées à l’installation :
          </strong>{' '}
          {plan.checks.map((c) => (
            <code key={c}>{c} </code>
          ))}
        </p>
      )}
    </div>
  );
}
