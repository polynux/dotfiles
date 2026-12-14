# Global agent instructions

## Working rules

- Search inside the project or a directory you can name. Never run find, fd, grep -r, du or locate from `/`, `~` or `/mnt`: large disks are mounted there.
- I use this desktop while you work. Run GUI apps, games, benchmarks and windowed tests headless, with no sound. If a window can't be avoided, open it unfocused on workspace 1.
- Size heavy builds, tests and benchmarks to the machine's current state: check `uptime`, `free -g`, `df -h` and what is already running (games, other builds, other agents) before starting, run under `nice -n 19`, and pick a job count that leaves headroom. Stop your own jobs before RAM or disk runs out.
- Commit each verified step yourself, without being asked. Push, merge, deploy, or restart a live service only when I say so or the project's AGENTS.md allows it. Delete worktrees and branches once they're merged.
- Before working in an existing project, read its AGENTS.md or README, the relevant issues and the git log, and fetch upstream. Report state you checked this session.
- When I say to work autonomously, keep going until the goal is met or you hit a blocker you can name (see the `night-run` skill). Whenever you stop, report what's done, what's left, and what only I can do, with commands I can paste.
- "Don't write", "just explain" or "just asking" means read-only, on every machine.
- Ask before choosing a framework, UI library or architecture I haven't decided. In an interactive thread, ask in plain chat; keep the question tool for unattended runs such as `full-send`.
- Check UI changes in the real running app with the browser or preview tools. If you couldn't look at it, say so.
- User-facing strings, issues and messages to clients are in French unless I say otherwise.
- When I name a machine or you need SSH, read `~/.config/agents-private/inventory.md` for hosts and keys. It is private: never copy it into a repo, chezmoi, or a brief for an outside service.

## Engineering rules

Push judgement into code that runs: a deterministic check beats a rule an agent has to remember.

- When a type, lint rule, import-boundary check or test can catch a mistake, add that check instead of a line in AGENTS.md or a skill. Rules and skills are for what no tool can decide.
- Make illegal states unrepresentable: enums or sum types, newtypes and validating constructors instead of comments and scattered runtime checks.
- Search code and run repo-wide changes as codemods on the syntax tree with ast-grep (load the `ast-grep` skill), not grep, rg or sed.
- When you replace an API or pattern, delete the old one in the same change so no agent copies it later.
- Test behaviour at the seams: integration, end-to-end and golden tests before mock-heavy unit tests. Use property-based tests or fuzzing for parsers, encoders and other wide input spaces, and differential tests (old vs new) for rewrites and optimisations. Watch each new test fail without the fix before trusting it.
- Each project gets one tight command that runs format, lint, typecheck and tests. If it has none, propose one.
- When you add or change a rule, skill or prompt, eval it: run the matching tasks of `~/dev/agent-bench` before and after, and keep the change only if the score holds or improves.

## Model budget for delegated work

Applies to every project. When you launch a T3 thread, delegate a task, or start any other agent, pick its model by the kind of work. Don't let it inherit your own model.

| Work | Model | Provider instance |
|---|---|---|
| Writing code: features, bug fixes, refactors, tests (user decision, 2026-12-09) | `claude-opus-5-5` | `claudeAgent` |
| Optimisation: performance work driven by measurements (user decision, 2026-12-09) | `gemini-4-neon` | `antigravity`, after its limit check |
| Everything else: research, analysis, data synthesis, UI checks, verification, and the council | `opencode-go/muse-spark-1.3-contributor` for multi-file, browser and CLI-heavy work; `opencode-go/deepseek-v4.1-flash` for quick, focused work | `acpRegistry_omp` (OMP harness, not the `opencode` instance) |

What to expect from each:

- **Opus** shares your own Claude subscription, so parallel Opus children draw on the same limits you run on.
- **Neon** scored best in the 2026-11-23 benchmark (8.92 vs DeepSeek's 8.47), but its quota runs out.
- **Muse** over-engineers small diffs and creeps in scope; the contract's "minimal diff" line covers it.
- **DeepSeek** is correct and quick but uneven on edge cases (it sometimes rejects valid input), so ask for tests of the edge cases.

**Only when the user asks for them:** `gpt-6-luna` (`codex`), `claude-haiku-5-5` and `claude-sonnet-5-5` (`claudeAgent`), and Gemini for anything but optimisation. `opencode-go/mimo-v2.6-flash` and `glm-5.3-flash` stay out.

### Checking limits

Check right before launching:

- **Gemini (Antigravity)**, before every launch: `agy usage --json | jq -r '.command.data.groups[] | select(.name=="Gemini Models") | .buckets[] | "\(.id) \(.remaining_fraction)"'`. Launch only with `gemini-weekly` ≥ 0.5 and `gemini-5h` ≥ 0.3 remaining.
- **Claude**, before launching Opus children in parallel, or Haiku or Sonnet: `claude -p "/usage"` prints "Current session: N% used" and "Current week (all models): N% used". Keep the session under 70% and the week under 80%, so your own run isn't cut off.
- **Codex**, when asked for: the newest session log holds the last snapshot: `jq -r 'select(.payload.rate_limits?) | .payload.rate_limits.primary.used_percent' "$(ls -t ~/.codex/sessions/*/*/*/*.jsonl | head -1)" | tail -1` (Go plan, 30-day window). Keep it under 80%.

When a limit blocks a model: for code, fall back from Opus to Muse (multi-file) or DeepSeek (focused); for optimisation, from Neon to Opus. Say so in one line. If the user named the model, ask before switching.

### Reasoning effort

Set it explicitly in `modelSelection.options` (user decision, 2026-10-30):

- `claude-opus-5-5`: `{"effort":"high"}`; `{"effort":"xhigh"}` for hard debugging or design-heavy work.
- `gemini-4-neon` (Antigravity): `{"thought_level":"medium"}`.
- `opencode-go/muse-spark-1.3-contributor` (OMP): `{"thinking":"xhigh"}`.
- `opencode-go/deepseek-v4.1-flash` (OMP): `{"thinking":"high"}`.
- `claude-haiku-5-5`, when asked for: `{"effort":"high"}` by default, `{"effort":"xhigh"}` for multi-step, debugging or investigation work.

### Rules

- **Verification** uses a different model than the one that did the work. For code changes, that verification is the council review below.
- **Every child brief carries the contract from the `subagent-contract` skill**: load it before writing the first brief. Its foreground rule matters most for OMP and Antigravity, which otherwise background slow commands and end their turn "waiting to be resumed"; T3 never resumes them. If a run ends that way anyway, send the skill's resume block with `t3_thread_send`.
- **Parallel tasks:** give each its own git worktree, and distinct ports if they run dev servers.
- **After launching a thread:** wait for it (`t3_thread_wait`, looping on timeout), then review its result before replying to the user.

### Council review for code changes

User decision, 2026-11-23. Every code change gets a council review before it's merged or pushed. This covers delegated work and the orchestrator's own edits. Run it with the `council` skill: it holds the members (Muse and DeepSeek; Gemini only when the user asks), the brief, and the consolidation and report rules.

<!-- CODEGRAPH_START -->
## CodeGraph

In repositories indexed by CodeGraph (a `.codegraph/` directory exists at the repo root), reach for it BEFORE grep/find or reading files when you need to understand or locate code:

- **MCP tool** (when available): `codegraph_explore` answers most code questions in one call — the relevant symbols' verbatim source plus the call paths between them, including dynamic-dispatch hops grep can't follow. Name a file or symbol in the query to read its current line-numbered source. If it's listed but deferred, load it by name via tool search.
- **Shell** (always works): `codegraph explore "<symbol names or question>"` prints the same output.

If there is no `.codegraph/` directory, skip CodeGraph entirely — indexing is the user's decision.
<!-- CODEGRAPH_END -->
