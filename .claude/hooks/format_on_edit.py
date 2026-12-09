"""PostToolUse hook (Edit|Write|MultiEdit): format + lint the edited file.
Does nothing if the tool chain is not installed yet. Exit 2 + output if lint errors remain."""
import json
import os
import subprocess
import sys


def run(cmd: list[str], cwd: str) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=120)


def exe(base: str, *names: str) -> str | None:
    for n in names:
        p = os.path.join(base, n)
        if os.path.exists(p):
            return p
    return None


def inside(path: str, root: str) -> bool:
    a, b = os.path.normcase(os.path.realpath(path)), os.path.normcase(os.path.realpath(root))
    return a.startswith(b + os.sep)


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    path = (data.get("tool_input") or {}).get("file_path", "")
    project = os.environ.get("CLAUDE_PROJECT_DIR", "")
    if not path or not project or not os.path.exists(path):
        return 0

    ext = os.path.splitext(path)[1].lower()
    try:
        if ext == ".py":
            backend = os.path.join(project, "backend")
            if not inside(path, backend):
                return 0
            ruff = exe(os.path.join(backend, ".venv"), "Scripts/ruff.exe", "bin/ruff")
            if not ruff:
                return 0
            run([ruff, "format", path], backend)
            res = run([ruff, "check", "--fix", path], backend)
        elif ext in (".ts", ".tsx", ".js", ".jsx"):
            frontend = os.path.join(project, "frontend")
            if not inside(path, frontend):
                return 0
            biome = exe(os.path.join(frontend, "node_modules", ".bin"), "biome.cmd", "biome")
            if not biome:
                return 0
            res = run([biome, "check", "--write", path], frontend)
        else:
            return 0
    except Exception:
        return 0

    if res.returncode != 0:
        print((res.stdout + res.stderr).strip(), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
