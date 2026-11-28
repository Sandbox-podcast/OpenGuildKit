# Setup

Read this file when the project has no `.openguildkit/project.json`, and when the user asks to change the profile after setup.

## Guide the person

Setup is the person's first contact with OpenGuildKit: lead it as a guided onboarding, chapter by chapter, not as a form.

- Open with three short lines: setup chooses the rules the agents follow, the boards that review each change and the guard that holds the agent; it goes chapter by chapter; nothing is written before they confirm the plan.
- Offer the guided page as an alternative: `openguildkit init --web` asks the same questions in their browser, one per screen, and connects the agent afterwards. If they choose it, give them the command and stop.
- Offer two paths. The complete path asks every question below. The short path asks only what has no safe default (the name, the sector, personal data, each proposed norm, the agent host) and leaves every other question out of the answers file, so that its documented default applies; say so.
- Open each chapter with its title and one sentence on what it decides. Ask one question at a time, in the user's language, with why it is asked (the question's one-line `help`, rephrased) and what the default keeps. Close each chapter with its answers in two or three lines and the rule count of `openguildkit recommend --answers FILE --json` (`rule_count`).
- Never answer a question for the user: when they do not answer, leave the question out of the answers file so that its documented default applies, and tell them which default that is. When they say they do not know, record `"unsure"`: `init` applies what the question's `unsure` field says and prints it. Use your multiple-choice tool when it can show the choices as printed, or use a numbered list in the conversation.

Ask the questions of `openguildkit init --questions` in the order it prints them. Save the answers in a temporary JSON file outside the repository as you go.

## Chapters

1. **The project.** Ask `name`, `sector` (say which laws the sector proposes: each norm of the questionnaire names its sectors in its `when`), then the stack: in a new repository ask `stack`; in an existing one, the `components` question carries the components that `openguildkit detect` found: show each one with its path and stack and ask the user to confirm or correct the technologies and versions.
2. **The team.** Ask `roles`: each role brings its core method as a pattern, and its other methods are suggested in chapter 4.
3. **Data and the law.** Ask `personal_data`, and when it is yes, `people_decisions`. Run `openguildkit recommend --answers FILE --json`. For each item of the `norms` question whose `when` the project meets (its sector, personal data, decisions about people, or a technology of its stack), ask the item's prompt on its own, with the reason in `matched` and the item's `help` and `sources`, and record `"yes"`, or for a no the name of the person who decides and why: `{"norms": {"ID": {"answer": "no", "by": "NAME", "reason": "WHY"}}}`. A norm left unanswered stops `init`. A no is recorded in `declined`, with who, when and why, and not proposed again. `--by` takes initials or a team handle: it is committed with the profile.
4. **The rules.** Show the other preselected patterns in `matched` with their `reasons` and `rules` (the rules of the pattern's own packs) and ask the user to keep or remove each one, then which patterns in `suggested` the team also uses: those are the other methods of the chosen roles, each with a one-line reason. For details, run `openguildkit patterns --id ID`. Leave `patterns` out to keep the preselection; otherwise record the full list. An empty list selects none (the norms answered yes still apply). Then ask `packs`: the packs listed are added to the recommended baseline, language and pattern packs. Only when the user wants to replace those, set `"replace_default_packs": true`.
5. **The board.** Ask `boards`: an empty list lets every board advise, including boards added later.
6. **The tools.** Ask `tools`: the tools the company works with, in the team's own words. Show the tools the question lists under `detected` (signs in the repository) as the default; names the registry does not know are kept.
7. **The agent.** Ask `host` (`claude-code`, `codex`, `gemini-cli` or `other`), then `guard`: read the three choices to the user as printed, each says what the agent can and cannot do when it edits a file without an approved task. The default is `observe`. When the user picks `enforce`, tell them that without signed approvals an agent that writes files could forge an approval. Then ask `research`.
8. **The team's habits.** Ask `conventions`, one house rule per line, then `checks`: show each command under `proposed` in the `checks` question with its evidence and record only those the user keeps. Say that `task verify` runs each one and a task cannot be done while one fails, so a check that needs the network or a service stays in CI.
9. **The seal.** Run `openguildkit preview --answers FILE`. Show the user their answers chapter by chapter, then the patterns with their reason and rule count, what each regulation asks of a task, the total and any warning, the packs with their origin and scope, and any conflict; the user confirms this list before `init`. Above 80 rules, offer to go back to chapter 4. For each conflict, ask which packs to keep and why, and record it in `resolutions`. Then run `openguildkit init --answers FILE`, and show the user its output: the guard line, any components it left aside, and the next steps.

## Launch

1. Run the next steps `init` printed, if any: `openguildkit host apply` then `openguildkit host check`, and read each control to the user with its status (enforced, partial, missing, by instruction, by a person). When the board control is missing because openguildkit is not on the PATH, tell the user to install it with pipx or uv, as the control says, and run `openguildkit host check` again. Run `openguildkit tools plan ...` and show its plan; apply it only once the user agrees.
2. Run `openguildkit check` and show what it finds.
3. Show that `.openguildkit/project.json`, `.openguildkit/catalog.lock.json`, `AGENTS.md` and the host files `host apply` wrote should be committed, alongside the selected patterns and the applied packs in `AGENTS.md`.
4. Explain the four steps of a task in one line each: scope (you and the user), consult the boards (you), decide (the user, at their terminal), deliver (you, then the user closes). Ask what they want to change first, and start the Task mode with their words as the brief.

## Change the profile after setup

After setup, change the profile only with `openguildkit profile`: `adopt` or `decline` a pattern or regulation, `add` or `remove` a pack, role, tool, check, convention or board, `set` the host, guard, research policy, sector, `personal-data` or `people-decisions`. Each takes `--by INITIALS --reason WHY` with the name of the person who asked. What weakens a protection (declining a regulation, removing a regulation, security or AI pack or the security or legal board, setting personal data to no, lowering the guard, allowing public research, moving to a host that enforces less) is the person's decision: they run it at their terminal. Show the user what the command prints: the tasks the change touches and the norms that now concern the project.
