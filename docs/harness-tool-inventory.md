# Harness tool inventory

For: maintainers choosing which project tools to expose to an agent.

The inventory for [issue #628](https://github.com/Sandbox-podcast/OpenGuildKit/issues/628) compares the project CLI, its local MCP server and the native tools a host may already authorize. The MCP column describes the current server in [project_mcp.py](../src/openguildkit/project_mcp.py). Native tools depend on the host's permissions and configuration.

| Use | CLI today | Project MCP today | Native host overlap | Proposed default |
| --- | --- | --- | --- | --- |
| Read project and active rules | `profile show`, `catalog` | `project_profile`, `project_rule` | Read repository and configuration files | Read the resolved policy through OpenGuildKit. Keep native search for surrounding source context. |
| Find a task | `task list --json` | `task_list` | Search task files | Keep list for discovery. Use the existing sanitized projection for an MCP client. |
| Resume a known task | `task show ID`, `task blockers ID --json`, `task handoff ID` | `task_status`, `task_next`, `task_blockers` | Read task files | Offer a filtered task view with status, next step and blockers. Keep handoff for authorized implementation context. |
| Read recorded check outcomes | `task show ID --full` | `task_check_results` | Read test and CI logs when authorized | Include the check IDs, statuses and revisions in the task view. Read full logs only when the host and project allow it. |
| Find or configure an external integration | `tools list`, `tools plan`, `tools apply`, `tools instructions` | Outside project MCP | The host can list configured tools | Keep OpenGuildKit's plan, instructions and application commands. The host lists its live capabilities and enforces host rules. |
| Run verification or record a decision | `task verify`, `task result`, `task decide` | Outside project MCP | Terminal and test runner | Keep task verification for results tied to the delivered revision. Use the native runner for development checks. Keep approvals at the person's terminal. |

## Candidate read surface

Start with one task ID and an explicit allowlist of requested sections covering status, next step, blockers and check outcomes. Reuse the current read projections and their redaction. Scope the server to the initialized project selected at startup. Reject unknown sections and keep omitted check counts. The existing MCP calls stay available during adoption. The CLI keeps its current task commands.

Use the current `needs_person` flag in the next-step section. A suggested command is information for the reader. A tool call cannot amend policy, clear a blocker or approve work. Keep host settings and external connections outside this read surface.

## Comparison

Replay the same `request-export` state with the same project profile and host permissions. For a known task, compare the current four MCP requests for status, next step, blockers and check results with one request for the same four sections. Record calls, bytes returned, duplicate project or task reads and whether the client identified the correct next step. Four requests versus one is the proposed call count. Reads, bytes and task results still need measurement. Use the evaluation protocol from issue #630 and reuse the per-task transcript accounting planned in issue #599 for calls and human interventions. Measure response bytes from the same MCP replay and record them as unavailable if the transcript omits response payloads.

Include an unknown task, an attempt to escape the selected project, an omitted failed check and a reviewed task waiting on the person. The existing project MCP tests cover the access boundary and approval handoff. Run them again for the candidate and check that its combined response exposes the same fields as the corresponding separate responses.
