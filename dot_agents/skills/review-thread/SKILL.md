---
name: review-thread
description: Use when the user gives a T3 thread id or link and asks you to look at it, review it, check its work, or take ideas from it.
---

# Review a thread

## 1. Read

- `t3_thread_read` the thread. For a thread on another machine, pass that
  machine's `environmentId` from `t3_environment_links`.
- For a long thread (over ~200 messages), delegate the read to Muse or DeepSeek
  (the global model budget's analysis models), asking for the section 2 fields, and check its
  claims in section 3.

## 2. Extract

- **Request:** what the user asked, in their words.
- **Decisions:** what the user decided along the way.
- **Done:** commits, branches, worktrees, files, deployed changes.
- **Claimed vs proven:** each "works" or "tests pass" claim, and whether the
  thread shows proof (command output, screenshot).
- **Open:** unfinished items, unanswered questions, known bugs.

## 3. Check

Verify the Done and Claimed items against the world: the commits exist on the
named branch, the worktree has no uncommitted leftovers, and the stated test
command still passes. Mark each item `confirmed`, `missing` or `unproven`.

## 4. Report

Give a short summary, the checked table, and the next actions ranked. Act on
none of them until the user picks.
