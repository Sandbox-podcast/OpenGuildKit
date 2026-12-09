/**
 * The words of the guided setup: for each question of `init --questions`, the question as a person reads it, why it
 * is asked and what "I don't know" keeps. A question the page does not know shows the CLI's own English.
 */
import { setupPrompt } from '../setup';
import { NORM_FR, reasonLabel } from '../labels';
import type { SetupQuestion, Step } from './journey';

export interface StepCopy {
  title: string;
  /** Examples or a precision under the title. */
  detail?: string;
  /** Why the guild asks, and what the answer changes. */
  why: string;
  /** What the default keeps, or what "I don't know" applies. */
  unsure?: string;
  lang?: 'en';
}

const COPY: Record<string, StepCopy> = {
  name: {
    title: 'Comment s’appelle ton projet ?',
    why: 'Le nom apparaît dans les règles de l’agent et dans le dossier de chaque tâche. Le nom du dossier convient très bien.',
  },
  sector: {
    title: 'Dans quel secteur travaille le projet ?',
    why: 'Le secteur décide des lois proposées au chapitre « Données et lois », comme DORA pour la finance. Tu confirmeras chacune.',
    unsure: 'Général : aucune loi propre à un secteur n’est proposée. Celles des données personnelles le restent.',
  },
  stack: {
    title: 'Avec quelles technologies le code est-il écrit ?',
    detail: 'Langages, frameworks, bases de données, services de paiement. Ajoute une version quand elle compte : « Python 3.12 ».',
    why: 'Chaque technologie présélectionne ses modèles de règles : React apporte les règles du front-end React, Stripe propose PCI DSS.',
    unsure: 'Laisse vide : seuls le secteur et les métiers choisiront les modèles.',
  },
  components: {
    title: 'Voici ce que la guilde a trouvé dans ton dépôt',
    detail: 'Chaque composant a son dossier et ses technologies, lues dans ses manifestes.',
    why: 'Un modèle de règles ne s’applique qu’au composant qui utilise ses technologies : les règles de React ne concernent pas ton API.',
    unsure: 'Garde la détection : tu pourras corriger le profil plus tard avec openguildkit profile.',
  },
  roles: {
    title: 'Quels métiers travaillent sur ce projet ?',
    why: 'Chaque métier apporte sa méthode de base : le back-end apporte les services back-end, le produit la découverte continue. Ses autres méthodes te seront proposées au chapitre des règles.',
    unsure: 'Aucun métier : la pile et le secteur choisissent seuls les modèles.',
  },
  personal_data: {
    title: 'Le logiciel traite-t-il des données personnelles ?',
    detail: 'Des noms, des adresses e-mail, des données de santé ou de paiement : toute information sur une personne.',
    why: 'Oui propose le RGPD et les règles sur les données personnelles. Tu confirmeras chaque loi une par une.',
    unsure: '« Je ne sais pas » compte comme oui, la réponse protectrice : les lois te sont proposées et tu peux refuser chacune.',
  },
  people_decisions: {
    title: 'Le logiciel note-t-il, classe-t-il ou choisit-il des personnes ?',
    detail: 'À l’embauche, pour un crédit, une assurance, une place d’école ou un prix par personne.',
    why: 'Oui propose le règlement européen sur l’IA, qui encadre les décisions sur des personnes.',
    unsure: 'Non : le règlement sur l’IA n’est pas proposé. Tu pourras l’adopter plus tard.',
  },
  patterns: {
    title: 'Quels modèles de travail garder ?',
    detail: 'Un modèle regroupe les règles d’une pratique : un framework, une méthode de métier, une loi.',
    why: 'Ceux-ci sont présélectionnés par tes technologies, ton secteur et tes métiers. Chaque modèle ajoute des règles à lire : au-delà de 80 règles, garde seulement ceux qui concernent le projet.',
    unsure: 'Garde la présélection : c’est ce que fait la touche Entrée dans le terminal.',
  },
  packs: {
    title: 'Ajouter des packs de règles ?',
    detail: 'Les packs recommandés et ceux des modèles retenus sont déjà inclus.',
    why: 'Un pack ajouté s’applique en plus. N’en ajoute un que pour des règles que rien d’autre n’apporte.',
    unsure: 'Aucun pack en plus.',
  },
  boards: {
    title: 'Quels cerveaux peuvent conseiller ?',
    detail: 'Un cerveau par discipline : sécurité, produit, juridique, support, finance…',
    why: 'Pour chaque changement, la guilde convoque seulement les cerveaux qu’il concerne. Les laisser tous disponibles inclut aussi ceux ajoutés plus tard.',
    unsure: 'Tous les cerveaux.',
  },
  research: {
    title: 'L’agent peut-il consulter des sources publiques ?',
    why: 'Avec les sources du projet, une recherche publique est une décision que tu enregistres pour la tâche. Avec Claude Code, les réglages de l’hôte bloquent alors la recherche web de l’agent.',
    unsure: 'Sources du projet seulement.',
  },
  host: {
    title: 'Quel agent de code utilise l’équipe ?',
    why: 'Pour Claude Code, Codex et Gemini CLI, la guilde installe ensuite les réglages et les hooks qui rappellent le conseil à l’agent. Pour un autre agent, les règles restent dans AGENTS.md, sans réglage d’hôte.',
    unsure: 'Un autre agent : tu pourras changer d’hôte plus tard.',
  },
  guard: {
    title: 'Quel garde-fou pour l’agent ?',
    detail: 'Ce qui se passe quand l’agent veut modifier un fichier sans tâche approuvée.',
    why: 'Il décide si le conseil reste un rappel ou devient obligatoire avant que l’agent modifie le code. Les écritures par le shell échappent aux hooks de l’hôte : le contrôle de CI les rattrape.',
    unsure: 'Observation : l’agent est prévenu, jamais bloqué.',
  },
  tools: {
    title: 'Avec quels outils l’équipe travaille-t-elle ?',
    detail: 'Suivi des tickets, documentation, CI, messagerie, analyse de sécurité. Écris les noms que l’équipe utilise.',
    why: 'L’agent saura où lire. Pour les outils que la guilde connaît, openguildkit tools plan propose ensuite leurs serveurs MCP.',
    unsure: 'Ceux trouvés dans le dépôt.',
  },
  checks: {
    title: 'Quelles commandes prouvent que le code fonctionne ?',
    detail: 'Les tests, le lint, la vérification des types.',
    why: 'task verify lance chaque commande gardée à la racine du projet, et une tâche ne peut pas se terminer tant qu’une échoue. Garde une commande seulement si elle passe sur un poste où les dépendances sont installées ; une vérification qui a besoin du réseau reste dans la CI.',
    unsure: 'Aucune : tu en ajouteras avec openguildkit profile add check.',
  },
  conventions: {
    title: 'Quelles règles maison l’agent doit-il suivre ?',
    detail: 'Une règle par ligne : le nom des branches, la langue des commits, ce qu’il ne faut jamais toucher.',
    why: 'Elles s’ajoutent à AGENTS.md, que l’agent lit avant chaque tâche.',
    unsure: 'Aucune.',
  },
};

/** The words of a question: the page's French when it knows the ID, otherwise the CLI's English prompt and help. */
export function stepCopy(q: SetupQuestion): StepCopy {
  const known = COPY[q.id];
  if (known) return known;
  const prompt = setupPrompt(q);
  return { title: prompt.text, why: q.help ?? '', unsure: q.unsure, lang: prompt.lang };
}

/** The guard choices, each with what happens when the agent edits a file without an approved task. */
export const GUARD_CARDS: Record<string, { title: string; text: string; scene: string }> = {
  off: {
    title: 'Désactivé',
    text: 'Rien ne rappelle le conseil à l’agent et aucune modification n’est vérifiée.',
    scene: 'L’agent modifie le fichier. Tout repose sur sa lecture d’AGENTS.md.',
  },
  observe: {
    title: 'Observation',
    text: 'Chaque demande rappelle à l’agent d’ouvrir une tâche et de consulter le conseil.',
    scene: 'L’agent modifie le fichier, et il est prévenu qu’aucune tâche approuvée ne couvre ce changement.',
  },
  enforce: {
    title: 'Appliqué',
    text: 'Les modifications par les outils d’édition de l’agent sont refusées tant qu’une personne n’a pas approuvé une tâche.',
    scene:
      'La modification est refusée. Utilise-le avec des approbations signées : sans elles, un agent qui écrit des fichiers peut forger une approbation.',
  },
};

export const HOST_CARDS: Record<string, { title: string; text: string }> = {
  'claude-code': { title: 'Claude Code', text: 'Réglages et hooks dans .claude/settings.json, et la Skill OpenGuildKit.' },
  codex: { title: 'Codex', text: 'Réglages et hooks de Codex, et la Skill OpenGuildKit.' },
  'gemini-cli': { title: 'Gemini CLI', text: 'Réglages et hooks de Gemini CLI, et un GEMINI.md qui importe AGENTS.md.' },
  opencode: {
    title: 'OpenCode',
    text: 'Skill dans .agents/skills et règles dans AGENTS.md. Le garde-fou de fusion se configure dans la CI.',
  },
  other: { title: 'Un autre agent, ou aucun', text: 'Les règles restent dans AGENTS.md, sans réglage d’hôte.' },
};

export const RESEARCH_CARDS: Record<string, { title: string; text: string }> = {
  'local-only': { title: 'Sources du projet', text: 'L’agent travaille avec le dépôt. Une recherche publique se décide tâche par tâche.' },
  'public-sources': {
    title: 'Recherche publique permise',
    text: 'Quand une tâche l’autorise, l’agent consulte des sources publiques, sans détail privé du projet.',
  },
};

/** The roles, grouped as a team sees them; a role the page does not know goes to the last group. */
export const ROLE_GROUPS: { title: string; ids: string[] }[] = [
  { title: 'Technique', ids: ['engineering', 'frontend', 'backend', 'devops', 'security', 'qa', 'performance', 'data'] },
  { title: 'Produit et design', ids: ['product', 'design', 'project-management', 'localisation', 'developer-relations-and-docs'] },
  { title: 'Clients et marché', ids: ['marketing', 'communication', 'sales', 'partnerships', 'customer-success', 'support'] },
  { title: 'Fonctions de l’entreprise', ids: ['leadership', 'finance', 'procurement', 'legal', 'hr', 'it-and-workplace', 'operations'] },
];

/** A step in a few words, for the chapter rail and a chapter's opening. */
const STEP_TITLES: Record<string, string> = {
  name: 'Le nom du projet',
  sector: 'Le secteur',
  stack: 'Les technologies',
  components: 'Les composants du dépôt',
  roles: 'Les métiers',
  personal_data: 'Les données personnelles',
  people_decisions: 'Les décisions sur des personnes',
  patterns: 'Les modèles de travail',
  packs: 'Les packs de règles en plus',
  boards: 'Les cerveaux du conseil',
  research: 'La recherche publique',
  host: 'L’agent de code',
  guard: 'Le garde-fou',
  tools: 'Les outils de l’équipe',
  checks: 'Les vérifications',
  conventions: 'Les règles maison',
};
export const stepTitle = (step: Step) =>
  step.kind === 'norm'
    ? (NORM_FR[step.norm!] ?? step.norm!)
    : step.kind === 'review'
      ? 'Le plan et le sceau'
      : (STEP_TITLES[step.question?.id ?? ''] ?? step.question?.prompt ?? '');

/** Why `recommend` or `preview` brings a pattern, in French where the page knows the words. */
export const reasonText = (reason: string) => (reasonLabel(reason) ?? reason).replace('(core method)', '(méthode de base)');
