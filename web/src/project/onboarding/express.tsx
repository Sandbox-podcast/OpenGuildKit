/**
 * The express path on one screen: the essential questions as numbered choices, each with its help bubble, the laws
 * the answers propose with a way to accept them all, and what the recommended defaults set for the rest.
 */
import { useState, type ReactNode, type RefObject } from 'react';
import { Brand } from '@/shared/Brand';
import { Button } from '@/shared/ui/core';
import { currentSession, type ApiError } from '../api';
import { ErrorNotice } from '../parts';
import { stepCopy, stepTitle } from './copy';
import { FieldProblem } from './fields';
import { SetupSteps } from './harness';
import type { Step } from './journey';
import { QuestionTip } from './question';

function marked(step: string, issue: string | null, children: ReactNode) {
  return (
    <FieldProblem.Provider value={issue ? 'onb-problem' : null} key={step}>
      {issue && (
        <p className="onb-problem" role="alert" id="onb-problem">
          {issue}
        </p>
      )}
      {children}
    </FieldProblem.Provider>
  );
}

export function ExpressPage({
  steps,
  technologies,
  live,
  missing,
  draftStatus,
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
  technologies: string[];
  live: ReactNode;
  missing: Step[];
  draftStatus: string;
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
  const field = (key: string, body: ReactNode) => marked(key, key === missing[0]?.key ? problem : null, body);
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
      <main className={`onb-stage onb-express-stage ${confirming ? 'onb-confirm' : 'onb-questions'}`} id="main">
        {!confirming && live}
        <form
          ref={form}
          className="onb-card stack"
          noValidate
          onSubmit={(event) => {
            event.preventDefault();
            onSubmit();
          }}
        >
          <SetupSteps step={confirming ? 2 : 1} />
          <div className="row between onb-progress-info">
            <span className="onb-counter tiny">Étape {confirming ? 2 : 1} sur 3</span>
            <span className="tiny muted" role="status">
              {draftStatus}
            </span>
          </div>
          <h1 className="onb-title" tabIndex={-1} ref={heading}>
            {confirming ? 'Confirmer l’installation' : 'Configurer le harnais'}
          </h1>
          {confirming ? (
            review
          ) : (
            <>
              <p className="small muted">
                {asked.length} questions à choix
                {laws.length ? `, ${laws.length} ${laws.length > 1 ? 'réglementations' : 'réglementation'} à examiner` : ''}. Le plan reste
                modifiable avant l’installation.
              </p>
              <p className="small">
                <strong>Tu démarres en solo ?</strong> Ton dépôt local suffit. Le partage en équipe et les connecteurs sont facultatifs.
                Sans agent, choisis « Un autre agent, ou aucun » pour garder les consignes sans connexion.
              </p>
              {editing ? (
                field('q:name', nameField)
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
              <p className="small">
                {technologies.length ? (
                  <>
                    Technologies détectées : <strong>{technologies.slice(0, 4).join(', ')}</strong>
                    {technologies.length > 4 && ` et ${technologies.length - 4} de plus`}.
                  </>
                ) : (
                  <>
                    Aucune technologie détectée. Pour en déclarer, ouvre « Personnaliser des thèmes », puis « Technologies et composants ».
                  </>
                )}
              </p>
              {steps.map((step) => {
                if (step.key === 'q:name') return null;
                if (step.kind === 'question')
                  return <Section key={step.key} step={step} index={asked.indexOf(step) + 1} body={field(step.key, question(step))} />;
                if (step.kind !== 'norm') return null;
                return (
                  <div key={step.key} className="stack">
                    {step.key === firstLaw && (
                      <div className="onb-laws-head">
                        <h2 className="onb-section-title">Réglementations à examiner</h2>
                        <p className="small muted">
                          Tu choisis les consignes de l’agent, pas les lois qui s’appliquent. Si tu écartes des règles, indique qui décide
                          et pourquoi, puis confirme dans ton terminal.
                        </p>
                        {laws.length > 1 && pendingNorms > 0 && (
                          <Button size="small" icon="shield" onClick={onAcceptNorms}>
                            Inclure toutes les propositions en attente ({pendingNorms})
                          </Button>
                        )}
                      </div>
                    )}
                    {field(step.key, norm(step))}
                  </div>
                );
              })}
              <details className="onb-more onb-kept">
                <summary>Ce que l’express règle pour toi</summary>
                <p className="small">
                  Le dépôt aide à choisir les technologies, les outils et les modèles de règles. Le plan reprend aussi les réglages de ton
                  brouillon ou de ton profil d’équipe. Utilise « Personnaliser des thèmes » pour les modifier.
                </p>
              </details>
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
            <span className="grow tiny muted onb-unanswered" aria-live="polite">
              {!confirming &&
                !waiting &&
                !recommendError &&
                (missing.length ? (
                  <>
                    <span className="onb-status-detail">
                      {missing.length === 1 ? 'À compléter' : `${missing.length} réponses attendues`} : {stepTitle(missing[0]!)}
                    </span>
                    <span className="onb-status-short">{missing.length} à compléter</span>
                  </>
                ) : (
                  <>
                    <span className="onb-status-detail">Toutes les réponses obligatoires sont renseignées.</span>
                    <span className="onb-status-short">Complet</span>
                  </>
                ))}
            </span>
            {confirming && !waiting && !recommendError && (
              <Button
                size="small"
                variant="ghost"
                onClick={() => {
                  const files = document.getElementById('onb-files');
                  files?.focus({ preventScroll: true });
                  files?.scrollIntoView({ block: 'start' });
                }}
              >
                Fichiers et contrôles
              </Button>
            )}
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
