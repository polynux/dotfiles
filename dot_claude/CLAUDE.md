# Global agent instructions

For code search and refactors, use ast-grep (load the `ast-grep` skill) instead of grep/rg/sed.

## Model budget for delegated work

Applies to every project. When you launch a T3 thread, delegate a task, or start any other agent that does execution work (planning, coding, refactors, UI checks, verification), pick its model from the list below. Don't let it inherit your own model.

**Default models.** Prefer them in this order.

| Model | Provider instance | Use for |
|---|---|---|
| `gemini-4-neon` (Gemini 4 Neon), options `{"thought_level":"medium"}` | `antigravity` | First pick. General coding and verification. Best quality in the 2026-11-23 benchmark: 8.92 vs DeepSeek's 8.47 (3 runs each, 3 blind judges, 120/120 hidden tests), consistent across runs, about 15% slower than DeepSeek. |
| `opencode-go/deepseek-v4.1-flash` (DeepSeek V4.1 Flash 1017) | `acpRegistry_omp` (OMP harness) | Correct and quick. Small-to-medium coding tasks. Weak spot: strict or uneven edge-case handling (it sometimes rejects valid input), so ask for tests of the edge cases. |
| `opencode-go/muse-spark-1.3-contributor` | `acpRegistry_omp` (OMP harness) | Autonomous multi-file work, browser and UI work, CLI-heavy agent work. Weak spots: over-engineers small diffs and creeps in scope, so the brief must say "minimal diff, no new abstractions". |

Run the two opencode-go models through the OMP harness (`acpRegistry_omp`), not the `opencode` provider instance (user decision, 2026-11-23).

**Only when the user asks for them** (user decision, 2026-11-25): `gpt-6-luna` (`codex`) and `claude-haiku-5-5` (`claudeAgent`). Never pick them on your own, even when their accounts have headroom.

### Checking limits

Only needed when the user asked for Codex or Haiku. Check right before launching:

- **Claude:** `claude -p "/usage"` prints "Current session: N% used" and "Current week (all models): N% used". Keep Haiku under 70% session and 80% week, since it shares your own subscription.
- **Codex:** the newest session log holds the last snapshot: `jq -r 'select(.payload.rate_limits?) | .payload.rate_limits.primary.used_percent' "$(ls -t ~/.codex/sessions/*/*/*/*.jsonl | head -1)" | tail -1` (Go plan, 30-day window). Keep it under 80%.

If a limit blocks the model the user asked for, say so in one line and ask before switching.

### Reasoning effort

Set it explicitly in `modelSelection.options` (user decision, 2026-10-30):

- `gemini-4-neon` (Antigravity): `{"thought_level":"medium"}`.
- `opencode-go/muse-spark-1.3-contributor` (OMP): `{"thinking":"xhigh"}`.
- `opencode-go/deepseek-v4.1-flash` (OMP): `{"thinking":"high"}`.
- `claude-haiku-5-5`, when asked for: `{"effort":"high"}` by default, `{"effort":"xhigh"}` for multi-step, debugging or investigation work.

### Rules

- **Verification** uses a different model than the one that did the work. For code changes, that verification is the council review below.
- **Use only the three default models** unless the user names another one. In particular `opencode-go/mimo-v2.6-flash` (user decision, 2026-10-15) and `glm-5.3-flash` (slowest in the benchmark, and it stalled on opencode-go) stay out.
- **Larger Claude models (Opus, Sonnet, …)** are for the orchestrator's own review and judgement, not for execution threads, unless the user says otherwise.
- **Every OMP or Antigravity brief must include:** "Run commands in the foreground with long timeouts; never end your turn waiting for a background notification." Otherwise these agents background slow commands and end their turn "waiting to be resumed", and T3 never resumes them. If a run ends that way anyway, nudge it with `t3_thread_send`.
- **If a provider's limits run out mid-task:** move to the next default model in the order above, and tell the user.
- **Parallel tasks:** give each its own git worktree, and distinct ports if they run dev servers.
- **After launching a thread:** wait for it (`t3_thread_wait`, looping on timeout), then review its result before replying to the user.

### Council review for code changes

User decision, 2026-11-23. Every code change gets a council review before it's merged or pushed. This covers delegated work and the orchestrator's own edits. Run it with the `council` skill: it holds the members (always Muse, DeepSeek and Gemini), the brief, and the consolidation and report rules.
