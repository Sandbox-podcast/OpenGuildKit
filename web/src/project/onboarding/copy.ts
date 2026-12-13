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
    why: 'Le nom figure dans les consignes et le dossier de chaque tâche.',
  },
  sector: {
    title: 'Dans quel secteur travaille le projet ?',
    why: 'Le secteur suggère des règles à examiner, par exemple DORA en finance.',
    unsure: 'Général : pas de suggestion sectorielle. Les autres critères restent actifs.',
  },
  stack: {
    title: 'Avec quelles technologies le code est-il écrit ?',
    detail: 'Langages, frameworks, bases de données, services de paiement. Ajoute une version quand elle compte : « Python 3.12 ».',
    why: 'React propose des règles pour le front-end, Stripe des règles liées à PCI DSS.',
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
    why: 'Chaque métier suggère des méthodes, par exemple la découverte continue pour le produit.',
    unsure: 'Aucun métier : la pile et le secteur choisissent seuls les modèles.',
  },
  personal_data: {
    title: 'Le logiciel traite-t-il des données personnelles ?',
    detail: 'Des noms, des adresses e-mail, des données de santé ou de paiement : toute information sur une personne.',
    why: 'Oui propose notamment des consignes liées au RGPD.',
    unsure: '« Je ne sais pas » propose les mêmes règles que oui. À toi de les examiner.',
  },
  people_decisions: {
    title: 'Le logiciel note-t-il, classe-t-il ou choisit-il des personnes ?',
    detail: 'À l’embauche, pour un crédit, une assurance, une place d’école ou un prix par personne.',
    why: 'Oui propose des règles liées au règlement européen sur l’IA.',
    unsure: 'Non : aucune suggestion sur ce critère.',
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
    why: 'Avec les sources du projet, autorise la recherche publique tâche par tâche. Les contrôles dépendent de l’hôte.',
    unsure: 'Sources du projet seulement.',
  },
  host: {
    title: 'Quel agent de code utilise l’équipe ?',
    why: 'Claude Code, Codex et Gemini CLI proposent des réglages intégrés. OpenCode : Skill sans hook. Autre : intégration manuelle.',
    unsure: 'Tu peux choisir un agent plus tard.',
  },
  guard: {
    title: 'Quel garde-fou pour l’agent ?',
    detail: 'Ce qui se passe quand l’agent veut modifier un fichier sans tâche approuvée.',
    why: 'Sur un hôte compatible, ce réglage couvre les outils d’édition. Configure la CI pour vérifier les changements faits hors éditeur.',
    unsure: 'Observation : un rappel sans blocage sur les outils couverts.',
  },
  tools: {
    title: 'Avec quels outils l’équipe travaille-t-elle ?',
    detail: 'Suivi des tickets, documentation, CI, messagerie, analyse de sécurité. Écris les noms que l’équipe utilise.',
    why: 'Pour les outils reconnus, openguildkit tools plan propose leurs serveurs MCP.',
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
    why: 'Elles sont ajoutées dans AGENTS.md. L’assistant les charge selon son intégration.',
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
    text: 'Aucun contrôle automatique des modifications par l’hôte.',
    scene: 'La modification passe sans rappel de ce garde-fou.',
  },
  observe: {
    title: 'Observation',
    text: 'Les outils d’édition couverts signalent les écarts.',
    scene: 'Sans tâche approuvée, la modification passe avec un rappel.',
  },
  enforce: {
    title: 'Appliqué',
    text: 'Les outils d’édition couverts exigent une tâche approuvée.',
    scene: 'Sans approbation, la modification est refusée. Utilise des approbations signées pour protéger la décision.',
  },
};

export const HOST_CARDS: Record<string, { title: string; text: string }> = {
  'claude-code': { title: 'Claude Code', text: 'Réglages dans .claude/settings.json et Skill OpenGuildKit.' },
  codex: { title: 'Codex', text: 'Réglages de Codex et Skill OpenGuildKit.' },
  'gemini-cli': { title: 'Gemini CLI', text: 'Réglages de Gemini CLI et GEMINI.md qui importe AGENTS.md.' },
  opencode: {
    title: 'OpenCode',
    text: 'Skill dans .agents/skills, sans hook. Contrôle CI à configurer séparément.',
  },
  other: { title: 'Un autre agent, ou aucun', text: 'Consignes et Skill dans le dépôt, sans réglage d’hôte.' },
};

// The preview is a draft, not proof that the chosen host enforces anything.
export function previewGuard(host: unknown, guard: unknown) {
  if (!Object.hasOwn(HOST_CARDS, String(host))) return 'Agent à choisir';
  if (guard === 'off') return 'Désactivé';
  if (host === 'other' || host === 'opencode') return 'Pas de contrôle intégré';
  return guard === 'enforce' ? 'Blocage demandé' : guard === 'observe' ? 'Observation demandée' : 'À confirmer';
}

export function previewLabel(count: number | undefined, estimated: boolean, busy: boolean, failed: boolean) {
  if (failed) return 'Aperçu indisponible';
  if (busy) return 'Mise à jour…';
  if (count === undefined) return 'À confirmer dans le plan';
  if (estimated) return count === 1 ? 'règle estimée' : 'règles estimées';
  return count === 1 ? 'règle prévue' : 'règles prévues';
}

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
    general: 'Pas de suggestion sectorielle. Les données et les technologies peuvent en ajouter.',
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
    no: 'Aucune donnée personnelle, même pas une adresse e-mail de connexion.',
    unsure: 'Mêmes propositions que oui, à examiner.',
  },
  people_decisions: {
    yes: 'Le logiciel classe des personnes : des règles liées au règlement européen sur l’IA sont proposées.',
    no: 'Aucune proposition sur ce critère.',
  },
  host: {
    'claude-code': 'Réglages dans .claude/settings.json et Skill dans .claude/skills. Examine les hooks proposés dans le plan.',
    codex: 'Réglages de Codex et Skill dans .agents/skills. Examine les hooks proposés dans le plan.',
    'gemini-cli': 'La guilde écrit les réglages de Gemini CLI et un GEMINI.md qui importe AGENTS.md.',
    opencode: 'OpenCode : Skill dans .agents/skills, sans hook. Configure la CI séparément.',
    other: 'Aucun réglage d’hôte. Vérifie la prise en charge d’AGENTS.md et de la Skill avant usage.',
  },
  guard: {
    off: 'Pas de contrôle automatique des modifications. Confirme ce choix au terminal.',
    observe: 'Avec un hook compatible, une modification sans tâche approuvée entraîne un rappel, sans blocage.',
    enforce: 'Sur un hôte compatible, les outils couverts bloquent sans tâche approuvée. Prévois des approbations signées.',
  },
  research: {
    'local-only': 'Autorise les recherches publiques tâche par tâche. Chaque décision est enregistrée.',
    'public-sources': 'Sources publiques si la tâche le permet. Ne partage aucun détail privé. Confirme ce choix au terminal.',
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
    text: 'Sur les hôtes compatibles, choisir entre rappel, blocage ou absence de contrôle.',
    keeps: 'le mode Observation pour les outils d’édition compatibles',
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
