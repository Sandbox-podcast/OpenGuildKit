import { TextArea } from '@/shared/ui/core';
import { CONCERNS, DATA, KIND, QUESTION_FR, QUESTION_HELP_FR, QUESTION_UNSURE_FR, RESEARCH, SURFACE } from '../labels';
import { isMultiple, toggleChoice } from '../answers';
import type { Question } from '../types';

const LABELS: Record<string, Record<string, string>> = { kind: KIND, surface: SURFACE, data: DATA, research: RESEARCH, concerns: CONCERNS };

/**
 * One question of the task questionnaire. The prompt, choices, help and the effect of an unsure answer are in French
 * when the page knows the question, the CLI's English otherwise. A multi-select takes several choices.
 */
export function QuestionField({ q, value, onChange }: { q: Question; value: unknown; onChange: (v: string | string[]) => void }) {
  const prompt = QUESTION_FR[q.id] ? <span title={q.prompt}>{QUESTION_FR[q.id]}</span> : <span lang="en">{q.prompt}</span>;
  if (!q.choices?.length)
    return (
      <TextArea
        label={prompt}
        hint={<QuestionHelp q={q} />}
        value={typeof value === 'string' ? value : ''}
        onChange={(e) => onChange(e.target.value)}
        rows={3}
      />
    );
  const multi = isMultiple(q);
  const selected = [value].flat().filter(Boolean) as string[];
  return (
    <fieldset className="choices" data-question={q.id}>
      <legend>
        {prompt} <span className="tiny muted">({multi ? 'plusieurs réponses possibles, ' : ''}obligatoire)</span>
      </legend>
      <div className="choice-row">
        {q.choices.map((c) => {
          const on = selected.includes(c.id);
          const label = LABELS[q.id]?.[c.id];
          return (
            <label key={c.id} className={`choice ${on ? 'on' : ''}`}>
              <input
                type={multi ? 'checkbox' : 'radio'}
                name={q.id}
                value={c.id}
                checked={on}
                onChange={() => onChange(multi ? toggleChoice(selected, c.id) : c.id)}
              />
              {label ? <span title={c.label}>{label}</span> : <span lang="en">{c.label}</span>}
            </label>
          );
        })}
      </div>
      {(q.help || q.unsure) && (
        <p className="hint">
          <QuestionHelp q={q} />
        </p>
      )}
    </fieldset>
  );
}

/** The one-line help of a question and what a "don't know" answer applies: in French when the page knows the
 * question, the CLI's English otherwise (kept as a tooltip of the French). */
function QuestionHelp({ q }: { q: Question }) {
  const help = QUESTION_HELP_FR[q.id],
    unsure = QUESTION_UNSURE_FR[q.id];
  return (
    <>
      {q.help && (help ? <span title={q.help}>{help}</span> : <span lang="en">{q.help}</span>)}
      {q.unsure && <> Si tu ne sais pas : {unsure ? <span title={q.unsure}>{unsure}</span> : <span lang="en">{q.unsure}</span>}.</>}
    </>
  );
}
