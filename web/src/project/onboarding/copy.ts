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

/**
 * What each answer changes, in a bubble next to its card, by question and choice. The recommended answer of a question
 * is the first of RECOMMENDED; a question without one has no advice the guild can give without knowing the project.
 */
export const CHOICE_TIPS: Record<string, Record<string, string>> = {
  sector: {
    general:
      'Aucun secteur réglementé ne correspond. Seules les lois liées aux données personnelles ou à ta pile restent proposées. Le bon choix si tu hésites.',
    'software-publisher': 'Tu édites un logiciel que des clients installent ou utilisent en ligne (SaaS).',
    'e-commerce': 'Une boutique ou une place de marché en ligne qui vend à des consommateurs de l’Union européenne.',
    'financial-services': 'Une banque, un assureur, un acteur du paiement ou de l’investissement, ou leur prestataire informatique.',
    insurance: 'Un assureur, un réassureur, un intermédiaire, ou un logiciel qui distribue, tarifie ou gère des contrats.',
    healthcare: 'Un logiciel qui traite des données de santé ou sert des soignants, des patients ou des dispositifs médicaux.',
    education: 'Un logiciel pour des écoles, des universités, des organismes de formation, des élèves ou leurs parents.',
    'public-sector':
      'Un logiciel construit pour une administration, une collectivité ou une institution publique, ou vendu à l’une d’elles.',
    'critical-infrastructure': 'Énergie, transport, eau, infrastructures numériques, industrie : les secteurs que liste NIS 2.',
    aerospace: 'Un organisme agréé de l’aviation civile : conception, production, maintenance, exploitation, navigation aérienne.',
    automotive: 'Un constructeur, un équipementier, ou un logiciel qui met à jour ou gère des véhicules routiers.',
  },
  personal_data: {
    yes: 'Le logiciel stocke ou lit des informations sur des personnes. Le RGPD t’est proposé ensuite, et tu le confirmes.',
    no: 'Aucune information sur une personne, pas même une adresse e-mail de connexion. Aucune loi sur les données personnelles n’est proposée.',
    unsure: 'Compté comme oui, la réponse protectrice : les lois te sont proposées et tu peux refuser chacune.',
  },
  people_decisions: {
    yes: 'Le logiciel note, classe ou trie des personnes. Le règlement européen sur l’IA t’est proposé ensuite.',
    no: 'Il ne décide rien sur des personnes. Le règlement sur l’IA n’est pas proposé ; tu pourras l’adopter plus tard.',
  },
  host: {
    'claude-code':
      'La guilde écrit .claude/settings.json et ses hooks, puis installe la Skill OpenGuildKit : Claude Code consulte le conseil avant de coder.',
    codex: 'La guilde écrit les réglages et les hooks de Codex, puis installe la Skill dans .agents/skills.',
    'gemini-cli': 'La guilde écrit les réglages de Gemini CLI et un GEMINI.md qui importe AGENTS.md.',
    opencode: 'La Skill va dans .agents/skills et les règles dans AGENTS.md. OpenCode n’a pas de hook : la CI fait le contrôle.',
    other: 'Aucun réglage d’hôte n’est écrit : ton agent lit les règles dans AGENTS.md. Tu pourras choisir un hôte plus tard.',
  },
  guard: {
    off: 'Rien ne rappelle le conseil à l’agent. Baisser le garde-fou affaiblit une protection : tu le confirmes dans ton terminal.',
    observe:
      'Le bon départ : à chaque demande, l’agent est rappelé à l’ordre, sans jamais être bloqué. Tu passeras en « Appliqué » quand l’équipe sera rodée.',
    enforce:
      'Le plus strict : sans tâche approuvée, les outils d’édition de l’agent sont bloqués. À utiliser avec des approbations signées.',
  },
  research: {
    'local-only':
      'L’agent s’appuie sur le dépôt. Pour une tâche précise, tu peux autoriser une recherche publique, et ta décision est enregistrée.',
    'public-sources':
      'L’agent peut citer des pages web publiques quand une tâche l’autorise, sans y glisser de détail privé. Ce choix affaiblit une protection : il se confirme dans ton terminal.',
  },
};

/** The answer the guild advises for each question that has one, by question ID. */
export const RECOMMENDED: Record<string, string> = { guard: 'observe', research: 'local-only' };

/** The chapters a personalised setup chooses (TOPIC_IDS): what each sets, and what it keeps when left out. */
export const TOPIC_CARDS: Record<string, { title: string; text: string; keeps: string }> = {
  projet: {
    title: 'Technologies et composants',
    text: 'Corriger la pile et les composants que la guilde a trouvés dans le dépôt.',
    keeps: 'la détection du dépôt',
  },
  equipe: {
    title: 'Les métiers de l’équipe',
    text: 'Choisir les métiers dont l’agent suit la méthode : back-end, produit, design, support…',
    keeps: 'aucun métier, la pile et le secteur choisissent les modèles',
  },
  regles: {
    title: 'Modèles et packs de règles',
    text: 'Garder ou retirer les modèles présélectionnés, et ajouter des packs de règles.',
    keeps: 'la présélection recommandée',
  },
  conseil: {
    title: 'Le conseil et la recherche',
    text: 'Choisir les cerveaux qui conseillent, et autoriser ou non la recherche publique.',
    keeps: 'tous les cerveaux, les sources du projet seulement',
  },
  agent: {
    title: 'Le garde-fou de l’agent',
    text: 'Décider si l’agent est seulement prévenu, ou bloqué tant qu’une tâche n’est pas approuvée.',
    keeps: 'le mode Observation, où l’agent est prévenu sans jamais être bloqué',
  },
  habitudes: {
    title: 'Outils, vérifications et règles maison',
    text: 'Les outils de l’équipe, les commandes de test à lancer, les conventions à suivre.',
    keeps: 'les outils détectés et les choix du brouillon, dont les vérifications indiquées dans le plan',
  },
};

/** Technologies offered as cards when the repository shows no component; their names are those the catalog matches. */
export const STACK_CHOICES = [
  'Python',
  'TypeScript',
  'React',
  'Next.js',
  'Vue',
  'Angular',
  'Svelte',
  'Django',
  'FastAPI',
  'Ruby on Rails',
  'Laravel',
  'Symfony',
  'Spring Boot',
  'ASP.NET Core',
  'Go',
  'Rust',
  'Flutter',
  'React Native',
  'PostgreSQL',
  'Docker',
  'Kubernetes',
  'Terraform',
  'Stripe',
  'GitHub Actions',
];

/** The tools teams name most, as the registry titles them, grouped as a team thinks of them. */
export const TOOL_GROUPS: { title: string; tools: string[] }[] = [
  { title: 'Code et intégration continue', tools: ['GitHub', 'GitLab', 'Bitbucket', 'Jenkins', 'CircleCI'] },
  { title: 'Tickets et projets', tools: ['Jira', 'Linear', 'Asana', 'Trello', 'ClickUp'] },
  { title: 'Documentation', tools: ['Confluence', 'Notion', 'GitBook'] },
  { title: 'Messagerie', tools: ['Slack', 'Microsoft Teams', 'Discord'] },
  { title: 'Production et erreurs', tools: ['Sentry', 'Datadog', 'Grafana'] },
  { title: 'Design et qualité', tools: ['Figma', 'Storybook', 'SonarQube', 'Snyk', 'Semgrep'] },
];

/** Conventions offered as cards: the French words shown, and the sentence written in AGENTS.md, in its language. */
export const CONVENTION_CHOICES: { label: string; text: string }[] = [
  { label: 'Messages de commit au format Conventional Commits', text: 'Use Conventional Commits for commit messages.' },
  { label: 'Une branche par changement, nommée d’après son ticket', text: 'Work on one branch per change, named after its ticket.' },
  { label: 'Un test qui reproduit chaque bug avant sa correction', text: 'Add a test that reproduces each bug before fixing it.' },
  {
    label: 'Ne jamais modifier un fichier généré à la main',
    text: 'Never edit a generated file by hand: change its source and generate it again.',
  },
  {
    label: 'La documentation change avec le code',
    text: 'Update the documentation in the same change as the code it describes.',
  },
  { label: 'Une ligne au CHANGELOG pour chaque changement visible', text: 'Add a CHANGELOG line for each change a user can see.' },
];

/** The reasons offered to decline a proposed law; the person can still write their own. */
export const DECLINE_REASONS = [
  'Le projet ne remplit pas les conditions de cette loi.',
  'Une autre équipe ou un autre dispositif la couvre déjà.',
  'Prototype sans données réelles pour l’instant.',
];

/** The roles, grouped as a team sees them; a role the page does not know goes to the last group. */
export const ROLE_GROUPS: { title: string; ids: string[] }[] = [
  { title: 'Technique', ids: ['engineering', 'frontend', 'backend', 'devops', 'security', 'qa', 'performance', 'data'] },
  { title: 'Produit et design', ids: ['product', 'design', 'project-management', 'localisation', 'developer-relations-and-docs'] },
  { title: 'Clients et marché', ids: ['marketing', 'communication', 'sales', 'partnerships', 'customer-success', 'support'] },
  { title: 'Fonctions de l’entreprise', ids: ['leadership', 'finance', 'procurement', 'legal', 'hr', 'it-and-workplace', 'operations'] },
];

/** What each role covers, in its card's bubble: the agent follows its core method on the tasks it concerns. */
export const ROLE_TIPS: Record<string, string> = {
  engineering: 'Le code au quotidien : relecture, tests, dette technique.',
  frontend: 'Les écrans et l’interface : composants, accessibilité, performance côté navigateur.',
  backend: 'Les services côté serveur : API, bases de données, migrations.',
  devops: 'Le déploiement et l’hébergement : CI, infrastructure, supervision.',
  security: 'Les menaces et les secrets : authentification, failles, dépendances.',
  qa: 'La qualité : plans de test, non-régression, recette.',
  performance: 'La vitesse et la charge : temps de réponse, coûts, montée en charge.',
  data: 'Les données et l’IA : pipelines, modèles, qualité des données.',
  product: 'Le produit : besoins des utilisateurs, priorités, mesure de l’usage.',
  design: 'L’expérience : parcours, maquettes, système de design.',
  'project-management': 'L’organisation : planning, risques, suivi des livraisons.',
  localisation: 'Les langues : traduction, formats de date et de monnaie.',
  'developer-relations-and-docs': 'La documentation et les développeurs qui utilisent ton produit.',
  marketing: 'Les campagnes et les pages qui font connaître le produit.',
  communication: 'Les messages publics et internes, la marque.',
  sales: 'Les ventes : offres, devis, relation avec les prospects.',
  partnerships: 'Les partenaires, intégrations et accords commerciaux.',
  'customer-success': 'Les clients après la vente : adoption, renouvellement.',
  support: 'Les demandes des clients : tickets, base de connaissances.',
  'trust-and-safety': 'Les contenus et les abus : modération, signalements.',
  leadership: 'La direction : stratégie, arbitrages, objectifs.',
  finance: 'L’argent : budget, facturation, paie, dépenses.',
  procurement: 'Les achats : fournisseurs, contrats, licences.',
  legal: 'Le droit : contrats, conformité, propriété intellectuelle.',
  hr: 'Les personnes : recrutement, contrats de travail, données des salariés.',
  'it-and-workplace': 'L’informatique interne : postes, comptes, outils des salariés.',
  operations: 'Le fonctionnement de l’entreprise : processus, fournisseurs, logistique.',
};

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
