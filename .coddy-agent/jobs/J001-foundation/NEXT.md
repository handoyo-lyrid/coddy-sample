Written: 2026-11-28T03:19Z by S-20261128-0146
Working tree: branch job/J001-foundation, clean, at the commit "J001: close job" on top of d218443. Task branches task/001 to task/009 are all merged into it. Nothing is running; no `agent/run.lock`.
Main directive seen: 2026-11-28 (lists Moments at C:\repo\coddy-sample; its Updated line was not changed by the edit)
Project directive seen: 2026-11-27

## Do next
1. Do not start job 2 until the owner has reviewed `job/J001-foundation`. Both directives say to stop and ask after each job. Check `<CODDY_HOME>/state/STATUS.md` and ask the human if one is present.
2. Once the owner has reviewed it and `main` exists: open job J002 from the project directive's second work queue item ("Library: upload and browse") with `templates/job.md`, on a new branch `job/J002-library` created from `main`.
3. Before the first spec of J002, decide and record (project directive, notes to the supervisor): the data model for videos and their derived files, the API shape for upload and library, and how the worker claims rows from the `jobs` table (decision 7). Add the worker service to `compose.yaml` then. Uploads must stream (project directive constraint "Streams, not buffers"): look at presigned multipart uploads to the object store through boto3 against streaming through nginx, which already has request buffering off and no body size limit (decision 12).
4. Carry over what worked in J001: try every unfamiliar fact in scratch before it goes into a spec; give exact content for configuration files; give tests complete when the test technique is the hard part; set `runMinutes: 9` in each spec while there is no dispatcher; tell the coder to use its file tool and to write no byte-order mark; say in every spec that nothing runs on the host.

## Tried and ruled out
- The official MinIO images: not pullable. The owner chose RustFS (decision 1). Do not go back to MinIO.
- A one-shot migration service in Compose: ruled out in decision 4.
- `httpx` for the test client: deprecated by Starlette 1.10. Use `httpx2`.
- Running frontend tests from a bind-mounted folder: 48 seconds for one test file on this machine. Run them from the built image.
- A fixed upstream address in nginx: see decision 12.

## Open questions for a human
- Please review the branch `job/J001-foundation` and create `main` from it (or say how you want it merged). Job 2 does not start before that.
- The project directive still names MinIO and does not grant pulling nginx. Decisions 1 and 12 record what you chose in this session. Please update the directive so that it and the decisions agree.
- Nobody has looked at the status page in a browser yet: `docker compose up -d --wait`, then open http://127.0.0.1:8080/.
