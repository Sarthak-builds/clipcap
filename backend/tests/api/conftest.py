import importlib.util

# The routes need the optional `api` extra. Core CI without it skips them.
collect_ignore = ["test_routes.py"] if importlib.util.find_spec("fastapi") is None else []
