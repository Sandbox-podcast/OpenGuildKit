/**
 * What the project shows the person when a setting would unblock the work in front of them (#666). The first case
 * reads two things the project already knows: the brief of the tasks still open, and the Arsenal's features. A task
 * that names a tool no enabled feature covers leads to that tool's Arsenal card. Nothing here turns a setting on.
 */
import type { Feature, FeatureOption } from '@/shared/featureCards';
import { isDone } from './labels';
import type { TaskListItem } from './types';

export interface ToolRecommendation {
  /** The key the project keeps the answer under: `tool:<registry id>`. */
  id: string;
  option: FeatureOption;
  feature: Feature;
  /** The open tasks whose brief names the tool. */
  tasks: TaskListItem[];
}

const escape = (word: string) => word.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

/** Whether the text names the tool as a word, so that "Jira" matches "Jira" but a short id does not match inside a word. */
const names = (text: string, option: FeatureOption) =>
  [option.tool_title, option.title, option.tool]
    .filter((name): name is string => !!name && name.length >= 3)
    .some((name) => new RegExp(`(^|[^\\p{L}\\p{N}])${escape(name)}($|[^\\p{L}\\p{N}])`, 'iu').test(text));

/**
 * The one answer a recommendation keeps: `dismissed` hides it for good; `later:N` hides it until more than N open
 * tasks name the tool, which is the person coming back to the same need.
 */
export function hidden(state: string | undefined, tasks: number) {
  if (state === 'dismissed') return true;
  const later = /^later:(\d+)$/.exec(state ?? '');
  return later !== null && tasks <= Number(later[1]);
}

export function toolRecommendations(tasks: TaskListItem[], features: Feature[], answers: Record<string, string>): ToolRecommendation[] {
  const open = tasks.filter((t) => !isDone(t.status) && t.brief);
  const found: ToolRecommendation[] = [];
  for (const feature of features) {
    // A feature one of its tools already covers has no need left: the person chose an alternative.
    if (feature.enabled) continue;
    for (const option of feature.options) {
      const naming = open.filter((t) => names(t.brief!, option));
      const id = `tool:${option.tool}`;
      if (naming.length > 0 && !hidden(answers[id], naming.length) && !found.some((f) => f.id === id))
        found.push({ id, option, feature, tasks: naming });
    }
  }
  return found;
}
