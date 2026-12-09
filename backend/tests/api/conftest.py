import importlib.util

# The routes need the optional `api` extra (and the agent routes the `agent` extra).
# Core CI without them skips these files.
collect_ignore: list[str] = []
if importlib.util.find_spec("fastapi") is None:
    collect_ignore += ["test_routes.py", "test_agent_routes.py"]
elif importlib.util.find_spec("langgraph") is None:
    collect_ignore += ["test_agent_routes.py"]
