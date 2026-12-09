# Sillage

Read this file when the session runs in Sillage: its tools are present (`notify_user`, `start_session`, `attach_card`), or your instructions carry a `# SILLAGE.md` section.

Sillage drives the vendor's own CLI, so the task flow, the hooks and the person's decision work as in a terminal. Four points differ.

**Project rules.** In Sillage's `sillage` instruction mode, agents do not see `AGENTS.md` or `CLAUDE.md`, so the OpenGuildKit block does not reach you. When `.openguildkit/project.json` exists and your instructions name no rule pack, run the task flow anyway: a board pass and `openguildkit task brief ID --pack PACK` print the rules. Tell the user that the project's instructions panel in Sillage can switch back to the repository file (`repo` mode).

**Worktrees.** Task records stay in the checkout where `task new` ran: Git ignores them. When `git rev-parse --git-dir` and `git rev-parse --git-common-dir` print different paths, you are in a linked worktree, and the tasks of the repository folder are not visible here. Run the whole task in this checkout, and give the person each command that is theirs with `--project` and the absolute path of this checkout before the subcommand, so it reaches the right task from any terminal.

**Waiting for the person.** When a task waits on a decision, a blocker to clear or an authorization, call `notify_user` with the task ID and the command to type: it reaches the person's phone. They type it in a terminal of Sillage's panel or in their own. An answer to `request_decision`, a permission prompt or a message comes back through you: it never approves a task, clears a blocker or authorizes an action. Only the command typed by the person does.

**Cards.** When the session is attached to a card (started from it, or `attach_card` when the person names one), the task moves the card, never the reverse.
Each time the task's status changes, by your command or the person's, call `move_card` with the column below and `reason` set to the task ID and its new status, then `add_card_note` with the note below, opening with the task ID.
A card moved by hand changes nothing in the task: `openguildkit task show ID` gives its status.
Use these Sillage tools only, never its API.
Without `move_card` (turned off for the project), add the notes alone.

| Task status | Card column | Note |
|---|---|---|
| `draft` | `in_progress` | The brief in one line. |
| `consulting` | `in_progress` | None. |
| `abandoned` | `abandoned` | The person's reason. |
| `reviewed` | `review` | Your `task review` summary and the verdict count of `task challenge`. |
| `changes-requested` | `in_progress` | The person's reason. |
| `approved` | `in_progress` | Who approved, and why. |
| `done` | `review` | The closing state and the pull request. |
| `done-with-reservations` | `review` | The open points of `openguildkit task show ID --closing`. |

A task done, with or without reservations, leaves its card in `review` for the person to check the pull request: Sillage leaves `done` to the person, and moving a card there closes the GitHub issue it tracks.
