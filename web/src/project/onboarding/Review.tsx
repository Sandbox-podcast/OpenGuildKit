/**
 * The seal of the guided setup: every answer by chapter, with a way back to change it, the plan `preview` computes from
 * them (patterns and why, laws, packs, conflicts), the files `init` will write, and the button that writes them.
 */
import { useCallback, useState } from 'react';
import { Badge, Button, Checkbox, Notice, TextField } from '@/shared/ui/core';
import { Icon } from '@/shared/pixel/icons';
import { run, type ApiError } from '../api';
import { NORM_FR, SECTOR_FR } from '../labels';
import { CommandLine, En, ErrorNotice, Q } from '../parts';
import { useQuery } from '../query';
import { setupChoice, type NormDraft } from '../setup';
import type { RulePlan } from '../types';
import { GUARD_CARDS, HOST_CARDS, RESEARCH_CARDS, TOPIC_CARDS, reasonText, stepCopy } from './copy';
import type { HostControl } from './draft';
import { ControlGroups, HumanActions, WeakeningNotice } from './harness';
import { CHAPTERS, type Answers, type ChapterId, type SetupQuestion, type Step } from './journey';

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
  blocked,
  summaries,
  kept,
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
  blocked: Step | null;
  /** The words of an answer the page keeps apart from the answers: the patterns kept, the components detected. */
  summaries: Record<string, string>;
  /** The themes the path did not ask, which keep their recommended settings. */
  kept: ChapterId[];
  /** Asks a kept theme's questions after all. */
  onTopic: (id: ChapterId) => void;
  onGo: (key: string) => void;
  onAnswer: (id: string, value: unknown) => void;
  onInstall: (confirmation: string) => void;
  busy: boolean;
  error: ApiError | null;
  express: boolean;
}) {
  const plan = useQuery<Plan | null>(
    blocked ? null : `onboarding-plan:${file}`,
    useCallback(async () => {
      await prepare();
      return (await run<Plan>(['onboarding', '--preview', '--json'])).json;
    }, [prepare]),
  );
  const resolutions = Array.isArray(answers.resolutions) ? (answers.resolutions as Conflict['resolution'][]) : [];
  const conflicted = !!plan.data && openConflicts(plan.data).length > 0;
  return (
    <div className="stack onb-review">
      <section aria-labelledby="onb-recap">
        <h2 id="onb-recap" className="onb-section-title">
          Tes réponses
        </h2>
        {express && (
          <p>
            Nom du projet · <strong>{plan.data?.name ?? String(answers.name ?? '')}</strong>
          </p>
        )}
        <div className="onb-recap">
          {CHAPTERS.filter((c) => c.id !== 'sceau').map((c) => (
            <RecapCard key={c.id} id={c.id} steps={steps} answers={answers} norms={norms} summaries={summaries} onGo={onGo} />
          ))}
        </div>
        {kept.length > 0 && <KeptTopics kept={kept} onTopic={onTopic} />}
      </section>

      <section aria-labelledby="onb-plan">
        <h2 id="onb-plan" className="onb-section-title">
          Le plan des règles
        </h2>
        {blocked ? (
          <Notice tone="warn" title="Il reste une réponse.">
            Le plan se calcule quand chaque question obligatoire et chaque loi proposée ont leur réponse.{' '}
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
        <h2 id="onb-files" className="onb-section-title">
          Fichiers et contrôles du harnais
        </h2>
        {plan.data && (
          <p className="small">
            {plan.data.organization_policy && (
              <>
                Politique de l’organisation · <code>{plan.data.organization_policy.slice(0, 12)}</code>
                <br />
              </>
            )}
            {plan.data.guard && <>Garde-fou · {GUARD_CARDS[plan.data.guard]?.title ?? plan.data.guard}. </>}
            {plan.data.hook_available
              ? 'OpenGuildKit installera les hooks du projet et vérifiera leurs réglages. L’agent peut demander de les examiner dans une nouvelle session.'
              : 'Pour cet hôte, le harnais fournit les consignes et la skill. Le contrôle avant fusion demande d’activer la CI du dépôt.'}
          </p>
        )}
        {plan.data?.host_issue && (
          <Notice tone="warn" title="Un réglage de l’agent demande ton intervention">
            <En>{plan.data.host_issue}</En>
            <Button size="small" onClick={plan.reload}>
              Relire les réglages
            </Button>
          </Notice>
        )}
        <ul className="plain onb-files">
          {plan.data?.files.map(({ path, action }) => (
            <li key={path}>
              <code>{path}</code>{' '}
              {
                {
                  create: 'à créer',
                  merge: 'à compléter',
                  replace: 'à remplacer',
                  keep: 'version de l’équipe conservée',
                  unchanged: 'déjà installé',
                }[action]
              }
            </li>
          ))}
        </ul>
        {plan.data && (
          <>
            <ControlGroups controls={plan.data.controls ?? []} host={HOST_CARDS[plan.data.host]?.title ?? plan.data.host} />
            <HumanActions actions={plan.data.human_actions ?? []} />
          </>
        )}
        <ErrorNotice error={error} title="Installation refusée" />
        {error?.command && <CommandLine command={error.command} label="Commande à taper dans ton terminal" />}
        {error && (
          <Button size="small" onClick={plan.reload}>
            Actualiser le plan
          </Button>
        )}
        {plan.data?.needs_terminal && plan.data.terminal_command ? (
          <WeakeningNotice weakens={plan.data.weakens} command={plan.data.terminal_command} onApplied={() => window.location.reload()} />
        ) : (
          <div className="row">
            <Button
              variant="primary"
              icon="flag"
              busy={busy}
              disabled={!!blocked || !plan.data || !!plan.error || conflicted || !!plan.data.host_issue || plan.data.needs_terminal}
              onClick={() => plan.data && onInstall(plan.data.confirm)}
            >
              {express ? 'Confirmer et installer' : 'Installer la guilde'}
            </Button>
            <span className="tiny muted">
              {express
                ? 'OpenGuildKit configure l’agent et vérifie le projet automatiquement.'
                : 'Ensuite : brancher ton agent et lancer ta première quête.'}
            </span>
          </div>
        )}
      </section>
    </div>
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
                  ? 'acceptée'
                  : norms[s.norm!]?.answer === 'no'
                    ? `refusée (${norms[s.norm!]?.by})`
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
function KeptTopics({ kept, onTopic }: { kept: ChapterId[]; onTopic: (id: ChapterId) => void }) {
  return (
    <article className="onb-recap-card onb-kept-topics" aria-labelledby="onb-kept-topics">
      <h3 id="onb-kept-topics">Réglages recommandés, gardés sans question</h3>
      <p className="tiny muted">
        Tu peux régler un thème maintenant, ou plus tard avec <code>openguildkit profile</code>.
      </p>
      <ul className="plain stack tight">
        {kept.map((id) => (
          <li key={id} className="row onb-kept-topic">
            <span className="grow">
              <strong>{TOPIC_CARDS[id]!.title}</strong>
              <span className="tiny muted block">Gardé : {TOPIC_CARDS[id]!.keeps}.</span>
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
  boards: 'Cerveaux',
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
      <div className="onb-plan-count">
        <span className="onb-live-number">{plan.rule_count ?? plan.packs.reduce((n, p) => n + p.rules.length, 0)}</span>
        <span className="small">règles en vigueur. Une tâche ne reçoit que celles qui la concernent.</span>
      </div>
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
        <div>
          <h3 className="onb-group">Lois acceptées</h3>
          <ul className="plain stack tight">
            {plan.regulations.map((r) => (
              <li key={r.id} className="onb-plan-row">
                <Icon name="shield" size={14} /> <strong>{NORM_FR[r.id] ?? r.title}</strong> <En className="tiny muted block">{r.asks}</En>
              </li>
            ))}
          </ul>
        </div>
      )}
      {!!plan.patterns?.length && (
        <div>
          <h3 className="onb-group">Modèles de travail</h3>
          <ul className="plain onb-plan-patterns">
            {plan.patterns.map((p) => (
              <li key={p.id}>
                <strong lang="en">{p.title}</strong> <Badge>{p.rules} règle(s)</Badge>
                <span className="tiny muted block">{reasonText(p.reason)}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
      {!!plan.declined?.length && (
        <p className="small">
          <strong>Refusées :</strong>{' '}
          {plan.declined.map((d) => `${NORM_FR[d.id] ?? d.id}${d.by ? ` (${d.by} : ${d.reason})` : ''}`).join(' · ')}
        </p>
      )}
      <details className="onb-more">
        <summary>Les {plan.packs.length} packs de règles et leur origine</summary>
        <ul className="plain stack tight rule-plan">
          {plan.packs.map((p) => (
            <li key={p.id} className="row between">
              <span>
                <strong lang="en">{p.title}</strong> <span className="mono tiny">{p.id}</span>
                <span className="tiny muted block" lang="en">
                  {p.provenance.join(' · ')}
                </span>
              </span>
              <Badge>{p.rules.length} règle(s)</Badge>
            </li>
          ))}
        </ul>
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
          <strong>Vérifications :</strong>{' '}
          {plan.checks.map((c) => (
            <code key={c}>{c} </code>
          ))}
        </p>
      )}
    </div>
  );
}
