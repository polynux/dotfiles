#!/usr/bin/env python3
"""Nudge the agent toward one codemode `execute` program when a Bash command chains tool work.

Claude Code PreToolUse hook on Bash. It never blocks: when the codemode MCP server is configured and
the command chains work (a pipeline of three or more stages, two or more `&&`/`||`/`;` separators,
ssh/scp, or a job sent to the background with `&`), it adds a reminder to the model's context.

Modes:
  claude  JSON on stdin; prints a hookSpecificOutput.additionalContext reminder, or nothing.
  test    Run the built-in cases.

On input it cannot parse it stays silent rather than break the harness.
"""
import json
import os
import shlex
import sys

CLAUDE_JSON = os.path.expanduser("~/.claude.json")
REMOTE = {"ssh", "scp", "rsync"}
# Leading words that run the real command given after them.
WRAPPERS = {"sudo", "nice", "ionice", "timeout", "env", "command", "exec", "time", "nohup", "stdbuf"}
SEPARATORS = {"&&", "||", ";"}


def codemode_configured():
    try:
        with open(CLAUDE_JSON) as f:
            return "codemode" in (json.load(f).get("mcpServers") or {})
    except (OSError, ValueError):
        return False


def tokens(command):
    lex = shlex.shlex(command, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    return list(lex)


def command_words(toks):
    """First real word of each simple command: skips VAR=value, wrappers and their flags."""
    words, start = [], True
    for t in toks:
        if t in SEPARATORS or t in {"|", "&", "(", ")"}:
            start = True
            continue
        if not start:
            continue
        if "=" in t and not t.startswith("=") or t.startswith("-") or t in WRAPPERS or t.isdigit():
            continue
        words.append(os.path.basename(t))
        start = False
    return words


def reasons(command):
    try:
        toks = tokens(command)
    except ValueError:
        return []
    found = []
    pipes = toks.count("|")
    if pipes >= 2:
        found.append(f"a {pipes + 1}-stage pipeline")
    seps = sum(t in SEPARATORS for t in toks)
    if seps >= 2:
        found.append(f"{seps + 1} chained commands")
    remote = sorted(REMOTE & set(command_words(toks)))
    if remote:
        found.append("a remote command (" + ", ".join(remote) + ")")
    if "&" in toks:
        found.append("a background job (`&`)")
    return found


def message(found):
    return (
        "This Bash command has " + ", ".join(found) + ". Codemode is configured: for chained work, "
        "filtering, SSH or background jobs, prefer one `mcp__codemode__execute` program "
        "(load it by name with tool search; `tools.shell.run`, `tools.jobs.*`) and return only the "
        "trimmed result. A single short command stays in Bash."
    )


def run_claude():
    try:
        command = json.load(sys.stdin)["tool_input"]["command"]
    except (ValueError, KeyError, TypeError):
        return 0
    found = reasons(command)
    if found and codemode_configured():
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "additionalContext": message(found),
        }}))
    return 0


CASES = [
    ("ls -la", False),
    ("git status", False),
    ("cat f | grep x", False),
    ("make 2>&1 | tail -20", False),
    ("cd a && make", False),
    ("echo 'a | b | c && d && e &'", False),
    ("git commit -m \"fix: a; b; c\"", False),
    ("ps aux | grep foo | awk '{print $2}'", True),
    ("uptime; free -g; df -h", True),
    ("a && b || c", True),
    ("ssh srv uptime", True),
    ("nice -n 19 ssh -p 22 srv 'ls'", True),
    ("FOO=1 rsync -a x srv:/y", True),
    ("sleep 100 &", True),
    ("bun run dev > log 2>&1 &", True),
    ("echo 'unbalanced", False),
]


def run_test():
    failed = 0
    for command, expect in CASES:
        got = bool(reasons(command))
        if got != expect:
            failed += 1
            print(f"FAIL {command!r}: expected {expect}, got {reasons(command)}")
    print(f"{len(CASES) - failed}/{len(CASES)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "claude"
    sys.exit(run_test() if mode == "test" else run_claude())
