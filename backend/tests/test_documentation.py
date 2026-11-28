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
