/**
 * The answer of one question of the guided setup, by ID for the questions the page knows and by type for the others,
 * and the bubble that says why a question is asked and what "I don't know" keeps.
 */
import { InfoTip } from '@/shared/ui/tip';
import { En } from '../parts';
import { stepCopy } from './copy';
import {
  BoardsField,
  ChecksField,
  ComponentsField,
  ConventionsField,
  ListField,
  PacksField,
  PatternsField,
  RolesField,
  SectorField,
  SelectField,
  StackField,
  ToggleCards,
  ToolsField,
  YesNoField,
  useProblem,
  type Recommendation,
} from './fields';
import type { CatalogNorm, PatternEdits, SetupQuestion } from './journey';

/** Why a question is asked, and what "I don't know" keeps, in a bubble beside its title. */
export function QuestionTip({ q }: { q: SetupQuestion }) {
  const copy = stepCopy(q);
  if (!copy.why && !copy.unsure) return null;
  return (
    <InfoTip label={`Pourquoi cette question : ${copy.title}`} className="start">
      {copy.lang ? <En>{copy.why}</En> : copy.why}
      {copy.unsure && (
        <>
          {' '}
          <strong>Si tu ne sais pas :</strong> {copy.lang ? <En>{copy.unsure}</En> : copy.unsure}
        </>
      )}
    </InfoTip>
  );
}

export function Field({
  q,
  value,
  onChange,
  recommendation,
  catalogNorms,
  patternBase,
  edits,
  onEdits,
}: {
  q: SetupQuestion;
  value: unknown;
  onChange: (value: unknown) => void;
  recommendation: Recommendation | undefined;
  catalogNorms: CatalogNorm[];
  patternBase: string[];
  edits: PatternEdits;
  onEdits: (edits: PatternEdits) => void;
}) {
  const props = { q, value, onChange };
  switch (q.id) {
    case 'name':
      return <NameField value={value} onChange={onChange} />;
    case 'sector':
      return <SectorField {...props} norms={catalogNorms} />;
    case 'personal_data':
    case 'people_decisions':
      return <YesNoField {...props} />;
    case 'roles':
      return <RolesField {...props} />;
    case 'components':
      return <ComponentsField {...props} />;
    case 'stack':
      return <StackField {...props} />;
    case 'tools':
      return <ToolsField {...props} />;
    case 'conventions':
      return <ConventionsField {...props} />;
    case 'checks':
      return <ChecksField {...props} />;
    case 'patterns':
      return (
        <PatternsField q={q} recommendation={recommendation} norms={catalogNorms} selected={patternBase} edits={edits} onEdits={onEdits} />
      );
    case 'packs':
      return <PacksField {...props} included={recommendation?.recommended_packs ?? []} />;
    case 'boards':
      return <BoardsField {...props} />;
  }
  if (q.type === 'select') return <SelectField {...props} />;
  if (q.type === 'multi-select')
    return (
      <ToggleCards
        legend={q.prompt}
        name={q.id}
        compact
        options={(q.choices ?? []).map((c) => ({ id: c.id, title: c.label, lang: 'en' as const }))}
        value={Array.isArray(value) ? (value as string[]) : []}
        onChange={onChange}
      />
    );
  if (q.type === 'list') return <ListField {...props} />;
  return (
    <div className="field">
      <label htmlFor={`onb-${q.id}`} lang="en">
        {q.prompt}
      </label>
      <input id={`onb-${q.id}`} value={typeof value === 'string' ? value : ''} onChange={(e) => onChange(e.target.value)} />
    </div>
  );
}

function NameField({ value, onChange }: { value: unknown; onChange: (value: unknown) => void }) {
  const problem = useProblem();
  return (
    <div className="field onb-name" data-question="name">
      <label htmlFor="onb-name">Nom du projet</label>
      <input
        id="onb-name"
        data-autofocus
        value={typeof value === 'string' ? value : ''}
        onChange={(e) => onChange(e.target.value)}
        {...problem}
      />
      <p className="hint">Le nom vient du manifeste ou du dossier, sauf si tu l’as déjà modifié.</p>
    </div>
  );
}
