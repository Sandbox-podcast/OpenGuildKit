import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { RECOMMENDED } from '@/project/onboarding/copy';
import {
  answersFile,
  buildSteps,
  defaults,
  firstBlocked,
  NO_EDITS,
  personalDataChoice,
  TOPIC_IDS,
  type Answers,
  type ChapterId,
  type SetupQuestion,
} from '@/project/onboarding/journey';
import { applyChoice, currentChoice, settingRows } from '@/project/settings';
import type { NormDraft } from '@/project/setup';

/**
 * The reference drafts of #622, shared with tests/test_onboarding.py: the page and the CLI must find the same steps and
 * the same first blocked step, for the express path, every chapter, and the themes a personalised setup chose.
 */
interface Journey {
  name: string;
  express: boolean;
  /** The themes of a personalised setup; absent, every chapter. */
  topics?: ChapterId[];
  answers: Answers;
  norms: Record<string, NormDraft>;
  proposed: string[];
  detected_components?: unknown[];
  steps: string[];
  blocked: string | null;
}
const journeys = JSON.parse(readFileSync(new URL('../../../tests/fixtures/onboarding/journeys.json', import.meta.url), 'utf-8')) as {
  questions: SetupQuestion[];
  personal_data_answers: { input: string | boolean; choice: string }[];
  cases: Journey[];
};

describe('the reference drafts shared with the CLI', () => {
  it.each(journeys.personal_data_answers)('Issue #764: preserves the decisions follow-up for personal_data=$input', ({ input, choice }) => {
    const answers = { name: 'Portal', personal_data: input, people_decisions: 'yes' };
    const draft = { ...answers };
    expect(personalDataChoice(input)).toBe(choice);
    const steps = buildSteps(journeys.questions, ['gdpr-personal-data'], answers, true);
    expect(steps.some((step) => step.key === 'q:people_decisions')).toBe(choice !== 'no');
    expect(steps[firstBlocked(steps, answers, {})]?.key).toBe('norm:gdpr-personal-data');
    expect(answersFile(answers, {}, NO_EDITS, []).people_decisions).toBe(choice === 'no' ? undefined : 'yes');
    expect(answers).toEqual(draft);
  });

  /** Issue #660: deferring a theme and restoring its recommendation must agree with the CLI. */
  it('keeps the recommended guard and research modes across Express, custom setup and Settings', () => {
    const answers = defaults(journeys.questions);
    const profile = { name: 'portal', host: 'codex' };
    const rows = settingRows(profile, null);
    const express = buildSteps(journeys.questions, [], answers, true);
    for (const [id, topic] of [
      ['guard', 'agent'],
      ['research', 'conseil'],
    ] as const) {
      const published = journeys.questions.find((q) => q.id === id)!.default;
      expect(RECOMMENDED[id]).toBe(published);
      expect(answers[id]).toBe(published);
      expect(express.some((s) => s.question?.id === id)).toBe(false);
      for (let mask = 0; mask < 2 ** TOPIC_IDS.length; mask++) {
        const topics = TOPIC_IDS.filter((_, bit) => mask & (1 << bit));
        const steps = buildSteps(journeys.questions, [], answers, false, topics);
        expect(steps.some((s) => s.question?.id === id)).toBe(topics.includes(topic));
      }
      const restore = rows.find((row) => row.id === id)!.restore!;
      expect(restore).toBe(published);
      expect(currentChoice(applyChoice(profile, id, restore), id)).toBe(published);
    }
  });

  for (const journey of journeys.cases) {
    it(`finds the steps and the first blocked step of the CLI: ${journey.name}`, () => {
      const questions = journeys.questions.map((q) =>
        q.id === 'components' && journey.detected_components ? { ...q, default: journey.detected_components } : q,
      );
      const answers = { ...defaults(questions), ...journey.answers };
      const steps = buildSteps(questions, journey.proposed, answers, journey.express, journey.topics ?? null);
      expect(steps.map((s) => s.key)).toEqual(journey.steps);
      const blocked = firstBlocked(steps, answers, journey.norms);
      expect(blocked >= 0 ? steps[blocked]!.key : null).toBe(journey.blocked);
    });
  }
});
