---
name: resume
description: Use when the user says "continue", "continue where you left off" or "resume", or a run restarts after a usage limit, crash, restart or compaction.
---

# Resume

Rebuild the state from evidence, then continue the next unfinished step.
Re-exploring from scratch wastes the work already done.

## 1. Rebuild state

- **Goal:** restate it from the thread, a progress LOG, a handoff doc, or the
  todo list.
- **Repos:** in every worktree this work touched, run `git status`,
  `git diff --stat` and `git log -5`.
- **Jobs:** check whether the processes and background jobs you started are
  still alive, and read their last output.
- **Children:** read every delegated child (`task_status` or `t3_thread_read`).
  For each one that stopped with work left, send the resume block from the
  `subagent-contract` skill in a fresh message.
- **Interrupted command:** if the run died mid-command, check whether its
  effect already happened (a migration applied, a file written, a push landed)
  before you run it again.

## 2. Continue

Post one line: `Resuming: <goal>. Done: <...>. Next: <step>.` Then do that
step. You are done with this skill when every child is either running or
finished and checked, and you are executing the next step.
