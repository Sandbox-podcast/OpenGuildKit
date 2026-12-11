/**
 * A recommendation at the moment of need (#666): a task still open names a tool the Arsenal has not turned on. The
 * page proposes the setting, never applies it: « Voir le réglage » opens the Arsenal, where enabling the tool keeps
 * its confirmation, its decider and its reason. The answer is kept by the project, like the first steps.
 */
import { Button, Panel } from '@/shared/ui/core';
import { Icon } from '@/shared/pixel/icons';
import { purposeLabel, type Feature } from '@/shared/featureCards';
import { answerSuggestion, useSuggestions } from '../prefs';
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
        L’activer ajoute {title} au profil du projet et permet de brancher son serveur MCP sur l’agent. Rien n’est activé d’ici : l’Arsenal
        demande qui décide et pourquoi, comme pour tout autre réglage.
      </p>
      <div className="row">
        <a className="btn small primary" href="#/arsenal">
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
        « Plus tard » revient quand une nouvelle tâche ouverte parle encore de {title}. « Ne plus me le proposer » est gardé par le projet.
      </p>
    </Panel>
  );
}
