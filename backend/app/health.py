from collections.abc import Callable

from app.db import check_database
from app.storage import check_storage

CHECKS: dict[str, Callable[[], None]] = {"database": check_database, "storage": check_storage}


def run_checks() -> dict[str, dict[str, str]]:
    results: dict[str, dict[str, str]] = {}
    for name, check in CHECKS.items():
        try:
            check()
        except Exception as exc:
            results[name] = {"status": "error", "detail": type(exc).__name__}
        else:
            results[name] = {"status": "ok"}
    return results
