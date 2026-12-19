---
name: delegation
description: Delegating to other AI models (Muse, DeepSeek, Gemini or Neon, Codex or GPT, Opus, Haiku, Sonnet) through T3 Code's MCP tools. Use whenever I name another model, or before you start any other agent, thread or council review: it picks the model, provider instance, reasoning effort and limit checks.
---

# Delegation

## Model budget

When you launch a T3 thread, delegate a task, or start any other agent, pick its model by the kind of work. Don't let it inherit your own model.

Launch through T3 Code's MCP tools: call `orchestrator_capabilities` once per thread, then `delegate_task` with the provider instance from the table and the effort from "Reasoning effort". Use `t3_thread_launch` only when I ask for a new thread. Your native subagent tool fits only a child on your own provider and model with no settings beyond yours.

| Work | Model | Provider instance |
|---|---|---|
| Writing code: features, bug fixes, refactors, tests (user decision, 2026-12-09) | `claude-opus-5-5` | `claudeAgent` |
| Optimisation: performance work driven by measurements (user decision, 2026-12-09) | `gemini-4-neon` | `antigravity`, after its limit check |
| Everything else: research, analysis, data synthesis, UI checks, verification | `opencode-go/muse-spark-1.3-contributor` for multi-file, browser and CLI-heavy work; `opencode-go/deepseek-v4.1-flash` for quick, focused work | `acpRegistry_omp` (OMP harness, not the `opencode` instance) |

The council reviews with `opencode-go/muse-ember-1.1` and `opencode-go/deepseek-v4.1-flash` on `acpRegistry_omp` (user decision, 2026-12-20); the `council` skill holds its targets.

What to expect from each:

- **Opus** shares your own Claude subscription, so parallel Opus children draw on the same limits you run on.
- **Neon** scored best in the 2026-11-23 benchmark (8.92 vs DeepSeek's 8.47), but its quota runs out.
- **Muse** over-engineers small diffs and creeps in scope; the contract's "minimal diff" line covers it.
- **DeepSeek** is correct and quick but uneven on edge cases (it sometimes rejects valid input), so ask for tests of the edge cases.

**Only when the user asks for them:** `gpt-6-luna` (`codex`), `claude-haiku-5-5` and `claude-sonnet-5-5` (`claudeAgent`), and Gemini for anything but optimisation. `opencode-go/mimo-v2.6-flash` and `glm-5.3-flash` stay out.

## Checking limits

Check right before launching:

- **Gemini (Antigravity)**, before every launch: `agy usage --json | jq -r '.command.data.groups[] | select(.name=="Gemini Models") | .buckets[] | "\(.id) \(.remaining_fraction)"'`. Launch only with `gemini-weekly` ≥ 0.5 and `gemini-5h` ≥ 0.3 remaining.
- **Claude**, before launching Opus children in parallel, or Haiku or Sonnet: `claude -p "/usage"` prints "Current session: N% used" and "Current week (all models): N% used". Keep the session under 70% and the week under 80%, so your own run isn't cut off.
- **Codex**, when asked for: the newest session log holds the last snapshot: `jq -r 'select(.payload.rate_limits?) | .payload.rate_limits.primary.used_percent' "$(ls -t ~/.codex/sessions/*/*/*/*.jsonl | head -1)" | tail -1` (Go plan, 30-day window). Keep it under 80%.

When a limit blocks a model: for code, fall back from Opus to Muse (multi-file) or DeepSeek (focused); for optimisation, from Neon to Opus. Say so in one line. If the user named the model, ask before switching.

## Reasoning effort

Set it explicitly, in `target.options` for `delegate_task` or `modelSelection.options` for `t3_thread_launch` (user decision, 2026-10-30):

- `claude-opus-5-5`: `{"effort":"high"}`; `{"effort":"xhigh"}` for hard debugging or design-heavy work.
- `gemini-4-neon` (Antigravity): `{"thought_level":"medium"}`.
- `opencode-go/muse-spark-1.3-contributor` (OMP): `{"thinking":"xhigh"}`.
- `opencode-go/muse-ember-1.1` (OMP): `{"thinking":"xhigh"}`.
- `opencode-go/deepseek-v4.1-flash` (OMP): `{"thinking":"high"}`.
- `claude-haiku-5-5`, when asked for: `{"effort":"high"}` by default, `{"effort":"xhigh"}` for multi-step, debugging or investigation work.

## Rules

- **Verification** uses a different model than the one that did the work. For code changes, that verification is the council review below.
- **Every child brief carries the contract from the `subagent-contract` skill**: load it before writing the first brief. Its foreground rule matters most for OMP and Antigravity, which otherwise background slow commands and end their turn "waiting to be resumed"; T3 never resumes them. If a run ends that way anyway, send the skill's resume block with `t3_thread_send`.
- **Parallel tasks:** give each its own git worktree, and distinct ports if they run dev servers.
- **After launching a thread:** wait for it (`t3_thread_wait`, looping on timeout), then review its result before replying to the user.

## Council review for code changes

User decision, 2026-11-23. Every code change gets a council review before it's merged or pushed. This covers delegated work and the orchestrator's own edits. Run it with the `council` skill: it holds the members (Muse and DeepSeek; Gemini only when the user asks), the brief, and the consolidation and report rules.

