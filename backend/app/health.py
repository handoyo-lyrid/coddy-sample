from collections.abc import Callable

CHECKS: dict[str, Callable[[], None]] = {}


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
