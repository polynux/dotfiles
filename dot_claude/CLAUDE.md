# Global agent instructions

For code search and refactors, use ast-grep (load the `ast-grep` skill) instead of grep/rg/sed.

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

## Model budget for delegated work

Applies to every project. When you launch a T3 thread, delegate a task, or start any other agent that does execution work (planning, coding, refactors, UI checks, verification), pick its model from the list below. Don't let it inherit your own model.

**Default models.** Prefer them in this order.

| Model | Provider instance | Use for |
|---|---|---|
| `opencode-go/deepseek-v4.1-flash` (DeepSeek V4.1 Flash 1017) | `acpRegistry_omp` (OMP harness) | Correct and quick. Small-to-medium coding tasks. Weak spot: strict or uneven edge-case handling (it sometimes rejects valid input), so ask for tests of the edge cases. |
| `opencode-go/muse-spark-1.3-contributor` | `acpRegistry_omp` (OMP harness) | Autonomous multi-file work, browser and UI work, CLI-heavy agent work. Weak spots: over-engineers small diffs and creeps in scope; the contract's "minimal diff" line covers it. |

Run the two opencode-go models through the OMP harness (`acpRegistry_omp`), not the `opencode` provider instance (user decision, 2026-11-23).

**Gated on quota** (user decision, 2026-12-08): `gemini-4-neon` (`antigravity`), options `{"thought_level":"medium"}`. Best quality in the 2026-11-23 benchmark (8.92 vs DeepSeek's 8.47), but its quota runs out. Use it only when the user asks for it, or when the check below shows headroom right before launching. Otherwise pick a default model.

**Only when the user asks for them** (user decision, 2026-11-25): `gpt-6-luna` (`codex`) and `claude-haiku-5-5` (`claudeAgent`). Never pick them on your own, even when their accounts have headroom.

### Checking limits

Needed for Gemini before every launch, and for Codex or Haiku when the user asked for them. Check right before launching:

- **Gemini (Antigravity):** `agy usage --json | jq -r '.command.data.groups[] | select(.name=="Gemini Models") | .buckets[] | "\(.id) \(.remaining_fraction)"'`. Use Gemini only with `gemini-weekly` ≥ 0.5 and `gemini-5h` ≥ 0.3 remaining.

- **Claude:** `claude -p "/usage"` prints "Current session: N% used" and "Current week (all models): N% used". Keep Haiku under 70% session and 80% week, since it shares your own subscription.
- **Codex:** the newest session log holds the last snapshot: `jq -r 'select(.payload.rate_limits?) | .payload.rate_limits.primary.used_percent' "$(ls -t ~/.codex/sessions/*/*/*/*.jsonl | head -1)" | tail -1` (Go plan, 30-day window). Keep it under 80%.

If a limit blocks the model the user asked for, say so in one line and ask before switching.

### Reasoning effort

Set it explicitly in `modelSelection.options` (user decision, 2026-10-30):

- `gemini-4-neon` (Antigravity), when its gate passes: `{"thought_level":"medium"}`.
- `opencode-go/muse-spark-1.3-contributor` (OMP): `{"thinking":"xhigh"}`.
- `opencode-go/deepseek-v4.1-flash` (OMP): `{"thinking":"high"}`.
- `claude-haiku-5-5`, when asked for: `{"effort":"high"}` by default, `{"effort":"xhigh"}` for multi-step, debugging or investigation work.

### Rules

- **Verification** uses a different model than the one that did the work. For code changes, that verification is the council review below.
- **Use only the two default models**, plus Gemini when its quota gate passes, unless the user names another one. In particular `opencode-go/mimo-v2.6-flash` (user decision, 2026-10-15) and `glm-5.3-flash` (slowest in the benchmark, and it stalled on opencode-go) stay out.
- **Larger Claude models (Opus, Sonnet, …)** are for the orchestrator's own review and judgement, not for execution threads, unless the user says otherwise.
- **Every child brief carries the contract from the `subagent-contract` skill**: load it before writing the first brief. Its foreground rule matters most for OMP and Antigravity, which otherwise background slow commands and end their turn "waiting to be resumed"; T3 never resumes them. If a run ends that way anyway, send the skill's resume block with `t3_thread_send`.
- **If a provider's limits run out mid-task:** move to the next default model in the order above, and tell the user.
- **Parallel tasks:** give each its own git worktree, and distinct ports if they run dev servers.
- **After launching a thread:** wait for it (`t3_thread_wait`, looping on timeout), then review its result before replying to the user.

### Council review for code changes

User decision, 2026-11-23. Every code change gets a council review before it's merged or pushed. This covers delegated work and the orchestrator's own edits. Run it with the `council` skill: it holds the members (Muse and DeepSeek, plus Gemini when its quota gate passes), the brief, and the consolidation and report rules.
