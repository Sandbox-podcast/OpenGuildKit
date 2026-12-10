"""The output budget of the CLI and what departs from it: the commands no example runs and the higher ceilings,
each with its reason. tests/test_command_output_budget.py measures each example against them (issue #362)."""

DEFAULT_BUDGET = 10_000  # bytes

# What no example runs, with the reason.
NOT_RUN = {
    "docs share verify": "It asks the Documentalist password at a terminal and opens a session on a portal; "
                         "tests/test_portal_verification.py serves a stand-in portal and drives it.",
    "ui": "It serves the web interface until it is stopped, so a test cannot wait for its output; it prints a short "
          "banner with the address and the key of the run, and tests/test_webui.py starts the server and drives it.",
}

# What prints more than DEFAULT_BUDGET today: the command as an example writes it, the ceiling and the reason. The
# ceiling is the size measured on 25 November 2026 plus 10 %, rounded up to the next 1 000 bytes. A command that grows
# past its ceiling fails; raise the ceiling in the pull request that makes it grow, with the reason.
EXCEPTIONS = {
    "catalog": (12_000, ("One line per pack, board and sector (168 on 27 November 2026), the titles in one column "
                         "that starts after the longest identifier; it grows with each entry added, `catalog --json` "
                         "prints all.")),
    "catalog --json": (763_000, "The whole bundled catalog for a program to read; `catalog` lists it in 7 KB."),
    "references --json": (485_000, "Every reference of the library with its sources; `references` lists the families "
                                   "in 1 KB, and a search or `--id` prints a few."),
    "patterns --json": (110_000, "Every pattern with its rule packs; `patterns` lists them in 11 KB."),
    "patterns": (12_000, "One line per pattern of the bundled catalog, grouped by kind, so that a person can choose; "
                         "`patterns --id ID` prints one."),
    "brains --json": (192_000, "Every brain with its lenses and knowledge; `brains` lists them in 2 KB."),
    "brains --id security": (20_000, "One brain in full, which is what the option asks for: its lenses with their "
                                     "checks, and the knowledge attached."),
    "host scan --json": (46_000, "The whole inventory and every finding of a repository with 12 agent tools, 30 MCP servers "
                                 "and 107 findings, for a program to read; `host scan` prints 3 KB of it. It grows with "
                                 "the findings, up to 25 of a code for each file, and one per server without "
                                 "instructions (#590)."),
    "init --questions": (66_000, "The whole questionnaire as JSON, each choice with its label and help, for an agent "
                                 "that answers for a person."),
    "tools list": (13_000, "One line per tool of the registry (161 on 25 November 2026), so it grows with each tool "
                           "added; `--category` and `--brain` narrow it."),
    "tools list --json": (309_000, "The whole tool registry for a program to read."),
    "completion bash": (12_000, "Shell code, not prose: a row per command, 10.3 KB on 9 December 2026."),
    "completion zsh": (12_000, "As `completion bash`."),
    "features list --json": (20_000, "Each feature with its options and their servers, for a program to read; "
                                     "`features list` prints 5 KB."),
    "storybook extract --src $root/src --json": (12_000, "The whole inventory of the sources it scanned, every token and "
                                                         "component with its origin, for a program to read; it grows "
                                                         "with the project."),
    "task brief request-status --scope": (23_000, "The whole project scope as JSON with every rule text, which the "
                                                  "consultation names instead of printing; asked for on purpose."),
    "task challenge request-status": (16_000, "The decision brief the person reads before approving: every board's "
                                              "verdict and evidence, and the objections between boards."),
    "task checks request-status --json": (13_000, "Every check of the task with its status and evidence, for a program "
                                                  "to read; `task checks` prints 5 KB."),
    "task show request-status --json": (167_000, ("The whole task record as JSON, which `task show --full` prints too; "
                                                  "`task show` prints a screen of it in 1 KB.")),
    "task show request-status --full": (167_000, "The whole task record as JSON, consultation scope included; `task show "
                                                 "--closing` prints the open points in 250 bytes, `task brief` the "
                                                 "consultation in 5 KB."),
}
