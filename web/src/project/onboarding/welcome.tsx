/**
 * The first screens of the guided setup: the welcome, which offers the express path or a personalised one, and the
 * choice of the themes a personalised setup sets itself; the others keep their recommended defaults.
 */
import { useState } from 'react';
import { Brand } from '@/shared/Brand';
import { Button } from '@/shared/ui/core';
import { Icon } from '@/shared/pixel/icons';
import { Recommended } from '@/shared/ui/tip';
import { currentSession, terminalCommand } from '../api';
import { CommandLine } from '../parts';
import { TOPIC_CARDS, stepTitle } from './copy';
import type { Provenance } from './draft';
import { ToggleCards } from './fields';
import { ProvenanceList } from './harness';
import {
  TOPIC_IDS,
  detectedComponents,
  detectedTechnologies,
  topicQuestions,
  type ChapterId,
  type SetupQuestion,
  type Step,
} from './journey';
import { roomImage } from './panels';

/** The welcome: what the setup does, the two paths and how long each takes, and how to resume or import. */
export function Welcome({
  resume,
  questions,
  express,
  onExpress,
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
  express: boolean;
  onExpress: () => void;
  onPersonalise: () => void;
  onResume: (key: string) => void;
  onRestart: () => void;
  busy: boolean;
  existing: string[];
  provenance: Provenance[];
  source?: string;
  failure: string | null;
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
          <ol className="onb-entry-route" aria-label="Du dépôt à l’agent">
            <li>
              <Icon name="eye" size={18} />
              <div>
                <strong>Dépôt</strong>
                <span>Projet ouvert localement</span>
              </div>
            </li>
            <li>
              <Icon name="scroll" size={18} />
              <div>
                <strong>Règles</strong>
                <span>{resume ? 'Brouillon à reprendre' : 'À choisir selon le projet'}</span>
              </div>
            </li>
            <li>
              <Icon name="tower" size={18} />
              <div>
                <strong>Agent</strong>
                <span>Intégration après validation</span>
              </div>
            </li>
          </ol>
        </header>
        <div className="onb-entry-content">
          <h1 className="onb-welcome-title">Configurer le harnais</h1>
          <p className="onb-welcome-lead">Définis les consignes de ton agent, ses outils et les contrôles à prévoir pour ce projet.</p>
          {source && (
            <p className="small">
              Le brouillon reprend le profil d’équipe <strong>{source}</strong>.
            </p>
          )}
          {failure && (
            <p className="onb-problem" role="alert">
              {failure}{' '}
              <Button size="small" disabled={busy} onClick={() => window.location.reload()}>
                Relire le brouillon
              </Button>
            </p>
          )}
          {resume && (
            <div className="onb-resume">
              <Icon name="history" size={16} />
              <span className="grow">
                Tu avais commencé le parcours {express ? 'express' : 'personnalisé'}.<br />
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
          <h2 className="onb-welcome-choose">{resume ? 'Changer de parcours' : 'Choisis ton parcours'}</h2>
          <div className="onb-welcome-paths">
            <button type="button" className="onb-path" disabled={busy} onClick={onExpress}>
              <strong>
                Parcours express <Recommended />
              </strong>
              <span>Confirme l’essentiel sur un seul écran, puis vérifie le plan.</span>
            </button>
            <button type="button" className="onb-path" disabled={busy} onClick={onPersonalise}>
              <strong>Parcours personnalisé</strong>
              <span>Choisis les réglages à affiner et avance étape par étape.</span>
            </button>
          </div>
          <p className="small muted onb-welcome-later">
            Changer de parcours conserve tes réponses. Le plan indique quels fichiers de configuration seront modifiés après ton accord.
          </p>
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
            <p className="small">Les mêmes questions, dans ton terminal :</p>
            <CommandLine command={terminalCommand(['init'])} label="Commande d’installation" />
            <p className="small">
              Avec la Skill OpenGuildKit (<code>openguildkit integrations --host claude-code</code>), ton agent pose les mêmes questions
              dans la conversation : demande-lui d’installer OpenGuildKit dans ce projet.
            </p>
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
        <h1 className="onb-welcome-title">Que veux-tu régler toi-même ?</h1>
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
