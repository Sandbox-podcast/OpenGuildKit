/**
 * The answer of one question of the guided setup, by kind: cards for a choice, chips for a list, the components the
 * repository shows, the commands it proposes as checks, the patterns `recommend` preselects, the packs and the boards.
 */
import { createContext, useContext, useId, useState, type ReactNode } from 'react';
import { Badge } from '@/shared/ui/core';
import { Icon } from '@/shared/pixel/icons';
import { InfoTip, Recommended } from '@/shared/ui/tip';
import { BRAIN_FR, NORM_FR, SECTOR_FR } from '../labels';
import { En, ListEditor } from '../parts';
import { setupChoice } from '../setup';
import {
  CHOICE_TIPS,
  CONVENTION_CHOICES,
  GUARD_CARDS,
  HOST_CARDS,
  RECOMMENDED,
  RESEARCH_CARDS,
  ROLE_GROUPS,
  ROLE_TIPS,
  STACK_CHOICES,
  TOOL_GROUPS,
  reasonText,
} from './copy';
import {
  keptPatterns,
  personalDataChoice,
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
  /** What choosing it changes, in a bubble beside the card. */
  tip?: ReactNode;
  /** A mark after the title, such as the recommended answer. */
  badge?: ReactNode;
}

/** A card of a choice: the label holds the input and the words, the help bubble stays outside it, as a label must hold
 * no other control. */
function Card({ o, on, input, square }: { o: CardOption; on: boolean; input: ReactNode; square?: boolean }) {
  return (
    <div className={`onb-option ${on ? 'on' : ''} ${o.tip ? 'tipped' : ''}`} data-choice={o.id}>
      <label className="onb-option-hit">
        {input}
        <span className={`onb-option-mark ${square ? 'square' : ''}`} aria-hidden>
          {on && <Icon name="check" size={14} />}
        </span>
        <span className="onb-option-body">
          <span className="onb-option-title">
            <strong lang={o.lang}>{o.title}</strong>
            {o.badge}
          </span>
          {o.text && <span className="onb-option-text">{o.text}</span>}
          {o.aside && <span className="onb-option-aside">{o.aside}</span>}
        </span>
      </label>
      {o.tip && (
        <InfoTip label={`Ce que change : ${typeof o.title === 'string' ? o.title : o.id}`} className="onb-option-tip">
          {o.tip}
        </InfoTip>
      )}
    </div>
  );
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
        <Card
          key={o.id}
          o={o}
          on={value === o.id}
          input={<input type="radio" name={name} value={o.id} checked={value === o.id} onChange={() => onChange(o.id)} {...problem} />}
        />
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
      {options.map((o) => (
        <Card
          key={o.id}
          o={o}
          on={value.includes(o.id)}
          square
          input={<input type="checkbox" value={o.id} checked={value.includes(o.id)} onChange={() => toggle(o.id)} />}
        />
      ))}
    </fieldset>
  );
}

/* ------------------------------------------------------------------ choices of the CLI */

const choiceText = (q: SetupQuestion, c: { id: string; label: string }) => setupChoice(q.id, c, SECTOR_FR);

/** The sector, each card naming the laws it proposes, read from the catalog's norms, and who it is for in its bubble. */
export function SectorField({ q, value, onChange, norms, compact }: FieldProps & { norms: CatalogNorm[]; compact?: boolean }) {
  const problem = useProblem();
  const options = (q.choices ?? []).map((c): CardOption => {
    const laws = sectorNorms(norms, c.id);
    const text = choiceText(q, c);
    return {
      id: c.id,
      title: text.text,
      lang: text.lang,
      tip: CHOICE_TIPS.sector?.[c.id],
      badge: c.id === q.default ? <span className="onb-default">Si aucun ne correspond</span> : undefined,
      text: laws.length
        ? `Propose : ${laws.map((id) => NORM_FR[id] ?? norms.find((n) => n.id === id)?.title ?? id).join(' · ')}`
        : 'Aucune suggestion liée à ce secteur.',
    };
  });
  if (compact) {
    const current = options.find((o) => o.id === value);
    return (
      <div className="onb-sector" data-question="sector">
        <select
          aria-label="Secteur"
          value={String(value ?? '')}
          onChange={(e) => onChange(e.target.value)}
          aria-describedby="onb-sector-effect"
          {...problem}
        >
          {!current && <option value="">Choisir un secteur</option>}
          {options.map((o) => (
            <option key={o.id} value={o.id} lang={o.lang}>
              {o.title}
            </option>
          ))}
        </select>
        <span className="small muted" id="onb-sector-effect">
          {current?.text}
        </span>
      </div>
    );
  }
  return <OptionCards legend="Secteur" name="sector" options={options} value={String(value ?? '')} onChange={onChange} />;
}

/** Yes, no, or "I don't know" when the CLI accepts it (personal data: the protective yes), each with what it changes. */
export function YesNoField({ q, value, onChange }: FieldProps) {
  const tips = CHOICE_TIPS[q.id] ?? {};
  const options: CardOption[] = [
    { id: 'yes', title: 'Oui', tip: tips.yes },
    { id: 'no', title: 'Non', tip: tips.no },
  ];
  if (q.id === 'personal_data') options.push({ id: 'unsure', title: 'Je ne sais pas', text: 'Compté comme oui.', tip: tips.unsure });
  const choice = q.id === 'personal_data' ? personalDataChoice(value) : (value as string | undefined);
  return <OptionCards legend={q.id} name={q.id} options={options} value={choice} onChange={onChange} columns={3} />;
}

const CARDS: Record<string, Record<string, { title: string; text: string; scene?: string }>> = {
  host: HOST_CARDS,
  guard: GUARD_CARDS,
  research: RESEARCH_CARDS,
};

/** The host the repository's files point to, which `init --questions` names as `detected`. */
export const detectedHost = (q: SetupQuestion) => {
  const detected = (q as { detected?: unknown }).detected;
  return typeof detected === 'string' ? detected : undefined;
};

/** The mark after a choice's title: the advised answer, the host the repository shows, or the default. */
function choiceBadge(q: SetupQuestion, id: string): ReactNode {
  if (q.id === 'host') return detectedHost(q) === id ? <Recommended>Détecté dans ton dépôt</Recommended> : undefined;
  if (RECOMMENDED[q.id] === id) return <Recommended />;
  return q.default === id ? <span className="onb-default">Réponse par défaut</span> : undefined;
}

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
      tip: CHOICE_TIPS[q.id]?.[c.id],
      badge: choiceBadge(q, c.id),
      aside: card?.scene && (
        <span>
          <Icon name="eye" size={12} /> Ce qui arrive : {card.scene}
        </span>
      ),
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

/**
 * A list answered by cards first: the values the guild offers, grouped, then the person's own entries. An offered
 * value is kept as written on its card's ID, so the answer holds the checked IDs followed by what the person typed.
 */
export function ChoiceList({
  q,
  value,
  onChange,
  groups,
  other,
}: FieldProps & { groups: { title: string; options: CardOption[] }[]; other: { label: string; placeholder: string } }) {
  const items = Array.isArray(value) ? (value as string[]) : [];
  const offered = new Set(groups.flatMap((g) => g.options.map((o) => o.id)));
  const checked = items.filter((item) => offered.has(item));
  const own = items.filter((item) => !offered.has(item));
  return (
    <div className="stack" data-question={q.id}>
      {groups.map(
        (g) =>
          g.options.length > 0 && (
            <div key={g.title}>
              <h3 className="onb-group">{g.title}</h3>
              <ToggleCards
                legend={g.title}
                name={`${q.id}-${g.title}`}
                options={g.options}
                value={checked}
                compact
                onChange={(ids) => onChange([...ids, ...own])}
              />
            </div>
          ),
      )}
      <ListEditor label={other.label} items={own} onChange={(next) => onChange([...checked, ...next])} placeholder={other.placeholder} />
      <p className="tiny muted" role="status">
        {items.length ? `${items.length} choisi(s).` : 'Rien de choisi pour l’instant : c’est une réponse valable.'}
      </p>
    </div>
  );
}

/** The technologies, when the repository shows no component: the common ones as cards, then the person's own. */
export function StackField(props: FieldProps) {
  const options = STACK_CHOICES.map((name) => ({ id: name, title: name }));
  return (
    <ChoiceList
      {...props}
      groups={[{ title: 'Technologies courantes', options }]}
      other={{ label: 'Une autre technologie, avec sa version si elle compte', placeholder: 'Python 3.12, puis Entrée' }}
    />
  );
}

/** The tools: those the repository shows first and checked, with the file that shows them, then the common ones. */
export function ToolsField(props: FieldProps) {
  const detected = props.q.detected ?? [];
  const found = new Set(detected.map((d) => d.tool));
  const groups = [
    {
      title: 'Trouvés dans ton dépôt',
      options: detected.map((d) => ({ id: d.tool, title: d.tool, tip: `Trouvé dans ${d.signals.join(', ')}.` })),
    },
    ...TOOL_GROUPS.map((g) => ({
      title: g.title,
      options: g.tools.filter((tool) => !found.has(tool)).map((tool) => ({ id: tool, title: tool })),
    })),
  ];
  return (
    <ChoiceList {...props} groups={groups} other={{ label: 'Un autre outil', placeholder: 'Le nom que l’équipe emploie, puis Entrée' }} />
  );
}

/** The team conventions: common ones as cards, written in AGENTS.md in its language, then the person's own. */
export function ConventionsField(props: FieldProps) {
  const options = CONVENTION_CHOICES.map((c) => ({ id: c.text, title: c.label, tip: `Écrit dans AGENTS.md : « ${c.text} »` }));
  return (
    <ChoiceList
      {...props}
      groups={[{ title: 'Règles fréquentes', options }]}
      other={{ label: 'Une autre règle maison, en une phrase', placeholder: 'Ne jamais toucher au dossier legacy/' }}
    />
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
          .map((c) => ({ id: c.id, title: choiceText(q, c).text, lang: choiceText(q, c).lang, tip: ROLE_TIPS[c.id] }));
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
      <OptionCards
        legend="Composants"
        name="components-mode"
        value={editing ? 'edit' : 'keep'}
        onChange={(mode) => {
          setEditing(mode === 'edit');
          if (mode === 'keep') onChange(undefined);
        }}
        options={[
          {
            id: 'keep',
            title: 'Garder la détection',
            text: 'Les technologies lues dans les manifestes du dépôt.',
            badge: <Recommended />,
            tip: 'La guilde lit package.json, pyproject.toml et les autres manifestes. Tu pourras corriger plus tard avec openguildkit profile.',
          },
          {
            id: 'edit',
            title: 'Corriger une technologie',
            text: 'Ajouter une version ou une technologie que les manifestes ne montrent pas.',
            tip: 'Une version précise, comme « React 18.3 », écarte les règles écrites pour une autre version.',
          },
        ]}
      />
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
  // Changing roles can drop a suggestion. Keep explicit choices editable alongside any imported ones.
  const retained = new Set([...selected, ...edits.added]);
  const inherited = (q.choices ?? [])
    .filter(({ id }) => retained.has(id) && !listed.has(id) && !isNorm(id))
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
      <h3 className="onb-group">
        Présélectionnés pour ton projet ({matched.length}) <Recommended>Les garder est recommandé</Recommended>
      </h3>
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

/** Packs added to the recommended ones: none, the advised answer, or a search over the catalog, the packs already
 * included shown as such. */
export function PacksField({ q, value, onChange, included }: FieldProps & { included: string[] }) {
  const selected = Array.isArray(value) ? (value as string[]) : [];
  const [filter, setFilter] = useState('');
  const [choosing, setChoosing] = useState(selected.length > 0);
  const id = useId();
  const needle = filter.trim().toLowerCase();
  const choices = (q.choices ?? []).filter((c) => !needle || c.id.includes(needle) || c.label.toLowerCase().includes(needle));
  const mode = (
    <OptionCards
      legend="Packs en plus"
      name="packs-mode"
      value={choosing ? 'some' : 'none'}
      onChange={(next) => {
        setChoosing(next === 'some');
        if (next === 'none') onChange([]);
      }}
      options={[
        {
          id: 'none',
          title: 'Aucun pack en plus',
          text: `Les ${included.length ? `${included.length} ` : ''}packs recommandés pour ta pile et tes modèles suffisent.`,
          badge: <Recommended />,
          tip: 'Chaque pack ajoute des règles à lire par l’agent. La plupart des équipes gardent seulement les packs choisis pour elles.',
        },
        {
          id: 'some',
          title: 'Ajouter des packs',
          text: 'Pour des règles que ni ta pile ni tes modèles n’apportent.',
          tip: 'Un pack ajouté s’applique à chaque tâche qu’il concerne, en plus des packs recommandés.',
        },
      ]}
    />
  );
  if (!choosing) return <div data-question="packs">{mode}</div>;
  return (
    <div className="stack" data-question="packs">
      {mode}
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
            badge: <Recommended />,
            tip: 'Un changement de CSS ne réunit pas le juridique : seuls les cerveaux concernés sont convoqués, même s’ils sont tous disponibles.',
          },
          {
            id: 'some',
            title: 'Je choisis',
            text: 'Seuls les cerveaux cochés pourront conseiller.',
            tip: 'Retirer la sécurité ou le juridique affaiblit une protection : l’installation se confirme alors dans ton terminal.',
          },
        ]}
      />
      {choosing && <ToggleCards legend="Cerveaux choisis" name="boards" compact options={all} value={selected} onChange={onChange} />}
    </div>
  );
}

export type DraftFailure = { message: string; conflict: boolean };

export function DraftSaveError({ error }: { error: DraftFailure | null }) {
  return (
    error && (
      <p className="stack" role="alert">
        {error.message}
        {error.conflict && (
          <>
            <a href={location.href} target="_blank">
              Brouillon (nouvel onglet)
            </a>
            <button type="button" onClick={() => confirm('Abandonner ?') && location.reload()}>
              Abandonner
            </button>
          </>
        )}
      </p>
    )
  );
}
