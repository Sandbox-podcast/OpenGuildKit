# Onboard a project

Use the same project folder for each turn. The browser and the agent share the draft kept in `.openguildkit/work/`. You can close the conversation and continue in a new one, or switch between the agent and the guided page. The draft stays outside Git.

## Ask and record

1. Run `openguildkit onboarding --json`. Read `draft.revision`, `next` and `existing`. If a draft is already started, show where it stopped and continue there. If `draft.deployment` is set, resume at the step it names. Use `python -m openguildkit` if the command is off the PATH.
2. On a new draft, let the person choose the complete or the express path. Set express with `openguildkit onboarding --answer express --value true --revision REV --json`. The same questions apply in an agent and in the web page. The express path keeps documented defaults for optional choices. Offer `openguildkit init --web` when the person wants to switch surfaces.
3. For each `next.question`, ask in the person's language. Explain its help, the detected value and what accepting the default means. Ask before recording a consequential answer. To record a response, run `openguildkit onboarding --answer FIELD --value VALUE --revision REV --json` using the revision from the last response. Use JSON for a list or object, and the choice ID for a select. Use `--questions --json` for the whole questionnaire when the person needs to see other options.
4. For a `next.norm`, show why it applies. Record yes with `--answer norm:ID --value yes`. To decline it, pass `{"answer":"no","by":"INITIALS","reason":"WHY"}` as the value, using the person's decision. Use the same answer command to correct an earlier field. If the revision changed, read the current draft and reconcile the person's answer with it.
5. The person can bring a team profile produced by `openguildkit profile export`. Run `openguildkit onboarding --import PATH --revision REV --json` in the destination and show the inherited choices. Review those choices and settle any new questions for this repository.

## Review and connect

When the person reaches the review, run `openguildkit onboarding --preview --json`. Show the choices, rules, conflicts, files and host coverage the plan reports. Resolve conflicts with the person and record their choices in `resolutions`. Run the preview again after an edit. Ask the person to approve this plan before passing its `confirm` value to `openguildkit onboarding --apply PLAN --json`. The approval is for these configuration files, separate from deciding a work task.

Run `openguildkit onboarding --connect --json` to install the skill and the applicable host settings. Read the controls and any missing settings back to the person. Run `openguildkit onboarding --verify --json` and show the project check result. If it fails, explain the reported cause and continue from that step after correcting it. The draft records the progress even if the session ends.

## Reference check from the installed skill

When the person asks to verify the installed skill, use this reference and run `openguildkit onboarding --probe --json` in the current repository. If the skill was installed during the current session, the host may need a new session to discover it. The reference check records the installed skill and the project check result. Show the final phase, host and profile fingerprint. Offer to take the person's first request once the probe passes.

## Change the profile after setup

After setup, change the profile only with `openguildkit profile`: `adopt` or `decline` a pattern or regulation, `add` or `remove` a pack, role, tool, check, convention or board, `set` the host, guard, research policy, sector, `personal-data` or `people-decisions`. Each takes `--by INITIALS --reason WHY` with the name of the person who asked. What weakens a protection (declining a regulation, removing a regulation, security or AI pack or the security or legal board, setting personal data to no, lowering the guard, allowing public research, moving to a host that enforces less) is the person's decision: they run it at their terminal. Show the user what the command prints: the tasks the change touches and the norms that now concern the project.
