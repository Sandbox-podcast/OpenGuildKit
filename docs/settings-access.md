# Finding and changing a setting after setup

For: designers and maintainers of the web interface and of the `profile` commands, and anyone who needs to find a setting of a repository once setup is over.

This page answers issue [#665](https://github.com/Sandbox-podcast/OpenGuildKit/issues/665), a lot of [#660](https://github.com/Sandbox-podcast/OpenGuildKit/issues/660).
It takes the categories, defaults and levels from the [installation parameter matrix](installation-parameters.md) ([#662](https://github.com/Sandbox-podcast/OpenGuildKit/issues/662)).
Steering several repositories belongs to [#637](https://github.com/Sandbox-podcast/OpenGuildKit/issues/637) and is not covered.

## Findings

- Settings are spread over three places: the `profile` commands, the Blueprint screen (profile editor and raw `project.json`), and, for the host and the tools, the Intendance and Arsenal screens.
- Before this page, no screen showed one setting with its value, its origin and the action open to a person. The organization's minimum was visible only in `check` and `org-catalog policy`.
- The commands cover changing a setting well, and cover restoring a default, previewing effects, seeing a difference and reverting badly or not at all ([gaps](#gaps)).
- The page now has one entry point for one repository: the **Réglages** tab of Blueprint, `#/blueprint/reglages`. It lists the settings by category and sends each one to the screen or the command that changes it. It saves four of them itself, through the same server path as the `profile` commands.

## Inventory

| Operation | CLI (`profile` and neighbours) | Web screens before | Web after this change | Gap |
|---|---|---|---|---|
| Modify a setting | `profile set` (host, guard, research, sector, personal-data, people-decisions, approval, approved-scope, verification-retries, waivers, ask-every-rule, light-paths, separate-requester, freeze, max-approval-age, approver-roles, restricted-paths), `profile add` and `remove` (pack, role, tool, check, convention, board, required-board, required-rule), `profile adopt` and `decline` (pattern, regulation, rule), `profile import` | Blueprint "Profil": name, research, host, guard, conventions, checks, tools, required rules, boards, waivers, decisions; Blueprint "project.json": the rest | Réglages: host, guard, research and separate requester are changed in the row; every other row links to the editor or gives the command | No command changes `name`, `stack`, `components`, `resolutions` ([F4](installation-parameters.md#backlog)); the page's raw editor is the only way for them |
| Restore the default | None. Each switch has its own off value (`set waivers none`, `set light-paths none`, `set freeze off`) | "Annuler les modifications" before saving only | "Rétablir le défaut" on host, guard, research and separate requester | No `profile reset` or `profile unset`; the defaults are written in Python and in three web files ([decision](installation-parameters.md#architecture-decision)) |
| Preview the effects | `preview` shows the rules, files and host coverage of the profile as it is, not of a change; `profile` prints the tasks it consults again after writing | A warning at the top of Profil: a change voids approvals | "Voir les effets" and the review of a change: from what to what, what it does, whether it voids approvals | No dry run of a change: the tasks it would consult again are named only after it is written |
| See the difference | `git diff .openguildkit/project.json`; the profile history holds who, when, why and a line such as `set guard enforce` | None | The review shows "avant → après" for the four settings the page saves; each row shows who changed it last and why | The history keeps no old and new values; no command prints the difference between two versions |
| Revert to a previous version | None. A person runs the opposite `profile` command, or `git revert` on the commit | None | None | No `profile history` or `profile revert`; reverting a weakening goes through the terminal like any other |
| See what the organization requires | `org-catalog policy [--json]`, `check` | None | Rows under a minimum show "Défini par ton organisation" with the constraint; the freeze shows as a banner | Required packs and the freeze are shown, not yet tied to a row |

Screens that were inventoried and are not settings lists:

| Screen | What it holds | How a setting reaches it |
|---|---|---|
| Blueprint | Profile editor, rules in force, detected stack, raw `project.json` | The row's link "Ouvrir le profil" for lists (boards, checks, conventions, waivers) |
| Intendance | Agent host files, instructions coherence, catalog updates, interface preferences | The host row says to choose the host, then Intendance applies its files (`host apply`) |
| Arsenal | Optional features and MCP connections (`features enable`) | The tools row links to it |

## One access point

```text
Réglages (#/blueprint/reglages)
  3 réglage(s) attendent une décision : Hôte de l'agent, Commandes de vérification, ...
  Agent et garde-fou        -> host, guard, frozen, restricted_paths
  Approbation               -> approval, separate_requester, waivers, light_paths
  Conseil                   -> research, boards, required_boards
  Données et loi            -> personal_data, people_decisions
  Règles                    -> ask_every_rule
  Vérification              -> checks
  Équipe et outils          -> tools, conventions
  Identité                  -> sector
```

A row is always the same: label, state badge, value in force, origin, the constraint if one applies, a note, then the actions "Voir les effets", "Modifier", "Rétablir le défaut", and a link when another screen edits it.
This is the row proposed in the draft of [#668](https://github.com/Sandbox-podcast/OpenGuildKit/pull/668): label, effective value, origin, status, action, « Défini par ton organisation » for locked rows and « Voir les effets » before confirmation.

### Stable destinations

| Destination | Opens |
|---|---|
| `#/blueprint/reglages` | The list |
| `#/blueprint/reglages/<id>` | The list, scrolled to the row and its effects open |

Following a link to a row also focuses « Voir les effets », so the next Tab key continues within that setting.

The ids are `host`, `guard`, `frozen`, `restricted_paths`, `approval`, `separate_requester`, `waivers`, `light_paths`, `research`, `boards`, `required_boards`, `personal_data`, `people_decisions`, `ask_every_rule`, `checks`, `tools`, `conventions` and `sector`.
They are the ids of `SPECS` in `web/src/project/settings.ts`; a recommendation, a task or a message links to a setting with them.

## States

| State | Meaning | Example |
|---|---|---|
| Actif | A protection or option is on and no default exists for it | Separate requester on; personal data answered yes |
| Par défaut | The value is the setup's default | Guard observe, research local only |
| Personnalisé | A person chose a value other than the default | Guard enforce, signed approvals, a short lane |
| Désactivé | Turned off while the setup recommends it on | Guard off |
| À configurer | The setup left it for later; the effect is missing until it is set | No host, no check command, personal data never answered |
| Non pertinent | Another setting makes it meaningless | Decisions about people without personal data |
| Action requise | Something blocks or undercuts it | A profile under the organization's minimum; a guard on with a host that has no hook |
| Imposé par l'organisation | The organization requires the only available value | Guard enforce under a policy that requires enforce |

On OpenCode and « Un autre agent », the guard row distinguishes the selected mode from what runs locally: setup installs no edit hook. The row points to the repository's CI check without assuming it exists. An organization minimum still takes precedence; a locked mode remains locked. The freeze and restricted paths rows also distinguish a configured policy from a local edit hook. Only Claude Code gets file-tool deny rules from `host apply`. See [host coverage](host-coverage.md).

A guard minimum of « Observation » leaves « Appliqué » available. The row shows the value in the profile and cites the policy separately. Restoring « Observation » from « Appliqué » still requires confirmation at the terminal.

## Wireframes

Each wireframe is text; the French copy is the one the page shows.

### Active

```text
Demandeur distinct de l'approbateur                    [Actif]
Activée
Modifié par CM le 2026-12-02
Raison : deux personnes par changement
[Voir les effets] [Modifier] [Rétablir le défaut]
```

### Default

```text
Recherche publique                                     [Par défaut]
Locale uniquement
Choix de l'installation
[Voir les effets] [Modifier]
```

### Customised

```text
Garde-fou des modifications                            [Personnalisé]
Appliqué
Modifié par AB le 2026-11-20
Raison : l'équipe est rodée
[Voir les effets] [Modifier] [Rétablir le défaut]
```

### Disabled

```text
Garde-fou des modifications                            [Désactivé]
Désactivé
Aucune modification n'est vérifiée.
[Voir les effets] [Modifier] [Rétablir le défaut]
```

### To configure

```text
Hôte de l'agent                                        [À configurer]
Pas encore choisi
Sans hôte, aucun hook ne rappelle le conseil à l'agent.
[Voir les effets] [Modifier]
```

### Not relevant

```text
Décisions concernant des personnes                     [Non pertinent]
Sans objet
Cette question ne se pose que si le projet contient des données personnelles.
[Voir les effets]
```

### Action needed

```text
Garde-fou des modifications                            [Action requise]
Observation
Défini par ton organisation (politique 0123456789ab) : au moins « Appliqué ».
Le profil est sous le minimum : relève-le.
[Voir les effets] [Modifier]    (the only choice offered: Appliqué)
```

### Imposed by the organisation

```text
Garde-fou des modifications                            [Imposé par l'organisation]
Appliqué
Ton organisation
Défini par ton organisation (politique 0123456789ab) : au moins « Appliqué ».
[Voir les effets]    (no "Modifier", no "Rétablir le défaut")
```

### Review of a change

```text
Revue du changement : Hôte de l'agent
Nouveau réglage  [Codex v]
Pas encore choisi -> Codex
Décide des réglages, des hooks et des fichiers d'instructions ...
Tes initiales [__]   Raison du changement [__]
[Enregistrer et synchroniser]   [Fermer sans enregistrer]
```

### Weakening a protection

```text
Revue du changement : Garde-fou des modifications
Appliqué -> Observation (valeur par défaut)
Ce changement affaiblit une protection : il se décide dans ton terminal, pas ici.
  openguildkit profile set guard observe --by NOM --reason RAISON
```

The page has no save button here, and the server would refuse the save anyway: it keeps the approval circuit of [`profile`](profile-reference.md).

## What the page saves, and what it does not

The page saves host, guard, research and separate requester.
The save goes through `save_profile` of the interface server, the same path as the editor of the Profil tab: the person gives initials and a reason, the history records them, the instructions are synchronised, and the server asks a person at a terminal for anything that weakens a protection (the page then shows the command).
The page also warns before a change that it knows lowers a protection, so the person does not type a reason for nothing.
An organization minimum is read from `org-catalog policy --json`: the page offers no choice under it, and the server refuses one anyway (`org_policy.refuse_lowering`).

Every other setting is edited where it already was, and its row gives the command to type.

The Suggestions panel at the end of the list shows the recommendations of the Royaume the person answered ([contextual recommendations](contextual-recommendations.md)); « Proposer à nouveau » forgets an answer and enables nothing.

## Gaps

| Gap | Effect | Where it belongs |
|---|---|---|
| No `profile reset` or `profile unset` | "Rétablir le défaut" exists only for the four settings the page writes | A command that writes the default of the parameter spec ([#662 decision](installation-parameters.md#architecture-decision)) |
| No dry run of a change | The tasks a change would consult again are named after it is written | `profile ... --dry-run` printing the weakening, the voided tasks and the rules added or removed |
| The history keeps no values | No difference between two versions, no automatic revert | Record the old and new value of each field in `changes`, then `profile history` and `profile revert` (a revert that weakens goes to the terminal) |
| `stack`, `components`, `resolutions`, `name` have no command | Only the raw editor changes them | [F4](installation-parameters.md#backlog) |
| Defaults are written in several places | A row's default can differ from the setup's | The single spec decided in #662; the page reads `RECOMMENDED` of `onboarding/copy.ts` meanwhile |
| Required packs of an organization policy and `max-approval-age`, `approver-roles` have no row | Seen in `check` and `org-catalog policy` only | A later slice of this list |
| Environment variables and machine policy (`no_profile`, audit log, managed host settings) | Not repository settings | [U8](installation-parameters.md#backlog), and #637 for several repositories |
| Origin is read from the history text | A setting changed by `init --answers` has no entry and reads "Choix de l'installation" | [S1](installation-parameters.md#security) |

## Tests

- `web/tests/project/settings.test.ts`: the state of each row, including all five hosts at each guard level, the organization's constraint, the origin, which choices weaken.
- `tests/test_setup_questionnaire.py` compares the two CLI questionnaires with the web's shared fixture. `web/tests/project/journeys.test.ts` checks the guard and research defaults against Express, all 64 theme selections and Settings. This detects drift; it does not make the fixture a runtime source of truth.
- `web/tests/project/views/settings.test.tsx`: on an existing profile, the way to a deferred setting, the review and the save, a weakening that goes to the terminal, a locked setting, and a profile under the minimum.
- `web/tests/e2e/project.spec.ts`: the keyboard link to a deferred host, the before and after values, the recorded change, and the guard choices under two organization policies pinned through the CLI.
