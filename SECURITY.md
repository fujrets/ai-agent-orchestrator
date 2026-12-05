# Security policy

## Reporting a vulnerability

Use [GitHub private vulnerability reporting](https://github.com/fujrets/ai-agent-orchestrator/security/advisories/new). Include the affected revision, impact, and a minimal description using synthetic data. Keep credentials, vault contents, and local machine details out of the report. Security fixes target the default branch.

## Trust boundary

The CLI reads explicitly selected local JSON files and writes to explicitly selected paths. Use trusted input files and a directory that you control. The bundled adapter uses the standard library and makes no external requests. It evaluates supplied release facts and performs no shell execution.

Reports can contain titles, draft text, and review details. Treat output as project data, especially if you copy it to a synced Obsidian vault. Markdown uses literal text for task content. The export validates the report structure and the SHA-256 received from the operator. The digest confirms the identity of the reviewed bytes. Use a report from a run you trust for provenance.

CI runs without API keys. The workflow scans source and Git history on pushes and pull requests with read-only repository permissions.
