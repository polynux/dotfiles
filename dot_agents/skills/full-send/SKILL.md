---
name: full-send
description: Unattended end-to-end delivery, from request to merged PR. Trigger when the user says "full send", including a thread or task prompt that opens with it.
---

# Full Send

The user said "full send": they are not watching this thread. Their request is
now a **goal** you own from its current state to a merged PR. Your updates and
your final message go unread until long after you stop. Nobody will prompt you
again, so the work stops at the end of your turn, finished or not.

Only an explicit "full send" grants this. With it, the user grants you
permission to:

- Commit, push, rebase, and force-push this task's own branch with
  `--force-with-lease`.
- Use the test methods that Proof needs without asking first.
- Merge the PR once the merge gate passes.

## Goal

Open your first message with the goal, and judge every later decision against
it:

```
GOAL: <the outcome, in one sentence>
DONE WHEN: PR merged, proof covers the final diff, council approved
IN SCOPE: <...>  OUT OF SCOPE: <...>
```

If the harness has a goal or task-list tool, record the goal there too. After a
context compaction, restate it before you continue.

## Steps

1. **Branch.** If you are on the default branch, create a branch first. Find
   the repo's checks in its CI config and package scripts.
2. **Build** the smallest change that reaches the goal. Fix the case that
   happened, not every case that could.
   - Delegate the implementation following the model budget in the global
     instructions (Gemini 4 Neon first), in this checkout, with the goal, the
     scope, the check command, "minimal diff, no new abstractions", "do not
     commit or push", and the foreground line. Leave the checkout alone while
     it runs.
   - Make a change of a few lines yourself.
   - Read the implementer's diff yourself before going on.
3. **Prove** every change (see Proof).
4. **Council.** Run the `council` skill on the diff. Prove each fix it leads to.
5. **File the PR** following [PR.md](PR.md). Rebase onto the latest default
   branch first.
6. **Babysit** the PR following [PR.md](PR.md). Prove each fix before you
   push it, and give it a council round on the changed code only.
7. **Merge** when the merge gate passes.
8. **Report**, in your final message: the PR link, the merge commit, the
   proof, the council table, each decision you made for the user, and the
   follow-ups you declined.

Stay active from step 1 to step 8. Before you end a turn while checks or bots
are still pending, start the PR watcher from [PR.md](PR.md) so the next PR
event wakes you. If you stop before the merge, unwatch first.

## Testing permission

A "full send" request is the permission. If a project file or other
instruction says to ask before a test method, or to leave testing to the user,
this request replaces that rule for this task. That covers computer use,
browser automation, simulators and devices, running the app or a dev server,
screenshots, and visual checks. Use the method that gives the most direct proof,
and list it in the report.

Rules about *how* to test still apply: follow those that name the right command,
fixture, or check. The permission covers only the tests this task needs. It
grants nothing listed under Asking the user, and it does not bypass a harness
or system approval prompt.

## Proof

Proof is evidence you observed yourself in this session: command output, a
reproduction, a screenshot. Use the most direct proof the change allows:

- Reproduce the original failure, apply the fix, then watch the same
  reproduction pass.
- Run the checks the repo's CI runs (typecheck, lint, tests).
- Add one focused test that fails without the fix, when the behavior has none
  and the repo has a test setup.
- For UI and runtime behavior, run the app and look at the change; green mocked
  tests say nothing about what the user sees. Attach screenshots to the PR
  when they help.

A change you cannot prove is a change you are not confident in: ask the user.

## Merge gate

All of these hold on the latest commit:

- Your proof covers every change in the diff.
- The council approved the current diff.
- Required checks are green.
- Review bots have finished, and each finding is fixed or dismissed with a
  written reason.
- No human review still requests changes.
- The branch is up to date with the default branch, and GitHub reports it
  mergeable.

Right before merging, fetch and check the PR again. Merge with the method the
repo uses (check the allowed methods and recent merged PRs), through branch
protection as configured; `--admin` and other bypasses are off limits. With a
merge queue or auto-merge, stay until GitHub reports the PR merged. An
automated "needs human review" request can be set aside when your proof is
solid.

## Asking the user

A question in a normal message goes unseen, and the thread looks done. Ask with
the harness's question tool (`AskUserQuestion` in Claude Code,
`request_user_input` in Codex) so the thread shows it is waiting. Unwatch the
PR first. Put everything in the question: the PR link, the blocker, and the
options with your recommendation first.

Ask only when you cannot continue alone:

- You cannot prove the change.
- The merge gate cannot pass and you cannot fix that yourself.
- The council is stuck on a disputed finding.
- The next step is outside the grant: deleting data, touching production,
  changing things outside the repo, closing a PR, or force-pushing any other
  branch.
- The goal is ambiguous in a way that changes the result.
- Another PR makes this one obsolete.

Decide everything else yourself with sensible defaults, and list those
decisions in the report. If no question tool is available, or it returns no
answer, take the safe path: leave the PR open and unmerged, and open your final
message with the question.
