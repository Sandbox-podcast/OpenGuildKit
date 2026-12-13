/**
 * The screens of the guided setup around the questions: a proposed norm, and the panel that shows the guild taking
 * shape as the answers change.
 */
import { useState } from 'react';
import { Badge } from '@/shared/ui/core';
import { Icon } from '@/shared/pixel/icons';
import { Recommended } from '@/shared/ui/tip';
import { GUARD, NORM_FR, reasonLabel } from '../labels';
import { En, ExternalLink } from '../parts';
import type { NormDraft } from '../setup';
import { DECLINE_REASONS, GUARD_CARDS, HOST_CARDS } from './copy';
import { OptionCards, useProblem } from './fields';
import type { Answers, CatalogNorm } from './journey';

export const roomImage = (room: string) => `./assets/rooms/${room}.webp`;

/**
 * One proposed norm: why it is proposed, what it covers, its sources, and a yes or a no with who and why. Yes is the
 * advised answer; a no names its decider, the person remembered on this browser by default, and takes a ready reason
 * in one click.
 */
export function NormStep({
  norm,
  reasons,
  rules,
  draft,
  decider,
  onChange,
}: {
  norm: CatalogNorm | undefined;
  id: string;
  reasons: string[];
  rules?: number;
  draft: NormDraft | undefined;
  decider: string;
  onChange: (draft: NormDraft) => void;
}) {
  const byProblem = useProblem(!draft?.by?.trim());
  const reasonProblem = useProblem(!draft?.reason?.trim());
  if (!norm) return null;
  const why = reasons.map((r) => reasonLabel(r) ?? r).join(' · ');
  return (
    <div className="stack" data-norm={norm.id}>
      <div className="onb-norm-head">
        <Badge tone="warning" icon="shield">
          Suggestion liée à : {why || 'ton profil'}
        </Badge>
        {rules !== undefined && <Badge>{rules} règle(s)</Badge>}
        <span className="mono tiny muted">{norm.id}</span>
      </div>
      {norm.help && (
        <details className="onb-more">
          <summary>Portée de la référence</summary>
          <En block>{norm.help}</En>
        </details>
      )}
      {!!norm.sources?.length && (
        <ul className="plain onb-sources">
          {norm.sources.map((s) => (
            <li key={s.url}>
              <ExternalLink href={s.url}>{s.title}</ExternalLink>
            </li>
          ))}
        </ul>
      )}
      <OptionCards
        legend="Inclure les règles proposées ?"
        name={`norm-${norm.id}`}
        invalid={!draft}
        value={draft?.answer}
        onChange={(answer) =>
          onChange(answer === 'yes' ? { answer: 'yes' } : { answer: 'no', by: draft?.by ?? decider, reason: draft?.reason ?? '' })
        }
        options={[
          {
            id: 'yes',
            title: 'Inclure les règles proposées',
            text: 'Elles guideront l’agent sur les tâches concernées.',
            badge: <Recommended />,
            tip: 'Ce réglage ajoute des consignes. Il ne détermine pas les obligations du projet.',
          },
          {
            id: 'no',
            title: 'Ne pas les inclure',
            text: 'Indique qui décide et pourquoi, puis confirme au terminal.',
            tip: 'Écarter ces règles réduit la protection. Le profil garde la trace de cette décision.',
          },
        ]}
      />
      {draft?.answer === 'no' && (
        <div className="grid-2 onb-decline">
          <div className="field">
            <label htmlFor={`by-${norm.id}`}>Responsable de la décision</label>
            <input
              id={`by-${norm.id}`}
              value={draft.by ?? ''}
              onChange={(e) => onChange({ ...draft, by: e.target.value })}
              autoComplete="off"
              {...byProblem}
            />
            <p className="hint">Tes initiales ou le nom de l’équipe seront inscrits dans le profil.</p>
          </div>
          <div className="field">
            <label htmlFor={`why-${norm.id}`}>Pourquoi</label>
            <input
              id={`why-${norm.id}`}
              value={draft.reason ?? ''}
              onChange={(e) => onChange({ ...draft, reason: e.target.value })}
              {...reasonProblem}
            />
            <p className="hint">Une phrase, relue plus tard par l’équipe et l’auditeur. Choisis-en une ou écris la tienne :</p>
            <div className="onb-suggest">
              {DECLINE_REASONS.map((reason) => (
                <button
                  key={reason}
                  type="button"
                  className="chip onb-chip-add"
                  aria-pressed={draft.reason === reason}
                  onClick={() => onChange({ ...draft, reason })}
                >
                  {reason}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

/** A number that shows how it moved since the previous value. */
function Delta({ value }: { value: number | undefined }) {
  const [previous, setPrevious] = useState(value);
  const [delta, setDelta] = useState(0);
  if (value !== previous) {
    if (value !== undefined && previous !== undefined) setDelta(value - previous);
    setPrevious(value);
  }
  if (!delta) return null;
  return (
    <span key={`${value}`} className={`onb-delta ${delta > 0 ? 'up' : 'down'}`}>
      {delta > 0 ? `+${delta}` : delta}
    </span>
  );
}

/** What the answers already bring: the rules, the patterns, the laws decided, the agent and its guard. */
export function LivePanel({
  answers,
  proposed,
  ruleCount,
  pending: calculating,
  unavailable,
  decided,
  patternsKept,
  catalogNorms,
}: {
  answers: Answers;
  proposed: string[];
  ruleCount: number | undefined;
  pending: boolean;
  unavailable: boolean;
  decided: Record<string, NormDraft>;
  patternsKept: number | undefined;
  catalogNorms: CatalogNorm[];
}) {
  const accepted = proposed.filter((id) => decided[id]?.answer === 'yes');
  const declined = proposed.filter((id) => decided[id]?.answer === 'no');
  const pending = proposed.filter((id) => !decided[id]);
  const host = answers.host === 'other' ? 'Intégration manuelle' : (HOST_CARDS[String(answers.host)]?.title ?? 'À choisir');
  const guard = GUARD_CARDS[String(answers.guard ?? 'observe')]?.title ?? GUARD[String(answers.guard)] ?? '';
  const title = (id: string) => NORM_FR[id] ?? catalogNorms.find((n) => n.id === id)?.title ?? id;
  return (
    <aside className="onb-live" aria-label="Aperçu du harnais">
      <div className="onb-live-art" style={{ backgroundImage: `url(${roomImage('forge')})` }} aria-hidden />
      <h2 className="onb-live-title pixel-font">Aperçu du harnais</h2>
      <div className="onb-live-count" aria-live="polite">
        <span className="onb-live-number">{ruleCount ?? '—'}</span>
        <Delta value={ruleCount} />
        <span className="small muted">
          {unavailable ? (
            'Aperçu indisponible'
          ) : calculating ? (
            'Calcul des règles…'
          ) : ruleCount === undefined ? (
            'Nombre de règles à confirmer dans le plan.'
          ) : (
            <>
              {ruleCount === 1 ? 'règle prévue' : 'règles prévues'}
              {pending.length === 1
                ? ' si tu inclus la proposition en attente'
                : pending.length > 1
                  ? ` si tu inclus les ${pending.length} propositions en attente`
                  : ''}
            </>
          )}
        </span>
      </div>
      <dl className="onb-live-list">
        <dt>Projet</dt>
        <dd>{String(answers.name ?? '') || '…'}</dd>
        <dt>Tests du projet</dt>
        <dd>{Array.isArray(answers.checks) && answers.checks.length ? answers.checks.length : 'Aucun choisi'}</dd>
        <dt>Modèles</dt>
        <dd>{patternsKept ?? '…'}</dd>
        <dt>Références</dt>
        <dd>
          {proposed.length === 0 ? (
            <span className="muted">aucune proposée</span>
          ) : (
            <ul className="plain stack tight">
              {accepted.map((id) => (
                <li key={id} className="onb-law yes">
                  <Icon name="check" size={12} /> {title(id)}
                </li>
              ))}
              {declined.map((id) => (
                <li key={id} className="onb-law no">
                  <Icon name="cross" size={12} /> {title(id)}
                </li>
              ))}
              {pending.map((id) => (
                <li key={id} className="onb-law pending">
                  <Icon name="clock" size={12} /> {title(id)}
                </li>
              ))}
            </ul>
          )}
        </dd>
        <dt>Agent</dt>
        <dd>{host}</dd>
        <dt>Garde-fou demandé</dt>
        <dd>{guard}</dd>
      </dl>
      <p className="tiny muted onb-live-foot">
        <Icon name="lock" size={12} /> Le plan détaille les fichiers et les contrôles disponibles.
      </p>
    </aside>
  );
}
