/**
 * The express path on one screen: the essential questions as numbered choices, each with its help bubble, the laws
 * the answers propose with a way to accept them all, and what the recommended defaults set for the rest.
 */
import { useState, type ReactNode, type RefObject } from 'react';
import { Brand } from '@/shared/Brand';
import { Button } from '@/shared/ui/core';
import { currentSession, type ApiError } from '../api';
import { ErrorNotice } from '../parts';
import { stepCopy } from './copy';
import type { Step } from './journey';
import { QuestionTip } from './question';

/** What express keeps for the questions it does not ask: the defaults of `init --questions`, said in a few words. */
const KEPT: [string, ReactNode][] = [
  ['Technologies', 'celles que montrent les manifestes du dépôt'],
  ['Métiers', 'aucun : la pile et le secteur choisissent les modèles'],
  ['Modèles et packs de règles', 'la présélection recommandée pour ta pile et ton secteur'],
  ['Conseil', 'tous les cerveaux, convoqués seulement quand un changement les concerne'],
  ['Recherche', 'les sources du projet ; une recherche publique se décide tâche par tâche'],
  ['Garde-fou', 'le plan précise si ton agent peut appliquer les contrôles du projet'],
  ['Outils', 'ceux que le dépôt montre'],
];

export function ExpressPage({
  steps,
  name,
  nameField,
  checks,
  review,
  confirming,
  question,
  norm,
  pendingNorms,
  onAcceptNorms,
  waiting,
  recommendError,
  onRetry,
  problem,
  draftError,
  onSubmit,
  onBack,
  onPersonalise,
  heading,
  form,
}: {
  steps: Step[];
  name: string;
  nameField: ReactNode;
  checks?: ReactNode;
  review: ReactNode;
  confirming: boolean;
  question: (step: Step) => ReactNode;
  norm: (step: Step) => ReactNode;
  /** The proposed laws still without an answer, which "accept them all" answers yes. */
  pendingNorms: number;
  onAcceptNorms: () => void;
  waiting: boolean;
  recommendError?: ApiError;
  onRetry: () => void;
  problem: string | null;
  draftError: string | null;
  onSubmit: () => void;
  onBack: () => void;
  onPersonalise: () => void;
  heading: RefObject<HTMLHeadingElement | null>;
  form: RefObject<HTMLFormElement | null>;
}) {
  const [editing, setEditing] = useState(!name.trim());
  const asked = steps.filter((s) => s.kind === 'question' && s.key !== 'q:name');
  const laws = steps.filter((s) => s.kind === 'norm');
  const firstLaw = laws[0]?.key;
  return (
    <div className="onb">
      <header className="onb-top">
        <Brand />
        <span className="onb-top-project">
          Installation express de <strong>{currentSession()?.project.name}</strong>
        </span>
        <span className="grow" />
        {!confirming && (
          <Button size="small" variant="ghost" onClick={onPersonalise}>
            Personnaliser des thèmes
          </Button>
        )}
      </header>
      <main className="onb-stage onb-express-stage" id="main">
        <form
          ref={form}
          className="onb-card stack"
          noValidate
          onSubmit={(event) => {
            event.preventDefault();
            onSubmit();
          }}
        >
          <p className="onb-counter tiny muted">Étape {confirming ? 2 : 1} sur 3</p>
          <h1 className="onb-title" tabIndex={-1} ref={heading}>
            {confirming ? 'Confirmer l’installation' : 'Répondre aux questions'}
          </h1>
          {confirming ? (
            review
          ) : (
            <>
              <p>
                {asked.length} questions à choix{laws.length ? `, puis ${laws.length} loi(s) à confirmer` : ''}. Le reste prend les réglages
                recommandés : tu les verras dans le plan avant d’installer.
              </p>
              {editing ? (
                nameField
              ) : (
                <div className="row">
                  <span>
                    Nom du projet · <strong>{name}</strong>
                  </span>
                  <Button
                    size="small"
                    onClick={() => {
                      setEditing(true);
                      requestAnimationFrame(() => form.current?.querySelector<HTMLInputElement>('#onb-name')?.focus());
                    }}
                  >
                    Modifier le nom
                  </Button>
                </div>
              )}
              <details className="onb-more onb-kept">
                <summary>Ce que l’express règle pour toi</summary>
                <dl className="onb-live-list">
                  {KEPT.map(([what, kept]) => (
                    <div key={what} className="onb-kept-row">
                      <dt>{what}</dt>
                      <dd>{kept}</dd>
                    </div>
                  ))}
                </dl>
              </details>
              {steps.map((step) => {
                if (step.key === 'q:name') return null;
                if (step.kind === 'question')
                  return <Section key={step.key} step={step} index={asked.indexOf(step) + 1} body={question(step)} />;
                if (step.kind !== 'norm') return null;
                return (
                  <div key={step.key} className="stack">
                    {step.key === firstLaw && (
                      <div className="onb-laws-head">
                        <h2 className="onb-section-title">Les lois que tes réponses proposent</h2>
                        <p className="small muted">
                          Rien n’est actif sans l’accord d’une personne. Garder une loi est la réponse protectrice ; un refus nomme qui
                          décide et pourquoi, et se confirme dans ton terminal.
                        </p>
                        {laws.length > 1 && pendingNorms > 0 && (
                          <Button size="small" icon="shield" onClick={onAcceptNorms}>
                            Accepter les {pendingNorms} lois sans réponse
                          </Button>
                        )}
                      </div>
                    )}
                    {norm(step)}
                  </div>
                );
              })}
              {checks && (
                <details className="onb-more">
                  <summary>Choisir les vérifications du projet (facultatif)</summary>
                  <p className="small">
                    Vérifie chaque commande avant de la retenir. Seules les commandes choisies seront lancées par <code>task verify</code>.
                  </p>
                  {checks}
                </details>
              )}
              {waiting && !recommendError && <p role="status">Recherche des règles applicables…</p>}
              <ErrorNotice error={recommendError} title="Impossible de déterminer les règles applicables" />
              {recommendError && <Button onClick={onRetry}>Réessayer</Button>}
            </>
          )}
          {problem && (
            <p className="onb-problem" role="alert">
              {problem}
            </p>
          )}
          {draftError && (
            <p className="onb-problem" role="alert">
              Impossible d’enregistrer le brouillon. {draftError}{' '}
              <button type="button" className="linklike" onClick={() => window.location.reload()}>
                Relire le brouillon du projet
              </button>
            </p>
          )}
          <div className="onb-nav">
            <Button variant="ghost" onClick={onBack}>
              Retour
            </Button>
            <span className="grow" />
            {!confirming && (
              <Button type="submit" variant="primary" disabled={waiting || !!recommendError}>
                Voir le plan
              </Button>
            )}
          </div>
        </form>
      </main>
    </div>
  );
}

/** One question of the express screen: its number, its title with why it is asked, a precision, and its choices. */
function Section({ step, index, body }: { step: Step; index: number; body: ReactNode }) {
  const question = step.question!;
  const copy = stepCopy(question);
  return (
    <section aria-labelledby={`express-${question.id}`}>
      <h2 className="onb-section-title">
        <span className="onb-section-number">{index}.</span>{' '}
        <span id={`express-${question.id}`} lang={copy.lang}>
          {copy.title}
        </span>
        <QuestionTip q={question} />
      </h2>
      {copy.detail && <p className="small muted">{copy.detail}</p>}
      {body}
    </section>
  );
}
