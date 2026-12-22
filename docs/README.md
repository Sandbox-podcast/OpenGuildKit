# Documentation

For: anyone who looks for a page of this folder: it lists each page under the reader it is written for.
The first line after the title of every page names its reader.

## Administrator

- [Administration guide](admin-guide.md): install, set up, roll out, upgrade, incident.
- [Build and deploy a project harness](onboarding.md): set up or resume the same project in an agent or the web.
- [Setup replay results](onboarding-replay-results.md): what the setup scenarios do on the current version, with versions, times and what cannot be replayed.
- [Setup and first-use review](onboarding-first-use-review.md): baseline and scenarios for improving the setup journey.
- [Install a GitHub release](install.md) and its upgrade procedure.
- [Take only the parts you need](existing-harness.md): what each part needs and writes, and what it leaves of the harness your agents already have.
- [Project profile reference](profile-reference.md) and its [JSON Schema](project.schema.json).
- [Exit codes](exit-codes.md) of the commands, for a CI job or a script.
- [Troubleshooting](troubleshooting.md): the refusals most often met, with the next command.
- [Host coverage](host-coverage.md): what each host and surface enforces.
- [OpenGuildKit in Sillage](sillage.md): set up a project in the Sillage workspace, what holds there and what is not established.
- [Managed settings](managed-settings.md): the file an MDM deploys for each host, and the workstation policy.
- [Audit log](audit-log.md): one chained event per line, to verify and export to a SIEM.
- [Support and deprecation policy](support.md).
- [Tools and MCP servers](tools.md), [MCP server instructions](mcp-instructions.md), [stack patterns and work methods](patterns.md) and [project documentation and sharing](documentation.md).
- [Personal data the tool records](personal-data.md).

## Security reviewer

- [Threat model](threat-model.md), [host coverage](host-coverage.md) and [architecture](architecture.md).
- [Scan what an agent reads](host-scan.md) and [SARIF output](sarif.md).
- [Personal data the tool records](personal-data.md) and [support policy](support.md).
- [Controls and frameworks](compliance.md) and the `evidence export` dossier for an auditor.

## Developer and agent

- [Task workflow](workflow.md): the path of a change, from the request to the closing.
- [Professional brains](brains.md), [business deliverables](deliverables.md), [dependency alerts](alerts.md), [market dossiers](market.md) and [Storybook](storybook.md).
- [Glossary](glossary.md), in English and French.
- [Command reference](cli.md): every command and option with its help, written from the parser.
- [Error codes](errors.md): each coded error, the function that raises it and the tests that cite it.
- [Exit codes](exit-codes.md) and [troubleshooting](troubleshooting.md).

## Contributor

- [Your first contribution](first-contribution.md), [catalog format](catalog-format.md) and [reference library](references.md).
- [Try the demo](try-the-demo.md): install a portal with a task in every state on your machine, and see how the tool answers and how the guard reacts to your agent.
- [Architecture](architecture.md), [testing](testing.md), [catalog coverage](coverage.md) and [roadmap](roadmap.md).
- [Proposed coordination and execution servers](server-architecture.md).
- [Proposed evidence for verification and delivery](delivery-evidence.md).
- [Local diagnostics review](local-diagnostics-review.md): Windows setup checks, benchmark results and limits.
- [Harness tool inventory](harness-tool-inventory.md) for comparing the CLI, MCP server and native host tools.
- [Task contract design](harness-task-contract.md) for the next task workflow.
- [Contextual recommendations](contextual-recommendations.md): the settings the web interface proposes during use, from a project signal, with deferral and durable dismissal.
- [Installation parameters audit](installation-parameters.md) and its [parameter matrix](installation-parameters-matrix.md) for the defaults, levels and moments of every setup parameter, the decision on where they live, and the backlog of the setup lots.
- [Finding and changing a setting after setup](settings-access.md) for the inventory of the commands and screens that change a setting, the Réglages list of Blueprint, its states and wireframes, and the gaps.

## Other pages

- [Package description](package-description.md), the page the package index shows.
- [Partager un livrable avec des droits limités dans Documentalist](documentalist-sharing-scope.md), a scoping proposal in French.
