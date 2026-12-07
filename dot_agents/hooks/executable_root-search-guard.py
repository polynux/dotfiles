#!/usr/bin/env python3
"""Block shell commands that scan the whole filesystem, the home directory, or a mounted disk.

One checker shared by every agent harness. Modes:
  claude       Claude Code PreToolUse hook: JSON on stdin; exit 2 with the reason on stderr to block.
  antigravity  Antigravity PreToolUse hook: JSON on stdin; prints {"decision": "deny", ...} to block,
               nothing to let the command through.
  check        Generic: command on stdin, --cwd DIR; exit 1 with the reason on stdout to block.
  test         Run the built-in cases.

The guard stops accidental scans by agents. It is not a sandbox: a determined program (python, eval) can
still walk the disk. On input it cannot parse it lets the command through rather than break the harness.
"""
import glob
import json
import os
import re
import sys

HOME = os.path.expanduser("~")
USER = os.environ.get("USER") or os.path.basename(HOME)

# Directories whose recursive scan is never acceptable. Direct children of these parents are whole disks
# or whole home directories, so they count too (see is_forbidden).
FORBIDDEN = {"/", HOME, "/root", "/home", "/mnt", "/media", "/run/media", f"/run/media/{USER}"}
ROOT_PARENTS = {"/home", "/mnt", "/media", f"/run/media/{USER}"}

SHELLS = {"bash", "sh", "zsh", "dash", "fish"}
# Wrappers whose remaining arguments form the real command, with their value-taking flags.
WRAPPERS = {
    "sudo": {"-u", "-g", "-C", "-D", "-h", "-p", "-r", "-t", "-U"},
    "nice": {"-n"},
    "ionice": {"-c", "-n", "-p"},
    "timeout": {"-k", "-s"},
    "taskset": set(),
    "env": {"-u", "-C", "-S"},
    "command": set(),
    "exec": {"-a"},
    "time": set(),
    "nohup": set(),
    "stdbuf": {"-i", "-o", "-e"},
    "chrt": set(),
}
# Words that only mark structure when they sit where a command would start.
KEYWORDS = {"if", "then", "else", "elif", "fi", "while", "until", "do", "done", "{", "}", "!"}


# Per scanner: flags that take a value, and flags after which the rest of the line is another command.
VALUE_FLAGS = {
    "rg": {"-e", "-f", "-g", "-t", "-T", "-m", "-A", "-B", "-C", "-j", "-M", "-E", "-r", "-d",
           "--regexp", "--file", "--glob", "--iglob", "--type", "--type-not", "--type-add", "--max-count",
           "--context", "--after-context", "--before-context", "--threads", "--max-columns", "--encoding",
           "--max-depth", "--maxdepth", "--replace", "--sort", "--sortr", "--color", "--colors",
           "--path-separator", "--pre", "--pre-glob", "--max-filesize", "--engine", "--dfa-size-limit",
           "--regex-size-limit", "--context-separator", "--field-match-separator", "--ignore-file"},
    "ag": {"-G", "-g", "-m", "-A", "-B", "-C", "-p", "--ignore", "--depth", "--path-to-ignore",
           "--file-search-regex", "--max-count", "--context", "--after", "--before", "--pager", "--color-match"},
    "grep": {"-e", "-f", "-m", "-A", "-B", "-C", "-d", "-D", "--regexp", "--file", "--max-count",
             "--context", "--after-context", "--before-context", "--include", "--exclude", "--exclude-dir",
             "--exclude-from", "--label", "--directories", "--devices", "--binary-files", "--color", "--colour"},
    "fd": {"-e", "-E", "-t", "-d", "-j", "-S", "-o", "-c", "--extension", "--exclude", "--type",
           "--max-depth", "--min-depth", "--exact-depth", "--size", "--owner", "--changed-within",
           "--changed-before", "--max-results", "--base-directory", "--search-path", "--format", "--color",
           "--threads", "--batch-size", "--path-separator", "--ignore-file", "--max-buffer-time"},
    "du": {"-d", "-B", "-t", "-X", "--max-depth", "--block-size", "--threshold", "--exclude",
           "--exclude-from", "--time-style", "--files0-from"},
    "tree": {"-L", "-P", "-I", "-o", "-H", "-T", "--filelimit", "--charset", "--sort", "--timefmt"},
    "ls": {"-I", "-w", "-T", "--ignore", "--hide", "--width", "--tabsize", "--block-size", "--format",
           "--sort", "--time", "--time-style", "--color", "--indicator-style", "--quoting-style"},
}
STOP_FLAGS = {"fd": {"-x", "-X", "--exec", "--exec-batch"}}
ALIASES = {"egrep": "grep", "fgrep": "grep", "fdfind": "fd"}

REASON = (
    "Blocked by the root-search guard: `{prog}` would scan {path}, which holds the whole "
    "filesystem, the home directory or a mounted disk. Search inside the project or a "
    "directory you can name (for example ~/dev/<repo> or /mnt/superes/<folder>), or use "
    "`ls` for a shallow listing. User rule from the global CLAUDE.md; do not retry with "
    "another tool or path trick."
)


# --- paths -----------------------------------------------------------------------------------------

def norm(path, cwd):
    """Resolve a shell word to the absolute paths a scan of it would cover ([] when it can't be known)."""
    path = path.strip()
    if not path:
        return []
    for var in ("${HOME}", "$HOME"):
        if path == var or path.startswith(var + "/"):
            path = HOME + path[len(var):]
    m = re.match(r"^~([A-Za-z0-9_.-]*)(/.*)?$", path)
    if m:
        user, rest = m.group(1), m.group(2) or ""
        base = HOME if not user or user == USER else ("/root" if user == "root" else f"/home/{user}")
        path = base + rest
    if "$" in path or "`" in path:
        return []  # depends on runtime state we can't see
    if not path.startswith("/"):
        path = os.path.join(cwd, path)
    parts = path.split("/")
    for i, part in enumerate(parts):
        if any(c in part for c in "*?["):
            if part in ("*", ".*"):
                # every entry under the prefix: the scan covers the prefix itself (/*, ~/*, /mnt/*/x)
                return [_clean("/".join(parts[:i]) or "/")]
            # a partial glob (/mnt*, ~/.claude*): judge what it really expands to
            return [_clean(hit) for hit in glob.glob("/".join(parts[:i + 1]))[:200]]
    return [_clean(path)]


def _clean(path):
    path = os.path.normpath(path)
    return "/" + path.lstrip("/") if path.startswith("//") else path


def is_forbidden(path):
    if path in FORBIDDEN:
        return True
    return os.path.dirname(path) in ROOT_PARENTS


# --- tokens ----------------------------------------------------------------------------------------
#
# A small quote-aware lexer: only unquoted punctuation is an operator, comments start at an unquoted '#'
# at the start of a word, heredoc bodies are attached to the command that opened them, and $(...) or
# backticks inside double quotes are kept as nested commands to check.

OPERATORS = ["&&", "||", "|&", ";;", ";", "&", "|", "(", ")", "\n"]


class Word(str):
    """A shell word; `subs` holds commands substituted inside double quotes."""
    subs = ()


class Heredoc:
    def __init__(self):
        self.body = []


def _read_ansi_c(command, i):
    out, n = [], len(command)
    escapes = {"n": "\n", "t": "\t", "\\": "\\", "'": "'", '"': '"', "a": "", "e": "", "0": ""}
    while i < n and command[i] != "'":
        if command[i] == "\\" and i + 1 < n:
            out.append(escapes.get(command[i + 1], command[i + 1]))
            i += 2
        else:
            out.append(command[i])
            i += 1
    if i >= n:
        raise ValueError("unterminated $'")
    return "".join(out), i + 1


def _read_balanced(command, i, close):
    """From just after '$(' / '$((' / '<(' or '`', return (inner text, index after the closer).
    Quotes are skipped and plain parentheses nest, so `$(printf ')')` and `$(( (1+2) ))` close correctly."""
    depth, j, n = 1, i, len(command)
    while j < n:
        c = command[j]
        if c == "\\":
            j += 2
            continue
        if c == "'":
            k = command.find("'", j + 1)
            if k < 0:
                raise ValueError("unterminated '")
            j = k + 1
            continue
        if c == '"':
            j += 1
            while j < n and command[j] != '"':
                if command[j] == "\\":
                    j += 2
                elif command.startswith("$(", j):
                    _, j = _read_balanced(command, j + 2, ")")
                else:
                    j += 1
            if j >= n:
                raise ValueError('unterminated "')
            j += 1
            continue
        if close == ")":
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    return command[i:j], j + 1
        elif c == "`":
            return command[i:j], j + 1
        j += 1
    raise ValueError("unterminated substitution")


class Subs:
    """Commands substituted inside a word the lexer dropped (a redirection target such as `< <(cmd)`)."""
    def __init__(self, subs):
        self.subs = tuple(subs)


def lex(command):
    """Return a list of tokens: Word, operator strings from OPERATORS, and Heredoc placeholders."""
    tokens, word, subs = [], None, []
    pending = []  # (delimiter, strip_tabs, Heredoc) waiting for the end of the line
    skip_next_word = False
    i, n = 0, len(command)

    def end_word():
        nonlocal word, subs, skip_next_word
        if word is not None:
            if skip_next_word:
                skip_next_word = False  # redirection target: not an argument
                if subs:
                    tokens.append(Subs(subs))
            else:
                w = Word("".join(word))
                w.subs = tuple(subs)
                tokens.append(w)
        word, subs = None, []

    while i < n:
        c = command[i]
        if c == "\\":
            if i + 1 < n and command[i + 1] == "\n":
                i += 2
                continue
            word = (word or []) + [command[i + 1] if i + 1 < n else ""]
            i += 2
            continue
        if c == "'":
            j = command.find("'", i + 1)
            if j < 0:
                raise ValueError("unterminated '")
            word = (word or []) + [command[i + 1:j]]
            i = j + 1
            continue
        if c == "$" and command.startswith("$'", i):
            text, i = _read_ansi_c(command, i + 2)
            word = (word or []) + [text]
            continue
        if c == '"':
            buf, j = [], i + 1
            while True:
                if j >= n:
                    raise ValueError('unterminated "')
                d = command[j]
                if d == '"':
                    j += 1
                    break
                if d == "\\" and j + 1 < n and command[j + 1] in '"\\$`\n':
                    buf.append(command[j + 1])
                    j += 2
                    continue
                if command.startswith("$(", j) and not command.startswith("$((", j):
                    inner, j = _read_balanced(command, j + 2, ")")
                    subs.append(inner)
                    buf.append("$(" + inner + ")")
                    continue
                if d == "`":
                    inner, j = _read_balanced(command, j + 1, "`")
                    subs.append(inner)
                    buf.append("`" + inner + "`")
                    continue
                buf.append(d)
                j += 1
            word = (word or []) + ["".join(buf)]
            i = j
            continue
        if c in " \t\r":
            end_word()
            i += 1
            continue
        if c == "#" and word is None:
            while i < n and command[i] != "\n":
                i += 1
            continue
        if c == "\n":
            end_word()
            skip_next_word = False
            tokens.append("\n")
            i += 1
            while pending:  # heredoc bodies start on the next line
                delim, strip_tabs, doc = pending.pop(0)
                while i < n:
                    j = command.find("\n", i)
                    line = command[i:j if j >= 0 else n]
                    i = j + 1 if j >= 0 else n
                    if (line.lstrip("\t") if strip_tabs else line) == delim:
                        break
                    doc.body.append(line)
            continue
        if command.startswith("$((", i):
            inner, i = _read_balanced(command, i + 3, ")")  # arithmetic: not a command
            i += 1 if i < n and command[i] == ")" else 0
            word = (word or []) + ["0"]
            continue
        if command.startswith("$(", i) or c == "`":
            inner, i = _read_balanced(command, i + 2, ")") if c == "$" else _read_balanced(command, i + 1, "`")
            subs.append(inner)
            word = (word or []) + ["$(" + inner + ")"]  # the word's value is unknown until runtime
            continue
        if command.startswith("<(", i) or command.startswith(">(", i):
            inner, i = _read_balanced(command, i + 2, ")")  # process substitution: a command to check
            subs.append(inner)
            word = (word or []) + ["$(" + inner + ")"]
            continue
        if c in "<>" or (c == "&" and command.startswith("&>", i)):
            if command.startswith("<<<", i):
                end_word()
                i += 3
                skip_next_word = True
                continue
            if command.startswith("<<", i):
                end_word()
                i += 2
                strip_tabs = i < n and command[i] == "-"
                i += 1 if strip_tabs else 0
                while i < n and command[i] in " \t":
                    i += 1
                m = re.match(r"[^\s;&|<>()]+", command[i:])
                if m:
                    doc = Heredoc()
                    delim = re.sub(r"[\\'\"]", "", m.group(0))
                    pending.append((delim, strip_tabs, doc))
                    tokens.append(doc)
                    i += m.end()
                continue
            if word is not None and "".join(word).isdigit():
                word = None  # fd number of a redirection (2>, 1>&2)
            end_word()
            m = re.match(r"&>>?|>>|>&|<&|>\||<>|<|>", command[i:])
            i += m.end()
            if command.startswith("-", i) and i + 1 <= n and (i + 1 == n or command[i + 1] in " \t\n;&|)"):
                i += 1  # >&- closes an fd
            elif i < n and command[i].isdigit() and m.group(0).endswith("&"):
                while i < n and command[i].isdigit():
                    i += 1
            else:
                skip_next_word = True
            continue
        if c in "|&;()":
            end_word()
            skip_next_word = False
            for op in OPERATORS:
                if command.startswith(op, i):
                    tokens.append(op)
                    i += len(op)
                    break
            continue
        word = (word or []) + [c]
        i += 1
    end_word()
    return tokens


def events(tokens):
    """Yield ("cmd", words, piped, heredocs, subs), ("push",) or ("pop",) in order."""
    seg, docs, subs, piped = [], [], [], False
    for tok in tokens:
        if isinstance(tok, Heredoc):
            docs.append(tok)
            continue
        if isinstance(tok, Subs):
            subs.extend(tok.subs)
            continue
        if not isinstance(tok, Word):
            if seg or docs or subs:
                yield ("cmd", seg, piped, docs, subs)
            seg, docs, subs = [], [], []
            piped = tok in ("|", "|&")
            if tok == "(":
                yield ("push",)
            elif tok == ")":
                yield ("pop",)
            continue
        subs.extend(tok.subs)
        if not seg and tok in KEYWORDS:
            continue  # structure word at command position (if/then/do/!/{...)
        seg.append(str(tok))
    if seg or docs or subs:
        yield ("cmd", seg, piped, docs, subs)


def strip_wrappers(seg, cwd):
    """Drop env assignments and wrapper commands; return (real command words, its cwd)."""
    i = 0
    while i < len(seg):
        tok = seg[i]
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", tok) or tok in KEYWORDS:
            i += 1
            continue
        name = os.path.basename(tok)
        if name not in WRAPPERS:
            break
        i += 1
        value_flags = WRAPPERS[name]
        while i < len(seg) and seg[i].startswith("-"):
            flag = seg[i]
            i += 1
            if name == "env" and (flag in ("-C", "--chdir") or flag.startswith("--chdir=")):
                target = flag.split("=", 1)[1] if "=" in flag else (seg[i] if i < len(seg) else "")
                if "=" not in flag:
                    i += 1
                resolved = norm(target, cwd)
                if len(resolved) == 1:
                    cwd = resolved[0]
                continue
            if flag in value_flags and i < len(seg):
                i += 1
        if name in ("timeout", "taskset", "chrt") and i < len(seg):
            i += 1  # duration, cpu mask, priority
        if name == "env":
            while i < len(seg) and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", seg[i]):
                i += 1
    return seg[i:], cwd


# --- scanners --------------------------------------------------------------------------------------

def parse_args(args, value_flags, stop_flags=()):
    """Split argv into ([(flag, value)], [positionals]), honouring value flags, glued values and `--`."""
    opts, pos, i, rest = [], [], 0, False
    while i < len(args):
        a = args[i]
        if rest or a == "-" or not a.startswith("-"):
            pos.append(a)
        elif a == "--":
            rest = True
        elif a in stop_flags or a.split("=", 1)[0] in stop_flags:
            break
        elif a.startswith("--"):
            name, eq, val = a.partition("=")
            if not eq and name in value_flags:
                val = args[i + 1] if i + 1 < len(args) else ""
                i += 1
            opts.append((name, val or None))
        else:
            for j in range(1, len(a)):
                flag = "-" + a[j]
                if flag in stop_flags:
                    return opts, pos
                if flag in value_flags:
                    val = a[j + 1:]
                    if not val:
                        val = args[i + 1] if i + 1 < len(args) else ""
                        i += 1
                    opts.append((flag, val))
                    break
                opts.append((flag, None))
        i += 1
    return opts, pos


def scan_targets(prog, args, piped=False):
    """Paths the scanner would walk recursively ("." = its cwd), or [] when it is not a recursive scan."""
    prog = ALIASES.get(prog, prog)
    if prog == "find":
        i = 0
        while i < len(args):
            a = args[i]
            if a in ("-H", "-L", "-P") or a.startswith("-O"):
                i += 1
            elif a == "-D":
                i += 2
            elif a == "--":
                i += 1
                break
            else:
                break
        paths = []
        while i < len(args) and not args[i].startswith(("-", "(", "!", ",")):
            paths.append(args[i])
            i += 1
        return paths or ["."]
    if prog not in VALUE_FLAGS:
        return []
    opts, pos = parse_args(args, VALUE_FLAGS[prog], STOP_FLAGS.get(prog, ()))
    flags = {f for f, _ in opts}
    if prog == "ls":
        if "-R" not in flags and "--recursive" not in flags:
            return []
        return pos or ["."]
    if prog in ("du", "tree"):
        return pos or ["."]
    if prog == "grep":
        recursive = flags & {"-r", "-R", "--recursive", "--dereference-recursive"} or any(
            f in ("-d", "--directories") and v == "recurse" for f, v in opts)
        if not recursive:
            return []
    pattern_given = bool(flags & {"-e", "-f", "--regexp", "--file"})
    if prog == "rg" and flags & {"--files", "--type-list"}:
        pattern_given = True
    if prog == "fd":
        pattern_given = False  # fd's first positional is always the pattern
    paths = pos if pattern_given else pos[1:]
    if prog == "fd":
        base = next((v for f, v in opts if f == "--base-directory" and v), None)
        paths += [v for f, v in opts if f == "--search-path" and v]
        if base:
            paths = [p if p.startswith(("/", "~", "$")) else f"{base}/{p}" for p in paths] or [base]
    if not paths and piped and prog in ("rg", "ag"):
        return []  # reads the pipe, not the working directory
    return paths or ["."]


# --- check -----------------------------------------------------------------------------------------

def check(command, cwd, depth=0):
    """Return a block reason, or None when the command is fine."""
    cwd = cwd or os.getcwd()
    try:
        tokens = lex(command)
    except (ValueError, IndexError):
        return None  # unbalanced quotes: let the shell report it
    stack = [cwd]
    for event in events(tokens):
        kind = event[0]
        if kind == "push":
            stack.append(stack[-1])
            continue
        if kind == "pop":
            if len(stack) > 1:
                stack.pop()
            continue
        _, seg, piped, docs, subs = event
        seg, here = strip_wrappers(seg, stack[-1])
        if depth < 3:
            for sub in subs:
                reason = check(sub, here, depth + 1)
                if reason:
                    return reason
        if not seg:
            continue
        prog = os.path.basename(seg[0])
        args = seg[1:]
        if prog in ("cd", "pushd"):
            targets = [a for a in args if a not in ("-L", "-P", "-e", "-@", "--")]
            target = targets[0] if targets else "~"
            resolved = [] if target == "-" else norm(target, here)
            if len(resolved) == 1:
                stack[-1] = resolved[0]
            continue
        if prog in SHELLS and depth < 3:
            script = None
            for i, a in enumerate(args):
                if a.startswith("-") and not a.startswith("--") and "c" in a and i + 1 < len(args):
                    script = args[i + 1]
                    break
            bodies = [script] if script is not None else ["\n".join(d.body) for d in docs]
            for body in bodies:
                reason = check(body, here, depth + 1)
                if reason:
                    return reason
            continue
        for target in scan_targets(prog, args, piped):
            for path in norm(target, here):
                if is_forbidden(path):
                    return REASON.format(prog=prog, path=path)
    return None


# --- tests -----------------------------------------------------------------------------------------

CASES = [
    # blocked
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
    ("cat <<EOF > a\nx\nEOF\nfind / -name y", True),
    # council round 1: value flags, --, subshells, keywords, odd paths
    ("cd ~ && rg -t py foo", True),
    ("cd ~ && rg -g '*.ts' foo", True),
    ("cd ~ && fd -e rs foo", True),
    ("cd / && du -d 1", True),
    ("rg -- -foo /", True),
    ("find -- / -name x", True),
    ("rg --files /", True),
    ("rg --files ~", True),
    ("rg -g '*.ts' --files /mnt", True),
    ("grep -r -- -foo /", True),
    ("cd ~ && rg -m 1 foo", True),
    ("cd ~ && grep -r -e foo", True),
    ("find -D tree / -name x", True),
    ("! find / -name x", True),
    ("if grep -rq foo /; then echo hi; fi", True),
    ("find ~root -name x", True),
    ("rg foo ~bob", True),
    ("(echo hi); find / -name x", True),
    ("(cd /tmp && ls); find / -name x", True),
    ("(true); ls -R ~", True),
    ("cd -P / && find .", True),
    ("env -C / find . -name x", True),
    ("echo `find / -name x`", True),
    ("echo $(find / -name x)", True),
    ("grep -d recurse foo /", True),
    ("grep --directories=recurse foo ~", True),
    ("bash <<EOF\nfind / -name x\nEOF", True),
    ("bash -s <<'EOF'\nfind / -name x\nEOF", True),
    ("echo x # note\nfind / -name y", True),
    # council round 2: quotes, comments, globs, wrappers, heredoc cwd
    ("echo hi # don't\nfind / -name x", True),
    ('rg ";" /', True),
    ("grep -rn '|' /", True),
    ("du -sh /*/*", True),
    ("find /*/* -name x", True),
    ("rg foo /*/*", True),
    ("du -sh /mnt*", True),
    ("find /mnt* -name x", True),
    ("exec -a foo find / -name x", True),
    ("echo 'see <<EOF'\nfind / -name x", True),
    ("time { find /; }", True),
    ("bash -c $'find / -name x'", True),
    ('echo "$(find / -name x)"', True),
    ("cd / && bash <<EOF\nfind . -name x\nEOF", True),
    ("fd --base-directory ~ foo", True),
    ("cd ~ && du -sh 2>/dev/null", True),
    # council round 3: quotes inside substitutions, process substitution, escaped heredoc delimiter
    ("x=$(python3 -c 'print(1)'); find / -name x", True),
    ('find / -name $(echo "(x)")', True),
    ("(cd / && echo $(( (1+2) )) && find . -name x)", True),
    ("diff <(find / -name x) /dev/null", True),
    ("while read f; do echo $f; done < <(find / -name x)", True),
    ("cat <(rg foo ~)", True),
    ("cat <<\\EOF > a\nx\nEOF\nfind / -name y", True),
    ("echo \"$(printf ')'; find / -name x)\"", True),
    # allowed
    ("diff <(ls src) <(ls lib)", False),
    ("x=$(python3 -c 'print(1)'); rg foo src", False),
    ("ls -la # note; find /", False),
    ("cd ~/dev/proj && rg ';' src", False),
    ("fd --base-directory ~ foo dev/proj", False),
    ("rg foo ~/dev/*.go", False),
    ("rg foo src 2>/dev/null", False),
    ("find . -name x 2>&1 | head", False),
    ("echo $((1+2)); ls", False),
    ("cat <<< 'find / -name x'", False),
    ("cd $(go env GOROOT)/src && grep -rn foo --include=*.go .", False),
    ("grep -ril plane ~/.config/opencode* ~/.claude* 2>/dev/null", False),
    ("grep -rn foo $(rclone config file)", False),
    ("echo `find / -name x`", True),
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
    ("cd /; strings a | rg -i foo", False),
    ("rg -e / src", False),
    ("grep -r -e '/' src", False),
    ("grep -rn -e /home src", False),
    ("(cd ~ && ls) ; grep -rn foo .", False),
    ("(cd /tmp && ls) ; find .", False),
    ('echo "a\nfind" /', False),
    ("rg 'foo\nbar' src", False),
    ("cd - && find . -name x", False),
    ("fd -x rm {} \\; foo src", False),
    ("echo then find", False),
]


def run_tests():
    cwd = os.path.join(HOME, "dev", "proj")
    failed = 0
    for cmd, should_block in CASES:
        got = check(cmd, cwd) is not None
        if got != should_block:
            failed += 1
            print(f"FAIL {'block' if should_block else 'allow'} expected: {cmd!r}")
    extra = [
        (check("rg foo", HOME) is not None, "rg in ~ must block"),
        (check("find . -name x", "/mnt/superes") is not None, "find . on a disk root must block"),
        (check("cd - && find . -name x", "/") is not None, "cd - keeps the old cwd"),
        (check("cd ~ && rg ';' src", HOME) is None, "quoted ; is a pattern, src is the path"),
        (check("cd ~/dev/proj && bash <<EOF\nfind . -name x\nEOF", HOME) is None, "heredoc runs in the cd target"),
    ]
    for ok, label in extra:
        if not ok:
            failed += 1
            print(f"FAIL {label}")
    total = len(CASES) + len(extra)
    print(f"{total - failed}/{total} passed")
    return 1 if failed else 0


# --- entry -----------------------------------------------------------------------------------------

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "check"
    if mode == "test":
        sys.exit(run_tests())
    try:
        if mode == "claude":
            data = json.load(sys.stdin)
            tool_input = data.get("tool_input") if isinstance(data, dict) else None
            command = tool_input.get("command") if isinstance(tool_input, dict) else None
            cwd = data.get("cwd") if isinstance(data.get("cwd"), str) else None
            reason = check(command, cwd) if isinstance(command, str) else None
            if reason:
                print(reason, file=sys.stderr)
                sys.exit(2)
            sys.exit(0)
        if mode == "antigravity":
            data = json.load(sys.stdin)
            call = data.get("toolCall") if isinstance(data, dict) else None
            args = call.get("args") if isinstance(call, dict) else None
            args = args if isinstance(args, dict) else {}
            command = args.get("CommandLine") or args.get("commandLine")
            workspaces = data.get("workspacePaths") if isinstance(data.get("workspacePaths"), list) else []
            cwd = next((c for c in (args.get("Cwd"), args.get("cwd"), data.get("cwd"), *workspaces[:1])
                        if isinstance(c, str) and c), None)
            reason = check(command, cwd) if isinstance(command, str) else None
            if reason:
                print(json.dumps({"decision": "deny", "reason": reason}))
            sys.exit(0)
        if mode == "check":
            argv = sys.argv[2:]
            cwd = argv[argv.index("--cwd") + 1] if "--cwd" in argv[:-1] else None
            reason = check(sys.stdin.read(), cwd)
            if reason:
                print(reason)
                sys.exit(1)
            sys.exit(0)
    except SystemExit:
        raise
    except Exception:
        sys.exit(0)  # never break the harness on input we can't read
    print(__doc__, file=sys.stderr)
    sys.exit(64)


if __name__ == "__main__":
    main()
