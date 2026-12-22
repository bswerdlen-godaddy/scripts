#!/usr/bin/env python3
"""PreToolUse hook for Bash: allow-list for the jenkins_cli and jenkins_status wrappers.

Reads the hook JSON on stdin. Commands that never mention jenkins_cli,
jenkins_status or jenkins-cli are left alone (no output, exit 0, so the normal
permission flow applies). Commands that do mention them are denied unless every
invocation passes the allow-list. Deny is emitted as hookSpecificOutput JSON on
stdout with exit 0. A silent exit never approves a call.

Stdlib only. Fails closed on parse errors for anything mentioning jenkins.
This is a lexical guard, not a sandbox: see README.md for what it cannot close.
"""
from __future__ import annotations

import json
import re
import sys

CLI_ALLOW = frozenset({
    "list-jobs", "get-view", "get-job", "console", "list-changes", "build",
    "stop-builds", "clear-queue", "restart-from-stage",
    "keep-build", "set-build-description", "set-build-display-name",
    "help", "who-am-i", "version",
})
STATUS_ALLOW = frozenset({"status", "running", "queue", "stages"})

DYN = "\x00"  # marks a part of a word that is only known at run time

MENTION = re.compile(r"jenkins[_-](cli|status)", re.IGNORECASE)
SECRET_RE = re.compile(
    r"environ|password-store|\.gnupg|/dev/(tcp|udp)"
    r"|jenkins_(url|user|username|user_id|api_token|password|token)\b", re.IGNORECASE)
SECRET_WORDS = frozenset({"pass", "gpg", "gpg2", "gpg-agent", "printenv", "env"})
NET_WORDS = frozenset({
    "curl", "wget", "nc", "ncat", "netcat", "socat", "telnet", "ssh", "scp",
    "sftp", "ftp", "rsync", "openssl", "python", "python3", "perl", "ruby",
    "node", "php", "lua", "xxd", "base64",
})
SHELLS = frozenset({"bash", "sh", "zsh", "dash", "ksh", "ash"})
PREFIXES = frozenset({
    "command", "builtin", "exec", "time", "nohup", "nice", "noglob", "!", "{",
    "}", "then", "do", "else", "elif", "if", "while", "until", "coproc",
})
# Commands that only read or move files; a jenkins_* word as their argument is a file name.
SAFE_ARG = frozenset({
    "rg", "grep", "egrep", "fgrep", "ls", "cat", "head", "tail", "which", "type",
    "whereis", "wc", "file", "stat", "tree", "less", "more", "bat", "batcat",
    "git", "chmod", "cp", "mv", "touch", "mkdir", "shellcheck", "diff", "difft",
    "tokei", "realpath", "dirname", "basename", "ruff", "black",
})


class ParseError(Exception):
    pass


class Cmd:
    __slots__ = ("piped_in", "redirs", "stdin", "words")

    def __init__(self):
        self.words: list[str] = []
        self.piped_in = False
        self.stdin = False
        self.redirs: list[str] = []


def base(w: str) -> str:
    return w.rsplit("/", 1)[-1].lower()


def is_dyn(w: str) -> bool:
    return DYN in w


class Lexer:
    """Small shell lexer: quotes, escapes, $(), backticks, ANSI-C strings, redirects."""

    def __init__(self, out: list[Cmd], depth: int = 0):
        self.out = out
        self.depth = depth
        if depth > 8:
            raise ParseError("nesting too deep")

    def scan(self, s: str) -> None:
        n = len(s)
        i = 0
        cmd = Cmd()
        parts: list[str] = []
        started = False
        redir: str | None = None  # pending redirect: "in", "out", "heredoc"
        next_piped = False

        def end_word():
            nonlocal started, redir
            if not started:
                return
            w = "".join(parts)
            parts.clear()
            started = False
            if redir is not None:
                cmd.redirs.append(w)
            if redir == "in":
                if w != "/dev/null":
                    cmd.stdin = True
            elif redir == "heredoc":
                cmd.stdin = True
            elif redir is None:
                cmd.words.append(w)
            redir = None

        def end_cmd(piped=False):
            nonlocal cmd, next_piped
            end_word()
            if cmd.words or cmd.stdin or cmd.redirs:
                self.out.append(cmd)
            cmd = Cmd()
            cmd.piped_in = next_piped = piped

        while i < n:
            c = s[i]
            if c in " \t":
                end_word()
                i += 1
            elif c == "\n":
                end_cmd()
                i += 1
            elif c == "#" and not started:
                while i < n and s[i] != "\n":
                    i += 1
            elif c == "\\":
                if i + 1 < n:
                    if s[i + 1] != "\n":
                        parts.append(s[i + 1])
                        started = True
                    i += 2
                else:
                    i += 1
            elif c == "'":
                j = s.find("'", i + 1)
                if j < 0:
                    raise ParseError("unterminated single quote")
                parts.append(s[i + 1:j])
                started = True
                i = j + 1
            elif c == '"':
                i = self._dquote(s, i, parts)
                started = True
            elif c == "`":
                j = self._backtick_end(s, i)
                Lexer(self.out, self.depth + 1).scan(s[i + 1:j])
                parts.append(DYN)
                started = True
                i = j + 1
            elif c == "$":
                i = self._dollar(s, i, parts)
                started = True
            elif c in ";()":
                end_cmd()
                i += 1
            elif c == "|":
                end_cmd(piped=True)
                i += 1
                if i < n and s[i] in "|&":
                    # '||' is a list separator, not a pipe
                    if s[i] == "|":
                        cmd.piped_in = False
                    i += 1
            elif c == "&":
                if i + 1 < n and s[i + 1] == ">":
                    end_word()
                    redir = "out"
                    i += 2
                    if i < n and s[i] == ">":
                        i += 1
                else:
                    end_cmd()
                    i += 1
                    if i < n and s[i] == "&":
                        i += 1
            elif c in "<>":
                # a bare fd number just before the operator is not a word
                if started and "".join(parts).isdigit():
                    parts.clear()
                    started = False
                else:
                    end_word()
                if s.startswith("<(", i) or s.startswith(">(", i):
                    j = self._paren_end(s, i + 1)
                    Lexer(self.out, self.depth + 1).scan(s[i + 2:j])
                    parts.append(DYN)
                    started = True
                    i = j + 1
                    continue
                if s.startswith("<<<", i):
                    redir, i = "heredoc", i + 3
                elif s.startswith("<<", i):
                    redir, i = "heredoc", i + 2
                    if i < n and s[i] == "-":
                        i += 1
                    # heredoc body lines are parsed below as ordinary commands (conservative)
                elif c == "<":
                    redir, i = "in", i + 1
                    if i < n and s[i] == ">":
                        i += 1
                else:
                    redir, i = "out", i + 1
                    if i < n and s[i] in ">|&":
                        i += 1
            else:
                parts.append(c)
                started = True
                i += 1
        end_cmd()

    # helpers -----------------------------------------------------------
    def _paren_end(self, s: str, i: int) -> int:
        """s[i] == '('; return index of the matching ')'."""
        depth = 0
        n = len(s)
        j = i
        while j < n:
            c = s[j]
            if c == "\\":
                j += 2
                continue
            if c == "'":
                k = s.find("'", j + 1)
                if k < 0:
                    raise ParseError("unterminated quote in substitution")
                j = k + 1
                continue
            if c == '"':
                j = self._dquote_end(s, j) + 1
                continue
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    return j
            j += 1
        raise ParseError("unterminated substitution")

    def _dquote_end(self, s: str, i: int) -> int:
        j = i + 1
        n = len(s)
        while j < n:
            c = s[j]
            if c == "\\":
                j += 2
                continue
            if c == '"':
                return j
            if c == "$" and s.startswith("$(", j):
                j = self._paren_end(s, j + 1) + 1
                continue
            if c == "`":
                j = self._backtick_end(s, j) + 1
                continue
            j += 1
        raise ParseError("unterminated double quote")

    def _backtick_end(self, s: str, i: int) -> int:
        j = i + 1
        while j < len(s):
            if s[j] == "\\":
                j += 2
                continue
            if s[j] == "`":
                return j
            j += 1
        raise ParseError("unterminated backtick")

    def _dquote(self, s: str, i: int, parts: list[str]) -> int:
        end = self._dquote_end(s, i)
        j = i + 1
        buf: list[str] = []
        while j < end:
            c = s[j]
            if c == "\\" and j + 1 < end and s[j + 1] in '"\\$`\n':
                if s[j + 1] != "\n":
                    buf.append(s[j + 1])
                j += 2
            elif c == "$":
                tmp: list[str] = []
                j = self._dollar(s, j, tmp, limit=end)
                buf.append("".join(tmp))
            elif c == "`":
                k = self._backtick_end(s, j)
                Lexer(self.out, self.depth + 1).scan(s[j + 1:k])
                buf.append(DYN)
                j = k + 1
            else:
                buf.append(c)
                j += 1
        parts.append("".join(buf))
        return end + 1

    def _dollar(self, s: str, i: int, parts: list[str], limit: int | None = None) -> int:
        n = limit if limit is not None else len(s)
        if s.startswith("$(", i):
            j = self._paren_end(s, i + 1)
            Lexer(self.out, self.depth + 1).scan(s[i + 2:j])
            parts.append(DYN)
            return j + 1
        if s.startswith("${", i):
            j = s.find("}", i)
            if j < 0:
                raise ParseError("unterminated ${")
            parts.append(DYN)
            return j + 1
        if s.startswith("$'", i):
            j = i + 2
            buf: list[str] = []
            while j < n and s[j] != "'":
                if s[j] == "\\" and j + 1 < n:
                    m = re.match(r"\\(x[0-9a-fA-F]{1,2}|u[0-9a-fA-F]{1,4}|U[0-9a-fA-F]{1,8}|[0-7]{1,3})", s[j:])
                    if m:
                        g = m.group(1)
                        buf.append(chr(int(g[1:], 16)) if g[0] in "xuU" else chr(int(g, 8)))
                        j += len(m.group(0))
                        continue
                    esc = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", "'": "'", '"': '"'}
                    buf.append(esc.get(s[j + 1], s[j + 1]))
                    j += 2
                    continue
                buf.append(s[j])
                j += 1
            if j >= n:
                raise ParseError("unterminated $'")
            parts.append("".join(buf))
            return j + 1
        if s.startswith('$"', i):
            return self._dquote(s, i + 1, parts) if limit is None else i + 1
        m = re.match(r"\$([A-Za-z_][A-Za-z0-9_]*|[0-9@*#?$!-])", s[i:n])
        if m:
            parts.append(DYN)
            return i + len(m.group(0))
        parts.append("$")
        return i + 1


class Analyzer:
    def __init__(self):
        self.cmds: list[Cmd] = []
        self.reasons: list[str] = []
        self.pending: list[str] = []  # nested scripts (bash -c / eval)
        self.gm = False  # any jenkins_* name anywhere in the command

    def deny(self, why: str) -> None:
        if why not in self.reasons:
            self.reasons.append(why)

    def analyze(self, command: str) -> None:
        Lexer(self.cmds).scan(command)
        self.gm = any(MENTION.search(w) for c in self.cmds for w in c.words + c.redirs)
        idx = 0
        while True:
            while idx < len(self.cmds):
                self.classify(self.cmds[idx])
                idx += 1
            if not self.pending:
                break
            script = self.pending.pop(0)
            Lexer(self.cmds).scan(script)
        if not any(MENTION.search(w) for c in self.cmds for w in c.words + c.redirs):
            self.reasons.clear()
            return
        if SECRET_RE.search(command):
            self.deny("references credentials or the environment (pass/gpg/env/printenv/JENKINS_* values)")
        for c in self.cmds:
            for w in c.words + c.redirs:
                wl = w.lower()
                if base(w) in SECRET_WORDS or SECRET_RE.search(w):
                    self.deny("references credentials or the environment (pass/gpg/env/printenv/JENKINS_* values)")
                if base(w) in NET_WORDS:
                    self.deny(f"'{base(w)}' in a command that uses jenkins_cli (possible exfiltration); run it separately")
                if "jenkins-cli" in wl and base(w) != "jenkins-cli" or base(w) == "jenkins-cli":
                    self.deny("direct jenkins-cli use is not allowed; use jenkins_cli")

    # per simple command ------------------------------------------------
    def classify(self, c: Cmd) -> None:
        words = c.words
        has_mention = any(MENTION.search(w) for w in words + c.redirs)
        # strip env assignments and prefixes
        i = 0
        while i < len(words) and (re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", words[i]) or words[i] in PREFIXES):
            i += 1
        if i >= len(words):
            if has_mention:
                self.deny("jenkins_* name used in an assignment or bare construct")
            return
        name = base(words[i])
        rest = words[i + 1:]
        if c.piped_in and self.gm and (name in SHELLS or name in ("eval", "xargs", "source", ".")):
            self.deny("piping output into a shell, eval or xargs in a command that uses jenkins_*")
        if is_dyn(words[i]):
            if self.gm or any("jenkins" in w.lower() for w in words):
                self.deny("command name built at run time in a command that mentions jenkins")
            return
        if name in ("jenkins_cli",):
            self.check_cli(c, rest)
        elif name == "jenkins_status":
            self.check_status(rest)
        elif name in SHELLS:
            self.check_shell(c, rest, has_mention)
        elif name == "eval":
            if any(is_dyn(w) for w in rest):
                if self.gm:
                    self.deny("eval with run-time content in a command that mentions jenkins")
            else:
                self.pending.append(" ".join(rest))
        elif name in ("source", "."):
            if has_mention:
                self.deny("sourcing a file in a command that mentions jenkins")
        elif has_mention and (name not in SAFE_ARG or any(re.search(r"[\s!;|&]", w) and MENTION.search(w) for w in words)):
            # a bare mention as an argument of a read-only command is allowed (e.g. rg jenkins_cli)
            self.deny(f"jenkins_* name used as an argument of '{name}'")

    def check_shell(self, c: Cmd, rest: list[str], has_mention: bool) -> None:
        script = None
        k = 0
        while k < len(rest):
            w = rest[k]
            if w.startswith("-") and not w.startswith("--") and "c" in w[1:]:
                if k + 1 < len(rest):
                    script = rest[k + 1]
                break
            if not w.startswith("-"):
                break
            k += 1
        if script is not None:
            if not is_dyn(script):
                self.pending.append(script)
            elif self.gm:
                self.deny("shell -c script built at run time in a command that mentions jenkins")
        elif has_mention or self.gm:  # script file or stdin: contents unknown
            self.deny("shell reading a script from a file or stdin in a command that mentions jenkins")

    def check_status(self, rest: list[str]) -> None:
        r = list(rest)
        if r and r[0] == "--json":
            r = r[1:]
        if not r or is_dyn(r[0]) or r[0] not in STATUS_ALLOW:
            self.deny("jenkins_status subcommand not allowed (allowed: status, running, queue, stages; --json goes first)")

    def check_cli(self, c: Cmd, rest: list[str]) -> None:
        if not rest:
            self.deny("jenkins_cli needs an allowed subcommand (try: jenkins_cli help)")
            return
        sub = rest[0]
        if is_dyn(sub) or sub not in CLI_ALLOW:
            shown = "<run-time value>" if is_dyn(sub) else sub
            self.deny(f"jenkins_cli subcommand '{shown}' is not on the allow-list (options before the subcommand are not allowed either)")
            return
        args = rest[1:]
        if c.piped_in or c.stdin:
            self.deny("stdin (pipe, <, heredoc, here-string) into jenkins_cli is not allowed")
        if sub in ("set-build-description", "set-build-display-name"):
            if any(a in ("=", "-") for a in args):
                self.deny(f"{sub} reading its value from stdin ('=' or '-') is not allowed")
        elif sub in ("console", "build"):
            for a in args:
                if re.match(r"^-[A-Za-z]*f", a) and not a.startswith("--") and a != "-format":
                    self.deny(f"{sub} -f (follow) does not work through the buffered wrapper; use jenkins_status to poll")
                if sub == "build" and re.match(r"^-[A-Za-z]*s", a) and not a.startswith("--"):
                    self.deny("build -s blocks until the build ends and cancels it on interrupt; use -w and poll with jenkins_status")


def decide(command: str) -> list[str]:
    """Return a list of deny reasons; empty means 'no objection'."""
    a = Analyzer()
    try:
        a.analyze(command)
    except (ParseError, RecursionError) as e:
        if MENTION.search(command) or "jenkins" in command.lower():
            return [f"could not parse a command that mentions jenkins ({e}); failing closed"]
        return []
    return a.reasons


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except (ValueError, OSError):
        return 0  # not our payload; do not interfere
    if data.get("tool_name") != "Bash":
        return 0
    command = (data.get("tool_input") or {}).get("command")
    if not isinstance(command, str):
        return 0
    reasons = decide(command)
    if reasons:
        msg = "claude-jenkins allow-list: " + "; ".join(reasons)
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": msg,
        }}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
