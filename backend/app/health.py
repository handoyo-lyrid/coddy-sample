"""The checks behind GET /api/health."""
from collections.abc import Callable

from app.db import check_database
from app.storage import check_storage

# Each entry is the name shown in the answer and a function that raises when that dependency
# cannot be reached; a new dependency gets a check by adding an entry here.
CHECKS: dict[str, Callable[[], None]] = {"database": check_database, "storage": check_storage}


def run_checks() -> dict[str, dict[str, str]]:
    """Run every check and return one result per name: {"status": "ok"}, or
    {"status": "error", "detail": "<name of the exception class>"}.

    Only the class name is reported, never the exception's message, because a message can
    contain host names or credentials.
    """
    results: dict[str, dict[str, str]] = {}
    for name, check in CHECKS.items():
        try:
            check()
        except Exception as exc:
            results[name] = {"status": "error", "detail": type(exc).__name__}
        else:
            results[name] = {"status": "ok"}
    return results
