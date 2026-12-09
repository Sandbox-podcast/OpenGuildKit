import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { buildSteps, defaults, firstBlocked, type Answers, type SetupQuestion } from '@/project/onboarding/journey';
import type { NormDraft } from '@/project/setup';

/**
 * The reference drafts of #622, shared with tests/test_onboarding.py: the page and the CLI must find the same steps and
 * the same first blocked step. The introduction of each chapter is the page's own screen, left out of the comparison.
 */
interface Journey {
  name: string;
  express: boolean;
  answers: Answers;
  norms: Record<string, NormDraft>;
  proposed: string[];
  detected_components?: unknown[];
  steps: string[];
  blocked: string | null;
}
const journeys = JSON.parse(readFileSync(new URL('../../../tests/fixtures/onboarding/journeys.json', import.meta.url), 'utf-8')) as {
  questions: SetupQuestion[];
  cases: Journey[];
};

describe('the reference drafts shared with the CLI', () => {
  for (const journey of journeys.cases) {
    it(`finds the steps and the first blocked step of the CLI: ${journey.name}`, () => {
      const questions = journeys.questions.map((q) =>
        q.id === 'components' && journey.detected_components ? { ...q, default: journey.detected_components } : q,
      );
      const answers = { ...defaults(questions), ...journey.answers };
      const steps = buildSteps(questions, journey.proposed, answers, journey.express);
      expect(steps.filter((s) => s.kind !== 'intro').map((s) => s.key)).toEqual(journey.steps);
      const blocked = firstBlocked(steps, answers, journey.norms);
      expect(blocked >= 0 ? steps[blocked]!.key : null).toBe(journey.blocked);
    });
  }
});
