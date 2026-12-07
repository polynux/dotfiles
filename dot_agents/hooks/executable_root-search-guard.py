#!/usr/bin/env python3
"""Block shell commands that scan the whole filesystem, the home directory, or a mounted disk.

One checker shared by every agent harness. Modes:
  claude       Claude Code PreToolUse hook: JSON on stdin; exit 2 with the reason on stderr to block.
  antigravity  Antigravity PreToolUse hook: JSON on stdin; prints {"decision": ...} on stdout.
  check        Generic: command on stdin, --cwd DIR; exit 1 with the reason on stdout to block.
  test         Run the built-in cases.
"""
import json
import os
import re
import shlex
import sys

HOME = os.path.expanduser("~")
USER = os.environ.get("USER") or os.path.basename(HOME)

# Directories whose recursive scan is never acceptable. Direct children of /mnt and
# /run/media/<user> are whole disks, so they count too (see is_forbidden).
FORBIDDEN = {"/", HOME, "/home", "/mnt", "/media", "/run/media", f"/run/media/{USER}"}
DISK_PARENTS = {"/mnt", "/media", f"/run/media/{USER}"}

SCANNERS = {"find", "fd", "fdfind", "du", "rg", "ag", "grep", "egrep", "fgrep", "tree", "ls"}
# Wrappers whose remaining arguments form the real command. Value-taking flags are skipped.
WRAPPERS = {
    "sudo": {"-u", "-g", "-C", "-D", "-h", "-p", "-r", "-t", "-U"},
    "nice": {"-n"},
    "ionice": {"-c", "-n", "-p"},
    "timeout": {"-k", "-s"},
    "taskset": set(),
    "env": {"-u", "-C", "-S"},
    "command": set(),
    "exec": set(),
    "time": set(),
    "nohup": set(),
    "stdbuf": {"-i", "-o", "-e"},
    "chrt": set(),
}
SEPARATORS = {";", "&&", "||", "|", "&", "(", ")", "\n", "|&", ";;"}

REASON = (
    "Blocked by the root-search guard: `{prog}` would scan {path}, which holds the whole "
    "filesystem, the home directory or a mounted disk. Search inside the project or a "
    "directory you can name (for example ~/dev/<repo> or /mnt/superes/<folder>), or use "
    "`ls` for a shallow listing. User rule from the global CLAUDE.md; do not retry with "
    "another tool or path trick."
)


def norm(path, cwd):
    path = path.strip()
    if not path:
        return None
    for var in ("${HOME}", "$HOME"):
        if path == var or path.startswith(var + "/"):
            path = HOME + path[len(var):]
    if path == "~" or path.startswith("~/"):
        path = HOME + path[1:]
    if not path.startswith("/"):
        path = os.path.join(cwd, path)
    glob_parent = False
    if path.endswith("/*") or path.endswith("/.*"):
        path = path.rsplit("/", 1)[0] or "/"
        glob_parent = True
    path = os.path.normpath(path)
    if path.startswith("//"):
        path = "/" + path.lstrip("/")
    return path, glob_parent


def is_forbidden(path):
    if path in FORBIDDEN:
        return True
    return os.path.dirname(path) in DISK_PARENTS


HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")


def strip_heredocs(command):
    """Drop heredoc bodies: they are data (file contents, remote scripts), not local commands."""
    lines = command.split("\n")
    out = []
    pending = []
    for line in lines:
        if pending:
            if line.strip() == pending[0]:
                pending.pop(0)
            continue
        out.append(line)
        pending.extend(m.group(2) for m in HEREDOC.finditer(line))
    return "\n".join(out)


def tokenize(command):
    command = strip_heredocs(command)
    lexer = shlex.shlex(command.replace("\\\n", " "), posix=True, punctuation_chars=";&|()")
    lexer.whitespace_split = True
    lexer.whitespace = " \t\r"
    lexer.commenters = "#"
    out = []
    for tok in lexer:
        # shlex keeps newlines inside the whitespace-split token stream only as separators
        parts = tok.split("\n")
        for i, part in enumerate(parts):
            if i:
                out.append("\n")
            if part:
                out.append(part)
    return out


def segments(tokens):
    """Yield (tokens, piped) per simple command; piped means stdin comes from a pipe."""
    seg = []
    piped = False
    for tok in tokens:
        if tok in SEPARATORS:
            if seg:
                yield seg, piped
            seg = []
            piped = tok in ("|", "|&")
        else:
            seg.append(tok)
    if seg:
        yield seg, piped


def strip_wrappers(seg):
    i = 0
    while i < len(seg):
        tok = seg[i]
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", tok):
            i += 1
            continue
        name = os.path.basename(tok)
        if name in WRAPPERS:
            i += 1
            value_flags = WRAPPERS[name]
            while i < len(seg) and seg[i].startswith("-"):
                flag = seg[i]
                i += 1
                if flag in value_flags and i < len(seg):
                    i += 1
            if name == "timeout" and i < len(seg):
                i += 1  # duration
            if name == "taskset" and i < len(seg):
                i += 1  # cpu mask
            if name == "chrt" and i < len(seg):
                i += 1  # priority
            if name == "env":
                while i < len(seg) and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", seg[i]):
                    i += 1
            continue
        break
    return seg[i:]


def scan_targets(prog, args, cwd, piped=False):
    """Paths the scanner would walk recursively, or [] when it is not a recursive scan."""
    if prog == "find":
        paths = []
        i = 0
        while i < len(args) and args[i] in ("-H", "-L", "-P"):
            i += 1
        while i < len(args) and not args[i].startswith(("-", "(", "!")):
            paths.append(args[i])
            i += 1
        return paths or ["."]
    if prog in ("ls", "tree", "du"):
        if prog == "ls" and not any(
            a == "--recursive" or (a.startswith("-") and not a.startswith("--") and "R" in a) for a in args
        ):
            return []
        positional = [a for a in args if not a.startswith("-")]
        return positional or ["."]
    if prog in ("grep", "egrep", "fgrep"):
        recursive = any(
            a in ("--recursive", "--dereference-recursive")
            or (a.startswith("-") and not a.startswith("--") and ("r" in a or "R" in a))
            for a in args
        )
        if not recursive:
            return []
    # grep -r, rg, ag, fd: first positional is the pattern unless -e/-f/--regexp gave it.
    pattern_from_flag = any(a in ("-e", "-f", "--regexp", "--file") or a.startswith(("--regexp=", "--file=")) for a in args)
    positional = [a for a in args if not a.startswith("-")]
    paths = positional if pattern_from_flag else positional[1:]
    for i, a in enumerate(args):
        if a in ("--search-path", "--base-directory") and i + 1 < len(args):
            paths.append(args[i + 1])
        elif a.startswith(("--search-path=", "--base-directory=")):
            paths.append(a.split("=", 1)[1])
    if not paths and piped and prog in ("rg", "ag"):
        return []  # reads the pipe, not the working directory
    return paths or ["."]


def check(command, cwd, depth=0):
    """Return a block reason, or None when the command is fine."""
    try:
        tokens = tokenize(command)
    except ValueError:
        return None  # unbalanced quotes: let the shell report it
    cwd = cwd or os.getcwd()
    for seg, piped in segments(tokens):
        seg = strip_wrappers(seg)
        if not seg:
            continue
        prog = os.path.basename(seg[0])
        args = seg[1:]
        if prog == "cd":
            target = args[0] if args else "~"
            resolved = norm(target, cwd)
            if resolved:
                cwd = resolved[0]
            continue
        if prog in ("bash", "sh", "zsh", "dash", "fish") and depth < 3:
            for i, a in enumerate(args):
                if a.startswith("-") and not a.startswith("--") and "c" in a and i + 1 < len(args):
                    reason = check(args[i + 1], cwd, depth + 1)
                    if reason:
                        return reason
                    break
            continue
        if prog not in SCANNERS:
            continue
        for target in scan_targets(prog, args, cwd, piped):
            resolved = norm(target, cwd)
            if resolved and is_forbidden(resolved[0]):
                return REASON.format(prog=prog, path=resolved[0])
    return None


CASES = [
    ("find / -name foo", True),
    ("find ~ -name AGENTS.md", True),
    ("find $HOME -maxdepth 2", True),
    ("find /mnt -name '*.iso'", True),
    ("find /mnt/superes -name x", True),
    ("sudo find / -xdev -name x 2>/dev/null", True),
    ("nice -n 19 find / -name x", True),
    ("timeout 60 find ~ -type f", True),
    ("cd ~ && find . -name x", True),
    ("cd / ; du -sh *", True),
    ("du -sh /*", True),
    ("du -sh ~/*", True),
    ("du -sh /mnt/superes/*", True),
    ("grep -rn foo /", True),
    ("grep -Rl foo ~", True),
    ("rg foo ~", True),
    ("rg -e foo /mnt", True),
    ("fd pattern /", True),
    ("fd -e rs foo ~", True),
    ("fd --search-path / foo", True),
    ("ls -laR ~", True),
    ("tree /", True),
    ("bash -lc 'find / -name x'", True),
    ("echo hi; find /home -name x", True),
    ("find ~/dev/proj -name '*.go'", False),
    ("find . -name x", False),
    ("find /mnt/superes/Games/victory -name x", False),
    ("grep foo ~/notes.txt", False),
    ("grep -n foo /etc/hosts", False),
    ("rg foo src/", False),
    ("rg foo", False),
    ("ls -la ~", False),
    ("ls /", False),
    ("du -sh ~/.cache", False),
    ("echo 'find / -name x'", False),
    ("git log --oneline", False),
    ("ssh msi.local 'ls ~/dev'", False),
    ("cd ~/dev/proj && rg foo", False),
    ("tree -L 2 src", False),
    ("cat > t.go <<'EOF'\n// find / -name x\nEOF\ngo test", False),
    ("ssh root@h 'sh -s' <<EOF\nfind / -uid 0\nEOF", False),
    ("cat <<EOF > a\nx\nEOF\nfind / -name y", True),
    ("cd /; strings a | rg -i foo", False),
]


def run_tests():
    cwd = os.path.join(HOME, "dev", "proj")
    failed = 0
    for cmd, should_block in CASES:
        got = check(cmd, cwd) is not None
        if got != should_block:
            failed += 1
            print(f"FAIL {'block' if should_block else 'allow'} expected: {cmd}")
    print(f"{len(CASES) - failed}/{len(CASES)} passed")
    # rg with no path from a forbidden cwd scans the cwd
    assert check("rg foo", HOME) is not None, "rg in ~ must block"
    assert check("find . -name x", "/mnt/superes") is not None, "find . on a disk root must block"
    return 1 if failed else 0


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "check"
    if mode == "test":
        sys.exit(run_tests())
    if mode == "claude":
        data = json.load(sys.stdin)
        command = (data.get("tool_input") or {}).get("command") or ""
        reason = check(command, data.get("cwd"))
        if reason:
            print(reason, file=sys.stderr)
            sys.exit(2)
        sys.exit(0)
    if mode == "antigravity":
        data = json.load(sys.stdin)
        args = ((data.get("toolCall") or {}).get("args") or {})
        command = args.get("CommandLine") or args.get("commandLine") or ""
        cwd = args.get("Cwd") or args.get("cwd") or data.get("cwd")
        reason = check(command, cwd)
        if reason:
            print(json.dumps({"decision": "deny", "reason": reason}))
        sys.exit(0)
    if mode == "check":
        cwd = None
        if "--cwd" in sys.argv:
            cwd = sys.argv[sys.argv.index("--cwd") + 1]
        reason = check(sys.stdin.read(), cwd)
        if reason:
            print(reason)
            sys.exit(1)
        sys.exit(0)
    print(__doc__, file=sys.stderr)
    sys.exit(64)


if __name__ == "__main__":
    main()
