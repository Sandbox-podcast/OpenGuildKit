<p align="center">
  <img src="assets/brand/logo.png" alt="Open Guild Kit" width="460">
</p>

<p align="center"><a href="README.en.md">English version</a></p>

OpenGuildKit est un framework open source pour les équipes qui développent avec des agents IA. Tu choisis les règles que tes agents doivent suivre, et tu fais relire chaque changement par les métiers qu'il concerne avant de le valider.

Tu décris un changement à ton agent de code : Claude Code, Codex, Gemini CLI ou un autre. OpenGuildKit choisit les métiers concernés (par exemple la sécurité, le juridique ou la finance), et l'agent rédige l'avis de chacun. Tu lis ces avis et tu décides dans ton terminal. OpenGuildKit ne remet le brief d'implémentation à l'agent qu'après ton accord, et le garde-fou signale ou refuse une modification qu'aucune tâche approuvée ne couvre.

C'est un outil en ligne de commande écrit en Python, sans dépendance à l'exécution, avec un catalogue de règles et de boards et une interface web locale. Il n'appelle aucun modèle d'IA : ton agent rédige les avis avec ses propres outils, dans les limites de recherche que tu autorises. OpenGuildKit choisit les boards, contrôle et enregistre ce qu'ils rendent, et attend qu'une personne valide avant de remettre à l'agent le brief d'implémentation.

**Langues.** Le questionnaire, les commandes, tout ce qu'affiche la CLI et la documentation de `docs/` sont en anglais. L'interface web (`web/`) et sa documentation sont en français, comme cette page. Tu peux écrire tes demandes en français : le choix des boards lit le français ("formulaire de paiement" appelle le design et la finance), et l'agent te pose ses questions dans ta langue. Le [glossaire](docs/glossary.md) traduit les mots du produit.

https://github.com/user-attachments/assets/d4e4e58d-fa36-41c1-8c8e-2a18d33faa72

## Ce que tu obtiens

- **Des règles que tes agents lisent.** Un questionnaire traduit ta stack, ton secteur et les réglementations que tu rencontres en packs de règles. `AGENTS.md` nomme chaque règle par son identifiant, et un fichier de verrou fige la version en vigueur. Le catalogue compte plus de 120 packs, plus de 100 patterns (stacks, méthodes de travail, réglementations) et plus de 500 références.
- **L'avis de chaque métier concerné.** Le catalogue a 27 brains, un par métier d'un éditeur de logiciels. Les boards qu'un changement concerne le relisent chacun de leur côté, puis répondent aux objections des autres.
- **Une décision qui reste la tienne.** Tu valides, tu demandes des modifications ou tu retires une approbation dans ton propre terminal. L'approbation est scellée, et un projet peut exiger qu'elle soit signée.
- **Un garde-fou dans l'agent et en CI.** Les hooks de Claude Code, Codex et Gemini CLI rappellent le board à l'agent à chaque demande et peuvent refuser une modification qu'aucune tâche approuvée ne couvre. En CI, un contrôle exige l'enregistrement de la décision dans chaque pull request, quel que soit l'agent.
- **Une trace de chaque décision.** La décision, ses preuves et les fichiers qu'elle couvre sont commités avec le travail. Tu les retrouves depuis un fichier, tu les rassembles pour un auditeur ou tu les exportes vers un SIEM.
- **Une interface web locale.** Le même projet dans ton navigateur, sur 127.0.0.1 ; chaque action lance une commande de la CLI.

Chaque changement suit la même boucle :

```mermaid
flowchart TB
    S["Configurer le projet"] --> R["Profil et règles dans AGENTS.md"]
    R --> B["Cadrer une tâche avec l'agent"]
    B --> V["Consulter les boards concernés"]
    V --> D{"Tu décides"}
    D -- demander des modifications --> B
    D -- valider --> H["Brief d'implémentation avec périmètre et contrôles"]
```

## Les mots à connaître

| Mot | Ce qu'il désigne |
|---|---|
| pack | Un ensemble de règles et de contrôles pour l'agent, par exemple les règles de React ou du RGPD. |
| pattern | Une stack, une méthode de travail ou une réglementation. Il dit quand il s'applique au projet et quels packs il apporte. |
| norme | Un pattern de réglementation (RGPD, DORA, NIS 2...) que le questionnaire te propose. Tu acceptes ou refuses chaque norme. |
| board | Les relecteurs d'un métier qu'OpenGuildKit choisit pour une tâche. Chaque board rend un verdict. Au singulier, "le board" désigne aussi l'ensemble des boards consultés. |
| brain | Ce que sait un board : ses spécialistes, ce que chacun vérifie, les preuves qu'il demande, ses objections et ses critères de décision. |
| tâche | Un changement suivi de la demande à la clôture : cadrage, avis des boards, décision, réalisation et enregistrement. |
| point bloquant | Une condition posée par un board. Une personne la lève avec une preuve avant l'approbation, ou la couvre par une dérogation si la politique du projet le permet. Un point de phase `verification` se lève après l'approbation, une fois le code écrit. |
| brief d'implémentation | Ce que l'agent reçoit une fois la tâche approuvée : le périmètre, les règles en vigueur, les contrôles à lancer et l'avis des boards. |
| agent hôte | L'agent de code qui travaille dans le projet : `claude-code`, `codex`, `gemini-cli` ou `other`. |
| hook | Une commande que l'agent hôte lance de lui-même, à chaque demande ou à chaque modification de fichier. |
| garde-fou | Le réglage qui dit avec quelle fermeté le board est rappelé à l'agent : `off`, `observe` ou `enforce`. |

## Pour commencer

Il te faut Python 3.11 ou plus récent, et Git. Node 22.12 ou 24 est facultatif : il ne sert qu'à construire l'interface web. Choisis la première ligne qui correspond à ce que tu veux, puis suis les étapes dans l'ordre : l'étape 1 d'abord, sauf pour une équipe, où l'étape 6 la remplace. Chaque étape dit ce que tu dois voir.

| Tu veux | Va à |
|---|---|
| Voir OpenGuildKit fonctionner en deux minutes | [2. Le voir fonctionner](#2-le-voir-fonctionner) |
| Le tester, en mainteneur ou en relecteur, sur un projet qui a une tâche dans chaque état | [3. L'essayer dans le projet de démo](#3-lessayer-dans-le-projet-de-démo) |
| L'utiliser sur ton dépôt | [4. Configurer ton projet](#4-configurer-ton-projet) |
| Travailler avec Claude Code, Codex, Gemini CLI ou un autre agent | [5. Travailler avec ton agent](#5-travailler-avec-ton-agent) |
| L'installer sur chaque poste d'une équipe | [6. L'installer pour une équipe](#6-linstaller-pour-une-équipe) |

### 1. Récupérer le code

```bash
git clone https://github.com/Sandbox-podcast/OpenGuildKit.git
cd OpenGuildKit
python -m pip install -e .
```

`openguildkit --version` doit afficher le numéro de version. Si ton shell ne trouve pas la commande, lance `python -m openguildkit --version`, ou installe dans un environnement virtuel que tu actives d'abord.

### 2. Le voir fonctionner

```bash
python examples/request-status/replay.py
```

Le script rejoue une tâche, de la configuration au brief d'implémentation, pour un portail support fictif qui veut montrer à ses clients l'état de leurs demandes. Il crée un projet temporaire, déroule chaque étape avec des avis préparés et affiche les boards choisis, avec la raison de chacun.

- Dans un terminal, il te demande ton nom, te laisse valider en tapant l'identifiant de la tâche, puis affiche le brief que reçoit l'agent.
- Sans terminal, il s'arrête avant la décision et affiche les deux commandes à lancer toi-même.

[Quoi regarder](examples/request-status/README.md#what-to-look-at) pendant le déroulé.

### 3. L'essayer dans le projet de démo

```bash
python scripts/demo.py
```

En une minute environ, la commande crée `~/openguildkit-demo` avec :

- OpenGuildKit installé depuis ton clone, dans son propre environnement ;
- un portail support fictif et six tâches, chacune dans un état différent ;
- le garde-fou en `observe` et les réglages de Claude Code (`--host codex` ou `--host gemini-cli` pour un autre agent) ;
- l'interface web, si Node est installé.

La [visite guidée](docs/try-the-demo.md) montre ce que répond chaque commande, comment une tâche bloquée est débloquée puis validée, et comment les hooks réagissent quand ton agent modifie un fichier. Supprime le dossier quand tu as fini.

### 4. Configurer ton projet

Depuis ton propre dépôt :

```bash
openguildkit init --web
```

Une page guidée pose les questions de configuration, une par écran. Elle dit pourquoi chaque question est posée et montre les règles que tes réponses apportent. Rien n'est écrit avant que tu confirmes le plan. Sans navigateur, `openguildkit init` pose les mêmes questions dans le terminal. La section [Configurer ton projet](#configurer-ton-projet) détaille les deux.

### 5. Travailler avec ton agent

```bash
openguildkit integrations --host claude-code
```

Remplace `claude-code` par `codex` ou `gemini-cli`, ou par `other` pour tout agent qui lit le dossier Agent Skills `.agents/skills/`. La commande copie la Skill OpenGuildKit dans le projet et, pour Claude Code, trois sous-agents : le board, l'analyste de marché et la veille des dépendances.

Ensuite, dans ton agent et depuis le dossier du projet, écris cette phrase suivie de ta demande :

```text
With OpenGuildKit, frame this request with me, consult the board, then wait for my decision before changing the code:
```

L'agent cadre la tâche avec toi, joue chaque board, puis s'arrête. Tu valides dans ton propre terminal, et il n'implémente qu'ensuite. [Le board avant chaque changement](integrations/README.md#the-board-before-every-change) dit ce que les hooks refusent.

### 6. L'installer pour une équipe

Pour une équipe, installe plutôt sur chaque poste une [release GitHub](https://github.com/Sandbox-podcast/OpenGuildKit/releases). L'installeur télécharge la roue, vérifie son empreinte SHA-256 dans le `SHA256SUMS.txt` de la release, et seulement ensuite l'installe avec pipx, ou uv si pipx manque. Remplace `X.Y.Z` par la version que la page des releases affiche, sans son `v` :

```sh
curl --proto '=https' --tlsv1.2 -fsSL https://github.com/Sandbox-podcast/OpenGuildKit/releases/download/vX.Y.Z/install.sh | sh -s -- --version X.Y.Z
```

La ligne plus courte prend la dernière release stable. Une release du canal `pilot` est une pré-version, que GitHub ne sert jamais comme la dernière : tant que toutes les releases publiées en sont, cette ligne répond 404.

```sh
curl --proto '=https' --tlsv1.2 -fsSL https://github.com/Sandbox-podcast/OpenGuildKit/releases/latest/download/install.sh | sh
```

OpenGuildKit n'est pas sur PyPI. À la main, la même roue s'installe avec pipx (`pipx install ./openguildkit-X.Y.Z-py3-none-any.whl`) ou uv (`uv tool install ./openguildkit-X.Y.Z-py3-none-any.whl`). [Installer une release GitHub](docs/install.md) donne la ligne pour Windows, le téléchargement et la vérification des empreintes à la main, et les fichiers de l'agent.

## Interface web

`openguildkit ui` ouvre ton projet dans le navigateur, sur 127.0.0.1. Tu y trouves :

- les tâches par état, la consultation des brains et la passe de chacun ;
- les avis, les points bloquants, les vérifications et les résultats ;
- les alertes de dépendances, les dossiers de marché et les livrables ;
- les outils et serveurs MCP, l'export de la documentation et ses partages.

Chaque action lance une commande de la CLI. Les validations, dérogations et autres décisions qui demandent une personne restent dans ton terminal : la page affiche la commande à taper. La roue d'une release embarque l'interface construite ; dans un clone, construis-la une fois avec `cd web && npm ci --ignore-scripts && npm run build`. [Interface d'un projet](web/docs/interface-projet.md)

**En démo, sans la CLI.** Depuis un clone, `cd web && npm ci --ignore-scripts && npm run dev` lance la même interface sur Atelier Nova, un éditeur de logiciels fictif ; la roue ne l'embarque pas. Tu y retrouves les règles du projet, tu compares les avis, tu valides une décision et tu suis le livrable jusqu'aux contrôles. Comme dans le produit, "Approuver" et "Refuser" affichent la commande qu'une personne tape dans son terminal, puis la démo simule sa saisie. Les rôles et les validations de chaque version de livrable n'existent que dans la démo. Les services externes sont simulés et les modifications restent dans ton navigateur. [Lancer la démo web](web/README.md)

## Le board des brains

Chaque métier d'un éditeur de logiciels a son brain, 27 en tout :

| Domaine | Brains |
|---|---|
| Technique | développement logiciel, front-end, back-end, sécurité, DevOps, QA, performance, données et IA |
| Produit | produit, design, gestion de projet, localisation, relations développeurs et documentation |
| Clients et marché | marketing, communication, vente, partenariats, support client, succès client, confiance et sécurité des contenus |
| Entreprise | finance, achats, juridique et conformité, RH, informatique interne, opérations, direction |

Un brain apporte des spécialistes avec ce que chacun vérifie, les preuves qu'il demande, les objections qu'il soulève, ses critères de décision, et les méthodes, packs de règles et normes de son métier.

Pour chaque changement, OpenGuildKit réunit les boards concernés, chacun avec son brain. Chaque board relit la tâche séparément, puis les boards répondent aux objections des autres. Tu décides avec leurs verdicts, leurs preuves et les désaccords qui restent.

`openguildkit brains` les liste, et `openguildkit brains --id legal` montre ce qu'un brain connaît. Une entreprise complète un brain avec un fichier dans `.openguildkit/catalog/boards/`, ou ajoute le sien avec `openguildkit brains --new ID`. [Brains métier](docs/brains.md)

## Configurer ton projet

Depuis ton dépôt, lance ces cinq commandes dans l'ordre :

```bash
openguildkit detect
openguildkit init
openguildkit preview
openguildkit host apply
openguildkit check
```

- `detect` propose, dans un dépôt existant, tes composants et leurs versions d'après les manifestes. Chaque pattern s'applique ensuite au composant qui utilise ses technologies.
- `init` pose le questionnaire et écrit le profil du projet.
- `preview` montre les packs de règles retenus, d'où vient chacun et ce qu'il couvre.
- `host apply` installe les réglages et les hooks de ton agent hôte. Avec Claude Code, Codex ou Gemini CLI, `check` échoue tant que cette commande n'a pas tourné. Avec un autre agent, elle n'écrit rien : passe-la.
- `check` vérifie que les instructions, les réglages de l'agent hôte et le verrou du catalogue correspondent au profil, et que chaque approbation tient toujours.

Le questionnaire demande notamment, dans cet ordre :

1. ton secteur, ta stack et les métiers concernés ;
2. si le projet traite des données personnelles ;
3. chaque norme qui en découle (RGPD, DORA, NIS 2...), avec la raison pour laquelle elle est proposée : tu gardes ou refuses chacune ;
4. les autres patterns, puis les packs à ajouter aux packs recommandés ;
5. les boards, les outils de l'entreprise, l'agent hôte et le garde-fou du board.

Chaque question affiche ce que la touche Entrée retient, sauf la question obligatoire sur les données personnelles, qui attend une réponse. Les deux longues listes, patterns et packs, n'affichent que ce que retient cette touche : tape `list` pour voir les autres.

### Sans terminal

Dans un script ou depuis ton agent, `openguildkit init --questions` imprime le questionnaire en JSON et `openguildkit init --answers reponses.json` lit les réponses dans un fichier.

- Le fichier doit répondre à `personal_data` : `yes`, `no` ou `unsure` (qui propose les lois sur les données personnelles). Sans cette réponse, `init` n'écrit rien et nomme la question.
- Avec `yes` ou `unsure`, il doit aussi répondre à `norms`, une entrée par norme que le projet rencontre, par exemple `"norms": {"gdpr-personal-data": "yes"}`. S'il manque une de ces réponses, `init` n'écrit rien et imprime la ligne `norms` à coller dans le fichier.

### Dans ton navigateur

`openguildkit init --web` ouvre une page guidée qui pose les mêmes questions, une par écran, regroupées par thème : le projet, l'équipe, les données et la loi, les règles, le conseil, l'agent et son garde-fou, les habitudes de l'équipe. La page dit pourquoi chaque question est posée et ce que garde la réponse par défaut, et montre au fil des réponses les règles qu'elles apportent.

Un parcours express ne pose que ce qui n'a pas de réponse sûre par défaut : le nom, le secteur, les données personnelles, chaque norme proposée et l'agent hôte.

Rien n'est écrit avant que tu confirmes le plan de `preview`. La page lance alors `init --answers`, branche l'agent (`host apply`, `integrations`, `host check`), lance `check`, liste les fichiers à commiter et rédige ta première demande à l'agent. `openguildkit ui` ouvre la même page sur un projet sans profil.

### Un second dépôt comme le premier

Lance `openguildkit profile export > answers.json` dans le premier dépôt, puis `openguildkit init --answers answers.json` dans le second. Le second reprend les patterns, les packs, les boards, le garde-fou et les conventions.

Restent dans le premier : les noms des personnes, l'historique des changements, le fichier des signataires, les chemins des composants et les commandes de vérification. Un réglage qui nomme une personne ou abaisse une protection doit être retapé au terminal, par la personne, dans le second ; l'export imprime chacun de ces réglages ([reprendre le profil](docs/workflow/following-the-work.md#reuse-the-profile-in-another-repository)).

### Ce qu'écrit `init`

| Fichier | Contenu |
|---|---|
| `.openguildkit/project.json` | Le profil du projet. |
| `.openguildkit/catalog.lock.json` | La version figée des règles en vigueur. |
| `AGENTS.md` | Un bloc géré : le workflow des tâches, les décisions du projet et chaque pack de règles avec les identifiants de ses règles. Une passe de board ou `openguildkit task brief ID --pack PACK` imprime le texte d'un pack. |
| `CLAUDE.md` | Une ligne qui importe `AGENTS.md` pour Claude Code. `check` l'exige même si personne n'utilise Claude Code. |
| `GEMINI.md` | La même ligne pour Gemini CLI, quand c'est ton agent hôte. |

Commite ces fichiers avec `.openguildkit/` (Git ignore déjà ses dossiers locaux) et les réglages qu'a écrits `host apply` (`.claude/`, `.codex/` ou `.gemini/`) : sans eux, `check` échoue dans tout autre clone et en CI. [Installe la Skill](integrations/) pour répondre au questionnaire dans ton agent et lancer des tâches depuis la conversation.

**Mettre à jour les règles.** Après une mise à jour d'OpenGuildKit, `openguildkit update` montre la date du catalogue installé (le jour où ses sources ont été vérifiées pour la dernière fois), le nombre d'enregistrements modifiés et ce qui changerait. `openguildkit update --apply` adopte le nouveau catalogue, puis affiche les étapes suivantes qui s'appliquent, comme `openguildkit host apply` pour ton agent et `openguildkit tools plan ...` pour les outils que le registre connaît.

**Changer le profil.** Pour adopter ou refuser une réglementation, ajouter un contrôle, changer d'agent ou de garde-fou, utilise `openguildkit profile` : la commande enregistre qui, quand et pourquoi, et réécrit `AGENTS.md` ([patterns](docs/patterns.md#change-the-profile-after-setup)).

### Le garde-fou du board

Le garde-fou a trois modes :

- `off` : rien ne rappelle le board à l'agent.
- `observe`, le mode d'un nouveau projet : une fois les hooks installés par `host apply`, le board est rappelé à l'agent à chaque demande, et une modification sans tâche approuvée est signalée, sans être bloquée.
- `enforce` : le board n'est plus facultatif. Les hooks le rappellent à chaque demande et refusent les modifications faites par les outils d'édition de l'agent tant qu'aucune tâche n'est approuvée. En CI, un contrôle exige la décision approuvée dans chaque pull request.

Un projet créé avant que `observe` devienne le mode par défaut garde son mode, ou `off` si son profil n'en dit rien.

Deux limites à connaître. Les écritures par le shell ne passent pas par les hooks : le contrôle CI les rattrape. Une approbation locale ne détecte que les modifications accidentelles : passe aux approbations signées si l'agent ne doit pas pouvoir approuver à ta place. [Board automatique](integrations/README.md#the-board-before-every-change)

## Le parcours d'une tâche

Chaque changement suit le même parcours, de la demande à la clôture. L'agent lance les commandes et joue les boards. Toi, tu réponds aux questions, tu décides et tu confirmes en ton nom ce qui te revient, dans ton propre terminal. Le [détail de chaque étape](docs/workflow.md) est en anglais.

| Étape | Ce qui se passe | Qui agit |
|---|---|---|
| 1. Cadrer | La demande devient une tâche, avec ses réponses et les boards retenus. | L'agent, avec tes réponses |
| 2. Consulter | Chaque board rend son avis, puis les boards en désaccord débattent. | L'agent |
| 3. Décider | Tu lèves les points bloquants, tu approuves ou tu demandes des modifications. | Toi seul |
| 4. Réaliser et clore | L'agent code dans le périmètre approuvé, vérifie, clôt et exporte la décision. | L'agent, toi pour les confirmations |

**1. Ouvrir et cadrer la tâche.**

```bash
openguildkit task new "Afficher aux clients connectés le statut de leurs demandes" --id statut-demandes
openguildkit task questions statut-demandes
openguildkit task questions statut-demandes --answers reponses.json --follow-ups
openguildkit task route statut-demandes --answers reponses.json
openguildkit task consult statut-demandes --answers reponses.json
```

- `task new` ouvre la tâche avec ta demande, écrite avec tes mots (la CLI l'appelle le brief).
- `task questions` donne le questionnaire : l'agent te demande le type de travail, les zones touchées, les données en jeu et les recherches permises.
- `task questions --answers --follow-ups` donne seulement les questions de suivi qu'appellent tes réponses, et les points encore ouverts.
- `task route` montre les boards retenus et pourquoi, sans rien enregistrer. Toi seul ajoutes ou retires un board, avec une raison.
- `task consult` enregistre tes réponses et prépare une consultation courte : la tâche, le périmètre du projet, une ligne par board.

Pour consulter de nouveau une tâche avec les réponses qu'elle garde (après une demande de modifications, un rebase ou un changement de règles), lance `task consult ID --reuse-answers` : la commande n'a pas besoin de terminal.

Un `reponses.json` minimal donne l'identifiant d'un choix pour chaque question de `task questions`. `concerns` nomme les sujets qui appellent leurs propres spécialistes (argent, IA, décisions sur des personnes, secrets), ou `none` :

```json
{
  "kind": "feature",
  "surface": "customer",
  "data": "personal",
  "research": "local",
  "concerns": ["none"],
  "context": "Les clients connectés voient le statut de leurs propres demandes support."
}
```

Les questions de suivi ajoutent leurs réponses au même fichier, sous leur identifiant : `outcome` (ce qu'on peut voir ou mesurer une fois le travail fini), `affected` (qui remarque le changement) et, pour une décision, `options`.

Les fichiers JSON de ces étapes (les réponses, un avis par board, la délibération, le résultat) sont des fichiers de travail. Écris-les dans `.openguildkit/work/`, pas à la racine du projet : Git ignore ce dossier, et le garde-fou laisse l'agent y écrire avant toute approbation.

**2. Consulter les boards.**

```bash
openguildkit task pass statut-demandes security --mode subagent
openguildkit task submit statut-demandes --file security.json
openguildkit task progress statut-demandes
openguildkit task review statut-demandes --summary "Accords, désaccords et prochaine étape"
openguildkit task deliberate statut-demandes
openguildkit task respond statut-demandes --file deliberation.json
openguildkit task challenge statut-demandes
```

- `task pass` donne à un board, et à lui seul, ce dont il a besoin. L'agent le lance pour chaque board, souvent avec un sous-agent par board.
- `task submit` enregistre l'avis du board. Un avis mal formé est refusé avec la liste de tous ses problèmes.
- `task progress` dit quels boards ont rendu leur avis.
- `task review` rassemble les avis avec le résumé que l'agent écrit.
- `task deliberate` liste les objections entre boards en désaccord. Avec `task respond`, chaque board maintient, amende ou cède. Quand aucun board ne fait d'objection à un autre, `task deliberate` le dit : passe `task respond`.
- `task challenge` imprime la note de décision que l'agent te montre : verdicts, objections, points bloquants et vérifications qui pourraient changer la décision.

**3. Décider.** `task clear`, `task decide` et `task revoke` sont à toi. L'agent te propose les preuves, mais il ne lance jamais ces commandes à ta place.

```bash
openguildkit task blockers statut-demandes
openguildkit task clear statut-demandes security:1 --evidence tests/test_access.py --supports "L'accès à un autre compte est refusé" --by CM
openguildkit task decide statut-demandes --approve --by CM --reason "Périmètre en lecture seule validé"
openguildkit task decide statut-demandes --request-changes --by CM --reason "Ajouter l'écran sans demande"
openguildkit task revoke statut-demandes --by CM --reason "Le portail passe à une autre équipe"
```

- `task blockers` liste les points bloquants posés par les boards, avec leur responsable et ce qui les lève.
- `task clear` lève un point bloquant avec une preuve : un fichier du projet ou un lien. Un point de phase `verification` est une condition de l'approbation : tu approuves avant, et tu le lèves une fois le code écrit.
- `task decide --approve` affiche la note de décision et te demande de taper l'identifiant de la tâche. L'approbation est scellée.
- `task decide --request-changes` renvoie la tâche au cadrage, et l'historique est gardé.
- `task revoke` retire une approbation quand le travail est abandonné ou qu'une condition de l'approbation ne peut pas être remplie. La tâche repasse en changements demandés, et le garde-fou ne couvre plus ses modifications. Si la décision était déjà exportée, relance `task export` et commite l'enregistrement : il porte alors le retrait.
- `--by` prend tes initiales ou ton identifiant d'équipe, pas ton nom complet : il est recopié dans des fichiers que l'équipe commite, et une approbation le garde sous son sceau ([données personnelles](docs/personal-data.md)).

**4. Réaliser et clore.**

```bash
openguildkit task handoff statut-demandes
openguildkit task verify statut-demandes
openguildkit task result statut-demandes --template > result.json
openguildkit task result statut-demandes --file result.json
openguildkit task complete statut-demandes
git add -A && git commit -m "Afficher le statut de chaque demande"
openguildkit task export statut-demandes
git add .openguildkit/decisions && git commit -m "Enregistrement de la décision statut-demandes"
```

- `task handoff` remet à l'agent le brief d'implémentation : le périmètre approuvé et les règles en vigueur. L'agent ne réalise que ce périmètre.
- `task verify` lance les contrôles du projet et enregistre leurs résultats. Avant tout `task result`, il compte les règles à rapporter, sans les lister : c'est `task result --template` qui les liste.
- `task result --template` ne demande que les règles qui concernent la tâche ; les autres sont listées comme non concernées, avec la raison. Un critère est `met` (atteint) ou `not-met` ; une règle est `passed`, `failed`, `skipped` ou `not-applicable`.
- `task result --file` enregistre le résultat que l'agent a rempli. Un résultat mal formé est refusé avec la liste de tous ses problèmes, chacun sous son entrée (`criteria[1]`, `checks[2]`). En plus :
  - le responsable de chaque pièce justificative (registre des traitements, décision d'AIPD) la fournit, et le résultat nomme le document et la personne qui l'a fourni ;
  - quand le résultat déclare non applicable une règle de protection des données, de sécurité ou d'IA que les réponses de la tâche sélectionnent (les règles RGPD pour des données personnelles), `task complete` liste chacune, et la personne qui clôt la tâche les confirme dans son terminal (`--by`, puis l'identifiant de la tâche retapé) ;
  - une même preuve citée pour les règles réussies de trois packs ou plus est signalée, et la tâche se clôt alors avec réserves.
- `task complete` clôt la tâche en `done` quand rien ne reste ouvert, ou en `done-with-reservations` (terminée avec réserves) avec les points ouverts, du plus grave au moins grave. `task show --closing` les réaffiche, et `task new --follows` ouvre une tâche liée pour les reprendre.
- Commite le travail avant `task export` : l'enregistrement liste les fichiers suivis par Git qui ont changé depuis l'approbation, et le contrôle de la pull request exige que chaque fichier modifié y figure. `task export` nomme les nouveaux fichiers que Git ne suit pas encore, qu'aucun enregistrement ne couvre donc.
- `task export` écrit l'enregistrement de la décision ; commite-le dans la même pull request. Après `task revoke`, `task export` écrit le retrait dans l'enregistrement, et le contrôle le refuse alors.

## Parcourir le catalogue

```bash
openguildkit catalog
openguildkit references
openguildkit patterns --role project-management
openguildkit patterns --role hr
openguildkit patterns --id python-fastapi-postgresql
openguildkit brains --id product
```

- `catalog` liste les packs, les boards et les secteurs que tu peux utiliser dans un projet, avec les packs que chaque secteur présélectionne : aéronautique, automobile, infrastructures critiques, e-commerce, éducation, services financiers, santé, assurance, secteur public, éditeurs de logiciels.
- `references` parcourt la bibliothèque de références ; l'[index des références](docs/references.md) donne les résumés et les liens vers les sources.
- `patterns` dit, pour chaque pattern, quand il s'applique et quels packs il apporte ([patterns](docs/patterns.md)). Les packs contiennent les consignes et les contrôles que `AGENTS.md` nomme par identifiant de règle et qu'une tâche imprime en entier.

`openguildkit recommend` montre les patterns que présélectionnent la stack, le secteur et les métiers de ton projet, et les packs qu'ils apportent. `openguildkit guard --ci` et `openguildkit check` contrôlent une pull request en CI ([le board avant chaque changement](integrations/README.md#the-board-before-every-change)). `openguildkit ci-check` est l'exemple d'une règle centrale : il évalue une seule règle, `export-link-expiry`, lue dans un dépôt de politique ([exemple](examples/export-expiry/README.md)).

## Au-delà de la tâche

La même CLI suit le travail, alimente les boards et répond à une revue de sécurité. Chaque ligne donne une commande et sa page, qui dit ce dont la commande a besoin et ce qu'elle affiche.

**Suivre le travail**

| Tu veux | Commande | Page |
|---|---|---|
| Voir ce qu'attend chaque tâche | `openguildkit task list` | [Inspecter une tâche](docs/workflow.md#inspecting-a-task) |
| Passer un petit changement devant un seul board, sans questionnaire, une fois la voie courte ouverte par une personne | `openguildkit task new "Corriger une coquille du guide" --lane light --paths docs/guide.md` | [Voie courte](docs/workflow/short-lane.md) |
| Faire relire par chaque board le diff qu'une tâche a livré, avant sa clôture | `openguildkit task diff-review statut-demandes` | [Relecture du diff livré](docs/workflow/delivered-diff-review.md) |
| Retrouver les décisions qui couvrent un fichier | `openguildkit trace src/app.py` | [D'un fichier à ses décisions](docs/workflow/from-a-file-to-its-decisions.md) |
| Lire ce que les tâches closes laissent à apprendre | `openguildkit task retro --all` | [Rétrospective](docs/workflow/retrospective.md) |
| Voir plusieurs projets d'un coup d'œil | `openguildkit projects ~/code` | [Plusieurs projets](docs/workflow/several-projects.md) |
| Refuser toute modification des agents pendant un incident | `openguildkit profile set freeze on --by CM --reason "Modèle compromis"` | [Réponse à un incident](docs/workflow/incident-response.md) |

**Alimenter les boards et livrer**

| Tu veux | Commande | Page |
|---|---|---|
| Importer le rapport d'un scanner et trier ses alertes | `openguildkit alerts import audit.json` | [Alertes de dépendances](docs/alerts.md) |
| Lister les pages de concurrents à revoir | `openguildkit market due --all` | [Dossiers de marché](docs/market.md) |
| Démarrer un livrable métier depuis une tâche approuvée | `openguildkit deliverable list` | [Livrables](docs/deliverables.md) |
| Inventorier les composants d'une application React | `openguildkit storybook extract --src src` | [Storybook](docs/storybook.md) |
| Exporter la documentation des tâches terminées | `openguildkit docs export --tasks statut-demandes --output docs-site --version 1.0` | [Documentation](docs/documentation.md) |
| Brancher les outils de l'entreprise par leurs serveurs MCP | `openguildkit tools recommend` | [Outils](docs/tools.md) |
| Activer ou désactiver un outil pour le projet | `openguildkit features list` | [Fonctionnalités](docs/tools.md#features) |
| Laisser un client MCP lire les règles et les tâches du projet | `openguildkit --project . mcp` | [Serveur MCP du projet](docs/tools.md#read-an-openguildkit-project-through-mcp) |

**Sécurité et conformité**

| Tu veux | Commande | Page |
|---|---|---|
| Voir ce que chaque hôte et chaque surface font respecter | `openguildkit host check --matrix` | [Couverture des hôtes](docs/host-coverage.md) |
| Analyser les fichiers qu'un agent lit | `openguildkit host scan` | [Analyse de l'hôte](docs/host-scan.md) |
| Produire le fichier de réglages qu'un MDM déploie | `openguildkit host managed --host claude-code --os macos` | [Réglages gérés](docs/managed-settings.md) |
| Exiger des approbations signées | `openguildkit profile set approval signed --signers .openguildkit/allowed_signers --approver CM --by CM --reason "Mode enforce"` | [Approbations signées](docs/workflow/decide.md#signed-approvals) |
| Envoyer les constats de `check` à l'analyse de code | `openguildkit check --format sarif` | [SARIF](docs/sarif.md) |
| Vérifier le journal d'audit, désactivé par défaut, avant qu'un SIEM le collecte | `openguildkit audit verify` | [Journal d'audit](docs/audit-log.md) |
| Rassembler les décisions d'une période pour un auditeur | `openguildkit evidence export --output evidence-2026-q4 --since 2026-10-01` | [Dossier de preuves](docs/compliance.md#the-evidence-dossier) |
| Suivre le catalogue de ton organisation | `openguildkit org-catalog show` | [Catalogue d'organisation](docs/catalog-format/organization-catalog.md) |

`openguildkit sync` réécrit le bloc géré de `AGENTS.md` à partir du profil, et `openguildkit completion zsh` (ou `bash`) imprime le script qui complète les commandes dans ton shell. La [référence des commandes](docs/cli.md) liste chaque commande et chaque option.

## Ne prendre que ce qu'il te faut

Tes agents ont peut-être déjà leurs fichiers d'instructions, leurs hooks, leurs sous-agents, leur orchestrateur et leurs contrôles CI. Chaque brique d'OpenGuildKit fonctionne seule et laisse en place ce que tu as écrit :

- `catalog`, `detect`, `host scan` et `host managed` n'ont pas besoin de profil et n'écrivent rien ;
- `init` n'écrit qu'entre ses marqueurs dans `AGENTS.md`, `CLAUDE.md` et `GEMINI.md` ;
- `host apply` ajoute ses hooks et ses règles `deny` à côté des tiens ;
- `integrations` garde un sous-agent à toi qui porte le nom d'un des siens.

Avec `"host": "other"` et `"guard": "off"`, tu as les règles dans `AGENTS.md` et un `check` pour la CI, sans aucun réglage d'agent. [La page des briques](docs/existing-harness.md), en anglais, liste chaque brique, ce qu'elle demande et ce qu'elle écrit, et les combinaisons courantes.

## État et limites

- **Alpha.** OpenGuildKit est dans sa série 0.x, avec un seul mainteneur. Chaque release publiée est une pré-version du canal `pilot`, et seule la dernière reçoit des correctifs ([politique de support](docs/support.md)).
- **Où il tourne.** La CI lance les tests sous Linux, macOS et Windows, avec Python 3.11 et 3.15.
- **Ce que tient le garde-fou.** OpenGuildKit ne peut pas empêcher un agent d'utiliser ses outils. Les hooks couvrent les outils d'édition de fichiers de Claude Code, Codex et Gemini CLI sur un poste, pas une écriture par le shell, ni toutes les surfaces de chaque hôte. `guard --ci` est le contrôle qui tient quel que soit l'agent ([couverture des hôtes](docs/host-coverage.md), [modèle de menaces](docs/threat-model.md)).
- **Ce que prouve une approbation.** Une approbation locale détecte une modification accidentelle. Seule une approbation signée résiste à un agent qui peut écrire des fichiers.
- **Ce qu'est le catalogue.** Les packs aident une équipe à poser les bonnes questions. Ce n'est pas un audit, et le dossier de preuves n'affirme aucune conformité ([contrôles et référentiels](docs/compliance.md)).

## Documentation

L'[index de la documentation](docs/README.md) range chaque page sous le lecteur pour qui elle est écrite : administrateur, relecteur sécurité, développeur et agent, contributeur. Les pages sont en anglais, sauf le glossaire, bilingue.

### Installer et administrer

- [Installer une release GitHub](docs/install.md) et [journal des changements](CHANGELOG.md)
- [Guide d'administration](docs/admin-guide.md), [référence du profil de projet](docs/profile-reference.md) et [dépannage](docs/troubleshooting.md)
- [Référence des commandes](docs/cli.md) et [codes d'erreur](docs/errors.md)
- [Codes de sortie des commandes, pour un job de CI ou un script](docs/exit-codes.md)

### Intégrer à la CI

- [Vérifier une règle de catalogue en CI](examples/export-expiry/README.md)
- [Coordonner les vérifications de PR avec GitHub Actions et Jenkins](integrations/ci/README.md)
- [Prototype d'origine de la règle d'export et vérificateur de redémarrage sous Windows](integrations/ci/prototype/README.md)

### Fonctionnalités

- [Brains métier et notes de décision](docs/brains.md)
- [Dossiers marché et veille concurrentielle](docs/market.md)
- [Alertes de dépendances et veille des vulnérabilités](docs/alerts.md)
- [Analyser les fichiers qu'un agent lit, et lister les outils d'agents et les serveurs MCP d'un projet](docs/host-scan.md)
- [Sortie SARIF de `check` et `guard --ci` pour l'analyse de code](docs/sarif.md)
- [Livrables métier issus des tâches approuvées](docs/deliverables.md)
- [Storybook du projet, design system de l'entreprise et extraction](docs/storybook.md)
- [Documentation du projet et partage avec Documentalist](docs/documentation.md)
- [Outils de la stack d'entreprise, leurs serveurs MCP et leurs simulations](docs/tools.md)
- [Correspondance avec la stack et méthodes de travail](docs/patterns.md)
- [Tests de bout en bout avec ChaosFolk, en option](integrations/chaosfolk/)

### Sécurité et conformité

- [Modèle de menaces](docs/threat-model.md) et [ce que chaque hôte et chaque surface font respecter](docs/host-coverage.md)
- [Réglages gérés qu'un MDM déploie](docs/managed-settings.md) et [journal d'audit pour un SIEM](docs/audit-log.md)
- [Contrôles, référentiels auxquels ils peuvent répondre et dossier de preuves](docs/compliance.md)
- [Politique de support et de dépréciation](docs/support.md) et [politique de sécurité](SECURITY.md)

### Comprendre et contribuer

- [Glossaire des mots du produit, en anglais et en français](docs/glossary.md)
- [Données personnelles que l'outil enregistre, et comment remplacer un nom](docs/personal-data.md)
- [Architecture](docs/architecture.md) et [parcours d'une tâche](docs/workflow.md)
- [Contribuer](CONTRIBUTING.md), [ta première contribution](docs/first-contribution.md), [format du catalogue](docs/catalog-format.md) et [tests](docs/testing.md)
- [Couverture du catalogue](docs/coverage.md), [feuille de route](docs/roadmap.md) et [gouvernance](GOVERNANCE.md)
- [Code de conduite](CODE_OF_CONDUCT.md) et [licence MIT](LICENSE)
