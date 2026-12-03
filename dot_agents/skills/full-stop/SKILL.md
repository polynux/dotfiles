---
name: full-stop
description: Same unattended run as full-send, ending at a PR ready for the user to merge. Trigger when the user says "full stop", even as a closing "Full stop." that reads like emphasis.
---

# Full Stop

Do the work of `full-send`, but stop with the PR ready for the user to merge.
Never merge it.

Read [full-send](../full-send/SKILL.md) and follow its goal, steps, proof,
council, and babysitting rules. A "full stop" request grants everything a "full
send" request does except merging, including the testing permission: use the
test methods Proof needs directly, even when a project file says to ask first.
The overrides below take precedence.

## Goal

```
GOAL: <the outcome, in one sentence>
DONE WHEN: PR open and ready to merge, proof covers the final diff, council approved
IN SCOPE: <...>  OUT OF SCOPE: <...>
```

## Merging stays with the user

You may commit, push, rebase, fix conflicts, and use `--force-with-lease` on
this task's branch. Merging, enabling auto-merge, entering a merge queue,
pushing to the default branch, and bypassing branch protection are the user's
alone, and so is delegating any of them.

Before work begins, disable existing auto-merge and remove the PR from any merge
queue; check again before each push, and report these changes. If you cannot
prevent an automatic merge, report the blocker before going on.

## Stop at the gate

Use full-send's merge gate as the readiness check, and replace its merge and
report steps with a handoff. Proof and council must cover the final diff;
recheck behavior changes and meaningful conflict fixes before the handoff.

Fetch the base branch and check the live PR's head, base, checks, reviews, and
mergeability. Confirm it is open, not a draft, and not set to merge without the
user. If someone else merged it, report that instead.

- **Ready to merge:** the merge gate passes. Leave the PR open and unmerged.
- **Waiting for required approval:** only human approval remains, and you have
  confirmed that is the actual blocker.
- **Blocked:** explain what prevents readiness, what you tried, and what is
  needed. Follow full-send's rules for asking the user.

Call `unwatch_pull_request` before the handoff or a question. Report the PR
link, the final head, the readiness verdict, the proof, the council table, the
decisions you made, and remaining risks. State that the PR is still open and
unmerged.
