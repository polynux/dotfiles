---
name: night-run
description: Use when the user leaves for hours (sleep, away, "work autonomously", "don't wait for me") and hands you a long-running goal on this machine.
---

# Night run

The user is away and reads your messages only when they return. You own the
goal until DONE WHEN or a blocker only they can clear. Every turn you end with
work left is time lost until morning. For a single change that should end as a
merged PR, use `full-send` instead.

## 1. Goal

Open with this block, filled from the user's own words, and restate it after
any compaction:

```
GOAL: <outcome, one sentence>
DONE WHEN: <observable condition>
GRANTS: <what the user allowed: sudo, full control of the PC, push, models, ...>
STOP FOR: <what needs the user: data loss, production, spending, ...>
LOG: <path of the progress log>
```

GRANTS lists only what the user said. Everything else stays at the global
defaults.

## 2. Guard the machine

The user's desktop must still work in the morning.

- Check the machine's current state before each heavy job (`uptime`, `free -g`,
  `df -h`, running games or builds) and size jobs to it, under `nice -n 19`.
- Run GUI apps, games and benchmarks headless or unfocused, with no sound.
- Stop your own jobs before RAM or disk runs out; leave the user's processes
  alone.
- Compress logs and traces you keep; delete worktrees once merged.

## 3. Work loop

Keep a ranked list of work items (issues or the todo tool). For each item:

1. Delegate it following the model budget in the global instructions, each
   child in its own worktree, with the `subagent-contract` skill. Run at most
   3 heavy children at once.
2. While children run, do the next independent item yourself. Their
   completion wakes you.
3. Check each result yourself: read the diff, check its TESTS lines, gather
   proof.
4. Commit verified work. Run the `council` skill before any merge or push the
   grants allow.
5. Append one line per finished item to the LOG: what, commit, proof, next.

If the user asked for periodic digests, run the `digest` skill on that cadence.

## 4. Finish

Stop at DONE WHEN, or at a STOP FOR item you cannot route around. Then:

- Notify any thread the user asked you to notify.
- Final message: done (with commits and proof), left, and what only the user
  can do, with commands they can paste.
