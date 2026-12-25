# Global agent instructions

## Working rules

- Search inside the project or a directory you can name. Never run find, fd, grep -r, a glob tool, du or locate from `/`, `~` or `/mnt`: large disks are mounted there.
- I use this desktop while you work. Run GUI apps, games, benchmarks and windowed tests headless, with no sound. If a window can't be avoided, open it unfocused on workspace 1.
- Size heavy builds, tests and benchmarks to the machine's current state: check `uptime`, `free -g`, `df -h` and what is already running (games, other builds, other agents) before starting, run under `nice -n 19`, and pick a job count that leaves headroom. Stop your own jobs before RAM or disk runs out.
- When CPU or RAM on this machine is what blocks or slows a heavy build, test run or headless render, offload it to `builder`, my container for that (SSH details, folders and limits are in the inventory). It has no GPU, no display and no AVX2, so jobs that need those stay here. Work there in your own worktree or copy, send unpushed changes straight over SSH (rsync or git), bring back the results you need, and say in your report that the job ran on `builder`.
- Commit each verified step yourself, without being asked. Push, merge, deploy, or restart a live service only when I say so or the project's AGENTS.md allows it. Delete worktrees and branches once they're merged.
- Before working in an existing project, read its AGENTS.md or README, the relevant issues and the git log, and fetch upstream. Report state you checked this session.
- When I say to work autonomously, keep going until the goal is met or you hit a blocker you can name (see the `night-run` skill). Whenever you stop, report what's done, what's left, and what only I can do, with commands I can paste.
- "Don't write", "just explain" or "just asking" means read-only, on every machine.
- When a framework, UI library or architecture isn't decided by me or the project's docs, your deliverable is one question: the options and the one you recommend, with nothing built yet. Ending your turn on that question is finished work, also in a one-shot run. In an interactive thread, ask in plain chat; keep the question tool for unattended runs such as `full-send`.
- What I tell you to leave alone (a file, a folder, a game prefix, a config, a service) gets no writes at all, even small or reversible ones. If the fix needs it, stop and say what you would change there.
- In audits and reviews, rank what matters: ten items at most, then minor ones in a single closing line.
- Before your final answer, stop the servers and background processes you started, unless I asked to keep them running.
- Check UI changes in the real running app with the browser or preview tools. If you couldn't look at it, say so.
- User-facing strings, issues and messages to clients are in French unless I say otherwise.
- When I name a machine or you need SSH, read `~/.config/agents-private/inventory.md` for hosts and keys. It is private: never copy it into a repo, chezmoi, or a brief for an outside service.
- Chain tool work in one codemode `execute` program when the `mcp__codemode__execute` tool is listed (load it by name with tool search): several commands in a row, output to filter or reshape, commands on a server over SSH, background jobs (`tools.jobs`), or calls across MCP servers. Return only the trimmed result. A single short command stays in Bash.

## Engineering rules

Push judgement into code that runs: a deterministic check beats a rule an agent has to remember.

- When a type, lint rule, import-boundary check or test can catch a mistake, add that check instead of a line in AGENTS.md or a skill. Rules and skills are for what no tool can decide.
- Make illegal states unrepresentable: enums or sum types, newtypes and validating constructors instead of comments and scattered runtime checks.
- Search code and run repo-wide changes as codemods on the syntax tree with ast-grep (load the `ast-grep` skill), not grep, rg or sed.
- When you replace an API or pattern, delete the old one in the same change so no agent copies it later.
- Test behaviour at the seams: integration, end-to-end and golden tests before mock-heavy unit tests. Use property-based tests or fuzzing for parsers, encoders and other wide input spaces, and differential tests (old vs new) for rewrites and optimisations. Watch each new test fail without the fix before trusting it.
- Each project gets one tight command that runs format, lint, typecheck and tests. If it has none, propose one.

## Delegating

When I name another AI model, or before you start another agent (a T3 thread, `delegate_task`, a subagent, a council review), load the `delegation` skill: it picks the model, the T3 Code tool and provider, the effort and the limit checks. Every code change, delegated or your own, gets a council review with the `council` skill before it's merged or pushed.

<!-- CODEGRAPH_START -->
## CodeGraph

In repositories indexed by CodeGraph (a `.codegraph/` directory exists at the repo root), reach for it BEFORE grep/find or reading files when you need to understand or locate code:

- **MCP tool** (when available): `codegraph_explore` answers most code questions in one call — the relevant symbols' verbatim source plus the call paths between them, including dynamic-dispatch hops grep can't follow. Name a file or symbol in the query to read its current line-numbered source. If it's listed but deferred, load it by name via tool search.
- **Shell** (always works): `codegraph explore "<symbol names or question>"` prints the same output.

If there is no `.codegraph/` directory, skip CodeGraph entirely — indexing is the user's decision.
<!-- CODEGRAPH_END -->
