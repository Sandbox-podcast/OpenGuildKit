# Harness tool inventory

For: maintainers choosing which project tools to expose to an agent.

The inventory for [issue #628](https://github.com/Sandbox-podcast/OpenGuildKit/issues/628) compares the project CLI, its local MCP server and the native tools a host may already authorize. The MCP column describes the current server in [project_mcp.py](../src/openguildkit/project_mcp.py). Native tools depend on the host's permissions and configuration.

| Use | CLI today | Project MCP today | Native host overlap | Proposed default |
| --- | --- | --- | --- | --- |
| Read project and active rules | `profile show`, `catalog` | `project_profile`, `project_rule` | Read repository and configuration files | Read the resolved policy through OpenGuildKit. Keep native search for surrounding source context. |
| Find a task | `task list --json` | `task_list` | Search task files | Keep list for discovery. Use the existing sanitized projection for an MCP client. |
| Resume a known task | `task show ID`, `task blockers ID --json`, `task handoff ID` | `task_status`, `task_next`, `task_blockers`, `task_context` | Read task files | Use `task_context` for a filtered view of status, next step, blockers and checks. Keep handoff for authorized implementation context. |
| Read recorded check outcomes | `task show ID --full` | `task_check_results`, `task_context` | Read test and CI logs when authorized | Include the check IDs, statuses and revisions in the task view. Read full logs only when the host and project allow it. |
| Find or configure an external integration | `tools list`, `tools plan`, `tools apply`, `tools instructions` | Outside project MCP | The host can list configured tools | Keep OpenGuildKit's plan, instructions and application commands. The host lists its live capabilities and enforces host rules. |
| Run verification or record a decision | `task verify`, `task result`, `task decide` | Outside project MCP | Terminal and test runner | Keep task verification for results tied to the delivered revision. Use the native runner for development checks. Keep approvals at the person's terminal. |

## Implemented read surface

The `task_context` tool takes one task ID and an explicit allowlist of requested sections: status, next step, blockers and check outcomes. It reuses the current read projections and their redaction. The server stays scoped to the initialized project selected at startup. It rejects unknown sections, duplicate sections, malformed IDs and empty requests, and preserves omitted check counts. Existing MCP calls remain available; the CLI keeps its current task commands.

Use the current `needs_person` flag in the next-step section. A suggested command is information for the reader. A tool call cannot amend policy, clear a blocker or approve work. Keep host settings and external connections outside this read surface.

## Comparison

`tests/test_project_mcp.py` replays one approved task and profile through four MCP calls and then through `task_context` with the same four sections. It checks equivalent section results, four task reads versus one, and captures response bytes for both paths. The combined path reduces the request count from four to one; byte totals vary with the returned section content and are not a performance target. Use the evaluation protocol from issue #630 for a client-level replay, and the per-task transcript accounting planned in issue #599 for calls and human interventions. Record response bytes as unavailable if a client transcript omits response payloads.

The project MCP tests include an unknown task, an attempt to escape the selected project, an omitted failed check and a reviewed task waiting on the person. They cover the access boundary and approval handoff, and verify that the combined response exposes the same fields as the corresponding separate responses.
