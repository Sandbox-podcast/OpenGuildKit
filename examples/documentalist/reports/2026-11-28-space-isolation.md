# Documentalist, 28 novembre 2026 : rejeu de l'isolement par espace, avec une échéance

Rejeu de la [recette du 23 novembre](2026-11-23-space-isolation.md) pour l'issue [#266](https://github.com/Sandbox-podcast/OpenGuildKit/issues/266), sur la révision de Documentalist qui porte l'option A retenue par les mainteneurs et l'échéance des lecteurs.
Le 23 novembre, la révision du build utilisé n'était pas connue.

## Versions et commandes

- Documentalist : `main` à `628c49773716dfba685d518473c96fa23668029e` (28 novembre 2026). Cette révision contient la [PR #25](https://github.com/azerothl/documentalist/pull/25) (échéance des lecteurs, fusionnée en `46976a9`) et la [PR #26](https://github.com/azerothl/documentalist/pull/26) (portée d'un lecteur invité dans le README et le guide, fusionnée en `d1c1f03`).
- Poste : macOS, Node v26.13.0 (le README de Documentalist recommande Node 22), Next.js 16.4.6, Playwright 1.64.1 avec son Chromium.
- Instance : `npm ci`, `npm run build`, puis `next start` sur 127.0.0.1, avec un dossier de données neuf, `DOCUMENTALIST_COOKIE_SECURE=false` et un récepteur SMTP local dans le script. `npm run build` a téléchargé les polices Google ; aucune autre connexion vers l'extérieur n'a été observée ou bloquée, faute de garde réseau.
- Adresses en `@example.test`, documents fictifs, mot de passe administrateur tiré au hasard à chaque exécution.

```sh
git clone https://github.com/azerothl/documentalist.git && cd documentalist
npm ci && npm run build
node /chemin/vers/openguildkit/examples/documentalist/replay-isolation.mjs . DOSSIER_DE_SORTIE
```

[`replay-isolation.mjs`](../replay-isolation.mjs) joue les gestes de l'administrateur par l'API HTTP, avec le cookie de session de l'administrateur.
Les gestes du lecteur passent par un vrai navigateur (contexte Chromium neuf) : ouverture du lien reçu par courriel, bouton « Ouvrir la documentation », navigation et recherche du portail.
Le script lit aussi chaque page avec les cookies de ce contexte, pour vérifier la réponse HTML entière et pas seulement ce qui s'affiche.
Exécution de référence : 28 novembre 2026, 21:35:53 UTC, 26 vérifications sur 26 passées, code de sortie 0. Deux exécutions précédentes du même script, à 21:28 UTC, ont donné le même résultat.

## Étapes

1. Deux espaces, « Livrable Alpha » et « Livrable Bravo », chacun avec une page importée en Markdown (« Plan Alpha », « Budget Bravo ») et une phrase propre à chacune. Accès par lien magique, un invité différent par espace (`lecteur-a`, `lecteur-b`), publication des deux.
2. Le lecteur A ouvre son invitation, puis le portail Alpha, le portail Bravo et l'adresse directe de la page Bravo. Dans le portail Alpha, il cherche une phrase de sa page, puis une phrase et le titre de la page Bravo.
3. Le lecteur A est invité dans Bravo et ouvre ce lien dans la même session. Il est ensuite retiré d'Alpha.
4. La page Bravo est modifiée, puis Bravo est republié. Une copie de cette révision est importée dans un troisième espace, « Livrable Charlie », dont le seul invité est `lecteur-c`. La page Bravo est supprimée, puis Bravo est republié.
5. Échéance sur Bravo : une invitation envoyée avec un dernier jour (`lecteur-d`), puis le dernier jour du lecteur A fixé à aujourd'hui, à hier, repoussé, et enfin « Retirer l'accès ».

## Résultats

| Vérification | Observé |
| --- | --- |
| Première invitation | Le portail Alpha affiche sa page. Sa réponse HTML ne contient ni le titre ni le nom, l'adresse ou la phrase de l'espace Bravo. |
| Portail Bravo et adresse directe de sa page, avec la seule invitation Alpha | Réponse 200 avec le formulaire de demande de lien, sans le titre ni le contenu de la page Bravo. |
| Recherche dans le portail Alpha | « tournesol » : 1 résultat, la page Alpha. « mandoline » (phrase Bravo) et « Budget » (titre Bravo) : aucun résultat. |
| Même lecteur dans deux espaces | Après l'invitation Bravo, la page Bravo s'ouvre. Après le retrait d'Alpha, la même session voit le formulaire sur Alpha et lit toujours Bravo. |
| Nouvelle publication dans le même espace | Avant la publication, la session lit l'ancienne révision. Après, elle lit la nouvelle à la même adresse. |
| Copie dans un autre espace | La session du lecteur A n'ouvre pas la copie dans Charlie (formulaire). L'ancienne adresse Bravo sert la dernière publication jusqu'à la republication de Bravo, puis répond 404. |
| Invitation avec un dernier jour | La liste des invitations porte `lecteur-d@example.test` avec 2026-12-28. |
| Dernier jour aujourd'hui (2026-11-28, vers 21:36 UTC) | La session du lecteur A ouvre encore le portail Bravo. |
| Dernier jour hier (2026-11-27) | La session voit le formulaire. Un lien demandé avant et resté inutilisé est refusé (409, « Le portail n'est pas encore publié avec cet accès, ou l'invitation a été retirée ou a expiré. »). Une nouvelle demande reçoit la réponse neutre (200) et aucun courriel ne part. Le lecteur B, dans sa propre session, garde le portail. |
| Réinvitation sans date | 400, « L'échéance est passée. Choisissez une date à venir pour envoyer un lien. » |
| Date repoussée, puis « Retirer l'accès » | La même session rouvre le portail, puis le perd aussitôt après le retrait. |

Le comportement est celui du 23 novembre et des rapports d'échéance du [23 novembre](2026-11-23-expiry.md).
Les effets d'un déplacement, d'une nouvelle publication et d'une révocation décrits pour l'option A dans [le cadrage](../../../docs/documentalist-sharing-scope.md) sont observés tels quels.

## Limites

- Les gestes de l'administrateur passent par l'API, pas par les écrans de l'éditeur. Le 23 novembre, la recette avait été jouée dans l'interface.
- Chromium sans interface, pas Edge. Node 26, pas Node 22. macOS, pas Windows.
- L'échéance est vérifiée en changeant la date, sans attendre minuit UTC. Les courriels vont au récepteur local, aucun relais SMTP réel n'est testé.
- Une seule langue de documentation (anglais, la langue par défaut des espaces créés par l'API).
