## Attempt 1

Status: DONE

### Files changed
- `frontend/Dockerfile`: replaced. First nine lines kept unchanged (`deps` stage), then added a `build` stage (`RUN npm run build`) and a `runtime` stage (`FROM nginx:1.29-alpine`, copies `nginx.conf` to `/etc/nginx/conf.d/default.conf`, copies the built `dist` from the `build` stage to `/usr/share/nginx/html`, `EXPOSE 8080`). LF, no BOM.
- `frontend/nginx.conf`: new, exactly as specified. Listens on 8080, serves the built page with `try_files $uri $uri/ /index.html`, and proxies `/api/` to the backend via a `set $backend http://backend:8000` variable resolved at `127.0.0.11`. LF, no BOM.
- `compose.yaml`: added the `frontend` service under `services:` between `backend` and `backend-lock` (build target `runtime`, depends on `backend`, `127.0.0.1:8080:8080`, wget healthcheck on `/`). No other service or the `volumes:` section changed. LF, no BOM.

### Commands run
- `docker compose build frontend`: exit 0. `Image moments-frontend Built`.
- `docker compose run --rm frontend-test`: exit 0. Output contains `Test Files  2 passed (2)` and `Tests  12 passed (12)`.
- `docker compose up -d --wait`: exit 0. db, storage, backend and frontend all healthy.
- `docker compose ps --format "{{.Service}} {{.Health}}"`: exit 0. Prints exactly four lines: `db healthy`, `storage healthy`, `backend healthy`, `frontend healthy`.
- `docker compose port frontend 8080`: prints `127.0.0.1:8080`.
- `docker compose exec -T frontend wget -q -O - http://127.0.0.1:8080/`: exit 0. Output contains `<div id="root"></div>`.
- `docker compose exec -T frontend wget -q -O - http://127.0.0.1:8080/api/health`: exit 0. Output prints exactly `{"status":"ok","checks":{"database":{"status":"ok"},"storage":{"status":"ok"}}}`.
- `docker compose down`: exit 0. Nothing left running.

### Notes
- No host-side `frontend/node_modules` or `frontend/dist` was created; everything ran inside the images.
