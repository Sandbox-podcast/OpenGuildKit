# Release communication

Use this reference when the person asks for release notes, a handoff, or an announcement draft. Confirm the audience and the delivery state before describing the change.

- Say what the recipient can do now, who is affected and what to do next, if anything. For an internal handoff, include a pointer to the recorded evidence and unresolved work.
- Separate a planned change, a verified build and a published release. Keep rollout dates and impact numbers out unless their source confirms them. Explain remaining limits if they affect the reader.
- Remove credentials, customer details and internal paths from external drafts. Return the draft for review. Approval to prepare it is not approval to send or publish it.

For a closed task, `openguildkit task show TASK --closing` can show what remains unresolved. It does not show that the change reached users. If release state is missing, leave it unknown and name the public or project evidence needed.

Example: If ticket status was verified in a test deployment but production rollout is pending, write an internal handoff. Do not announce that the feature is already available.
