/**
 * A recommendation at the moment of need (#666): a task still open names a tool the Arsenal has not turned on. The
 * page proposes the setting, never applies it: « Voir le réglage » opens the tools row of the settings (#665), whose
 * Arsenal link enables the tool with its confirmation, its decider and its reason. The answer is kept by the project,
 * like the first steps, and the settings page lists it so that a dismissed recommendation can come back.
 */
import { Button, Panel } from '@/shared/ui/core';
import { Icon } from '@/shared/pixel/icons';
import { purposeLabel, type Feature } from '@/shared/featureCards';
import { answerSuggestion, forgetSuggestion, useSuggestions } from '../prefs';
import { useCli } from '../query';
import { toolRecommendations } from '../recommendations';
import type { TaskListItem } from '../types';

export function Recommendations({ tasks }: { tasks: TaskListItem[] }) {
  const features = useCli<Feature[]>(['features', 'list', '--json']);
  const answers = useSuggestions();
  const [first] = toolRecommendations(tasks, features.data ?? [], answers);
  if (!first) return null;
  const title = first.option.tool_title ?? first.option.title;
  const ids = first.tasks.map((t) => t.id).join(', ');
  return (
    <Panel
      title={
        <>
          <Icon name="flag" size={16} /> Suggestion
        </>
      }
    >
      <p>
        {first.tasks.length === 1 ? `La tâche ${ids} parle` : `Les tâches ${ids} parlent`} de {title}, et la fonctionnalité «{' '}
        {purposeLabel(first.feature.purpose)} » n’est pas activée.
      </p>
      <p className="small muted">
        L’activer ajoute {title} au profil du projet et permet de brancher son serveur MCP sur l’agent. Rien n’est activé d’ici : le réglage
        des outils mène à l’Arsenal, qui demande qui décide et pourquoi.
      </p>
      <div className="row">
        <a className="btn small primary" href="#/blueprint/reglages/tools">
          Voir le réglage
        </a>
        <Button size="small" onClick={() => answerSuggestion(first.id, `later:${first.tasks.length}`)}>
          Plus tard
        </Button>
        <Button size="small" onClick={() => answerSuggestion(first.id, 'dismissed')}>
          Ne plus me le proposer
        </Button>
      </div>
      <p className="small muted">
        « Plus tard » revient quand une nouvelle tâche ouverte parle encore de {title}. « Ne plus me le proposer » est gardé par le projet
        et se retire dans Blueprint, onglet Réglages.
      </p>
    </Panel>
  );
}

/** The name a person knows a recommendation by: the tool's title from the Arsenal, else the tool id it keeps. */
function suggestionName(id: string, features: Feature[]) {
  const tool = id.replace(/^tool:/, '');
  const option = features.flatMap((f) => f.options).find((o) => o.tool === tool);
  return option?.tool_title ?? option?.title ?? tool;
}

/**
 * The recommendations the person answered, on the settings page (#665, #666): each says whether it is dismissed or
 * deferred, and « Proposer à nouveau » forgets the answer so it shows again at its next moment of need.
 */
export function SuggestionAnswers() {
  const features = useCli<Feature[]>(['features', 'list', '--json']);
  const answers = Object.entries(useSuggestions());
  if (answers.length === 0) return null;
  return (
    <Panel title="Suggestions">
      <p className="small muted">Les suggestions du Royaume auxquelles tu as répondu. Les proposer à nouveau n’active rien.</p>
      <ul className="settings-list">
        {answers.map(([id, state]) => (
          <li key={id} className="setting-row row wrap">
            <span>
              <strong>{suggestionName(id, features.data ?? [])}</strong> :{' '}
              {state === 'dismissed' ? 'ne plus me le proposer' : 'reportée à la prochaine tâche qui en parle'}
            </span>
            <Button size="small" onClick={() => forgetSuggestion(id)}>
              Proposer à nouveau
            </Button>
          </li>
        ))}
      </ul>
    </Panel>
  );
}
