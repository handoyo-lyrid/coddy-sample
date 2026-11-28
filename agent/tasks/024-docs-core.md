# 024: Document the core backend modules

## Goal
Five backend modules written early in the project have no documentation at all: `config.py`, `db.py`, `storage.py`, `health.py` and `main.py`. This task adds a docstring to each module and to every class and function in them, and adds a test that fails when a backend module, class or function has no docstring. The code itself does not change: after this task the backend behaves exactly as before.

## Context
- Whoever continues this project, a person or an agent, has only what is on the page. A docstring here says what the thing is for and, where the code alone does not show it, why it is the way it is. The "why" for each item is given below; put it into the docstring in your own plain words.
- Follow "Documentation style" in the coder guide for Python, and imitate `backend/app/delivery.py`: a one-line module docstring as the very first line of the file; for each function one summary sentence in the imperative, then more sentences only where there is something to add; one `Raises ...` sentence per error; no `Args:` or `Returns:` headings.
- The new test reads the source files with Python's `ast` module. For now it skips the files in its set `NOT_YET_DOCUMENTED`; later tasks document those and take them out of the set.
- **Only docstrings and comments may be added.** Do not change, add, remove, rename or reorder any code, import or blank line between statements. The supervisor compares the code with all documentation removed, before and after; any difference fails the task.

## Files

### Change `backend/app/config.py`
Add docstrings that say this:

| Where | What the docstring must say |
|---|---|
| Module | The backend's settings, read from environment variables. |
| class `Settings` | One field per environment variable; the variable's name is the field's name in capitals (`POSTGRES_USER` fills `postgres_user`). Fields without a default must be set, and Docker Compose sets them from `.env.example` and `.env`. Other environment variables in the container are ignored. `upload_part_size_bytes` is the size of one part of an upload (16 MiB); every part except the last has exactly this size. |
| property `database_url` | Return the SQLAlchemy URL for the database, for the psycopg 3 driver. It is built with `URL.create` so that special characters in the password need no escaping. |
| `get_settings` | Return the settings, read once per process and then reused. A test that wants other values must set the environment variables before the first call. |

### Change `backend/app/db.py`

| Where | What the docstring must say |
|---|---|
| Module | The database engine, sessions, and the database health check. |
| `get_engine` | Return the one engine of this process. `pool_pre_ping` replaces a connection the database has closed instead of failing a request with it. The connect timeout of 3 seconds keeps the health check quick when the database is down. |
| `check_database` | Run `SELECT 1`. Raises whatever the driver raises when the database cannot be reached. Used by the health check. |
| `get_session_factory` | Return the one session factory of this process. `expire_on_commit=False` keeps objects readable after a commit, because request handlers return them after committing. |
| `get_session` | FastAPI dependency: yield a session for one request and close it afterwards. It does not commit; the handler commits when it has changed something. |

### Change `backend/app/storage.py`

| Where | What the docstring must say |
|---|---|
| Module | The object storage client (S3 API, served by RustFS), creating the bucket, and the storage health check. |
| `get_s3_client` | Return the one S3 client of this process. Path-style addressing is used because the store is reached under one host name, not under a name per bucket. The timeouts are short and nothing is retried, so that the health check answers within seconds when the store is down. |
| `ensure_bucket` | Create the application's bucket if it does not exist. Called once when the backend starts. Raises `ClientError` for every other problem, for example wrong credentials, and whatever the client raises when the store cannot be reached; the backend then does not start. |
| `check_storage` | Ask the store for the application's bucket. Raises when the store cannot be reached or the bucket is missing. Used by the health check. |

### Change `backend/app/health.py`

| Where | What to add |
|---|---|
| Module | Docstring: the checks behind `GET /api/health`. |
| `CHECKS` | A `#` comment on the line above it (a constant cannot have a docstring): each entry is the name shown in the answer and a function that raises when that dependency cannot be reached; a new dependency gets a check by adding an entry here. |
| `run_checks` | Docstring: run every check and return one result per name: `{"status": "ok"}`, or `{"status": "error", "detail": "<name of the exception class>"}`. Only the class name is reported, never the exception's message, because a message can contain host names or credentials. |

### Change `backend/app/main.py`

| Where | What the docstring must say |
|---|---|
| Module | The FastAPI application: what happens at startup, the routers, and the health endpoint. |
| `lifespan` | Runs once before the first request is served: make sure the storage bucket exists. If that fails the application does not start, so a wrong storage setup shows up at once and not on the first upload. |
| `get_health` | Report whether the database and the object storage can be reached. Answers 200 with `"status": "ok"` when every check passes and 503 with `"status": "degraded"` when one fails; `checks` holds the result of each check. |

### Create `backend/tests/test_documentation.py`
Exactly this content:

```python
"""Checks that the backend code is documented: every module, class and function has a docstring."""

import ast
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent

# Files that are not documented yet. Later tasks take names out of this set until it is empty.
# Never add a name to it: new code is documented when it is written.
NOT_YET_DOCUMENTED = {
    "app/jobqueue.py",
    "app/media.py",
    "app/models.py",
    "app/schemas.py",
    "app/videos.py",
    "tests/clips.py",
    "tests/conftest.py",
}


def checked_files() -> list[str]:
    """Return the files that must be documented, as paths relative to the backend folder.

    These are every module of the application that is not empty, and the two helper modules of the
    tests. Test files themselves are not checked: a test's name says what it tests.
    """
    names = [f"app/{path.name}" for path in sorted((BACKEND_DIR / "app").glob("*.py")) if path.stat().st_size > 0]
    names += ["tests/clips.py", "tests/conftest.py"]
    return [name for name in names if name not in NOT_YET_DOCUMENTED]


def undocumented(name: str) -> list[str]:
    """Return one line for the module and for each class and function in the file that has no docstring."""
    tree = ast.parse((BACKEND_DIR / name).read_text(encoding="utf-8"))
    missing = []
    if ast.get_docstring(tree) is None:
        missing.append(f"{name}: the module itself")
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and ast.get_docstring(node) is None:
            missing.append(f"{name}:{node.lineno}: {node.name}")
    return missing


@pytest.mark.parametrize("name", checked_files())
def test_every_module_class_and_function_has_a_docstring(name: str) -> None:
    assert undocumented(name) == []


def test_the_check_looks_at_the_application() -> None:
    """Guard against the check passing because it looked in the wrong folder."""
    files = checked_files()
    assert "app/main.py" in files
    assert "app/worker.py" in files
    assert len(files) >= 8
```

## Examples
`get_engine` in `backend/app/db.py` after this task (the code lines are the ones that are there now):

```python
@functools.lru_cache
def get_engine() -> Engine:
    """Return the one database engine of this process.

    pool_pre_ping replaces a connection that the database has closed instead of failing a request
    with it. The connect timeout of 3 seconds keeps the health check quick when the database is down.
    """
    return create_engine(
        get_settings().database_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 3},
    )
```

## Constraints
- Python 3.13. No new dependencies.
- Lines are at most 110 characters long.
- Do not create or change any file other than the six named above and your report. In particular do not change `backend/tests/conftest.py`, any other test, or any other module under `backend/app/`.
- Do not copy any value from `.env.example` into a docstring.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q tests/test_documentation.py`: exit code 0, and the last line of the output contains `9 passed`. (With the test file in place and the five modules not yet documented, it reports 5 failed.)
- `docker compose run --rm backend pytest -q`: exit code 0, and the last line of the output contains `123 passed`. (Before this task it reports `114 passed`.)
