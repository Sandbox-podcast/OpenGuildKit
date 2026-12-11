# Contextual recommendations

For: designers and maintainers of the web interface and the setup paths, who decide when the project proposes a setting during use instead of asking for it at installation.

This page answers issue [#666](https://github.com/Sandbox-podcast/OpenGuildKit/issues/666), part of [#660](https://github.com/Sandbox-podcast/OpenGuildKit/issues/660).
The [installation parameters audit](installation-parameters.md) says which parameters can wait; its [matrix](installation-parameters-matrix.md) gives the moment of each one.
The parameters flagged "Deferrable" with the moment M4, after setup, are the candidates here: each needs a signal in the project that says the person now needs it.

## Rules

- A recommendation rests on a fact the project already holds (a task record, the profile, a count from `task retro --all`), never on a guess about the person.
- A recommendation proposes; it never applies. Enabling a capability keeps every validation and authorisation it has today: the Arsenal still asks who decides and why and writes the change into the profile history, a profile change that weakens a protection is still typed at a terminal by a person, and an approval a change voids is still voided. Following a recommendation adds no shortcut.
- One recommendation shows at a time, on the page where the work is, and says in one sentence what in the project caused it.
- The person has three answers: see the setting, later, or never. The answers are kept by the project, not by the browser.

## The journey

| Stage | What the person does | What the project may propose |
|---|---|---|
| Discovery | Reads what the harness is for, picks an entry point | Nothing: setup (M1, M2) and the first useful action ([#664](https://github.com/Sandbox-podcast/OpenGuildKit/issues/664)) come first. |
| First launch | Finishes Express, connects an agent | Nothing: the Royaume's first steps carry the next action. A recommendation waits until the person has opened a task. |
| Exploration | Opens the first tasks, reads the Council | The tool a task names (R1). |
| Daily use | Closes tasks, decides, delivers | What the closed tasks show coming back (R2, R3, R4). |
| Advanced use | A second person decides, an audit or an incident, a team rule | The protections that mean something only with a team (R5, R6). |
| Maintenance | Upgrades, reviews the profile, onboards a person | The same recommendations, seen again on request; the settings page ([#665](https://github.com/Sandbox-podcast/OpenGuildKit/issues/665)) lists what was dismissed. |

## Retained recommendations

Parameter numbers are the rows of the [matrix](installation-parameters-matrix.md#defaults-level-and-moment).
"Built" means the prototype of this page implements it; the others are designed and waiting for a lot.

| Id | Trigger, from a real project state | Benefit | Relevant when | Suppressed when | Destination |
|---|---|---|---|---|---|
| R1 `tool:ID`, built | The brief of a task that is not done names a tool of the Arsenal (`task list --json`, `features list --json`) | The agent can reach the tool once its server is connected; the profile records the choice | The tool's feature is off | The feature is on, through this tool or an alternative; only done tasks name the tool; the brief names no tool; the person answered later or never | Arsenal (`#/arsenal`); parameter 12 `tools` |
| R2 `rule:ID` | `task retro --all` finds one `rule:` set aside in at least 3 closed tasks, with its `profile decline rule` proposal | Stops a rule that does not apply from costing a decision at each task; parameter 22 | The rule is active and the proposal exists | The rule is already declined or required; fewer than 3 tasks | Blueprint, with the proposal's command shown for the terminal |
| R3 `board:ID` | A board convened in every task of a retro and brought nothing each time (`remove board` proposal) | Fewer opinions to read; parameter 11 | The board is not in `required_boards` | The board is required; a task is still open for it | Blueprint |
| R4 `required-rule:ID` | A rule that failed in several closed tasks (`add required-rule` proposal) | Makes a recurring failure a blocking point; parameter 20 | The rule is active, not yet required | Already required; the person declined it | Blueprint; the change is a decision of the team |
| R5 `guard:enforce` | The profile has `guard: observe` and a task reached `approved` or later | `enforce` makes the hooks block an edit that no approved task covers; parameter 14 | `observe` and an agent connected | The profile sets `enforce`; an organization minimum holds it | Intendance |
| R6 `approval:separate` | Two different people recorded decisions on the tasks | A requester cannot approve their own task; parameter 25 | Two or more deciders | One decider; the organization already requires it | Intendance |

Not retained: a repeated correction of the same convention. No record keeps a correction of a convention, so there is no fact to read and a recommendation would be a guess. [#668](https://github.com/Sandbox-podcast/OpenGuildKit/pull/668) proposes « Ajouter une convention » for it; it becomes a row here when a signal exists, with the Blueprint as destination.
R2 to R4 draw on the counts `task retro --all` already makes, which read the task records and keep nothing. R5 and R6 weaken nothing: they strengthen a protection, which a person still decides.

## What the person sees

R1 on the Royaume, below the first steps. The text is French, as the interface is.

```
+-- Suggestion ----------------------------------------------------+
| La tâche t1 parle de Jira, et la fonctionnalité « Suivi des      |
| tickets » n'est pas activée.                                      |
| L'activer ajoute Jira au profil du projet et permet de brancher   |
| son serveur MCP sur l'agent. Rien n'est activé d'ici : l'Arsenal  |
| demande qui décide et pourquoi, comme pour tout autre réglage.    |
|                                                                   |
| [Voir le réglage]  [Plus tard]  [Ne plus me le proposer]          |
| « Plus tard » revient quand une nouvelle tâche ouverte parle      |
| encore de Jira. « Ne plus me le proposer » est gardé par le       |
| projet.                                                           |
+-------------------------------------------------------------------+
```

Open: « Voir le réglage » goes to the tools row of the settings (`#/blueprint/reglages/tools`), whose « Ouvrir l’Arsenal » leads to the tool's card. The recommendation answers nothing yet: it leaves once the feature is on, because its suppression test is then true.

```
Arsenal > Suivi des tickets            [ Jira ] [ Linear ] ...
  Activer Jira
  Jira rejoint la liste des outils du profil. Le changement est inscrit
  dans l'historique du profil.
  Personne qui décide [______]   Pourquoi [______]      [Activer]
```

Defer: « Plus tard » keeps `later:N`, N being the open tasks that name the tool. The panel leaves. It comes back when more than N open tasks name the tool, because the need came back. It does not return on a timer, and it does not return on a new session alone.

```
t1 names Jira   -> shown
[Plus tard]     -> kept: later:1        (hidden)
t1 names Jira   -> hidden, same session or a later one
t2 names Jira   -> 2 > 1: shown again, « Les tâches t1, t2 parlent de Jira »
```

Dismiss: « Ne plus me le proposer » keeps `dismissed`. It stays hidden whatever the tasks say, across sessions and browsers, until the person restores it. The Suggestions panel at the end of Blueprint, Réglages ([#665](https://github.com/Sandbox-podcast/OpenGuildKit/issues/665)), lists every answered recommendation, dismissed or deferred, and « Proposer à nouveau » forgets the answer: the recommendation shows again at its next moment of need.

```
[Ne plus me le proposer] -> kept: dismissed   (hidden for good)
```

Where it does not apply, nothing shows: a feature already on, a task already done, a brief that names no tool of the Arsenal, a word that only contains the tool's name.

## Where the answer lives

The project already keeps the preferences of its page in `.openguildkit/work/ui-prefs.json` (`POST /api/prefs`, left out of git by the project's `.gitignore`), because the browser's storage changes with each launch's host name. The answers join them as one key, `suggestions`: a map from a recommendation id to `dismissed` or `later:N`. `src/openguildkit/ui_suggestions.py` bounds it (40 ids of 80 characters, those two states), and an invalid file is read as empty. This answer is personal to the workstation, as the first steps are: it is not part of the profile and nothing shares it.

## Links to the other lots

- [#664](https://github.com/Sandbox-podcast/OpenGuildKit/issues/664), first useful action: a recommendation never shows before the first task exists, so the first steps keep the page until then.
- [#665](https://github.com/Sandbox-podcast/OpenGuildKit/issues/665), settings access: « Voir le réglage » of R1 opens the `tools` row of [the settings](settings-access.md), which shows the state of the parameter (active, locked by the organization) that a recommendation leaves out. R2 to R6 link to their own row the same way (`#/blueprint/reglages/<id>`) when they are built. The settings page lists the answered recommendations with « Proposer à nouveau ».
- [#660](https://github.com/Sandbox-podcast/OpenGuildKit/issues/660), the setup lots: each parameter the setup defers to M4 needs a row in the table above, or stays asked at setup.

## Recipe

`web/tests/project/views/recommendations.test.tsx` runs the four cases on R1: appearance at the moment of need, return after a deferral, durable dismissal, and the contexts where it does not apply; it also checks that the settings list the answers and that « Proposer à nouveau » brings a dismissed recommendation back. `tests/test_onboarding.py` covers what the project keeps (`suggestions` in the page preferences).

## Not established

- The wording of R2 to R6 and their thresholds are designs: no replay measures that a person acts on them.
- R1 matches the name of a tool in a task brief; it does not read the code or the tickets, so a tool named elsewhere is missed.
- Whether a recommendation reduces the decisions asked at installation is the hypothesis of #666, not a measure: the replays of [#667](https://github.com/Sandbox-podcast/OpenGuildKit/issues/667) are where it is checked.
