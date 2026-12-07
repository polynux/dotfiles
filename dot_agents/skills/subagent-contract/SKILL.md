---
name: subagent-contract
description: Use when writing a brief for a delegated child agent (delegate_task, t3_thread_launch, a subagent), or re-briefing one after an interrupt.
---

# Sub-agent contract

Every child brief carries this contract, so no rule depends on you retyping it.
Put task-specific facts (goal, files, protocol numbers, suite names) in the
brief; put nothing from this file there except the block below.

## Writing the brief

- Write any brief longer than a few lines to a file outside the repo
  (scratchpad or `/tmp/<project>-briefs/`). The task text is then one line:
  `Read <path> and do exactly what it says. Do not copy it into the repo.`
- Name the worktree, the branch, the test gate, and whether the child may push.
- Paste the matching contract block at the end of the brief file, filled in.

## Implementer block

```
Contract:
- Run commands in the foreground with long timeouts; never end your turn waiting for a background notification. Nobody will resume you.
- Work only in <worktree> on branch <branch>. Leave other files, issues and branches as they are.
- Minimal diff, no new abstractions, match the surrounding style.
- Search inside the repo or the directories named here; never from /, ~ or /mnt.
- Run GUI apps, games and windowed tests headless, with no sound. The user is working on this desktop.
- Size heavy jobs to the machine's current state: check `uptime`, `free -g` and `df -h` first, run under `nice -n 19`, leave headroom for what is already running, and stop your own jobs if free RAM falls below ~3 GB.
- Commit on this branch. Push or merge: <only if this line says yes: no>.
- Test gate: <command>. Fix failures; skip none.
- Finish with the report below, then stop. Start no next slice on your own.

Report:
STATUS: done | blocked: <reason you can name>
COMMITS: <sha> <subject>, one per line
FILES: <changed files>
TESTS: <command> -> <result>, one per command you ran
NOT VERIFIED: <what you could not check, e.g. not seen on screen>
```

## Reviewer block

```
Contract:
- Review only: edit, commit and push nothing. Scratch files go under /tmp/review-<id>/.
- Run commands in the foreground with long timeouts; never end your turn waiting for a background notification.
- Use stubs and local fakes only: no real network calls, logins, uploads or remote services.
- Search inside the repo or the directories named here; never from /, ~ or /mnt.
- Reply in the format the brief asks for, then stop.
```

## Resume block

Send this, in a fresh message, to a child that was cut off (restart, OOM,
quota, or it ended its turn waiting):

```
Your run stopped before finishing. Your work is still in <worktree>.
Run `git status`, `git diff` and `git log -5` there, then continue the brief at <path> from where it stopped; skip the exploration you already did.
Run commands in the foreground with long timeouts; never end your turn waiting for a background notification.
Finish with the report from the brief.
```

## After the child reports

Read its diff yourself and check each TESTS line against the gate before you
accept STATUS: done. A report without TESTS lines is not done.
