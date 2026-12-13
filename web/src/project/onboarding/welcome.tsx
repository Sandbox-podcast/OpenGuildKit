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
import { NORM_FR } from '../labels';
import { CommandLine } from '../parts';
import { TOPIC_CARDS, stepTitle } from './copy';
import type { Provenance } from './draft';
import { ToggleCards } from './fields';
import { ProvenanceList } from './harness';
import { TOPIC_IDS, chapter, detectedComponents, topicQuestions, type ChapterId, type SetupQuestion, type Step } from './journey';
import { roomImage } from './panels';

/** The welcome: what the setup does, the two paths and how long each takes, and how to resume or import. */
export function Welcome({
  resume,
  onExpress,
  onPersonalise,
  onResume,
  onRestart,
  existing,
  provenance,
  source,
  failure,
  onImport,
}: {
  resume: Step | undefined;
  onExpress: () => void;
  onPersonalise: () => void;
  onResume: (key: string) => void;
  onRestart: () => void;
  existing: string[];
  provenance: Provenance[];
  source?: string;
  failure: string | null;
  onImport: (file: File) => void;
}) {
  const name = currentSession()?.project.name;
  return (
    <div className="onb onb-welcome">
      <div className="onb-welcome-art" style={{ backgroundImage: `url(${roomImage('royaume')})` }} aria-hidden />
      <main className="onb-welcome-card" id="main">
        <Brand size="hero" />
        <h1 className="onb-welcome-title">Bienvenue dans la guilde</h1>
        <p className="onb-welcome-lead">
          Tu vas installer le harnais de <strong>{name}</strong>. Choisis les règles, les outils et les vérifications dont ton équipe a
          besoin.
        </p>
        <ol className="onb-welcome-steps">
          <li>
            <Icon name="question" size={18} />
            <span>
              <strong>Tu réponds à quelques questions à choix.</strong> Le bouton <span className="onb-tip-sample">?</span> à côté d’une
              question dit pourquoi elle est posée ; à côté d’une réponse, ce qu’elle change.
            </span>
          </li>
          <li>
            <Icon name="scroll" size={18} />
            <span>
              <strong>Tu relis le plan.</strong> Tu vois d’où viennent les règles et quels fichiers de configuration seront modifiés après
              ton accord.
            </span>
          </li>
          <li>
            <Icon name="crown" size={18} />
            <span>
              <strong>Tu branches ton agent</strong>, puis la guilde t’accompagne pas à pas jusqu’à ta première tâche livrée.
            </span>
          </li>
        </ol>
        {provenance.length > 0 ? (
          <ProvenanceList items={provenance} />
        ) : (
          existing.length > 0 && (
            <p className="small">
              Réglages et consignes détectés dans ce dépôt : <code>{existing.join(', ')}</code>.
            </p>
          )
        )}
        {source && (
          <p className="small">
            Le brouillon reprend le profil d’équipe <strong>{source}</strong>.
          </p>
        )}
        {failure && (
          <p className="onb-problem" role="alert">
            {failure}
          </p>
        )}
        {resume && (
          <div className="onb-resume">
            <Icon name="history" size={16} />
            <span className="grow">
              Tu avais commencé. Reprendre à :{' '}
              <strong>{resume.kind === 'norm' ? (NORM_FR[resume.norm!] ?? resume.norm) : chapter(resume.chapter).title}</strong>
            </span>
            <Button variant="primary" onClick={() => onResume(resume.key)}>
              Reprendre
            </Button>
            <Button variant="ghost" onClick={onRestart}>
              Effacer mes réponses
            </Button>
          </div>
        )}
        <h2 className="onb-welcome-choose">Comment veux-tu installer ?</h2>
        <div className="onb-welcome-paths">
          <button type="button" className="onb-path" onClick={onExpress}>
            <strong>
              Parcours express <Recommended />
            </strong>
            <span>
              Confirme le secteur, les données personnelles et ton agent. Tu peux corriger le nom détecté. Tes réponses déterminent les lois
              à examiner.
            </span>
          </button>
          <button type="button" className="onb-path" onClick={onPersonalise}>
            <strong>Parcours personnalisé</strong>
            <span>Tu choisis les thèmes à régler toi-même, une question par écran. Les autres gardent les réglages recommandés.</span>
          </button>
        </div>
        <p className="tiny muted onb-welcome-later">
          Le brouillon est enregistré au fil des réponses. L’installation attend ton accord sur le plan. Tu retrouveras les réglages dans
          Blueprint.
        </p>
        <details className="onb-more">
          <summary>Importer un profil d’équipe</summary>
          <label htmlFor="onb-team-profile">
            Fichier de réponses produit par <code>openguildkit profile export</code>
          </label>
          <input
            id="onb-team-profile"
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
            Avec la Skill OpenGuildKit (<code>openguildkit integrations --host claude-code</code>), ton agent pose les mêmes questions dans
            la conversation : demande-lui d’installer OpenGuildKit dans ce projet.
          </p>
        </details>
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
  const options = TOPIC_IDS.filter((id) => titles(id).length > 0).map((id) => ({
    id,
    title: TOPIC_CARDS[id]!.title,
    text: TOPIC_CARDS[id]!.text,
    aside: `Sinon : ${TOPIC_CARDS[id]!.keeps}.`,
    tip: `${titles(id).length} question(s) : ${titles(id).join(', ')}.`,
  }));
  return (
    <div className="onb onb-welcome">
      <div className="onb-welcome-art" style={{ backgroundImage: `url(${roomImage('guilde')})` }} aria-hidden />
      <main className="onb-welcome-card onb-topics" id="main">
        <p className="onb-counter tiny muted">Parcours personnalisé</p>
        <h1 className="onb-welcome-title">Que veux-tu régler toi-même ?</h1>
        <p className="onb-welcome-lead">
          Coche les thèmes à régler. Le nom, le secteur, les données personnelles, les lois proposées et l’agent sont toujours demandés. Un
          thème non coché garde les réglages recommandés, que tu verras dans le plan.
        </p>
        <ToggleCards legend="Thèmes à régler" name="topics" options={options} value={chosen} onChange={setChosen} />
        <div className="row onb-topics-all">
          <Button size="small" variant="ghost" onClick={() => setChosen(chosen.length === options.length ? [] : options.map((o) => o.id))}>
            {chosen.length === options.length ? 'Tout décocher' : 'Tout cocher'}
          </Button>
          <span className="small muted" role="status">
            {total} question(s) en tout, une par écran.
          </span>
        </div>
        <div className="onb-nav onb-topics-nav">
          <Button variant="ghost" icon="chevron" className="onb-back" onClick={onBack}>
            Retour
          </Button>
          <span className="grow" />
          <Button variant="ghost" onClick={onExpress}>
            Plutôt l’express
          </Button>
          <Button variant="primary" onClick={() => onStart(topics)}>
            Commencer
          </Button>
        </div>
      </main>
    </div>
  );
}
