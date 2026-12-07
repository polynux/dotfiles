---
name: digest
description: Use when the user asks for a digest or a check of upstream, forks, related projects or community channels for what is new and relevant.
---

# Digest

Report only what is new since the last digest and what matters to the current
work.

## Sources

Read the project's `AGENTS.md` or `CLAUDE.md` for a `Digest sources` section.
If there is none, list the candidates (upstream remote, known forks, issue
tracker, channels the user named) and ask the user once, then record the list
there.

## Ledger

Keep a ledger next to the sources list (`docs/digest-ledger.md` or the
scratchpad if the repo must stay clean): one line per source with the last
commit, issue number or date you checked. Read it first; update it last.

## Check each source

- **Git upstream and forks:** `git fetch`, then `git log <ledger-sha>..<ref>`
  and the diffs that touch areas we work on.
- **Issues and PRs:** `gh` (or `fj` for Forgejo) for items opened or updated
  since the ledger date.
- **Community channels:** the tools available for them. If a channel is out of
  reach, say so; leave nothing to guesswork.

Delegate bulk reading following the model budget in the global instructions.

## Report

1. **Act on:** items relevant to the current work, each with a link and one
   line on why.
2. **FYI:** other new items, one line each.
3. **Quiet:** sources with nothing new.

For a recurring digest ("every few hours"), schedule it with the harness's
scheduling tool rather than a sleep loop.
