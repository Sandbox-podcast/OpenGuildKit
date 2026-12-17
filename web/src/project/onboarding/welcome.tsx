/**
 * The first screens of the guided setup: choose who the project is for, or customise its optional chapters.
 */
import { useState } from 'react';
import { Brand } from '@/shared/Brand';
import { Button } from '@/shared/ui/core';
import { Icon } from '@/shared/pixel/icons';
import { currentSession, terminalCommand } from '../api';
import { CommandLine } from '../parts';
import { TOPIC_CARDS, stepTitle } from './copy';
import type { Provenance } from './draft';
import { DraftSaveError, ToggleCards, type DraftFailure } from './fields';
import { ProvenanceList } from './harness';
import {
  TOPIC_IDS,
  detectedComponents,
  detectedTechnologies,
  topicQuestions,
  type ChapterId,
  type SetupQuestion,
  type Step,
  type Usage,
} from './journey';
import { roomImage } from './panels';

const PATHS = [
  { id: 'individual', icon: 'user', title: 'Individuel', text: 'Mon projet et mon agent, sur un seul écran.' },
  { id: 'team', icon: 'guild', title: 'Équipe', text: 'Nos métiers, nos outils et nos tests en commun.' },
  {
    id: 'enterprise',
    icon: 'council',
    title: 'Entreprise',
    text: 'En plus, les règles partagées, les expertises et les sources autorisées.',
  },
] as const;

/** New setups start with usage; returning users can resume or adjust the scope of questions. */
export function Welcome({
  resume,
  questions,
  path,
  onUsage,
  onPersonalise,
  onResume,
  onRestart,
  busy,
  existing,
  provenance,
  source,
  failure,
  onImport,
}: {
  resume: Step | undefined;
  questions: SetupQuestion[];
  path: string;
  onUsage: (id: Usage) => void;
  onPersonalise: () => void;
  onResume: (key: string) => void;
  onRestart: () => void;
  busy: boolean;
  existing: string[];
  provenance: Provenance[];
  source?: string;
  failure: DraftFailure | null;
  onImport: (file: File) => void;
}) {
  const name = currentSession()?.project.name;
  const [reset, setReset] = useState(false);
  const tech = detectedTechnologies(questions);
  const checks = questions.find((q) => q.id === 'checks')?.proposed?.length ?? 0;
  return (
    <div className="onb onb-welcome">
      <div className="onb-welcome-art" style={{ backgroundImage: `url(${roomImage('royaume')})` }} aria-hidden />
      <main className="onb-welcome-card onb-entry" id="main">
        <header className="onb-entry-cover" style={{ backgroundImage: `url(${roomImage('royaume')})` }}>
          <Brand size="hero" />
          <div className="onb-deposit">
            <span className="onb-label">Dépôt local</span>
            <strong>{name}</strong>
            {(tech.length > 0 || checks > 0) && (
              <div className="onb-signals small">
                {tech.slice(0, 4).map((t) => (
                  <span key={t}>{t}</span>
                ))}
                {tech.length > 4 && <span>+ {tech.length - 4}</span>}
                {checks > 0 && (
                  <span>
                    {checks} commande{checks > 1 ? 's' : ''} à examiner
                  </span>
                )}
              </div>
            )}
          </div>
        </header>
        <div className="onb-entry-content">
          <h1 className="onb-welcome-title" tabIndex={-1}>
            Pour qui configures-tu OpenGuildKit ?
          </h1>
          <p className="onb-welcome-lead">Tu pourras ajuster chaque réglage avant de valider le plan.</p>
          {source && (
            <p className="small">
              Le brouillon reprend le profil d’équipe <strong>{source}</strong>.
            </p>
          )}
          <DraftSaveError error={failure} />
          {resume && (
            <div className="onb-resume">
              <Icon name="history" size={16} />
              <span className="grow">
                Tu avais commencé le parcours {path}.<br />
                <strong>{resume.kind === 'review' ? 'Vérifier le plan' : stepTitle(resume)}</strong>
              </span>
              <Button variant="primary" disabled={busy} onClick={() => onResume(resume.key)}>
                Reprendre
              </Button>
              {!reset ? (
                <Button size="small" variant="ghost" disabled={busy} busy={busy} onClick={() => setReset(true)}>
                  Effacer mes réponses
                </Button>
              ) : (
                <div className="row" role="group" aria-label="Effacer le brouillon">
                  <span className="small">Toutes les réponses du projet seront perdues.</span>
                  <Button size="small" onClick={() => setReset(false)}>
                    Annuler
                  </Button>
                  <Button
                    size="small"
                    variant="ghost"
                    disabled={busy}
                    onClick={() => {
                      setReset(false);
                      onRestart();
                    }}
                  >
                    Confirmer l’effacement
                  </Button>
                </div>
              )}
            </div>
          )}
          <div className="onb-welcome-paths" role="group" aria-label="Usage du projet">
            {PATHS.map(({ id, icon, title, text }) => (
              <button type="button" className="onb-path" key={id} disabled={busy} onClick={() => onUsage(id)}>
                <Icon name={icon} size={20} />
                <strong>{title}</strong>
                <span>{text}</span>
              </button>
            ))}
          </div>
          <div className="row onb-welcome-later">
            <Button size="small" variant="ghost" disabled={busy} onClick={onPersonalise}>
              Personnaliser
            </Button>
            <span className="small muted">
              {resume ? 'Changer d’usage conserve tes réponses.' : 'Choisis toi-même les thèmes à régler.'}
            </span>
          </div>
          {provenance.length > 0 ? (
            <ProvenanceList items={provenance} />
          ) : (
            existing.length > 0 && (
              <p className="small">
                Réglages et consignes détectés dans ce dépôt : <code>{existing.join(', ')}</code>.
              </p>
            )
          )}
          <details className="onb-more">
            <summary>Importer un profil d’équipe</summary>
            <label htmlFor="onb-team-profile">
              Fichier de réponses produit par <code>openguildkit profile export</code>
            </label>
            <input
              id="onb-team-profile"
              disabled={busy}
              type="file"
              accept=".json,application/json"
              onChange={(event) => {
                const profile = event.target.files?.[0];
                if (profile) onImport(profile);
              }}
            />
          </details>
          <details className="onb-more onb-terminal">
            <summary>Tu préfères le terminal ou ton agent ?</summary>
            <p className="small">Toutes les questions dans ton terminal :</p>
            <CommandLine command={terminalCommand(['init'])} label="Commande d’installation" />
            <p className="small">Avec la skill OpenGuildKit, demande à ton agent de configurer le projet.</p>
          </details>
        </div>
      </main>
    </div>
  );
}

/** The themes of a personalised setup: each adds its questions, and one left out keeps its recommended defaults. */
export function TopicPicker({
  questions,
  initial,
  count,
  onStart,
  onExpress,
  onBack,
}: {
  questions: SetupQuestion[];
  initial: ChapterId[];
  /** How many questions the path asks with these themes. */
  count: (topics: ChapterId[]) => number;
  onStart: (topics: ChapterId[]) => void;
  onExpress: () => void;
  onBack: () => void;
}) {
  const [chosen, setChosen] = useState<string[]>(initial);
  const components = detectedComponents(questions).length > 0;
  const titles = (id: ChapterId) =>
    topicQuestions(questions, id)
      .filter((q) => (q.id === 'stack' ? !components : q.id === 'components' ? components : true))
      .map((q) => stepTitle({ key: `q:${q.id}`, kind: 'question', chapter: id, question: q }));
  const topics = TOPIC_IDS.filter((id) => chosen.includes(id));
  const total = count(topics);
  const numberOfQuestions = (n: number) => (n === 1 ? '1 question' : `${n} questions`);
  const options = TOPIC_IDS.filter((id) => titles(id).length > 0).map((id) => ({
    id,
    title: TOPIC_CARDS[id]!.title,
    text: TOPIC_CARDS[id]!.text,
    aside: chosen.includes(id) ? `${numberOfQuestions(titles(id).length)} en plus` : `Par défaut : ${TOPIC_CARDS[id]!.keeps}.`,
    tip: `${numberOfQuestions(titles(id).length)} : ${titles(id).join(', ')}.`,
  }));
  return (
    <div className="onb onb-welcome">
      <div className="onb-welcome-art" style={{ backgroundImage: `url(${roomImage('guilde')})` }} aria-hidden />
      <main className="onb-welcome-card onb-topics" id="main">
        <p className="onb-counter tiny muted">Parcours personnalisé</p>
        <h1 className="onb-welcome-title" tabIndex={-1}>
          Que veux-tu régler toi-même ?
        </h1>
        <p className="onb-welcome-lead">
          Tu valideras le projet, les données, les règles proposées et ton agent. Coche seulement les options à affiner. Tu pourras revoir
          chaque choix dans le plan.
        </p>
        <ToggleCards legend="Thèmes à régler" name="topics" options={options} value={chosen} onChange={setChosen} />
        <div className="row onb-topics-all">
          <Button size="small" variant="ghost" onClick={() => setChosen(chosen.length === options.length ? [] : options.map((o) => o.id))}>
            {chosen.length === options.length ? 'Tout décocher' : 'Tout cocher'}
          </Button>
          <Button size="small" variant="ghost" onClick={onExpress}>
            Plutôt l’express
          </Button>
        </div>
        <div className="onb-nav onb-topics-nav">
          <Button variant="ghost" icon="chevron" className="onb-back" onClick={onBack}>
            Retour
          </Button>
          <span className="small muted grow" role="status">
            {numberOfQuestions(total)} {total === 1 ? 'prévue' : 'prévues'} à ce stade. Le nombre évolue selon tes réponses.
          </span>
          <Button variant="primary" onClick={() => onStart(topics)}>
            Commencer
          </Button>
        </div>
      </main>
    </div>
  );
}
