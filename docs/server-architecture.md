# Proposed coordination and execution servers

For: maintainers designing optional self-hosted services.

[Issue #802](https://github.com/Sandbox-podcast/OpenGuildKit/issues/802) proposes optional self-hosted coordination. [Issue #804](https://github.com/Sandbox-podcast/OpenGuildKit/issues/804) proposes an optional executor for approved repository work. Treat these as separate installations and grants. An organization can coordinate shared work while all development runs in local clones. A project can also continue using the local CLI and UI independently.

### Coordination and migration

The first server deployment should prove the shared data model on one machine with persistent storage, HTTPS and a documented restore. Keep the current local UI session separate from organization login. Use a versioned API and define access checks for requests, notifications, searches and exports. The server hosts the reservation and authorization contracts described in [existing project workflows](existing-harness.md). This proposal describes their deployment and synchronization. A local clone retains the source checkout, conversations and private evidence unless the person explicitly selects material for sharing.

Include the organization and project in every shared record and apply permission checks before returning rows or aggregates. Use a durable request ID for retried writes and an authoritative transaction for shared reservations. Stream committed events with a resumable cursor. A client recognizes duplicate events and labels its last observed state during an outage. A protected action whose authorization needs refreshing waits for the server.

Start with a Compose deployment and disposable fixtures, then verify restart, compatible client versions, migration and restoration. Before adding replicas, test simultaneous reservations across two instances using the same store. An integration delivers a signed event with a stable delivery ID, which should result in one traceable update even when the delivery is repeated.

### Approved development on a worker

A worker receives a pinned repository revision, a task from an approved plan, its allowed paths and checks, an expiry and a budget. A launch preview names the destination for code and model requests and gives a person a chance to withhold the run. A recurring schedule authorizes evaluation of readiness at a time. Dispatch still requires current approval, current eligibility and an available compatible worker.

Use a separate workspace for each run. Constrain credentials, resource limits and destinations to that grant. Require a live reservation and permission check before externally visible changes. Keep completion evidence and a human review request distinct. If a launch or publication response is lost, reconcile the recorded request and existing output before retrying. An expired worker cannot update the shared task. Its preserved work can be inspected before any authorized recovery.

The first worker trial uses a synthetic documentation task in a disposable repository. Require a separate human confirmation before publication. Test durable acceptance before the originating client disconnects, one dispatch after a duplicate request, dependency handling, and waiting for a required human review while independent work proceeds. Include restart, cancellation acknowledgement, a denied model destination, and recovery after an acknowledged commit or PR. Record which host features and artifacts were observed and which conditions remain unverified.
