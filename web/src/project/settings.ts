/**
 * The settings of one repository as a list of rows: what is applied, where it comes from and what a person can do
 * about it (#665). Pure: the Settings view feeds it the profile and the organization policy and draws the rows.
 *
 * The categories, defaults and levels follow the installation parameter matrix (docs/installation-parameters-matrix.md);
 * the page is docs/settings-access.md. Each row's `id` is a stable destination: `#/blueprint/reglages/<id>`.
 */
import { GUARD_CARDS, RECOMMENDED } from './onboarding/copy';
import type { Profile } from './types';

export type SettingState = 'active' | 'default' | 'custom' | 'disabled' | 'todo' | 'irrelevant' | 'action' | 'imposed';

export type Category = 'agent' | 'approval' | 'advice' | 'data' | 'rules' | 'team' | 'verification' | 'identity';
export const CATEGORY_ORDER: { id: Category; label: string }[] = [
  { id: 'agent', label: 'Agent et garde-fou' },
  { id: 'approval', label: 'Approbation' },
  { id: 'advice', label: 'Conseil' },
  { id: 'data', label: 'Données et loi' },
  { id: 'rules', label: 'Règles' },
  { id: 'verification', label: 'Vérification' },
  { id: 'team', label: 'Équipe et outils' },
  { id: 'identity', label: 'Identité' },
];

/** The minimum an organization policy sets (`org-catalog policy --json`); `policy` is null without one. */
export interface OrgPolicy {
  commit: string;
  minimum: { guard?: string; approval?: string; separate_requester?: boolean };
  packs: string[];
  frozen: { by: string; reason: string; since: string } | null;
}

/** A change the page can save itself: the field and the value each option writes. */
export interface Choice {
  value: string;
  label: string;
}
export interface SettingRow {
  id: string;
  category: Category;
  label: string;
  state: SettingState;
  /** The value in force, in words. */
  value: string;
  /** Where it comes from: the organization, the last change in the profile history, or the setup. */
  origin: string;
  /** What the organization requires, when it does: shown whatever the state. */
  constraint?: string;
  /** Why the row needs an action, or what the state means here. */
  note?: string;
  effects: string;
  /** A change of this setting alters what an approval rests on: open tasks are consulted again. */
  voids: boolean;
  /** The profile command a person types, with NAME and WHY to fill in. */
  command?: string;
  /** The page edits it with a choice; the value written for each. */
  choices?: Choice[];
  /** The choice that restores the default, when the default is a value the page can write. */
  restore?: string;
  /** An existing screen that edits it. */
  link?: { href: string; label: string };
  history?: { by: string; on: string; reason: string };
}

const PERSON = '--by NOM --reason RAISON';
const GUARD_LEVEL: Record<string, number> = { off: 0, observe: 1, enforce: 2 };
const GUARD_LABEL: Record<string, string> = Object.fromEntries(Object.entries(GUARD_CARDS).map(([k, v]) => [k, v.title]));
const HOST_LABEL: Record<string, string> = {
  'claude-code': 'Claude Code',
  codex: 'Codex',
  'gemini-cli': 'Gemini CLI',
  opencode: 'OpenCode',
  other: 'Un autre agent',
};
const RESEARCH_LABEL: Record<string, string> = {
  'local-only': 'Locale uniquement',
  'public-sources': 'Sources publiques autorisées, tâche par tâche',
};
const PROFILE_TAB = { href: '#/blueprint/profil', label: 'Ouvrir le profil' };
const yesNo = (on: boolean) => (on ? 'Activée' : 'Désactivée');

/** The last entry of the profile history that names the setting, for the origin. */
function lastChange(profile: Profile, keys: string[]) {
  const words = (text: string) => text.toLowerCase().split(/[^a-z_-]+/);
  return [...(profile.changes ?? [])].reverse().find((c) => words(c.change).some((w) => keys.includes(w)));
}

/** A choice that lowers a protection: the person types it at a terminal. */
export function weakens(id: string, before: string, after: string): boolean {
  if (id === 'guard') return (GUARD_LEVEL[after] ?? 0) < (GUARD_LEVEL[before] ?? 0);
  if (id === 'research') return after === 'public-sources' && before !== 'public-sources';
  if (id === 'separate_requester') return before !== after;
  return false;
}

interface Spec {
  id: string;
  category: Category;
  label: string;
  keys: string[];
  effects: string;
  voids?: boolean;
  command?: string;
  link?: SettingRow['link'];
  choices?: Choice[];
  restore?: string;
}

const SPECS: Spec[] = [
  {
    id: 'host',
    category: 'agent',
    label: 'Hôte de l’agent',
    keys: ['host'],
    effects: 'Décide des réglages, des hooks et des fichiers d’instructions que la guilde écrit, et de ce que `check` exige.',
    command: `openguildkit profile set host HÔTE ${PERSON}`,
    choices: Object.entries(HOST_LABEL).map(([value, label]) => ({ value, label })),
    restore: 'other',
  },
  {
    id: 'guard',
    category: 'agent',
    label: 'Garde-fou des modifications',
    keys: ['guard'],
    effects: 'Ce qui arrive quand l’agent modifie un fichier sans tâche approuvée : rien, un rappel, ou un refus.',
    command: `openguildkit profile set guard off|observe|enforce ${PERSON}`,
    choices: Object.entries(GUARD_LABEL).map(([value, label]) => ({ value, label })),
    restore: RECOMMENDED.guard,
  },
  {
    id: 'frozen',
    category: 'agent',
    label: 'Gel du projet',
    keys: ['freeze', 'frozen'],
    effects: 'En cas de gel, le hook actif refuse les modifications qu’il reçoit. Le contrôle guard --ci vérifie aussi le gel.',
    command: `openguildkit profile set freeze on|off ${PERSON}`,
  },
  {
    id: 'restricted_paths',
    category: 'agent',
    label: 'Chemins fermés à l’agent',
    keys: ['restricted-paths', 'restricted_paths'],
    effects: 'Le hook actif signale ces modifications en observation et les refuse en mode bloquant.',
    command: `openguildkit profile set restricted-paths CHEMIN ${PERSON}`,
  },
  {
    id: 'approval',
    category: 'approval',
    label: 'Mode d’approbation',
    keys: ['approval'],
    effects: 'Sceaux locaux, ou approbations signées par des personnes nommées.',
    command: `openguildkit profile set approval signed --signers CHEMIN --approver NOM ${PERSON}`,
  },
  {
    id: 'separate_requester',
    category: 'approval',
    label: 'Demandeur distinct de l’approbateur',
    keys: ['separate-requester', 'separate_requester'],
    effects: 'Le demandeur d’une tâche ne peut pas l’approuver : deux personnes par changement.',
    command: `openguildkit profile set separate-requester on|off ${PERSON}`,
    choices: [
      { value: 'on', label: 'Activée' },
      { value: 'off', label: 'Désactivée' },
    ],
    restore: 'off',
  },
  {
    id: 'waivers',
    category: 'approval',
    label: 'Dérogations',
    keys: ['waivers'],
    effects: 'Des personnes nommées peuvent déroger à un point bloquant, pour une durée limitée.',
    command: `openguildkit profile set waivers allowed --allowed-by NOM --max-days 30 ${PERSON}`,
    link: PROFILE_TAB,
  },
  {
    id: 'light_paths',
    category: 'approval',
    label: 'Voie courte',
    keys: ['light-paths', 'light_paths'],
    effects: 'Les changements sur ces chemins évitent le parcours complet d’une tâche.',
    command: `openguildkit profile set light-paths 'docs/**' ${PERSON}`,
  },
  {
    id: 'research',
    category: 'advice',
    label: 'Recherche publique',
    keys: ['research'],
    effects: 'En « Locale uniquement », une recherche publique demande une autorisation par tâche.',
    command: `openguildkit profile set research local-only|public-sources ${PERSON}`,
    choices: Object.entries(RESEARCH_LABEL).map(([value, label]) => ({ value, label })),
    restore: RECOMMENDED.research,
  },
  {
    id: 'boards',
    category: 'advice',
    label: 'Expertises consultées',
    keys: ['board', 'boards'],
    effects: 'Expertises disponibles pour la revue. Sans sélection, toutes le sont.',
    command: `openguildkit profile add|remove board ID_EXPERTISE ${PERSON}`,
    link: PROFILE_TAB,
    voids: true,
  },
  {
    id: 'required_boards',
    category: 'advice',
    label: 'Expertises obligatoires',
    keys: ['required-board', 'required_boards'],
    effects: 'Ces expertises sont requises à chaque consultation.',
    command: `openguildkit profile add|remove required-board ID_EXPERTISE ${PERSON}`,
    link: PROFILE_TAB,
    voids: true,
  },
  {
    id: 'personal_data',
    category: 'data',
    label: 'Données personnelles',
    keys: ['personal-data', 'personal_data'],
    effects: 'Propose les réglementations de protection des données et la question sur les décisions concernant des personnes.',
    command: `openguildkit profile set personal-data yes|no ${PERSON}`,
    voids: true,
  },
  {
    id: 'people_decisions',
    category: 'data',
    label: 'Décisions concernant des personnes',
    keys: ['people-decisions', 'people_decisions'],
    effects: 'Un oui propose le règlement européen sur l’IA pour un système qui décide à propos de personnes.',
    command: `openguildkit profile set people-decisions yes|no ${PERSON}`,
    voids: true,
  },
  {
    id: 'ask_every_rule',
    category: 'rules',
    label: 'Toutes les règles demandées',
    keys: ['ask-every-rule', 'ask_every_rule'],
    effects: 'Chaque règle est demandée à chaque tâche, pour un audit complet.',
    command: `openguildkit profile set ask-every-rule yes|no ${PERSON}`,
    voids: true,
  },
  {
    id: 'checks',
    category: 'verification',
    label: 'Commandes de vérification',
    keys: ['check', 'checks'],
    effects: '`task verify` lance chaque commande, et chacune est obligatoire.',
    command: `openguildkit profile add check "npm test" ${PERSON}`,
    link: PROFILE_TAB,
    voids: true,
  },
  {
    id: 'tools',
    category: 'team',
    label: 'Outils approuvés',
    keys: ['tool', 'tools'],
    effects: 'Un livrable métier ne démarre qu’avec un outil approuvé ; `tools plan` nomme les serveurs MCP.',
    command: `openguildkit profile add tool OUTIL ${PERSON}`,
    link: { href: '#/arsenal', label: 'Ouvrir l’Arsenal' },
  },
  {
    id: 'conventions',
    category: 'team',
    label: 'Conventions de l’équipe',
    keys: ['convention', 'conventions'],
    effects: 'Des règles d’une ligne que l’agent lit dans AGENTS.md.',
    command: `openguildkit profile add convention "RÈGLE" ${PERSON}`,
    link: PROFILE_TAB,
  },
  {
    id: 'sector',
    category: 'identity',
    label: 'Secteur',
    keys: ['sector'],
    effects: 'Propose les motifs et réglementations du secteur.',
    command: `openguildkit profile set sector SECTEUR ${PERSON}`,
    voids: true,
  },
];

type Reading = Pick<SettingRow, 'state' | 'value'> & { note?: string };
const list = (items: string[] | undefined): string[] => items ?? [];

/** What the profile says about one setting: its state and value, before the organization and the history are read. */
function read(id: string, p: Profile): Reading {
  const text = (value: string, recommended: string, labels: Record<string, string>): Reading => ({
    state: value === recommended ? 'default' : 'custom',
    value: labels[value] ?? value,
  });
  switch (id) {
    case 'host':
      return p.host
        ? text(p.host, 'other', HOST_LABEL)
        : { state: 'todo', value: 'Pas encore choisi', note: 'Sans hôte, aucun hook ne rappelle le conseil à l’agent.' };
    case 'guard': {
      const guard = p.guard ?? 'off';
      return guard === 'off'
        ? { state: 'disabled', value: GUARD_LABEL.off!, note: 'Le garde-fou local ne vérifie pas les modifications.' }
        : text(guard, RECOMMENDED.guard!, GUARD_LABEL);
    }
    case 'frozen': {
      const frozen = p.frozen;
      return frozen ? { state: 'active', value: `Gelé par ${frozen.by}`, note: frozen.reason } : { state: 'default', value: 'Pas de gel' };
    }
    case 'restricted_paths': {
      const rules = p.restricted_paths ?? [];
      return rules.length
        ? { state: 'custom', value: rules.flatMap((r) => r.paths).join(', ') }
        : { state: 'default', value: 'Aucun chemin fermé' };
    }
    case 'approval':
      return p.approval?.mode === 'signed'
        ? { state: 'custom', value: `Signée, ${list(p.approval.approvers).join(', ') || 'approbateurs à nommer'}` }
        : { state: 'default', value: 'Sceau local, au terminal' };
    case 'separate_requester':
      return p.separate_requester ? { state: 'active', value: yesNo(true) } : { state: 'default', value: yesNo(false) };
    case 'waivers':
      return p.waivers
        ? { state: 'custom', value: `${p.waivers.allowed_by.join(', ')}, ${p.waivers.max_days} jours au plus` }
        : { state: 'default', value: 'Aucune dérogation' };
    case 'light_paths': {
      const paths = p.light_paths ?? [];
      return paths.length ? { state: 'custom', value: paths.join(', ') } : { state: 'default', value: 'Aucune voie courte' };
    }
    case 'research':
      return text(p.research ?? 'local-only', RECOMMENDED.research!, RESEARCH_LABEL);
    case 'boards':
      return list(p.boards).length
        ? { state: 'custom', value: p.boards!.join(', ') }
        : { state: 'default', value: 'Toutes les expertises sont disponibles' };
    case 'required_boards':
      return list(p.required_boards).length
        ? { state: 'active', value: p.required_boards!.join(', ') }
        : { state: 'default', value: 'Aucune expertise obligatoire' };
    case 'personal_data':
      return p.personal_data === undefined
        ? { state: 'todo', value: 'Pas encore répondu', note: 'La réponse décide des réglementations proposées.' }
        : { state: p.personal_data ? 'active' : 'custom', value: p.personal_data ? 'Oui' : 'Non' };
    case 'people_decisions':
      return p.personal_data !== true
        ? {
            state: 'irrelevant',
            value: 'Sans objet',
            note: 'Cette question ne se pose que si le projet contient des données personnelles.',
          }
        : { state: p.people_decisions ? 'active' : 'default', value: p.people_decisions ? 'Oui' : 'Non' };
    case 'ask_every_rule':
      return p.ask_every_rule
        ? { state: 'active', value: yesNo(true) }
        : { state: 'default', value: 'Seules les règles utiles à la tâche' };
    case 'checks':
      return list(p.checks).length
        ? { state: 'active', value: `${p.checks!.length} commande(s) : ${p.checks!.join(', ')}` }
        : {
            state: 'todo',
            value: 'Aucune commande',
            note: '`task verify` ne lance rien : aucune tâche n’est vérifiée par les tests du projet.',
          };
    case 'tools':
      return list(p.tools).length ? { state: 'custom', value: p.tools!.join(', ') } : { state: 'default', value: 'Aucun outil nommé' };
    case 'conventions':
      return list(p.conventions).length
        ? { state: 'custom', value: `${p.conventions!.length} convention(s)` }
        : { state: 'default', value: 'Aucune convention' };
    default:
      return text(p.sector ?? 'general', 'general', {});
  }
}

/** The organization's requirement on a setting, and whether the profile meets it. */
function constraint(id: string, p: Profile, policy: OrgPolicy | null): { text: string; met: boolean } | null {
  const minimum = policy?.minimum;
  if (!minimum) return null;
  const at = `Défini par ton organisation (politique ${policy!.commit.slice(0, 12)})`;
  if (id === 'guard' && minimum.guard)
    return {
      text: `${at} : au moins « ${GUARD_LABEL[minimum.guard] ?? minimum.guard} ».`,
      met: (GUARD_LEVEL[p.guard ?? 'off'] ?? 0) >= (GUARD_LEVEL[minimum.guard] ?? 0),
    };
  if (id === 'approval' && minimum.approval === 'signed')
    return { text: `${at} : approbations signées.`, met: p.approval?.mode === 'signed' };
  if (id === 'separate_requester' && minimum.separate_requester)
    return { text: `${at} : demandeur distinct de l’approbateur.`, met: !!p.separate_requester };
  return null;
}

/** The choices a person may still pick: under an organization minimum, never a lower guard or a lifted separation. */
function allowed(spec: Spec, policy: OrgPolicy | null): Choice[] | undefined {
  const floor = spec.id === 'guard' ? policy?.minimum.guard : undefined;
  const lifted = spec.id === 'separate_requester' && policy?.minimum.separate_requester;
  return spec.choices?.filter(
    (c) => (!floor || (GUARD_LEVEL[c.value] ?? 0) >= (GUARD_LEVEL[floor] ?? 0)) && !(lifted && c.value === 'off'),
  );
}

/** An edit hook is not part of the setup plan on these hosts (see hosts.py). */
function hookless(p: Profile): boolean {
  return !['claude-code', 'codex', 'gemini-cli'].includes(p.host ?? '');
}

export function settingRows(profile: Profile, policy: OrgPolicy | null): SettingRow[] {
  return SPECS.map((spec) => {
    const reading = read(spec.id, profile);
    const rule = constraint(spec.id, profile, policy);
    const history = lastChange(profile, spec.keys);
    const choices = allowed(spec, policy);
    const locked = rule?.met && (!choices || choices.length < 2);
    const row: SettingRow = {
      id: spec.id,
      category: spec.category,
      label: spec.label,
      state: reading.state,
      value: reading.value,
      origin: history ? `Modifié par ${history.by} le ${history.on}` : locked ? 'Ton organisation' : 'Choix de l’installation',
      note: reading.note,
      effects: spec.effects,
      voids: !!spec.voids,
      command: rule && choices ? undefined : spec.command,
      choices: locked ? undefined : choices,
      restore: choices?.some((c) => c.value === spec.restore) ? spec.restore : undefined,
      link: spec.link,
      history,
    };
    const noHook = hookless(profile);
    if ((spec.id === 'frozen' || spec.id === 'restricted_paths') && (noHook || (profile.guard ?? 'off') === 'off')) {
      row.effects =
        spec.id === 'frozen'
          ? 'Sans hook actif, le gel ne bloque pas les modifications locales. Vérifie que guard --ci est configuré avant fusion.'
          : 'Sans hook actif, le garde-fou local ne contrôle pas les modifications de ces chemins.';
    }
    if (spec.id === 'restricted_paths' && profile.host === 'claude-code') {
      row.effects += ' Avec Claude Code, host apply ajoute aussi des règles de refus aux outils de fichiers.';
    }
    if (spec.id === 'guard' && noHook) {
      row.effects = 'Sans hook local, ce réglage ne déclenche ni rappel ni refus lors de la modification d’un fichier.';
      if ((profile.guard ?? 'off') !== 'off') {
        row.state = 'action';
        row.note = 'Pas de hook pour cet hôte. Vérifie que le contrôle avant fusion est configuré dans la CI du dépôt.';
      }
    }
    if (rule) row.constraint = rule.text;
    if (rule && !rule.met) {
      row.state = 'action';
      row.note = 'Le profil est sous le minimum de ton organisation : relève-le.';
    } else if (locked) {
      row.state = 'imposed';
    }
    return row;
  });
}

/** The profile after the choice, for the review and the save: the field is removed when the choice is its default. */
export function applyChoice(profile: Profile, id: string, value: string): Profile {
  const next: Profile = { ...profile };
  if (id === 'separate_requester') {
    if (value === 'on') next.separate_requester = true;
    else delete next.separate_requester;
  } else if (id === 'guard') next.guard = value as Profile['guard'];
  else if (id === 'research') next.research = value as Profile['research'];
  else if (id === 'host') next.host = value;
  return next;
}

/** The value a choice replaces, in the same words as the choices: for the "before → after" lines of the review. */
export function currentChoice(profile: Profile, id: string): string {
  if (id === 'separate_requester') return profile.separate_requester ? 'on' : 'off';
  if (id === 'guard') return profile.guard ?? 'off';
  if (id === 'research') return profile.research ?? 'local-only';
  return profile.host ?? '';
}

/** The `profile set` a person types for the choice: the same change the page would save. */
export function choiceCommand(id: string, value: string): string {
  const field = id === 'separate_requester' ? 'separate-requester' : id;
  return `openguildkit profile set ${field} ${value} ${PERSON}`;
}
