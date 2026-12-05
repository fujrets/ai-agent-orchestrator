# Grok integration roadmap

The offline workflow is the baseline for testing provider selection, stage handoffs, and approval. The milestones below describe proposed integrations.

| Milestone | Design | Acceptance criteria |
| --- | --- | --- |
| 1. Grok API research and second opinions | Use the Responses API with Web Search or X Search for opt-in research. Return short findings with cited URLs, retrieval times, and uncertainty. For code second opinions, send an explicitly selected diff and acceptance criteria through a separate review request. | Validate the response schema and citation annotations with fixtures. Run opt-in live smoke tests on public material. Check claims against primary sources and record provider-reported usage when available. |
| 2. Grok Build coding adapter | Use ACP for structured session events. Evaluate headless JSON output for short read-only reviews. Run approved write tasks in disposable worktrees and pass the minimal task brief, diff, and test summary to an independent reviewer. | Cancellation and timeouts produce a trace and preserve the main branch. A reviewer and local checks must pass before a person can approve promotion of a diff. |
| 3. Dynamic routing and evaluation | Add provider availability, task capability, language, estimated cost, and observed reliability as routing inputs. Retain the attempt record for replay with different policies. | Compare the same English and Japanese tasks using pinned model IDs and documented settings. Record successful completions, review agreement, retries, latency, and reported usage or cost. Mark missing measurements explicitly. |
| 4. Grok Bot and mobile intake | Evaluate Grok Bot as a human-supervised entry point for bounded research briefs. Prototype a separate authenticated queue that can accept structured mobile requests and relay status. Verify a supported integration surface before automating any Bot handoff. | Demonstrate duplicate-safe submissions, cancellation, redacted status messages, and explicit approval for actions that write, publish, or spend. |
| 5. Reusable project knowledge | Export selected citations, decisions, and verified task results as Markdown. Import context through an explicit project-scoped selection. | Verify that earlier decisions can be found and reused in both languages. Keep each approved note tied to its source or run ID. |

## Implementation constraints

- Evaluate API features against the model and endpoint selected for the adapter. Use an explicit opt-in for external requests and configure retention and authorization for each deployment. Evaluate `store: false` for stateless Responses API calls.
- Treat web pages, X posts, and model output as data. The research adapter cannot grant shell or file access. Store citations separately from prompts and check key claims against authoritative sources before using them in implementation.
- Use local credits as a preflight control. A live adapter needs its own rate limits, timeouts, tool limits, and spending controls. Record token and tool usage independently. X Search usage can include post and profile counts.
- Use a separate review adapter where available. Local tests and human review remain required for promotion. Provider diversity is a routing property and reviewer agreement is an evaluation metric.
- Keep remote access outside the offline engine. A dedicated intake service needs scoped authentication, replay protection, and a trusted worker that owns the worktree and approval state.

## Official references

- [Grok for Builders](https://grok.com/builders)
- [Responses API](https://docs.grok.com/developers/rest-api-reference/inference/responses)
- [Web Search](https://docs.grok.com/developers/tools/web-search) and [X Search](https://docs.grok.com/developers/tools/x-search)
- [Grok Build headless scripting and ACP](https://docs.grok.com/build/cli/headless-scripting)
- [Introducing Grok Bot](https://x.ai/news/introducing-grok-bot)
- [API pricing and tool usage](https://docs.grok.com/developers/pricing)
