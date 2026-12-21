# Review OpenGuildKit changes

Report a finding with its severity, file and line, a reachable scenario and its consequence. Group repeated instances of the same defect. Leave formatting and generated output to CI unless the diff weakens a check or breaks its inputs.

- Prioritize a change that lets an agent approve its own work, write beyond an approved scope, or present a claim as observed evidence. Follow the actual CLI, web or host entry point through to the decision.
- Check stored profiles, tasks and decisions from older versions. Look for data loss on retry, concurrent edits or partial writes.
- On changed process and file handling, check Windows paths and encodings and the Python 3.11 floor. On installation changes, check the installed wheel as well as a source checkout.
- Review changes to CI, hook commands, permissions, fixtures and assertions as carefully as product code. Identify any case a weakened check would now let through.
- Keep optional style comments to five at most. A human maintainer reviews the PR and `contribution-checks` remains the required CI status.
