# Reprise des contrôles sur de vrais dépôts GitHub, 28 novembre 2026

Acceptation de [#261](https://github.com/Sandbox-podcast/OpenGuildKit/issues/261) sur GitHub : dépôts privés, vrai `gh`, workflow de recontrôle de l'archive, exécuteurs hébergés de GitHub Actions.
Elle reprend la [répétition locale du 24 novembre](resume-check-2026-11-24.md) et le [rejeu du 25 novembre](resume-check-2026-11-25.md), qui simulaient GitHub.

## Versions et commandes

- Code : `origin/main` à `853d9f1b6d517d37881e49b11de23471591424eb`.
- Archive : `npm pack ./integrations/ci` depuis ce commit donne `openguildkit-0.17.1-dev.0.tgz` (SHA-256 `a181e64023651b8fb219c12fbd480e0b50eae09ffe3610799b6bb75a99c599f1`). Le workflow refuse ce nom : il n'accepte que `openguildkit-X.Y.Z.tgz` et télécharge la release `vX.Y.Z`. L'archive utilisée est donc le même contenu avec `version` à `0.17.1` dans `package.json`, la seule différence : `openguildkit-0.17.1.tgz`, SHA-256 `037dc496707c74d893ff6aa2507a7ee492726ab664f3c3d5ece3c4dd88d1a903`, `--version` répond `0.17.1`. Ce n'est pas une archive publiée.
- Coordinateur : macOS, Node v26.13.0, gh 2.100.0, Git 2.50.1, compte GitHub `loukan42`.
- Exécuteurs : `ubuntu-latest`, image `ubuntu-26.04` version 20261122.9.1.

```sh
npm pack ./integrations/ci --ignore-scripts   # puis version 0.17.1 dans une copie de integrations/ci et npm pack de cette copie
GH_TOKEN=... node examples/export-expiry/resume-check/rehearse-github.mjs --archive openguildkit-0.17.1.tgz \
  --owner loukan42 --prefix ogk-recette-261 --work DOSSIER --phase setup   # puis --phase s1, puis --phase s2
```

## Montage

[`rehearse-github.mjs`](resume-check/rehearse-github.mjs) reprend le contenu de [`rehearse.mjs`](resume-check/rehearse.mjs) : même règle `export-link-expiry`, même profil `openguildkit.json`, mêmes `export.json`, mêmes épingles `pilot/recheck.json` et `pilot/recheck-kit.sha256`, mêmes auteurs fixes.
Il crée deux dépôts privés et les remplit :

- [`loukan42/ogk-recette-261-portal`](https://github.com/loukan42/ogk-recette-261-portal) pour le scénario 1, avec les PR #1 (45 min), #2 (30 min) et #3 (20 min) ;
- [`loukan42/ogk-recette-261-service`](https://github.com/loukan42/ogk-recette-261-service) pour le scénario 2, avec la PR #1 (45 min).

Dans chacun : `main` porte le profil, l'export et `.github/workflows/openguildkit.yml`, copie sans modification de `pilot/recheck-workflow.yml` de l'archive (GitHub ne déclenche un workflow par son nom que s'il est sur la branche par défaut ; son job ne tourne que sur `pilot/recheck-base`). `pilot/recheck-base` ajoute les épingles. La release `v0.17.1` porte l'archive.

Écart avec le montage local : la règle est sur une branche `policies` du même dépôt, pas dans un dépôt `policies` séparé. Le jeton du workflow ne lit que son propre dépôt ; lire un dépôt de règles privé demande une clé de déploiement ou un jeton, que le script ne crée pas. Le dépôt `ogk-recette-261-policies` n'a donc pas été créé, et chaque scénario a sa propre configuration `integration.json`.

Le coordinateur trouve d'abord dans son `PATH` un `gh` du montage, qui lance le vrai `gh` et journalise l'appel. À la demande, il tue le coordinateur par `SIGKILL` juste après qu'un déclenchement a été accepté par GitHub : c'est l'interruption, jouée par le montage, sans personne au terminal. Les appels `gh auth` (identifiants Git) ne sont journalisés que par leur nom. Après l'exécution, le chemin du dossier temporaire a été remplacé par `$TMPDIR` dans le journal ; le script commité le fait lui-même.

Preuves : [chronologie](resume-check/timeline-2026-11-28-github.jsonl) (passages, états, identifiants et URL d'exécution, SHA, preuves téléchargées) et [appels du coordinateur au vrai `gh`](resume-check/github-calls-2026-11-28-github.jsonl).

## Scénario 1 : interruption après acceptation

Règle `6fdb4c71d563` (60 min). PR #1 `38c1e73c8096` (clé `0350c057f45d`), PR #2 `3831d57175d5` (clé `1d9972c241d6`), PR #3 `d2a0c088322f` (clé `e67de2292c69`). Le coordinateur déclenche dans l'ordre #3, #2, #1.

| Heure UTC | Observation |
| --- | --- |
| 21:35:35 | Passage 1. `gh workflow run` pour #3 renvoie l'URL de l'exécution [46192380523](https://github.com/loukan42/ogk-recette-261-portal/actions/runs/46192380523). |
| 21:35:37 | Déclenchement de #2 accepté : `gh` renvoie [46192383237](https://github.com/loukan42/ogk-recette-261-portal/actions/runs/46192383237). Le coordinateur est tué à 21:35:39, avant d'enregistrer ce numéro (signal `SIGKILL`, aucune sortie). |
| 21:35:44 | État : `e67de2292c69` en `dispatched` (46192380523), `1d9972c241d6` en `requesting` avec la tentative `a6f040d4-8aa8-4439-8577-45659e41d031`. `watch.lock` reste. Trois preuves locales écrites. GitHub liste déjà 46192383237, dont le titre porte cette clé et cette tentative. |
| 21:35:51 | Passage 2, même état. Verrou du processus mort remplacé, code de sortie 0. 46192383237 retrouvée par sa tentative (`recovered: true`), 46192380523 suivie, #1 déclenchée une fois : [46192401121](https://github.com/loukan42/ogk-recette-261-portal/actions/runs/46192401121). |
| 21:36:02 | Les trois exécutions sont terminées avec succès, en 11 à 15 secondes chacune. |
| 21:36:13 | Passage 3 : les trois contrôles sont `verified`. Chaque preuve téléchargée porte la règle `6fdb4c71d563` et le commit de sa PR. |
| 21:36:16 | Passage 4 : aucun déclenchement. GitHub liste trois exécutions du workflow, une par clé de travail. |

Bilan : trois exécutions pour trois contrôles, aucun doublon, un fichier de preuve locale par clé, verrou libéré.

## Scénario 2 : règle ou commit modifiés pendant un contrôle

PR #1 au commit `96d49f84d7f5` (45 min), règle `4c27998dc92e` (60 min). Chaque changement est poussé sur GitHub : la règle sur `policies`, le commit sur la branche de la PR. Huit exécutions, de r1 à r8.

| Étape | Observation |
| --- | --- |
| A1 | Clé `50866185240e`, r1 [46192494128](https://github.com/loukan42/ogk-recette-261-service/actions/runs/46192494128). |
| Règle à 30 min (`de0ff0ad1590`) après la lecture de la règle par r1 | r1 a lu la règle à 21:37:12. La nouvelle est poussée ; à 21:37:16, r1 est encore en cours. r1 finit à 21:37:21 avec une preuve conforme sur `4c27998dc92e`. |
| A2 | Nouvelle clé `46c175410ef1`, verdict local en écart, r2 [46192530723](https://github.com/loukan42/ogk-recette-261-service/actions/runs/46192530723). La preuve locale de l'ancienne règle reste sous sa clé. |
| A3 | `verified` avec r2, preuve sur `de0ff0ad1590`. La preuve de r1 n'est pas reprise ; l'enregistrement de l'ancienne clé reste en `dispatched`, comme historique. |
| B1, commit `21dc307d5d24` (30 min) | Clé `74872ef7371e`, r3 [46192590265](https://github.com/loukan42/ogk-recette-261-service/actions/runs/46192590265). r3 lit la PR à 21:38:17. |
| Commit `a1af1833eaa7` (25 min) | Poussé après cette lecture. La PR change à 21:38:25 ; r3 avait déjà fini à 21:38:23, avec une preuve sur `21dc307d5d24`. Le changement arrive donc après r3, mais avant que le coordinateur relise son résultat. |
| B2 et B3 | Clé `5d116121b0e3`, r4 [46192624720](https://github.com/loukan42/ogk-recette-261-service/actions/runs/46192624720), puis `verified` avec une preuve sur `a1af1833eaa7`. La preuve de r3 n'est pas reprise. |
| C1, règle à 20 min (`511121f783a1`) | Clé `dde0e8fe8fe2`, r5 [46192679101](https://github.com/loukan42/ogk-recette-261-service/actions/runs/46192679101). |
| Règle à 45 min (`70514a85a451`) juste après le déclenchement de r5 | Poussée ; à 21:39:18, r5 est encore en file. r5 lit la règle à 21:39:22 et échoue : « This workflow computed another work key than the coordinator », puis `"policyCommit": coordinator "511121f783a1…", workflow "70514a85a451…"`. |
| C2 et C3 | Clé `a6701aecae17`, r6 [46192693289](https://github.com/loukan42/ogk-recette-261-service/actions/runs/46192693289), puis `verified` sur `70514a85a451`. |
| D1, commit `845a48d27826` (40 min) | Clé `a33015f7e7b5`, r7 [46192742814](https://github.com/loukan42/ogk-recette-261-service/actions/runs/46192742814). |
| Commit `9d903dd8a85d` (50 min) juste après le déclenchement de r7 | La PR change à 21:40:10. r7 récupère la PR à 21:40:11, trouve un autre commit que celui demandé et échoue à l'étape « Load trusted code and the exact PR objects » (code 1). |
| D2 et D3 | Clé `d217001ec4b8`, verdict local en écart, r8 [46192767204](https://github.com/loukan42/ogk-recette-261-service/actions/runs/46192767204), puis `verified` avec une preuve sur `9d903dd8a85d`. |

Seules les preuves portant sur le commit de PR, le profil et la règle actifs ont satisfait le contrôle. Les quatre enregistrements des clés abandonnées restent en `dispatched` dans le dossier d'état, sans être suivis.

## Défauts

Aucun défaut du coordinateur ni du workflow sur ces scénarios. Deux remarques :

- Le workflow refuse une archive de développement (`0.17.1-dev.0`) par un test `[[ … ]]` sans message ; l'exécution échouerait avec le seul code 1. D'après le code (`checkPins`, `lib/watch.mjs`), le coordinateur accepte pourtant l'épingle `openguildkit-0.17.1-dev.0.tgz` et déclenche. Ce cas n'a pas tourné sur GitHub : seule l'expression du workflow a été essayée en local. Seule une archive versionnée `X.Y.Z` peut être recontrôlée.
- Même absence de message quand la PR a changé avant la lecture (étape D) : le journal ne dit pas quel commit était attendu.

## Ce qui est vérifié pour la première fois

- `gh workflow run --json` (gh 2.100.0) renvoie l'URL de l'exécution, et le coordinateur la lit.
- Une exécution déclenchée apparaît aussitôt dans la liste des exécutions, avec le titre qui porte la clé et la tentative.
- Le workflow tourne sur un exécuteur hébergé, télécharge l'archive d'une release privée, vérifie son empreinte et publie un artefact que `gh run download` récupère.

## Limites

- Règle dans le dépôt du projet, pas dans un dépôt privé séparé : l'accès en lecture par clé de déploiement ou jeton (`OPENGUILDKIT_POLICY_DEPLOY_KEY`, `OPENGUILDKIT_POLICY_READ_TOKEN`) n'est pas exercé.
- L'écart `mismatch` (preuve servie d'un autre commit pour la même clé) ne se produit pas sans altérer un artefact. Il reste couvert par le 24 novembre et les tests unitaires.
- En B, le commit a changé après la fin de r3, pas pendant : les exécutions durent 11 à 23 secondes.
- `--publish` n'est pas exercé. Coordinateur sous macOS et Node 26, pas sous Jenkins ni Windows.
- Archive construite localement, pas une release publiée de `Sandbox-podcast/OpenGuildKit`.

## Ressources créées

Les deux dépôts privés ci-dessus, chacun avec sa release `v0.17.1`, ses PR et ses exécutions. Ils ne sont pas supprimés : la suppression est irréversible et revient au propriétaire du compte.
