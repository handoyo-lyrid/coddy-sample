# Coder guide

Standing instructions from the supervisor for this project. The coder reads this at the start of every task, and every item applies to every task unless the spec says otherwise.

The supervisor maintains this file. The coder never edits it.

## Always

1. Run every command exactly as the spec writes it, from the repository root. Everything runs in containers through `docker compose`. Never run `python`, `pip`, `pytest`, `alembic`, `node`, `npm` or `ffmpeg` directly on the host: the host has other versions, and what they leave on disk (`node_modules`, `dist`, `__pycache__`) does not belong in the repository.
2. Rebuild before you test: `docker compose build backend` before backend tests, `docker compose build frontend-test` before frontend tests. Tests run from the built image, not from the folders on disk, so without a rebuild you test the old code.
3. Read files with your read tool and change them with your file editing tool, not with shell commands such as `cat` or `type`. If the editing tool has not changed the file after two tries, stop trying it. Do not send filler commands such as `echo` while you wait for it to work: every one costs money and none helps. Write the file through the shell with the patterns under "Writing a file through the shell" below, then carry on with the task and say in your report that you used them.
4. Write every file with LF line endings, no byte-order mark, ASCII characters only, and exactly one newline at the end.
5. When the spec gives a file complete ("exactly", "the whole file must be"), copy it character for character, blank lines included. The supervisor compares it byte for byte.

## Never

1. Never use git to change files: no `git checkout`, `git restore`, `git stash`, `git reset`. They also throw away the work you were asked to do. If you damaged a file, repair it with your file tool, or write a BLOCKED report.
2. Never run `docker compose down`, never stop or remove containers or volumes, never add `-v`. The owner's copy of the app is running with their data. `docker compose up -d --wait` and `docker compose run --rm ...` are all you need.
3. Never copy a value from `.env.example` (user names, passwords, keys) into code, tests, documents or your report. Code reads settings through `get_settings()` in `backend/app/config.py`.
4. Never edit `backend/requirements.txt`, `frontend/package-lock.json` or `e2e/package-lock.json` by hand, and never add a dependency the spec does not name.

## Writing a file through the shell

Only when your file editing tool does not work (see "Always" 3). The shell here is Windows PowerShell. Use exactly these patterns: other shell ways of writing a file add a byte-order mark and carriage returns, and that has broken a build here. Give the path relative to the repository root.

To create a file, or replace a whole file:

```powershell
$path = Join-Path (Get-Location) "relative/path/to/file"
$text = @'
first line
last line
'@
[System.IO.File]::WriteAllText($path, ($text -replace "`r", "") + "`n", (New-Object System.Text.UTF8Encoding($false)))
```

To change part of a file, replace lines you copied exactly from it:

```powershell
$path = Join-Path (Get-Location) "relative/path/to/file"
$old = @'
the exact lines that are in the file now
'@
$new = @'
the lines that replace them
'@
$old = $old -replace "`r", ""; $new = $new -replace "`r", ""
$text = [System.IO.File]::ReadAllText($path)
if (-not $text.Contains($old)) { throw "old text not found in $path" }
[System.IO.File]::WriteAllText($path, $text.Replace($old, $new), (New-Object System.Text.UTF8Encoding($false)))
```

The closing `'@` must be the first thing on its line. After every such write, check the file. This must print `bom=False cr=0 end=True` (`end` says that the file ends with a newline; the first pattern adds it with `+ "`n"`, so keep that part):

```powershell
$bytes = [System.IO.File]::ReadAllBytes($path); "bom=$($bytes[0] -eq 239) cr=$(@($bytes -eq 13).Count) end=$($bytes[-1] -eq 10)"
```

## Documentation style

How code is documented in this project, with a file to imitate.

- Python: the first line of every file is a one-line module docstring that says what the file is for. Every function, class and method has a docstring: one summary sentence in the imperative ("Return ...", "Claim ..."), then, only where the signature does not already say it, what the arguments mean, what comes back, and one `Raises ...` sentence per error. Plain sentences, no `Args:` or `Returns:` headings. Imitate `backend/app/delivery.py`.
- TypeScript: the file starts with a `//` comment of one or two lines that says what the file is for. Every exported function, type, constant and component has a `/** ... */` comment above it.
- Comments explain why, not what, on the line above the code they explain. Example from `backend/app/worker.py`: `# MediaError means the file is not a usable video: do not retry.`
- Tests: the test name states the behaviour (`test_a_range_header_that_is_not_understood_is_ignored`). Helper functions and fixtures get a docstring. A test function needs one only when its name cannot say why the case matters.

## How we do things here

Patterns to follow, each with a file to imitate.

- API routes live in an `APIRouter` in their own module, included in `backend/app/main.py`. Errors are `HTTPException` with a plain-language `detail`. Imitate `backend/app/videos.py`.
- Database: request handlers get a session from `get_session`, the worker from `get_session_factory` (`backend/app/db.py`). Migrations are hand-written files in `backend/migrations/versions/`; imitate `0002_create_videos.py`.
- Object storage goes through `get_s3_client()` in `backend/app/storage.py`. A video is never read into memory whole: stream it in chunks, or give ffmpeg a URL.
- Backend tests run against the real database and object store, in the database `moments_test` and the bucket `moments-test` that `backend/tests/conftest.py` sets up. Test videos are generated with ffmpeg by the helpers in `backend/tests/clips.py`; no media file is ever added to the repository.
- Frontend functions that call the API take the fetch function as a parameter, so tests pass a fake one. Imitate `frontend/src/health.ts`.
