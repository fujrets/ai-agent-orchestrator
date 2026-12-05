# AI Agent Orchestrator

[日本語](README.ja.md) · [Grok integration roadmap](docs/grok-roadmap.md)

AI Agent Orchestrator is a local-first workflow engine for delegating stages of software development. It chooses a route across provider and model profiles, records what each stage used, and lets a person decide what becomes reusable project knowledge.

The first workflow turns verified release facts into a reviewed Markdown note. It exercises the same routing, handoff, and approval rules with deterministic local adapters, so you can inspect both successful and blocked runs without an account, API key, or network connection.

## Problem

When several agents share a project, the developer often has to choose the model, relay the relevant context, check the result, and keep track of consumption. Provider-specific conversation logs make that work harder to reuse. This project makes the rules for delegation and the artifacts passed between stages part of the workflow.

## Features

- Select the lowest-credit **complete route** that satisfies the requested locale, capability tier, and budget. Each route uses distinct provider IDs for drafting and review.
- Replan once if an adapter confirms unavailability. Failed attempts consume credits, and the remaining stages still need to fit within the budget.
- Record the stage, provider ID, model ID, charge, and outcome of each attempt in a local JSON report.
- Check the draft against the supplied facts and plan, then preview the Markdown note and approve its exact source report by SHA-256.
- Run English and Japanese examples with the Python standard library.

## Architecture

```mermaid
flowchart LR
    T["Task JSON and policy"] --> O["Orchestrator and route selection"]
    O --> P["Plan the order of facts"]
    P --> D["Draft from the selected facts"]
    D --> R["Review through a different provider ID"]
    R --> V["Verify facts and plan order"]
    V --> J["Local run report"]
    J --> H["Preview and approve report SHA-256"]
    H --> M["New Markdown note"]
    M -. "Copy or export to a vault" .-> B["Obsidian"]
```

The planner returns fact indexes. The drafter receives those indexes and the task. The reviewer receives the draft and the original facts. The orchestrator checks the review result and compares the draft with the accepted plan. A blocked run keeps its report and cannot be exported as a note. Markdown export writes a new file at an explicit path.

## Providers

| Provider or integration | Status |
| --- | --- |
| Offline fixture profiles | Available. The sample profiles share a deterministic Python adapter and simulate provider separation through distinct IDs. |
| Grok API / Grok Build / Grok Bot | Planned. See the [Grok integration roadmap](docs/grok-roadmap.md). |
| Codex, Claude Code, and Google Antigravity | Candidate adapters. The separate Mac prototype uses T3 Code for these integrations. |

## Getting started

Use Python 3.11 or later on macOS or Linux. Run the commands from the repository root. The output directory must exist and support hard links.

```sh
mkdir -p out
python3 -m orchestrator run --task examples/release-note.json --config examples/policy.json --out out/report.json
python3 -m orchestrator preview-note --report out/report.json
```

The run prints `verified (checks-passed) · 5/12 credits`. The preview includes the draft and the report's SHA-256. After reading the preview, substitute the displayed digest below.

```sh
python3 -m orchestrator export-note --report out/report.json --approve-sha256 <reviewed-sha256> --out out/release-note.md
```

Replace the entire placeholder, including the angle brackets. Copy the resulting note into Obsidian, or choose a new Markdown path inside an existing vault you control. Use a fresh path for each report and note.

## Example use cases

- **Review a Japanese release note.** Run with `examples/release-note.ja.json` for a Japanese note and a route that requires the `careful` tier.
- **Inspect a failover.** Add `--simulate-unavailable local-review` and use a fresh output path. The report records the unavailable attempt, a new reviewer, and 8 credits consumed.
- **Check a tighter usage budget.** Run with `ORCHESTRATOR_MAX_CREDITS=4` before the command and use a fresh output path. The run records `blocked` and exits with code 2 without calling an adapter. Credits are local planning units. The environment variable can only lower the configured limit.

## Implementation status

| Stage | Scope |
| --- | --- |
| Implemented here | Release-note workflow, route selection, budget checks, one failover, JSON reports, and approval-bound Markdown export. |
| Separate prototype | Muse task intake, T3 Code orchestration, and reviewed knowledge capture on macOS informed this design. |
| In design | Live Grok adapter, model evaluation, and a portable handoff contract for coding and research workflows. |
| Planned | Grok Build for coding and second opinions, read-only research via Grok API, Grok Bot experiments, and authenticated mobile intake. |

## Grok integration and future development

Start with a JSON contract for source-backed technical research and second opinions through the Grok API. Add Grok Build as an ACP adapter for coding tasks in isolated worktrees with test results and review required before promotion. Explore Grok Bot as a human-supervised mobile entry point. The [roadmap](docs/grok-roadmap.md) defines the evaluation cases and criteria for each phase.

## Contributing

Run `python3 -m unittest discover -s tests -v`. See [CONTRIBUTING.md](CONTRIBUTING.md) for adapter and fixture guidelines and [SECURITY.md](SECURITY.md) for the trust boundary and reporting channel.

## License

[MIT](LICENSE)
