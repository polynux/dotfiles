---
name: council
description: Trigger when the user asks with "council", and before merging or pushing any code change.
---

# Council

Three read-only reviewers from different providers check the work. You are the
**judge**, not a relay: you check every finding against the code, fix what holds
up, and run fresh rounds until the council agrees. Your other job is to keep the
scope tight.

Most councils review code. For other requests (a plan, a design, a decision),
use the same members, the read-only line from the brief, and ask for a
recommendation instead of findings.

## Members

Muse Ember and DeepSeek always (Muse Ember 1.1 replaced Muse Spark 1.3: user decision, 2026-12-20); Gemini only when the user asks for it (user decision, 2026-12-09), and then
only if its limit check in the global instructions ("Checking limits") passes. Launch them in parallel, one `delegate_task` each, with
`role: "review"`, `mode: "async"` and these exact targets:

| Member | `providerInstanceId` | `model` | `options` |
|---|---|---|---|
| Muse Ember | `acpRegistry_omp` | `opencode-go/muse-ember-1.1` | `{"thinking":"xhigh"}` |
| DeepSeek | `acpRegistry_omp` | `opencode-go/deepseek-v4.1-flash` | `{"thinking":"high"}` |
| Gemini (when asked) | `antigravity` | `gemini-4-neon` | `{"thought_level":"medium"}` |

When the user asked for Gemini but its limits keep it out, mark it `skipped (quota)` in the report; a skipped member is not a failure.
Call `orchestrator_capabilities` once per thread before the first launch. If a
member fails to start or errors out, retry it once. If it still fails, carry on
with the others, mark it `unavailable` in the report, and never swap in
another model. With fewer than two members left, stop and tell the user.

Outside T3 Code, use the harness's subagent tools on the same models. If no
route reaches them, report that instead of substituting.

## 1. Prepare

- Fix known issues and answer outstanding PR comments first, then run the
  repo's checks. The council reviews the current implementation, not one with
  known defects.
- Find the **base** after `git fetch origin`: for a PR,
  `git merge-base HEAD origin/<baseRefName>`; for a local branch, the merge-base
  with the default branch; for uncommitted work only, `HEAD`.
- Fix one diff command for every round: `git diff <base> [-- <paths>]`, plus
  `git status --short` for untracked files. Leave unrelated changes alone; if
  they mix with this change in the same paths, ask the user.
- Write the goal in one to three sentences (issue number or spec), plus what is
  out of scope.

## 2. Brief

Send all three members the same brief. Give them facts only: leave your own
opinions about the change out.

```
Review only. Do not edit files, commit, push, comment on PRs, or start subagents.
Run commands in the foreground with long timeouts; never end your turn waiting for a background notification.
Repo: <abs path or worktree>  Base: <sha>
Diff: git diff <base> [-- <paths>]; git status --short (read untracked files)
Goal: <issue or spec>  Out of scope: <...>
Check: <what to look at: correctness against the goal, broken callers, regressions, missing tests the goal needs>
Build/test: <command>  Current result: <pass/fail summary>
Read the surrounding code. Hold the change to the smallest diff that meets the goal; flag code the goal does not need.
Severity: blocker = the intended case is wrong. should = a real bug callers will hit within the goal. nit = everything else.
Reply exactly:
VERDICT: APPROVE | CHANGES
SCORE: <n>/10
F1 [blocker|should|nit] <file>:<line> <claim>. Failure: <concrete scenario>. Fix: <suggestion>
```

## 3. Wait and judge

Follow each delegate's `next`; never poll. When a result arrives, check its
findings against the code at once while the others run. Make no edits while
any member is still reviewing the same checkout.

Then **consolidate** into one ledger (id, members who raised it, your severity,
outcome, reason):

- Merge duplicates. A finding raised by two or more members is **confirmed**.
  A finding from one member needs your own evidence before you act on it.
- If a council model also wrote the change, its findings and dismissals get the
  same scrutiny as single-member findings.
- Set the severity yourself. Another code path, a rare case, or a small cost is
  a nit, whatever label it came with.
- Give each finding one outcome: **fixed**, **rejected** (with file:line,
  test, or output as evidence), or **declined** (out of scope, listed as a
  follow-up).
- Fix small confirmed findings yourself. Send larger ones to the code-writing model from the
  global model budget (Opus), with "minimal diff, no
  new abstractions" in the brief.
- Prefer the fix that deletes or narrows code. If review grew the diff, cut it
  back. Never agree just to end the loop.

Re-run the checks after fixing.

## 4. Next round

Start a round only while a blocker or should stays open, or when behavior code
changed after the last approval. Each round is a fresh `delegate_task` per
member, never `t3_thread_send`. Send the round 1 brief, the ledger
(`fixed:` / `rejected:` / `declined:` with evidence), and the diff since the
last round. Tell the members to review only changed code and open ids, and to
mark each old id `resolved` or `still open: <reason>`.

Budget: 3 rounds. Go up to 5 only for security, auth, data loss, or
concurrency while a blocker stays open with evidence, or when the user asks.
Doc, comment, and formatting fixes need no new round.

**Done** when every available member gives APPROVE on the current diff, or only
nits remain. **Stuck** when a finding is still disputed after two replies, or
the budget runs out: show both sides in two or three lines each and let the
user decide. A spent budget is not approval.

## 5. Report

Report each member's verdict and score per round, the findings you fixed, and
the ones you rejected or declined with the reason. Write `no score` when a
member gave none and `unavailable` when it never answered; never invent a
score.

If a PR exists, edit its description (never a comment) to add this section
before the attribution line at the end. Without a PR, put it in the final reply.

```markdown
## Council review

Rounds: 2

| Member | Round 1 | Round 2 |
| --- | --- | --- |
| Muse Ember 1.1 | 7/10 | 9/10 |
| DeepSeek V4.1 Flash | 8/10 | 10/10 |
| Gemini 4 Neon | 7/10 | 9/10 |
```
