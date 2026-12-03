# Filing and babysitting the PR

Reference for `full-send` and `full-stop`.

## Filing

- Check whether a PR already exists for the branch. Review the diff against the
  base and confirm it matches the goal.
- Follow the repo's title conventions (look at recently merged PRs). The title
  says why the change matters, not what mechanism it touches.
- Open the description with the problem in plain words, taken from the user's
  request, then the solution in a sentence or two. Leave out lists of every
  changed function.
- Add one line saying how you proved the change, then the `## Council review`
  section from the `council` skill.
- End with the attribution the harness specifies, and name any subagent models
  that wrote part of the change.
- Check the title, description, and attachments for secrets and private
  details.
- Open a ready PR, not a draft, so review bots run. In T3 Code use
  `pull_request_create`, which links the PR to the thread. Elsewhere use
  `gh pr create`; if the GraphQL limit is spent, go through REST with
  `gh api repos/<owner>/<repo>/pulls`.
- If the goal came from an issue, link it (`link_issue` in T3 Code) and
  reference it in the description.

## Watching

One watcher per PR, and never a hand-written polling or `sleep` loop.

- **T3 Code:** handle existing checks and comments first, then call
  `watch_pull_request` and end your turn. Pass `until: "merged"` when you will
  merge it (full-send), `until: "checks"` when you hand it to the user
  (full-stop). T3 wakes you on failed checks, passed required checks, new
  comments or reviews, and conflicts.
- **Elsewhere:** run `gh pr checks <n> --watch` through the Monitor tool, and
  read new comments with `gh pr view <n> --comments` when it exits.

A wake is news, not a merge decision: check the merge gate yourself. When an
event needs no action, end the turn without a message. Only the thread that owns
the PR watches it; delegated children never do. Unwatch before a handoff or a
question, because a watched thread stays in Working and out of the user's
inbox.

"Stopped watching, could not read it" usually means the GitHub rate limit is
spent. Check `gh api rate_limit --jq .resources.graphql`, and if `remaining` is
near 0, wait for `reset` with one background command before watching again.

## Reviews and CI

- Act only on checks and comments newer than the latest push.
- Verify every bot finding against the source before changing code.
- Tell repository failures from infrastructure flakes; rerun flakes
  (`ci_rerun` in T3 Code) instead of patching around them.
- Fix real findings in the intended case. Decline the rest with a written reason
  and list them as follow-ups: unneeded tests, guards for edge cases that do
  not matter, extra compatibility, small performance costs.
- To dismiss a finding, reply with the reason, then resolve the thread. Open
  every comment you post with `🤖 <model> on behalf of the user` on its own
  line, lead with the conclusion, and cite the code or output.
- CodeRabbit is advisory: treat its findings like any other, but never wait or
  hold a merge for it.

## Base branch

Watch for new commits on the base branch. `watch_pull_request` reports
conflicts only, so check for BEHIND yourself before you call the PR ready.
Never merge while it is BEHIND or DIRTY, or when base commits that landed after
the last green run touch this PR's files: rebase, push, and wait for green.

If an overlapping PR makes this one obsolete, stop watching and ask the user
before closing anything.
