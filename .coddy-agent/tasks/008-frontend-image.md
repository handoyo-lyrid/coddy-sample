# 008: Frontend image and service

## Goal
The frontend runs as the `frontend` service in Docker Compose: an nginx container that serves the built status page on `http://127.0.0.1:8080/` and passes every request under `/api/` to the backend. After this task `docker compose up -d --wait` starts the whole system: database, object storage, backend and frontend.

## Context
- Nothing is installed on the host. Do not run `npm`, `node` or `nginx` on the host.
- `frontend/Dockerfile` has one stage, `deps`, which the `frontend-test` service uses to run the tests. Keep that stage exactly as it is and add two stages after it.
- The browser must see one origin: the page and the API both come from port 8080. That is why nginx proxies `/api/`.
- nginx resolves the name `backend` through Docker's internal DNS at `127.0.0.11` each time it is needed (a `resolver` line and a variable in `proxy_pass`). This lets the frontend start, and keep serving the page, when the backend is down. Do not replace the variable with a fixed `proxy_pass http://backend:8000;`.
- The `frontend` service gets no `env_file`: it needs no configuration and must not receive the database or storage credentials.

## Files
Use LF line endings and no byte-order mark in every file. Create and edit files with your file tool, not with shell commands.

### Replace `frontend/Dockerfile`
The first nine lines are the existing file, unchanged. The whole file must be exactly:

```dockerfile
FROM node:24-slim AS deps

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY . .

CMD ["npm", "test"]

FROM deps AS build

RUN npm run build

FROM nginx:1.29-alpine AS runtime

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 8080
```

### Create `frontend/nginx.conf`
Exactly (indent with four spaces):

```nginx
server {
    listen 8080;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    client_max_body_size 0;

    resolver 127.0.0.11 valid=10s;
    set $backend http://backend:8000;

    location /api/ {
        proxy_pass $backend;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_request_buffering off;
        proxy_buffering off;
        proxy_read_timeout 300s;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

### Change `compose.yaml`
Add this service under `services:`, after the `backend` service and before the `backend-lock` service. Indent it like the existing services. Do not change any existing service or the `volumes:` section.

```yaml
  frontend:
    build:
      context: ./frontend
      target: runtime
    depends_on:
      - backend
    ports:
      - "127.0.0.1:8080:8080"
    healthcheck:
      test: ["CMD", "wget", "-q", "-O", "/dev/null", "http://127.0.0.1:8080/"]
      interval: 5s
      timeout: 5s
      retries: 20
      start_period: 5s
```

## Constraints
- Images allowed: `node:24-slim` (already used) and `nginx:1.29-alpine`. No others.
- Dependencies allowed: none new. Do not change `frontend/package.json`, `frontend/package-lock.json` or anything under `frontend/src/`.
- Do not add TLS, compression, caching headers, or extra `location` blocks.
- Do not create or change any file other than the three named above and your report. In particular do not change `frontend/.dockerignore`, `backend/`, `.env.example`, `AGENTS.md`, `.vscode/tasks.json` or anything under `agent/` except your report.
- When you finish there must be no `frontend/node_modules` and no `frontend/dist` folder on the host.

## Settings
- runMinutes: 9
- reason: the dispatch skill requires the coder to run in the foreground, and the supervisor's tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build frontend`: exit code 0.
- `docker compose run --rm frontend-test`: exit code 0, and the output contains `12 passed`. This proves the `deps` stage still works.
- `docker compose up -d --wait`: exit code 0. (Before this task it starts three services; now it starts four.)
- `docker compose ps --format "{{.Service}} {{.Health}}"`: prints exactly four lines, `db healthy`, `storage healthy`, `backend healthy` and `frontend healthy`, in any order.
- `docker compose port frontend 8080`: prints `127.0.0.1:8080`.
- `docker compose exec -T frontend wget -q -O - http://127.0.0.1:8080/`: the output contains `<div id="root"></div>`.
- `docker compose exec -T frontend wget -q -O - http://127.0.0.1:8080/api/health`: prints exactly `{"status":"ok","checks":{"database":{"status":"ok"},"storage":{"status":"ok"}}}`.
- `docker compose down`: exit code 0. Run this last so nothing is left running. Do not add `-v`.
