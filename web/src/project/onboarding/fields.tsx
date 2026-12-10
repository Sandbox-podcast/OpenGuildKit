/**
 * The answer of one question of the guided setup, by kind: cards for a choice, chips for a list, the components the
 * repository shows, the commands it proposes as checks, the patterns `recommend` preselects, the packs and the boards.
 */
import { createContext, useContext, useId, useState, type ReactNode } from 'react';
import { Badge, Button } from '@/shared/ui/core';
import { Icon } from '@/shared/pixel/icons';
import { BRAIN_FR, NORM_FR, SECTOR_FR } from '../labels';
import { En, ListEditor } from '../parts';
import { setupChoice } from '../setup';
import { GUARD_CARDS, HOST_CARDS, RESEARCH_CARDS, ROLE_GROUPS, reasonText } from './copy';
import {
  keptPatterns,
  sectorNorms,
  togglePattern,
  type CatalogNorm,
  type Component,
  type PatternEdits,
  type SetupQuestion,
} from './journey';

/** A pattern as `recommend --json` lists it, matched or suggested. */
export interface Recommended {
  id: string;
  title: string;
  description?: string;
  reasons?: string[];
  rules?: number;
}
export interface Recommendation {
  matched: Recommended[];
  suggested: Recommended[];
  recommended_packs: string[];
  rule_count: number;
}

export interface FieldProps {
  q: SetupQuestion;
  value: unknown;
  onChange: (value: unknown) => void;
}

/* ------------------------------------------------------------------ cards */

/**
 * The ID of the message that says why the step cannot be left, while there is one: the fields that must change take
 * aria-invalid and point to it with aria-describedby, so that a screen reader reads the error with the field.
 */
export const FieldProblem = createContext<string | null>(null);

/** The attributes that tie a field to the step's error, when it is the field to correct. */
export function useProblem(invalid = true) {
  const problem = useContext(FieldProblem);
  return problem && invalid ? { 'aria-invalid': true as const, 'aria-describedby': problem } : {};
}

export interface CardOption {
  id: string;
  title: ReactNode;
  text?: ReactNode;
  aside?: ReactNode;
  lang?: 'en';
}

/** One choice among cards, as radios: arrows move between them, the selected card is outlined. */
export function OptionCards({
  legend,
  options,
  value,
  onChange,
  columns = 2,
  name,
  invalid,
}: {
  legend: string;
  options: CardOption[];
  value: string | undefined;
  onChange: (id: string) => void;
  columns?: 1 | 2 | 3;
  name: string;
  /** Whether this choice is the field the step's error is about; by default, any choice of a blocked step. */
  invalid?: boolean;
}) {
  const problem = useProblem(invalid ?? true);
  return (
    <fieldset className={`onb-cards cols-${columns}`} data-question={name} {...problem}>
      <legend className="sr-only">{legend}</legend>
      {options.map((o) => (
        <label key={o.id} className={`onb-option ${value === o.id ? 'on' : ''}`} data-choice={o.id}>
          <input type="radio" name={name} value={o.id} checked={value === o.id} onChange={() => onChange(o.id)} {...problem} />
          <span className="onb-option-mark" aria-hidden>
            {value === o.id && <Icon name="check" size={14} />}
          </span>
          <span className="onb-option-body">
            <strong lang={o.lang}>{o.title}</strong>
            {o.text && <span className="onb-option-text">{o.text}</span>}
            {o.aside && <span className="onb-option-aside">{o.aside}</span>}
          </span>
        </label>
      ))}
    </fieldset>
  );
}

/** Several choices among cards, as checkboxes. */
export function ToggleCards({
  legend,
  options,
  value,
  onChange,
  name,
  compact,
}: {
  legend: string;
  options: CardOption[];
  value: string[];
  onChange: (ids: string[]) => void;
  name: string;
  compact?: boolean;
}) {
  const toggle = (id: string) => onChange(value.includes(id) ? value.filter((x) => x !== id) : [...value, id]);
  return (
    <fieldset className={`onb-cards ${compact ? 'compact' : 'cols-2'}`} data-question={name}>
      <legend className="sr-only">{legend}</legend>
      {options.map((o) => {
        const on = value.includes(o.id);
        return (
          <label key={o.id} className={`onb-option ${on ? 'on' : ''}`} data-choice={o.id}>
            <input type="checkbox" checked={on} onChange={() => toggle(o.id)} />
            <span className="onb-option-mark square" aria-hidden>
              {on && <Icon name="check" size={14} />}
            </span>
            <span className="onb-option-body">
              <strong lang={o.lang}>{o.title}</strong>
              {o.text && <span className="onb-option-text">{o.text}</span>}
              {o.aside && <span className="onb-option-aside">{o.aside}</span>}
            </span>
          </label>
        );
      })}
    </fieldset>
  );
}

/* ------------------------------------------------------------------ choices of the CLI */

const choiceText = (q: SetupQuestion, c: { id: string; label: string }) => setupChoice(q.id, c, SECTOR_FR);

/** The sector, each card naming the laws it proposes, read from the catalog's norms. */
export function SectorField({ q, value, onChange, norms }: FieldProps & { norms: CatalogNorm[] }) {
  const options = (q.choices ?? []).map((c) => {
    const laws = sectorNorms(norms, c.id);
    const text = choiceText(q, c);
    return {
      id: c.id,
      title: text.text,
      lang: text.lang,
      text: laws.length
        ? `Propose : ${laws.map((id) => NORM_FR[id] ?? norms.find((n) => n.id === id)?.title ?? id).join(' · ')}`
        : 'Aucune loi propre au secteur.',
    };
  });
  return <OptionCards legend="Secteur" name="sector" options={options} value={String(value ?? '')} onChange={onChange} />;
}

/** Yes, no, or "I don't know" when the CLI accepts it (personal data: the protective yes). */
export function YesNoField({ q, value, onChange }: FieldProps) {
  const options: CardOption[] = [
    { id: 'yes', title: 'Oui' },
    { id: 'no', title: 'Non' },
  ];
  if (q.id === 'personal_data') options.push({ id: 'unsure', title: 'Je ne sais pas', text: 'Compté comme oui.' });
  return <OptionCards legend={q.id} name={q.id} options={options} value={value as string | undefined} onChange={onChange} columns={3} />;
}

const CARDS: Record<string, Record<string, { title: string; text: string; scene?: string }>> = {
  host: HOST_CARDS,
  guard: GUARD_CARDS,
  research: RESEARCH_CARDS,
};

/** A choice of the CLI as cards: the page's words when it knows the choice, the CLI's label otherwise. */
export function SelectField({ q, value, onChange }: FieldProps) {
  const known = CARDS[q.id];
  const options = (q.choices ?? []).map((c): CardOption => {
    const card = known?.[c.id];
    const text = choiceText(q, c);
    return {
      id: c.id,
      title: card?.title ?? text.text,
      lang: card ? undefined : text.lang,
      text: card?.text,
      aside: card?.scene ? (
        <span>
          <Icon name="eye" size={12} /> Ce qui arrive : {card.scene}
        </span>
      ) : q.default === c.id ? (
        'Réponse par défaut'
      ) : undefined,
    };
  });
  const columns = q.id === 'guard' ? 1 : 2;
  return (
    <OptionCards legend={q.id} name={q.id} options={options} value={value as string | undefined} onChange={onChange} columns={columns} />
  );
}

/* ------------------------------------------------------------------ lists */

/** A list of short texts, with the examples the CLI gives as one-click suggestions. */
export function ListField({ q, value, onChange, suggestions = [] }: FieldProps & { suggestions?: string[] }) {
  const items = Array.isArray(value) ? (value as string[]) : [];
  const offered = [...new Set([...suggestions, ...((q.examples ?? []).filter((e) => typeof e === 'string') as string[])])].filter(
    (s) => !items.includes(s),
  );
  return (
    <div className="stack" data-question={q.id}>
      <ListEditor label="Ta liste" items={items} onChange={onChange} placeholder="Écris puis Entrée" />
      {offered.length > 0 && (
        <div className="onb-suggest">
          <span className="tiny muted">Suggestions :</span>
          {offered.map((s) => (
            <button key={s} type="button" className="chip onb-chip-add" onClick={() => onChange([...items, s])}>
              <Icon name="plus" size={11} /> {s}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

/** The tools: those the repository shows come checked, with the file that shows them. */
export function ToolsField({ q, value, onChange }: FieldProps) {
  const detected = q.detected ?? [];
  return (
    <div className="stack">
      {detected.length > 0 && (
        <ul className="plain onb-found">
          {detected.map((d) => (
            <li key={d.tool}>
              <Icon name="search" size={12} /> <strong>{d.tool}</strong>{' '}
              <span className="tiny muted">
                trouvé dans <span className="mono">{d.signals.join(', ')}</span>
              </span>
            </li>
          ))}
        </ul>
      )}
      <ListField
        q={q}
        value={value}
        onChange={onChange}
        suggestions={['Jira', 'Confluence', 'GitHub Actions', 'Slack', 'Linear', 'Notion']}
      />
    </div>
  );
}

/** The roles, grouped by kind of work. */
export function RolesField({ q, value, onChange }: FieldProps) {
  const selected = Array.isArray(value) ? (value as string[]) : [];
  const choices = q.choices ?? [];
  const known = new Set(ROLE_GROUPS.flatMap((g) => g.ids));
  const groups = [...ROLE_GROUPS, { title: 'Autres métiers', ids: choices.map((c) => c.id).filter((id) => !known.has(id)) }];
  return (
    <div className="stack" data-question="roles">
      {groups.map((g) => {
        const options = g.ids
          .map((id) => choices.find((c) => c.id === id))
          .filter((c): c is { id: string; label: string } => !!c)
          .map((c) => ({ id: c.id, title: choiceText(q, c).text, lang: choiceText(q, c).lang }));
        if (!options.length) return null;
        return (
          <div key={g.title}>
            <h3 className="onb-group">{g.title}</h3>
            <ToggleCards legend={g.title} name={`roles-${g.title}`} options={options} value={selected} onChange={onChange} compact />
          </div>
        );
      })}
      <p className="tiny muted" role="status">
        {selected.length ? `${selected.length} métier(s) choisi(s).` : 'Aucun métier choisi pour l’instant.'}
      </p>
    </div>
  );
}

/** The components the repository shows; "Corriger" edits the technologies of each one. */
export function ComponentsField({ q, value, onChange }: FieldProps) {
  const detected = (Array.isArray(q.default) ? q.default : []) as Component[];
  const list = (Array.isArray(value) ? value : detected) as Component[];
  const [editing, setEditing] = useState(Array.isArray(value));
  const setStack = (id: string, stack: string[]) => onChange(list.map((c) => (c.id === id ? { ...c, stack } : c)));
  return (
    <div className="stack" data-question="components">
      <div className="onb-components">
        {list.map((c) => (
          <article key={c.id} className="onb-component">
            <header className="row between">
              <strong>{c.id}</strong>
              <span className="mono tiny muted">{c.path}</span>
            </header>
            {editing ? (
              <ListEditor
                label={`Technologies de ${c.id}`}
                items={c.stack}
                onChange={(s) => setStack(c.id, s)}
                placeholder="Ajouter une technologie"
              />
            ) : (
              <ul className="plain chips">
                {c.stack.length ? (
                  c.stack.map((s) => (
                    <li key={s} className="chip">
                      {s}
                    </li>
                  ))
                ) : (
                  <li className="tiny muted">Aucune technologie lue</li>
                )}
              </ul>
            )}
          </article>
        ))}
      </div>
      <div className="row">
        {editing ? (
          <Button
            size="small"
            variant="ghost"
            icon="replace"
            onClick={() => {
              setEditing(false);
              onChange(undefined);
            }}
          >
            Revenir à la détection
          </Button>
        ) : (
          <Button size="small" icon="edit" onClick={() => setEditing(true)}>
            Corriger une technologie
          </Button>
        )}
      </div>
    </div>
  );
}

/** The test commands the repository shows, each kept only when the person checks it, then their own commands. */
export function ChecksField({ q, value, onChange }: FieldProps) {
  const items = Array.isArray(value) ? (value as string[]) : [];
  const proposed = q.proposed ?? [];
  const own = items.filter((c) => !proposed.some((p) => p.command === c));
  const options = proposed.map((p) => ({ id: p.command, title: <code>{p.command}</code>, text: <En>{p.evidence}</En> }));
  return (
    <div className="stack" data-question="checks">
      {proposed.length > 0 && (
        <>
          <p className="small">Le dépôt montre ces commandes. Coche celles qui passent sur un poste prêt :</p>
          <ToggleCards
            legend="Commandes trouvées"
            name="checks-proposed"
            options={options}
            value={items.filter((c) => proposed.some((p) => p.command === c))}
            onChange={(kept) => onChange([...kept, ...own])}
          />
        </>
      )}
      <ListEditor
        label={proposed.length ? 'Autres commandes' : 'Tes commandes'}
        items={own}
        onChange={(next) => onChange([...items.filter((c) => proposed.some((p) => p.command === c)), ...next])}
        placeholder="npm test"
      />
    </div>
  );
}

/* ------------------------------------------------------------------ rules */

const reasonsText = (reasons?: string[]) => (reasons ?? []).map(reasonText).join(' · ');

/** The patterns: those `recommend` preselects, checked, and the other methods of the chosen roles, as suggestions. */
export function PatternsField({
  q,
  recommendation,
  norms,
  selected,
  edits,
  onEdits,
}: {
  q: SetupQuestion;
  recommendation: Recommendation | undefined;
  norms: CatalogNorm[];
  selected: string[];
  edits: PatternEdits;
  onEdits: (edits: PatternEdits) => void;
}) {
  if (!recommendation) return <p className="muted">Calcul des modèles proposés…</p>;
  const isNorm = (id: string) => norms.some((n) => n.id === id);
  const matched = recommendation.matched.filter((m) => !isNorm(m.id));
  const suggestions = recommendation.suggested.filter((m) => !isNorm(m.id));
  const listed = new Set([...matched, ...suggestions].map((pattern) => pattern.id));
  const inherited = (q.choices ?? [])
    .filter(({ id }) => selected.includes(id) && !listed.has(id) && !isNorm(id))
    .map(({ id, label }) => ({ id, title: label }));
  const suggested = [...suggestions, ...inherited];
  const kept = keptPatterns(selected, edits);
  const option = (p: Recommended): CardOption => ({
    id: p.id,
    title: p.title,
    lang: 'en',
    text: p.description ? <En>{p.description}</En> : undefined,
    aside: (
      <>
        {reasonsText(p.reasons) && <span>Pourquoi : {reasonsText(p.reasons)}</span>}{' '}
        {p.rules !== undefined && <Badge>{p.rules} règle(s)</Badge>}
      </>
    ),
  });
  const set = (list: Recommended[]) => (ids: string[]) => {
    let next = edits;
    for (const p of list) next = togglePattern(next, p.id, selected.includes(p.id), ids.includes(p.id));
    onEdits(next);
  };
  return (
    <div className="stack">
      <h3 className="onb-group">Présélectionnés pour ton projet ({matched.length})</h3>
      {matched.length ? (
        <ToggleCards legend="Présélectionnés" name="patterns-matched" options={matched.map(option)} value={kept} onChange={set(matched)} />
      ) : (
        <p className="small muted">Aucun modèle présélectionné : ajoute ceux que l’équipe pratique.</p>
      )}
      {suggested.length > 0 && (
        <details className="onb-more" open={edits.added.length > 0 || inherited.length > 0}>
          <summary>
            Autres méthodes de tes métiers ({suggested.length}) <span className="tiny muted">à ajouter si l’équipe les pratique</span>
          </summary>
          <ToggleCards
            legend="Suggestions"
            name="patterns-suggested"
            options={suggested.map(option)}
            value={kept}
            onChange={set(suggested)}
          />
        </details>
      )}
    </div>
  );
}

/** Packs added to the recommended ones: a search over the catalog, the packs already included shown as such. */
export function PacksField({ q, value, onChange, included }: FieldProps & { included: string[] }) {
  const selected = Array.isArray(value) ? (value as string[]) : [];
  const [filter, setFilter] = useState('');
  const id = useId();
  const needle = filter.trim().toLowerCase();
  const choices = (q.choices ?? []).filter((c) => !needle || c.id.includes(needle) || c.label.toLowerCase().includes(needle));
  return (
    <div className="stack" data-question="packs">
      {included.length > 0 && (
        <details className="onb-more">
          <summary>Déjà inclus ({included.length})</summary>
          <ul className="plain chips">
            {included.map((p) => (
              <li key={p} className="chip mono">
                {p}
              </li>
            ))}
          </ul>
        </details>
      )}
      <label htmlFor={id} className="small">
        Chercher un pack
      </label>
      <input
        id={id}
        className="input"
        type="search"
        value={filter}
        onChange={(e) => setFilter(e.target.value)}
        placeholder="sécurité, api, accessibility…"
      />
      <div className="onb-scroll">
        <ToggleCards
          legend="Packs"
          name="packs"
          compact
          options={choices.filter((c) => !included.includes(c.id)).map((c) => ({ id: c.id, title: c.label, lang: 'en' as const }))}
          value={selected}
          onChange={onChange}
        />
      </div>
      <p className="tiny muted" role="status">
        {selected.length ? `${selected.length} pack(s) ajouté(s).` : 'Aucun pack ajouté.'}
      </p>
    </div>
  );
}

/** Every board, or a chosen few: an empty list keeps every board, including those added later. */
export function BoardsField({ q, value, onChange }: FieldProps) {
  const selected = Array.isArray(value) ? (value as string[]) : [];
  const [choosing, setChoosing] = useState(selected.length > 0);
  const all = (q.choices ?? []).map((c) => ({ id: c.id, title: BRAIN_FR[c.id] ?? c.label }));
  return (
    <div className="stack">
      <OptionCards
        legend="Cerveaux"
        name="boards-mode"
        value={choosing ? 'some' : 'all'}
        onChange={(mode) => {
          setChoosing(mode === 'some');
          if (mode === 'all') onChange([]);
        }}
        options={[
          {
            id: 'all',
            title: 'Tous les cerveaux',
            text: 'La guilde convoque ceux qu’un changement concerne, y compris ceux ajoutés plus tard.',
            aside: 'Réponse par défaut',
          },
          { id: 'some', title: 'Je choisis', text: 'Seuls les cerveaux cochés pourront conseiller.' },
        ]}
      />
      {choosing && <ToggleCards legend="Cerveaux choisis" name="boards" compact options={all} value={selected} onChange={onChange} />}
    </div>
  );
}
