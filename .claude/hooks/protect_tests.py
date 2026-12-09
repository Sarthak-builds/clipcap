"""PreToolUse hook (Edit|Write|MultiEdit): block deleting tests or adding skip/xfail/only."""
import json
import os
import re
import sys

TEST_PATH = re.compile(
    r"(^|/)tests?/|(^|/)test_[^/]*\.py$|_test\.py$|\.(test|spec)\.(ts|tsx|js|jsx)$"
)
TEST_FUNC = re.compile(r"(?m)^\s*(?:async\s+)?def\s+test_|\b(?:it|test)(?:\.\w+)?\s*\(")
SKIP_MARK = re.compile(
    r"pytest\.mark\.(?:skip|skipif|xfail)|pytest\.skip\(|unittest\.skip"
    r"|\b(?:it|test|describe)\.(?:skip|only|todo)\b|\bxit\s*\("
)


def inside_project(path: str) -> bool:
    root = os.environ.get("CLAUDE_PROJECT_DIR")
    if not root:
        return False
    a = os.path.normcase(os.path.realpath(path))
    b = os.path.normcase(os.path.realpath(root))
    return a == b or a.startswith(b + os.sep)


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    ti = data.get("tool_input") or {}
    path = ti.get("file_path", "")
    if not path or not inside_project(path):
        return 0
    if not TEST_PATH.search(path.replace("\\", "/")):
        return 0

    if "edits" in ti:
        old = "\n".join(e.get("old_string", "") for e in ti["edits"])
        new = "\n".join(e.get("new_string", "") for e in ti["edits"])
    elif "old_string" in ti:
        old, new = ti.get("old_string", ""), ti.get("new_string", "")
    else:
        new = ti.get("content", "")
        try:
            with open(path, encoding="utf-8") as f:
                old = f.read()
        except OSError:
            old = ""

    if len(TEST_FUNC.findall(new)) < len(TEST_FUNC.findall(old)):
        print("BLOCKED: this edit removes test functions. Do not delete tests.", file=sys.stderr)
        return 2
    if len(SKIP_MARK.findall(new)) > len(SKIP_MARK.findall(old)):
        print("BLOCKED: this edit adds a skip/xfail/only marker. Fix the test instead.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
