/**
 * The screens of the guided setup around the questions: a proposed norm, and the panel that shows the guild taking
 * shape as the answers change.
 */
import { useState } from 'react';
import { Badge } from '@/shared/ui/core';
import { Icon } from '@/shared/pixel/icons';
import { Recommended } from '@/shared/ui/tip';
import { NORM_FR, reasonLabel } from '../labels';
import { En, ExternalLink } from '../parts';
import type { NormDraft } from '../setup';
import { DECLINE_REASONS, HOST_CARDS, previewGuard, previewLabel } from './copy';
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

/** One live region: the desktop rail becomes a keyboard-accessible disclosure above the form on small screens. */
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
  const [open, setOpen] = useState(false);
  const busy = calculating || unavailable;
  const count = busy ? undefined : ruleCount;
  const estimated = proposed.some((id) => !decided[id]);
  const host = answers.host === 'other' ? 'Intégration manuelle' : (HOST_CARDS[String(answers.host)]?.title ?? 'À choisir');
  const title = (id: string) => NORM_FR[id] ?? catalogNorms.find((n) => n.id === id)?.title ?? id;
  return (
    <aside
      className="onb-live"
      aria-label="Aperçu du harnais"
      onBlur={(e) => {
        if (e.relatedTarget && !e.currentTarget.contains(e.relatedTarget)) setOpen(false);
      }}
      onKeyDown={(e) => {
        if (e.key === 'Escape' && open) {
          e.currentTarget.querySelector('button')?.focus();
          setOpen(false);
        }
      }}
    >
      <div className="onb-live-art" style={{ backgroundImage: `url(${roomImage('forge')})` }} aria-hidden />
      <h2 className="onb-live-title pixel-font">Aperçu du harnais</h2>
      <button type="button" className="onb-peek" aria-expanded={open} aria-controls="onb-effects" onClick={() => setOpen(!open)}>
        Aperçu <span aria-hidden>{open ? '−' : '+'}</span>
      </button>
      <div className="onb-live-count" aria-live="polite" aria-atomic="true">
        {count !== undefined && <span className="onb-live-number">{count}</span>}
        <span className="small">{previewLabel(count, estimated, calculating, unavailable)}</span>
      </div>
      <div id="onb-effects" tabIndex={open ? 0 : undefined}>
        <dl className="onb-live-list">
          <dt>Projet</dt>
          <dd>{String(answers.name ?? '') || '…'}</dd>
          <dt>Agent</dt>
          <dd>{host}</dd>
          <dt>Garde-fou</dt>
          <dd>{previewGuard(answers.host, answers.guard)}</dd>
          <dt>Tests choisis</dt>
          <dd>{Array.isArray(answers.checks) ? answers.checks.length : 0}</dd>
          <dt>Modèles</dt>
          <dd>{busy ? '—' : (patternsKept ?? '…')}</dd>
          <dt>Références</dt>
          <dd>
            {busy ? (
              '—'
            ) : !proposed.length ? (
              'Aucune proposée'
            ) : (
              <ul className="plain stack tight">
                {proposed.map((id) => (
                  <li key={id}>
                    <strong>{decided[id]?.answer === 'yes' ? 'Retenue' : decided[id]?.answer === 'no' ? 'Écartée' : 'À décider'}</strong>
                    {' · '}
                    {title(id)}
                  </li>
                ))}
              </ul>
            )}
          </dd>
        </dl>
        <p className="small onb-live-foot">
          <Icon name="lock" size={12} />
          {estimated && count !== undefined ? 'Estimation avec les propositions en attente. ' : ''}
          Ce brouillon n’active aucun contrôle.
        </p>
      </div>
    </aside>
  );
}
