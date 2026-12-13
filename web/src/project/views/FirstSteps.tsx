/**
 * The Royaume's first steps after setup (#622): what to do next, read from the project itself (the agent connected,
 * the first task, its council, the decision, the delivery) and, for the team share that only the person knows, kept
 * by the project. The current step carries its action; the list leaves once every step is done or the person hides it.
 */
import { Button, Panel, Progress } from '@/shared/ui/core';
import { InfoTip } from '@/shared/ui/tip';
import { Icon, type PixelIconName } from '@/shared/pixel/icons';
import type { ProjectSignals } from '../data';
import { forgeTaskPath, isDone } from '../labels';
import { setFirstSteps, useFirstSteps } from '../prefs';
import type { Profile } from '../types';

export interface FirstStep {
  id: 'agent' | 'share' | 'task' | 'council' | 'decision' | 'delivery';
  icon: PixelIconName;
  title: string;
  why: string;
  done: boolean;
  /** The action of the step when it is the current one: a page to open, or the share to mark done. */
  action: { label: string; to?: string };
}

function recoveryStep(signals: ProjectSignals): Pick<FirstStep, 'title' | 'why' | 'action'> | undefined {
  const unreadable = signals.unreadable[0];
  if (unreadable)
    return {
      title: 'Vérifier la tâche',
      why: 'Son fichier est illisible. Consulte le diagnostic avant de poursuivre.',
      action: { label: 'Voir la tâche', to: `/quetes/${unreadable.id}` },
    };
  const stale = signals.reconsult[0];
  if (stale)
    return {
      title: 'Consulter à nouveau le Conseil',
      why: 'L’approbation n’est plus valide. Reprends la consultation avant de réaliser la tâche.',
      action: { label: 'Reprendre la consultation', to: `/conseil/${stale.id}` },
    };
  const blocked = signals.blocked[0];
  if (blocked)
    return {
      title: 'Lever les points bloquants',
      why: 'Le Conseil signale des points à résoudre avant la décision.',
      action: { label: 'Voir les blocages', to: `/conseil/${blocked.id}#blocages` },
    };
  const returned = signals.tasks.find((t) => t.status === 'changes-requested');
  if (returned)
    return {
      title: 'Reprendre la tâche',
      why: 'Des modifications sont demandées. Relis le retour du Conseil.',
      action: { label: 'Voir le retour', to: `/conseil/${returned.id}` },
    };
}

export function firstSteps(signals: ProjectSignals, profile: Profile | null, shared: boolean): FirstStep[] {
  const projectCheckFailed = signals.offPath || signals.instructionsDrift;
  const repair = projectCheckFailed || signals.hostMissing > 0;
  const waiting = signals.awaitingDecision[0];
  const manual = profile?.host === 'other';
  const approved = signals.toBuild[0];
  // An old delivery must not complete a new task. An abandoned task is neither active nor a delivery.
  const delivered = signals.tasks.some((t) => isDone(t.status)) && signals.tasks.every((t) => isDone(t.status) || t.status === 'abandoned');
  const recovery = waiting ? undefined : recoveryStep(signals);
  const councilDone = !recovery && (!!waiting || !!approved || delivered);
  const draft = manual && !councilDone && signals.tasks.find((t) => t.status === 'draft');
  return [
    {
      id: 'agent',
      icon: 'tower',
      title: repair ? 'Vérifier la configuration' : manual ? 'Intégration manuelle' : 'Brancher ton agent',
      why: signals.offPath
        ? 'La commande openguildkit est absente du PATH.'
        : repair
          ? 'Consulte les contrôles du projet et de ton agent dans l’Intendance avant de commencer.'
          : manual
            ? 'Tes consignes sont dans AGENTS.md. Aucun agent n’est configuré.'
            : 'Choisis ton agent pour lui transmettre les règles du projet.',
      done: !!profile?.host && !repair,
      action: repair
        ? { label: 'Voir le diagnostic', to: projectCheckFailed ? '/intendance' : '/intendance/hote' }
        : { label: 'Brancher', to: '/accueil' },
    },
    {
      id: 'task',
      icon: 'quest',
      title: 'Ouvrir ta première tâche',
      why: manual
        ? 'Décris la demande. Pour travailler avec un agent, choisis-le dans les réglages du projet.'
        : 'Une tâche décrit une demande, par exemple « ajouter l’export CSV ». L’agent la cadre ensuite avec toi par quelques questions.',
      done: signals.tasks.length > 0,
      action: { label: 'Nouvelle tâche', to: '/quetes?nouvelle=1' },
    },
    {
      id: 'council',
      icon: 'council',
      title: 'Recevoir les avis du Conseil',
      why: draft
        ? 'Réponds au questionnaire pour préparer la consultation du Conseil sans agent.'
        : manual
          ? 'Retrouve les consultations et les avis dans le Conseil.'
          : 'Demande à ton agent de consulter le Conseil : chaque cerveau choisi rend un avis indépendant sur la tâche, avant toute ligne de code.',
      done: councilDone,
      action: draft ? { label: 'Cadrer la tâche', to: `/conseil/${draft.id}` } : { label: 'Voir le Conseil', to: '/conseil' },
      ...recovery,
    },
    {
      id: 'decision',
      icon: 'lock',
      title: 'Décider',
      why: 'Toi seul approuves dans ton terminal avec la commande affichée dans le Conseil. L’interface n’approuve jamais à ta place.',
      done: !waiting && councilDone,
      action: waiting
        ? { label: 'Voir la décision attendue', to: `/conseil/${waiting.id}` }
        : { label: 'Voir ce qui attend', to: '/conseil' },
    },
    {
      id: 'delivery',
      icon: 'anvil',
      title: 'Livrer',
      why: manual
        ? 'Réalise les changements approuvés, puis lance les vérifications et consigne le résultat dans la Forge.'
        : 'L’agent réalise le périmètre approuvé dans la Forge, lance les vérifications et rapporte les preuves avant de clore la tâche.',
      done: delivered,
      action: { label: 'Ouvrir la Forge', to: approved ? forgeTaskPath(approved.id) : '/forge' },
    },
    {
      id: 'share',
      icon: 'guild',
      title: 'Partager avec l’équipe (facultatif)',
      why: 'Tu peux partager le profil et les règles quand ton équipe en a besoin. Relis les fichiers proposés dans l’aide au démarrage.',
      done: shared,
      action: { label: 'C’est fait' },
    },
  ];
}

export function FirstSteps({ signals, profile }: { signals: ProjectSignals; profile: Profile | null }) {
  const kept = useFirstSteps();
  const steps = firstSteps(signals, profile, kept === 'shared');
  const left = steps.filter((s) => !s.done);
  if (kept === 'hidden' || left.length === 0) return null;
  const current = left[0]!;
  const done = steps.length - left.length;
  return (
    <Panel
      title={
        <>
          <Icon name="flag" size={16} /> Premiers pas
        </>
      }
      actions={
        <Button size="small" onClick={() => setFirstSteps('hidden')}>
          Masquer
        </Button>
      }
    >
      <p className="small muted">
        {done} sur {steps.length} faits. Seul le partage facultatif est à confirmer à la main.
      </p>
      <p className="small">
        <a href="#/accueil">Aide au démarrage</a> · <a href="#/blueprint/reglages">Réglages</a>
      </p>
      <Progress value={(done / steps.length) * 100} label="Avancement des premiers pas" />
      <ol className="plain stack tight first-steps">
        {steps.map((step) => (
          <li key={step.id} className={`first-step ${step.done ? 'done' : step === current ? 'current' : ''}`}>
            <Icon name={step.done ? 'check' : step.icon} size={16} />
            <span className="grow">
              {step.done ? <s>{step.title}</s> : <strong>{step.title}</strong>}
              <span className="sr-only">{step.done ? ' (fait)' : step === current ? ' (étape en cours)' : ''}</span>
              {step === current && <span className="small muted block">{step.why}</span>}
            </span>
            {step !== current && <InfoTip label={`Pourquoi : ${step.title}`}>{step.why}</InfoTip>}
            {step === current &&
              (step.action.to ? (
                <a className="btn small primary" href={`#${step.action.to}`}>
                  {step.action.label}
                </a>
              ) : (
                <Button size="small" variant="primary" onClick={() => setFirstSteps('shared')}>
                  {step.action.label}
                </Button>
              ))}
          </li>
        ))}
      </ol>
    </Panel>
  );
}
