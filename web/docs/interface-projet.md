# Interface d'un projet réel

`openguildkit ui` ouvre l'interface web sur le projet du dossier courant. Elle reprend les lieux et les deux styles RPG et Pro de la démonstration Atelier Nova, mais chaque écran lit le projet et chaque action lance une commande de la CLI. Rien n'y est simulé.

## Ce qui distingue la démonstration

La démonstration Atelier Nova ([web/README.md](../README.md#démonstration-atelier-nova)) montre l'expérience sur une organisation fictive, sans la CLI. Elle diffère du produit sur trois points :

- **L'approbation.** Dans le produit, une personne approuve, refuse ou déroge dans son propre terminal, et la page n'enregistre jamais ces décisions. Dans la démo, « Approuver » et « Refuser » affichent la même commande du terminal ; la démo, qui n'a pas de terminal, peut ensuite simuler sa saisie.
- **Les rôles.** Propriétaire, mainteneur, contributeur, lecteur, auditeur et agent IA n'existent que dans la démo ([rôles](roles.md)). La CLI n'a pas de rôles : elle demande le nom de la personne qui décide (`--by`).
- **Les versions de livrables et du Blueprint.** La démo valide chaque version d'un livrable et du Blueprint. La CLI approuve une tâche, vérifie ses livrables (`deliverable check`) et change le profil avec `openguildkit profile`.

La démo n'est pas dans le paquet : `openguildkit ui` ne la charge jamais, et `?demo=1` sur sa page dit comment la lancer depuis un clone du dépôt (`cd web && npm run dev`).

## Lancer

OpenGuildKit n'est pas sur PyPI : installe la roue d'une release GitHub, qui embarque l'interface construite ([installation](../../docs/install.md)).

```bash
pipx install ./openguildkit-X.Y.Z-py3-none-any.whl
cd mon-projet
openguildkit ui                   # imprime http://ogk-….localhost:7311/?key=… et l'ouvre
openguildkit ui --port 0 --no-browser
```

Le serveur écoute seulement sur 127.0.0.1, sous un nom d'hôte propre à chaque lancement (`ogk-….localhost`), que les navigateurs envoient à la boucle locale. Si le port 7311 est pris, il en choisit un libre et l'affiche. Ctrl+C l'arrête.

Les préférences de la page (style RPG ou Pro, mouvement réduit, raccourcis à une touche, noms de la personne qui décide et de la personne qui signe) sont gardées par le projet, dans `.openguildkit/work/ui-prefs.json`, que le `.gitignore` du projet laisse hors de Git : chaque lancement les retrouve, quel que soit le nom d'hôte. La page les écrit par `POST /api/prefs`, qui refuse toute autre clé, une valeur hors de sa liste et un nom de plus de 80 caractères ou sur plusieurs lignes. Le navigateur en garde aussi une copie, pour une origine (le nom d'hôte et le port), lue tant que la session n'a pas répondu.

`openguildkit ui --stable-address` donne en plus au projet un nom fixe, `ogk-<empreinte du chemin du projet>.localhost`, ce qui garde aussi le cache du navigateur d'un lancement à l'autre. Cette option est désactivée par défaut, avec deux limites :

- l'origine ne reste la même qu'au même port : si 7311 est pris, le serveur en prend un autre, et le cache repart de zéro ;
- le nom vient du chemin du projet, et non de la clé du lancement : un processus local qui connaît le chemin peut le calculer. La clé reste secrète (elle ne vit que dans l'adresse imprimée et le cookie), et le serveur répond sous ce seul nom ; mais un nom que personne d'autre ne peut deviner n'existe plus.

Dans un projet sans `.openguildkit/project.json`, la page ouvre le parcours d’accueil (`#/installation`, ou directement `openguildkit init --web`). Le brouillon appartient au projet et se reprend depuis le navigateur ou un agent.

Le premier choix indique qui utilisera la configuration :

- **Individuel** : l’essentiel sur un seul écran.
- **Équipe** : les questions essentielles et les réglages à partager (technologies, métiers, garde-fou, outils, conventions et vérifications).
- **Entreprise** : toutes les questions utiles au projet, dont les modèles, les packs de règles, les spécialistes et la recherche publique.

Changer de parcours conserve les réponses déjà saisies ou importées. Les réglages du dépôt restent à vérifier dans le plan.

Le parcours **Individuel** (express) tient en trois étapes :

1. Confirmer le projet, le secteur, les données et le choix d’agent. Les commandes de test restent facultatives. Les références proposées guident les consignes de l’agent, sans conclure à la conformité. Pour écarter des règles, indiquer qui décide et pourquoi.
2. Relire le plan, les fichiers à créer ou à modifier et les contrôles prévus. Résoudre les conflits avant de confirmer l’installation. Si le plan affaiblit une protection, le valider depuis le terminal avec la commande affichée.
3. Vérifier l’état du harnais. L’installation ne lance pas les tests du projet. Avec un agent pris en charge, préparer la première demande et la copier dans une nouvelle session. Sans intégration, retrouver les consignes du dépôt ou choisir un agent dans les réglages. La liste des fichiers écrits lors de l’intégration aide à les relire : la sélection des fichiers et le commit restent manuels.

Le **parcours personnalisé** laisse choisir les thèmes à affiner. Il présente une question à la fois et ajuste le nombre de questions aux réponses. [Configurer ou reprendre le projet](../../docs/onboarding.md)

## Ce que fait chaque lieu

| Lieu | Ce qu'on y fait | Commandes |
| --- | --- | --- |
| Royaume | Les actions qui attendent une personne ou l'agent, les quêtes par état, la carte avec les compteurs | `task list`, `check`, `alerts list`, `docs share list`, `market due --all`, `update`, `host check` |
| Blueprint | Installer le projet, modifier le profil, adopter ou refuser une norme ou un pattern, lire les packs en vigueur et leur origine, la pile détectée et les patterns | `init --questions`, `init --answers`, `preview`, `detect`, `recommend`, `sync`, `profile adopt`, `profile decline` |
| Guilde | Les cerveaux, leurs lentilles, leurs questions, leurs critères de décision et leurs connaissances | `brains --json`, `brains --id` |
| Conseil | Cadrer une quête, prévisualiser et ajuster le routage (avec les cerveaux écartés par le brief et ceux que l'équipe attendait), consulter, corriger le brief à chaque consultation, en brouillon comme après une demande de changements, suivre les passes par cerveau, relire ou refaire une passe, lire les avis, délibérer, préparer la levée des blocages, décider, donner la commande qui retire une approbation | `task questions`, `task route`, `task consult` (`--brief-file`), `task progress`, `task pass` (`--again`), `task brief --board`, `task submit`, `task review`, `task challenge`, `task deliberate`, `task respond`, `task blockers`, `task clear --signature`, `task decide --request-changes` |
| Quêtes | Toutes les quêtes par état, une nouvelle quête (avec la personne qui l'a demandée quand le profil sépare demandeur et approbateur), la fiche d'une quête avec sa prochaine étape | `task list`, `task new`, `task show`, `task export` |
| Bibliothèque | Les références, les patterns, les packs avec chaque règle et sa vérification, les secteurs | `references`, `patterns`, `catalog`, `preview` |
| Forge | La passation, les conditions de la validation, les vérifications, les résultats, la clôture et ses réserves ; les livrables métier ; les outils et serveurs MCP, avec leurs simulations, et les consignes de chaque serveur, dont l'acceptation d'un fichier modifié renvoie au terminal ; le design system extrait d'une application | `task handoff`, `task blockers`, `task checks`, `task verify`, `task result`, `task complete`, `task authorize --deny`, `task runs`, `deliverable`, `tools`, `storybook` |
| Tour de guet | La cohérence des instructions, ce que l'hôte applique, la garde, le registre des alertes de dépendances, les blocages ouverts | `check`, `host check`, `host apply`, `guard`, `alerts import`, `alerts set`, `alerts link` |
| Observatoire | Les dossiers de marché, leurs lacunes, la veille des concurrents | `market new`, `competitor`, `observe`, `unknown`, `watch`, `checked`, `change`, `pause`, `resume`, `check`, `due` |
| Documentation | L'export des quêtes terminées pour Documentalist, le registre des partages, les relevés de décision | `docs export`, `docs share add`, `revoke`, `check`, `.openguildkit/decisions/` |
| Chroniques | L'historique reconstruit à partir des enregistrements des quêtes | `task show` |
| Intendance | Les réglages de l'hôte, les fichiers de l'agent, l'adoption du catalogue installé, le fonctionnement de l'interface | `host apply`, `integrations`, `update --apply`, `sync` |
| Arsenal | Activer ou désactiver une fonctionnalité : un outil de l'équipe ou l'une de ses trois alternatives les plus connues, avec la personne qui décide et pourquoi, inscrits dans l'historique du profil ; après une désactivation, la connexion MCP qui donne encore l'outil à l'agent, avec la commande qui la retire | `features list`, `features enable`, `features disable`, `tools status` |

Les textes renvoyés par la CLI en anglais (prochaine étape, questions du cadrage, points ouverts) sont affichés en français quand leur forme est connue. Les avis des cerveaux restent dans la langue où l'agent les a écrits.

Dans la fiche Quêtes, **Consulter le contrat de la tâche** regroupe chaque critère avec le verdict du contrôle lié, sa révision et le diagnostic disponible. Après une vérification ou une décision au terminal, **Actualiser le contrat** relit ces éléments sans relancer les contrôles ni prendre de décision. En cas d'échec de cette lecture, la fiche signale que les informations affichées viennent de la dernière lecture réussie.

Dans l'onglet Réalisation, une pièce justificative marquée « réussie » demande son chemin (ou un lien https) et la personne qui l'a fournie (« Fournie par »). Le bouton qui marque « non applicables » les règles non rapportées laisse de côté les règles que les réponses de la tâche sélectionnent (les règles RGPD pour des données personnelles), les règles obligatoires et les pièces justificatives : chacune garde sa propre réponse et son motif. Une règle de protection des données, de sécurité ou d'IA sélectionnée et déclarée non applicable se confirme au terminal, par la personne qui clôt la tâche (`task complete --by`).

## Ce que l'interface ne fait jamais

La CLI demande une personne devant un terminal pour valider une quête, lever ou déroger à un blocage, autoriser une action externe, accepter une alerte confirmée, écarter une alerte critique ou fixer la sévérité d'une alerte, déclarer qu'une commande de vérification ne peut pas tourner ici (`task verify --cannot-run`, `--withdraw`), clore une quête par-dessus des points sensibles ou des règles sensibles déclarées non applicables (`task complete --by`), et pour un changement du profil qui affaiblit une protection : baisser la garde, ouvrir la recherche publique, retirer ou refuser une réglementation, changer l'approbation signée, ouvrir ou élargir les dérogations, retirer une règle, un cerveau ou une commande de vérification obligatoire. L'interface n'enregistre aucune de ces décisions. Elle affiche la commande exacte, à copier dans son propre terminal :

```text
openguildkit --project 'C:\…\mon-projet' task decide request-export --approve --by CM --reason '…'
```

Dans un projet à approbation signée, la page guide la signature : `task decision-payload` (ou `task clear --payload` pour lever un blocage), `ssh-keygen -Y sign`, puis le dépôt de la signature, que la CLI vérifie.

Une commande qui échoue peut avoir enregistré quelque chose : `task verify` sort en 1 quand une commande obligatoire échoue mais garde le résultat de chaque contrôle, `task submit` garde la passe en échec avec la liste de ses problèmes. La page affiche ce que la commande a dit et se recharge. `tools apply --mock` sort en 0 quand chaque outil est connecté, en 2 quand une partie l'est, en 1 quand aucun ne l'est ; la page le dit.

Elle n'appelle aucune IA et n'ouvre aucune connexion vers l'extérieur. Les avis des cerveaux viennent de l'agent du projet (Claude Code, Codex) : la page lui donne la consigne et le brief de chaque passe, puis reçoit les avis qu'il dépose.

## Sécurité du serveur local

Tout programme du poste peut ouvrir une connexion vers 127.0.0.1 : ceux d'un autre compte sur un poste partagé, une machine de build ou une VM de développement, un processus sandboxé qui a le droit d'ouvrir des sockets locales, et une page d'un autre site chargée dans le navigateur. Le serveur ne fait donc confiance qu'à la clé de l'adresse qu'il imprime.

- Écoute sur 127.0.0.1 uniquement. L'en-tête `Host` doit être le nom d'hôte du lancement avec le bon port, ce qui bloque le rebinding DNS. Sur `127.0.0.1`, `localhost` ou `[::1]`, la page affiche seulement l'invitation à ouvrir l'adresse imprimée, même avec la clé.
- `openguildkit ui` imprime une adresse qui porte une clé tirée au lancement, `http://ogk-….localhost:7311/?key=…`, et l'ouvre dans le navigateur. Seul le terminal qui a lancé la commande la voit. Le nom d'hôte `ogk-….localhost` est tiré de la clé. En ouvrant cette adresse, le navigateur reçoit la clé dans un cookie `HttpOnly` et `SameSite=Strict` de ce seul nom d'hôte (`ogk-7311`), et la clé quitte la barre d'adresse. Un navigateur envoie un cookie à tous les ports de l'hôte qui l'a posé : posé sur `127.0.0.1`, il partirait vers tout autre serveur du poste, comme le serveur de développement du projet. Sous le nom du lancement, aucun autre serveur ne le reçoit. Sans ce cookie, `/api/session` répond 403 (`open-printed-link`) et la page affiche, à la place de l'interface, l'invitation à ouvrir l'adresse imprimée. La clé change à chaque lancement : après un redémarrage, ouvre la nouvelle adresse.
- Avec `--stable-address`, le nom d'hôte est tiré du chemin du projet et non de la clé : il ne change plus d'un lancement à l'autre, et un processus local qui connaît le chemin peut le calculer. La clé, elle, reste celle du lancement, et un autre serveur local ne la reçoit pas davantage. L'option est désactivée par défaut.
- La clé protège la session : le jeton que `/api/session` remet à la page et que chaque appel de l'API porte. Un programme qui ne connaît pas la clé ne lit ni le jeton, ni le profil, ni les fichiers, et ne lance aucune commande. Elle ne protège pas d'un programme qui tourne sous ton propre compte : celui-là peut déjà lire les fichiers du projet et lancer la CLI.
- Chaque appel de l'API est un `POST` JSON qui porte l'origine de la page et le jeton. Une page d'un autre site ne peut ni lire le jeton ni appeler l'API.
- Sous Windows, le serveur réserve son port en exclusivité : un autre programme ne peut pas s'y lier pour recevoir les requêtes de la page.
- Un script qui lance le serveur pour son propre navigateur, comme les tests de bout en bout, peut fixer la clé avec `OPENGUILDKIT_UI_KEY` (32 à 128 lettres, chiffres, `-` ou `_`) ; elle reste aussi secrète que le script la garde. En développement avec `OGK_API` (l'origine de l'adresse imprimée), Vite sert la page : ouvre une fois `http://localhost:5199/api/session?key=…` avec la clé imprimée, puis `http://localhost:5199/`. Le cookie est alors posé sur `localhost` et part vers ses autres ports : réserve ce mode à un projet d'exemple.
- Les commandes passent par l'analyseur de la CLI, puis par une liste de refus : `ci-check`, `mcp`, `ui`, `guard --hook`, `tools mock`, `integrations --user`, et les décisions réservées au terminal ci-dessus. Les abréviations d'options (`--appr`) sont résolues avant le contrôle.
- Pendant chaque commande, l'entrée standard n'est jamais un terminal, même si le serveur tourne dans un terminal : une invite interactive échoue au lieu d'attendre.
- Les fichiers lus ou écrits restent dans le projet, hors de `.git` quelle que soit sa casse : sur un disque qui ignore la casse, `.GIT/x` s'écrirait dans `.git`. Les fichiers envoyés par la page (avis, rapport de scanner, résultats) passent par un dossier temporaire supprimé après la commande. La page ne liste ni ne lit `.env`, les noms qui évoquent un secret, ni les fichiers où les outils gardent leurs jetons : `token*.json`, `auth.json`, `*service-account*.json`, `local.settings.json`, ni ceux où les gestionnaires de paquets, Docker et les frameworks gardent un jeton ou un mot de passe en clair : `.yarnrc.yml`, `.npmrc`, `.pypirc`, `.netrc`, `.git-credentials`, `appsettings*.json`, `database.yml`, `.docker/config.json` (les enregistrements de l'outil sous `.openguildkit/` restent listés et lisibles, même quand une quête s'appelle `token-rotation` ou `password-reset`, ou un dossier de marché `password-manager`). Une commande n'ouvre pas non plus ces fichiers par ses options : `task new --file credentials.md` est refusé (`secret-file`), alors qu'un fichier envoyé par la page est pris tel quel.
- La page enregistre le profil par le chemin des commandes `profile` : sous le verrou du projet, validé comme `init`, inscrit dans l'historique `changes` avec les initiales et la raison que la page demande avant d'enregistrer (`by`, `reason` ; `web interface` pour un appel qui ne les envoie pas), puis `AGENTS.md` et le verrou du catalogue sont réécrits. Un changement qui affaiblit une protection est refusé avant d'écrire (`weakens-protection`), avec la commande `profile` à taper ; un profil invalide, ou dont l'historique diffère de celui enregistré (la page l'a modifié, ou une autre commande a changé le profil depuis sa lecture), est refusé (`invalid-profile`) ; dans les deux cas rien n'est écrit. Le seul autre fichier que la page écrit est `.openguildkit/storybook/proposals.json`, sous le même verrou (`project-busy` quand une autre commande le tient trop longtemps).
- Les commandes s'exécutent une à la fois, dans le processus du serveur, sous un verrou. Une page envoie un fichier absent du projet comme une réponse vide, pas comme une erreur.

## Codes de refus

Chaque refus du serveur porte un code stable dans le champ `reason`, à côté du message anglais (`error`), de son numéro `OGK-WEB` (`code`) et, quand une personne peut taper la commande dans son terminal, de cette commande (`command`) : `{"error", "code", "command", "reason"}`. Le résultat d'une commande que la CLI refuse faute de terminal, seul ou dans un lot (`batch`), porte les mêmes champs `command` et `reason`. La page traduit le code ; le message anglais reste le détail. La liste vit dans `REFUSALS`, dans `src/openguildkit/web_requests.py`, et un test vérifie que chaque code y figure ici.

La commande rendue est celle que la CLI nomme dans son refus quand elle en nomme une (par exemple `task complete ID --by INITIALS` pour clore par-dessus des points sensibles), et sinon celle que la page a envoyée.

| Code | Sens |
|---|---|
| `approve-at-terminal` | Valider une quête : une personne au terminal, ou une signature dans un projet à approbation signée. |
| `withdraw-at-terminal` | Retirer une approbation : la personne au terminal. |
| `abandon-at-terminal` | Abandonner une quête qui n'a pas d'approbation : la personne au terminal (`task abandon ID --by INITIALES --reason MOTIF`). |
| `cannot-run-at-terminal` | Déclarer qu'une commande de vérification ne peut pas tourner ici, ou retirer cette déclaration. |
| `clear-at-terminal` | Lever un blocage sans signature. |
| `complete-at-terminal` | Clore une quête par-dessus des points sensibles (`task complete ID --by INITIALS`). |
| `live-plan-at-terminal` | Appliquer un plan MCP réel, hors simulation. |
| `waiver-at-terminal` | Déroger à un blocage : la personne nommée, au terminal. |
| `external-action-at-terminal` | Autoriser une action externe. |
| `alert-accept-at-terminal` | Accepter une alerte confirmée. |
| `alert-severity-at-terminal` | Fixer la sévérité d'une alerte. |
| `alert-status-at-terminal` | Écarter une alerte critique, ou revenir sur une alerte critique confirmée (`alerts set` ou `task alerts --set`). |
| `weakens-protection` | Un changement du profil qui affaiblit une protection : la commande `profile` à taper, avec `--by` et `--reason`. |
| `setup-weakens-at-terminal` | Appliquer un plan d'installation qui affaiblit une protection (garde-fou coupé, loi refusée, recherche publique) : la commande `onboarding --apply` à taper. |
| `person-at-terminal` | Une autre décision que la CLI réserve à une personne au terminal. |
| `send-setup-answers` | `init` sans réponses : la page envoie le questionnaire rempli. |
| `send-task-answers` | `task consult` sans réponses : la page envoie le cadrage rempli. |
| `invalid-profile` | Le profil envoyé n'est pas du JSON, n'est pas un profil valide, ou modifie l'historique des changements. Rien n'est écrit. |
| `not-initialized` | Le projet n'est pas encore installé. |
| `outside-project` | Un chemin sort du projet. |
| `secret-file` | Le nom du fichier évoque un secret, ou le fichier est dans `.git` : la page ne le liste ni ne le lit. Un fichier dont le texte contient un secret (clé de compte de service, jeton, mot de passe) n'est pas lu non plus. |
| `not-readable` | La page ne lit que le Markdown, le JSON, le YAML et le texte. |
| `too-large` | La requête ou le fichier est trop gros (8 Mo par requête, 2 Mo par fichier lu). |
| `not-in-page` | Une commande ou un fichier qui n'a pas sa place dans une page (`ui`, `ci-check`, `mcp`, `guard --hook`, `tools mock`, `integrations --user`, l'écriture d'un autre fichier que les propositions Storybook). |
| `project-busy` | Une autre commande d'OpenGuildKit écrit le projet : réessayer. |
| `stale-token` | Jeton de session absent ou périmé : le serveur a redémarré. Recharger la page. |
| `foreign-page` | La requête ne vient pas de la page du serveur (en-tête `Host` ou `Origin` inconnu). |
| `bad-request` | Une requête mal formée : corps, commande ou options, un chemin avec un octet nul, un texte qu'aucun fichier ne peut contenir (un substitut isolé). |
| `not-found` | Point d'accès ou fichier inconnu. |
| `open-printed-link` | Le navigateur n'a pas ouvert l'adresse imprimée par `openguildkit ui` pour ce lancement : l'ouvrir. |
| `server-error` | Le serveur a échoué en traitant la requête : le type, le message et la trace sont écrits dans le terminal de `openguildkit ui`. |

## Développer l'interface

```bash
python web/scripts/sample-project.py /tmp/portail     # projet d'exemple : une quête dans chaque état
openguildkit --project /tmp/portail ui --no-browser --port 7311
cd web
OGK_API=http://ogk-….localhost:7311 npm run dev       # l'origine de l'adresse imprimée ; rechargement à chaud
```

Sans `OGK_API`, `npm run dev` ouvre la démonstration ; `?demo=1` l'ouvre aussi quand `OGK_API` est posé. La construction du paquet (`npm run build`) laisse la démo de côté : sur une page servie par `openguildkit ui`, `?demo=1` affiche qu'elle n'est pas incluse et comment la lancer. `npm run build:demo` construit la démo seule, dans `dist-demo/`, pour `npm run preview:demo`.

Le code du mode réel est dans `src/project/` : le client de l'API (`api.ts`), le cache des commandes (`query.ts`), les données communes (`data.ts`), les libellés (`labels.ts`) et un fichier par lieu dans `views/`. Chaque lieu est chargé à la demande. Le serveur est `src/openguildkit/webui.py`.

## Empaqueter

```bash
cd web && npm ci --ignore-scripts && npm run build && npm run bundle   # copie dist/, sans la démo, dans src/openguildkit/web_dist
python -m build --wheel
```

`npm run bundle` refuse les images de la démo, les classes CSS inutilisées (hors exceptions de `KEPT_FOR_THE_DEMO`) et les compilations qui dépassent le plafond. Le 13 décembre 2026, la compilation avec le parcours guidé et le plan adapté au mobile pèse 1 308 Ko, soit le plafond fixé par `BUDGET_KB` dans `scripts/bundle.mjs` (0 Ko de marge). La release (`.github/workflows/release.yml`) et le job CI `package` font ces étapes, et refusent une roue sans `openguildkit/web_dist/index.html`. Le job `package` installe ensuite la roue sur Linux, macOS et Windows (avec `pipx` sous Windows) et vérifie que `openguildkit ui` répond 200 sur `/` avec chaque script de la page (`.github/scripts/check-installed-cli.py`). Dans un dépôt source, le serveur prend la plus récente des deux : `web/dist` ou la copie de `web_dist`.

## Performances

Le serveur garde entre deux commandes ce que chaque commande de la CLI reconstruit : l'analyseur d'arguments, le catalogue validé et le verrou du catalogue. Il les reprend tant que leurs fichiers n'ont pas changé, et chaque commande en reçoit sa propre copie. Une commande lancée par la page prend 2 à 25 ms, contre 70 à 130 ms pour la même commande lancée seule.

- Une réponse JSON ne porte pas le texte imprimé en double. Un écran peut demander d'omettre les champs qu'il n'affiche pas : la fiche d'une quête laisse le texte de la consultation sur le serveur, l'historique ne garde que les dates et les décisions.
- Les réponses de plus de 2 Ko sont compressées quand le navigateur l'accepte, ce qui compte à travers un tunnel SSH ou un port redirigé.
- La vue d'ensemble (quêtes, contrôle des instructions, alertes, partages, veille, catalogue, hôte) part en une seule requête. Elle seule se recharge après une action ; ce qui ne dépend que du catalogue (cerveaux, références, packs, outils, modèles) ne se recharge qu'après `sync`, `update`, `init` ou une modification du profil, et au clic sur « Actualiser ». Le retour sur l'onglet recharge le projet, pas le catalogue.
- Les cerveaux (`brains --json`, 145 Ko dont 97 % de lentilles, de déclencheurs et de sources) ne se chargent que là où on les lit : la recherche les demande après deux lettres, les écrans qui n'affichent que des titres (Conseil, Quêtes, Blueprint) en reçoivent 5,6 Ko (`omit`), la Guilde et les avis du Conseil les lisent en entier.
- Un champ dont le texte entre dans la clé d'une requête (motif et délégués du routage) attend 450 ms de pause avant de la lancer. La réponse d'une question dépassée sort du cache (`transient` dans `useQuery`), et le dernier routage reste affiché pendant le calcul du suivant.
- Le lieu de l'adresse ouverte est chargé avant le premier rendu ; les autres se chargent en arrière-plan ensuite. Changer de lieu ne passe donc jamais par l'écran d'attente que React 19 retient environ 300 ms.

Mesures du 27 novembre 2026 sur le projet d'exemple, avec `node scripts/measure-project.mjs` suivi de l'adresse imprimée par `openguildkit ui` (Chrome, navigateur neuf à chaque exécution, médiane de 3) :

| Écran | Temps d'affichage | Requêtes d'API | Données reçues (décompressées) |
| --- | ---: | ---: | ---: |
| Premier écran (Royaume) | 407 ms | 3 | 508 Ko, dont 219 Ko de React |
| Quêtes, Guilde, Tour de guet, Intendance | 6 à 16 ms | 0 | 2 à 24 Ko |
| Blueprint | 14 ms | 2 | 11 Ko |
| Conseil d'une quête | 30 ms | 4 | 178 Ko, dont 145 Ko de cerveaux lus en entier pour les avis |
| Forge d'une quête | 62 ms | 4 | 14 Ko |
| Bibliothèque (464 références) | 50 ms | 1 | 508 Ko |
| Chroniques | 77 ms | 1 | 40 Ko |

Le serveur ne renvoie plus `board_briefs` ni `domains` d'une consultation (jamais lus par la page), et la fiche de réalisation d'une tâche ne demande plus la consultation : la réponse de `task show` pour la Forge passe de 68 844 à 1 370 octets (tâche à réaliser `request-history`), de 74 021 à 6 199 pour une tâche terminée, qui garde son résultat. La fiche Quêtes passe de 85 865 à 18 940 octets et le Conseil de 102 612 à 35 687.

Mesures du 27 novembre 2026 (Chrome, même projet d'exemple) : premier écran, 3 requêtes d'API au lieu de 4 (plus de `brains --json`) ; « Actualiser » depuis le Royaume, 2 requêtes et 6 Ko décompressés au lieu de 3 et 148 Ko ; 40 caractères tapés dans le motif d'un ajustement, 1 requête `task route` au lieu de 40, et la grille des cerveaux ne disparaît plus (38 fois avant). `tests/e2e/project-requests.spec.ts` compte ces requêtes.

Avant ces optimisations, chaque changement de lieu prenait environ 320 ms, le premier écran environ 900 ms, et les Chroniques recevaient 1,3 Mo.

## Vérifier

```bash
python -m unittest tests.test_webui                    # tests du serveur : hôtes, origine, jeton, refus, chemins, envois, concurrence, cache, compression, profil
cd web && npm test                                     # dont les tests unitaires du mode réel (libellés, citations, signaux, cache) et ceux des composants (formulaires, routage, décision, installation, recherche), sans Chrome ni serveur
npm run build && npm run e2e:project                   # parcours et balayages sur des projets d'exemple neufs ; ils échouent sur toute violation de la politique de sécurité de la page (`securitypolicyviolation`), qui n'autorise aucun style en ligne
```

`npm run e2e:project` construit un projet d'exemple dans un dossier temporaire et le sert sur un port tiré du chemin de la copie du dépôt, entre 7322 et 11318 (`PW_PROJECT_PORT`), plus trois projets sur les trois ports suivants : deux dossiers vides pour l'installation (l'un avec Stripe dans sa pile) et un projet avec le pattern RGPD et une quête validée sur des données personnelles. Les parcours passent par chaque action de l'interface : nouvelle quête, refus de valider à la place d'une personne, dérogation, levée d'un blocage et autorisation renvoyées au terminal, arbitrage, renvoi au Conseil, cadrage et consultation, passes et avis de chaque cerveau, synthèse, refus d'une action externe, passation, vérifications, résultats et clôture, livrable métier, outil connecté et sa simulation, design system extrait puis généré, import d'un rapport de scanner, revue d'alerte et alerte critique renvoyée au terminal, contrôles, dossier de marché et veille, export Documentalist, partage puis retrait, historique, profil (y compris un profil refusé puis remis, et une protection affaiblie renvoyée au terminal), fichiers de l'agent, bibliothèque, recherche, raccourcis clavier, style Pro, installation d'un dossier vide, fonctionnalité de l'Arsenal activée puis désactivée. Les quatre balayages ouvrent 36 routes, en RPG et en Pro, sur bureau et sur mobile : aucune erreur, un seul titre principal, chaque champ et chaque bouton nommés, aucun identifiant en double, pas de défilement horizontal.
