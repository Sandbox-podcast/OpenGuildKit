/**
 * The Royaume's first steps after setup (#622): what to do next, read from the project itself (the agent connected,
 * the first task, its council, the decision, the delivery) and, for the team share that only the person knows, kept
 * by the project. The current step carries its action; the list leaves once every step is done or the person hides it.
 */
import { Button, Panel, Progress } from '@/shared/ui/core';
import { InfoTip } from '@/shared/ui/tip';
import { Icon, type PixelIconName } from '@/shared/pixel/icons';
import type { ProjectSignals } from '../data';
import { setFirstSteps, useFirstSteps } from '../prefs';
import type { Profile, TaskStatus } from '../types';

export interface FirstStep {
  id: 'agent' | 'share' | 'task' | 'council' | 'decision' | 'delivery';
  icon: PixelIconName;
  title: string;
  why: string;
  done: boolean;
  /** The action of the step when it is the current one: a page to open, or the share to mark done. */
  action: { label: string; to?: string };
}

const AFTER_COUNCIL: TaskStatus[] = ['reviewed', 'approved', 'changes-requested', 'done', 'done-with-reservations'];
const DECIDED: TaskStatus[] = ['approved', 'done', 'done-with-reservations'];
const DELIVERED: TaskStatus[] = ['done', 'done-with-reservations'];

export function firstSteps(signals: ProjectSignals, profile: Profile | null, shared: boolean): FirstStep[] {
  const reached = (statuses: TaskStatus[]) => signals.tasks.some((t) => statuses.includes(t.status));
  return [
    {
      id: 'agent',
      icon: 'tower',
      title: 'Brancher ton agent',
      why: 'L’agent lit les règles du projet et la guilde lui rappelle de consulter le Conseil avant de coder. Sans branchement, il travaille sans garde-fou.',
      done: !!profile?.host && !signals.offPath && !signals.instructionsDrift,
      action: { label: 'Brancher', to: '/accueil' },
    },
    {
      id: 'share',
      icon: 'guild',
      title: 'Partager avec l’équipe',
      why: 'Commiter le profil et les règles fait suivre les mêmes règles à chaque personne et chaque agent qui clone le projet. Les commandes git sont sur la page de lancement.',
      done: shared,
      action: { label: 'C’est fait' },
    },
    {
      id: 'task',
      icon: 'quest',
      title: 'Ouvrir ta première tâche',
      why: 'Une tâche décrit une demande, par exemple « ajouter l’export CSV ». L’agent la cadre ensuite avec toi par quelques questions.',
      done: signals.tasks.length > 0,
      action: { label: 'Nouvelle tâche', to: '/quetes?nouvelle=1' },
    },
    {
      id: 'council',
      icon: 'council',
      title: 'Recevoir les avis du Conseil',
      why: 'Demande à ton agent de consulter le Conseil : chaque cerveau choisi rend un avis indépendant sur la tâche, avant toute ligne de code.',
      done: reached(AFTER_COUNCIL),
      action: { label: 'Voir le Conseil', to: '/conseil' },
    },
    {
      id: 'decision',
      icon: 'lock',
      title: 'Décider',
      why: 'Toi seul approuves, dans ton terminal, avec la commande que l’agent te donne. L’interface n’approuve jamais à ta place.',
      done: reached(DECIDED),
      action: { label: 'Voir ce qui attend', to: '/conseil' },
    },
    {
      id: 'delivery',
      icon: 'anvil',
      title: 'Livrer',
      why: 'L’agent réalise le périmètre approuvé dans la Forge, lance les vérifications et rapporte les preuves avant de clore la tâche.',
      done: reached(DELIVERED),
      action: { label: 'Ouvrir la Forge', to: '/forge' },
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
        {done} sur {steps.length} faits. Chaque étape se coche seule quand le projet la constate.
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
