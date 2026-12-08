"""PreToolUse hook (Bash): block dangerous shell and git commands. Exit 2 = block."""
import json
import os
import re
import subprocess
import sys

PROTECTED = {"main", "master"}


def current_branch() -> str:
    try:
        out = subprocess.run(
            ["git", "symbolic-ref", "--short", "HEAD"],
            cwd=os.environ.get("CLAUDE_PROJECT_DIR") or None,
            capture_output=True,
            text=True,
            timeout=5,
        )
        return out.stdout.strip()
    except Exception:
        return ""


def check_push(args: str) -> str | None:
    tokens = args.split()
    positional = [t for t in tokens if not t.startswith("-")]
    for t in tokens:
        if t in ("--force", "-f") or t.startswith("--force-with-lease") or t.startswith("--force="):
            return "force-push is blocked"
        if re.fullmatch(r"-[a-zA-Z]*f[a-zA-Z]*", t):
            return "force-push is blocked"
    for p in positional:
        if p.startswith("+"):
            return "force-push (+ref) is blocked"
        ref = p.split(":")[-1].removeprefix("refs/heads/")
        if ref in PROTECTED:
            return "push to main/master is blocked"
    if len(positional) < 2 and current_branch() in PROTECTED:
        return "bare push on main/master is blocked: give remote + feature branch"
    return None


RULES = [
    (r"\bgit\s+reset\s+(?:[^;&|\n]*\s)?--hard\b", "git reset --hard is blocked"),
    (r"\bgit\s+clean\b[^;&|\n]*\s-[a-zA-Z]*f", "git clean -f is blocked"),
    (r"\bgit\s+branch\s+(?:[^;&|\n]*\s)?-D\b", "git branch -D is blocked"),
    (r"\bgit\s+checkout\s+(?:--\s+)?\.(?:\s|$)", "git checkout . is blocked"),
    (r"\bgit\s+restore\s+(?:[^;&|\n]*\s)?\.(?:\s|$)", "git restore . is blocked"),
    (r"--no-verify\b", "--no-verify is blocked"),
    (r"\brm\s+(?:-\S+\s+)*-[a-zA-Z]*(?:r[a-zA-Z]*f|f[a-zA-Z]*r)[a-zA-Z]*\b", "rm -rf is blocked"),
    (r"\brm\s+(?:-\S+\s+)*--recursive\b", "rm --recursive is blocked"),
    (r"\bRemove-Item\b[^;&|\n]*-Recurse[^;&|\n]*-Force|\bRemove-Item\b[^;&|\n]*-Force[^;&|\n]*-Recurse", "Remove-Item -Recurse -Force is blocked"),
    (r"\b(?:curl|wget)\b[^|;&\n]*\|\s*(?:sudo\s+)?(?:ba|z)?sh\b", "download piped to a shell is blocked"),
    (r"\b(?:iwr|irm|Invoke-WebRequest|Invoke-RestMethod)\b[^|;&\n]*\|\s*(?:iex|Invoke-Expression)\b", "download piped to iex is blocked"),
    (r"\b(?:cat|type|more|less|head|tail|Get-Content|gc)\b[^|;&\n]*\.env(?!\.example)(?:\.\w+)?(?=[\s\"']|$)", "reading .env is blocked"),
]


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    cmd = (data.get("tool_input") or {}).get("command", "")
    if not cmd:
        return 0
    for pattern, message in RULES:
        if re.search(pattern, cmd):
            print(f"BLOCKED: {message}", file=sys.stderr)
            return 2
    for m in re.finditer(r"\bgit\s+push\b([^;&|\n]*)", cmd):
        problem = check_push(m.group(1))
        if problem:
            print(f"BLOCKED: {problem}", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
