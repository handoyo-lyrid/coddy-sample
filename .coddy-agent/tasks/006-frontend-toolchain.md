# 006: Frontend toolchain with a test container

## Goal
A `frontend/` project (React, TypeScript, Vite, Vitest) with a pinned lock file, a placeholder page, one test, and a Compose service that runs the tests in a container. The real status page and the production image are later tasks; this task makes sure the toolchain works first.

## Context
- Nothing is installed on the host. Node runs only in containers. Do not run `npm`, `npx` or `node` on the host.
- `compose.yaml` already has the services `db`, `storage`, `backend` and `backend-lock`. You add two more and change nothing else in it.
- All versions below were tried together and work. Use them exactly; do not upgrade, downgrade or add packages.
- Vitest runs with `globals: true`, so test files use `describe`, `it` and `expect` without importing them.

## Files
Use LF line endings and no byte-order mark in every file. Create and edit files with your file tool, not with shell commands.

### Create `frontend/package.json`
Exactly:

```json
{
  "name": "moments-frontend",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "typecheck": "tsc --noEmit",
    "test": "vitest run"
  },
  "dependencies": {
    "react": "19.3.1",
    "react-dom": "19.3.1"
  },
  "devDependencies": {
    "@testing-library/dom": "10.4.2",
    "@testing-library/react": "16.3.3",
    "@types/react": "19.3.3",
    "@types/react-dom": "19.3.0",
    "@vitejs/plugin-react": "6.3.0",
    "jsdom": "31.0.1",
    "typescript": "7.0.2",
    "vite": "8.4.0",
    "vitest": "5.1.2"
  }
}
```

### Create `frontend/package-lock.json`
Do not write this file by hand. After you have changed `compose.yaml` (below), generate it with:

```
docker compose run --rm frontend-lock
```

Leave it exactly as generated. The command must not create a `frontend/node_modules` folder; if one appears, delete it.

### Create `frontend/tsconfig.json`
Exactly:

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["ES2022", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "moduleResolution": "bundler",
    "jsx": "react-jsx",
    "strict": true,
    "noEmit": true,
    "isolatedModules": true,
    "skipLibCheck": true,
    "types": ["vite/client", "vitest/globals"]
  },
  "include": ["src", "vite.config.ts"]
}
```

### Create `frontend/vite.config.ts`
Exactly:

```ts
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    globals: true,
  },
});
```

### Create `frontend/index.html`
Exactly:

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Moments</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
```

### Create `frontend/src/main.tsx`
Exactly:

```tsx
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import App from "./App";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
```

### Create `frontend/src/App.tsx`
Exactly:

```tsx
export default function App() {
  return (
    <main>
      <h1>Moments</h1>
    </main>
  );
}
```

### Create `frontend/src/App.test.tsx`
Exactly:

```tsx
import { render, screen } from "@testing-library/react";

import App from "./App";

describe("App", () => {
  it("shows the product name", () => {
    render(<App />);
    expect(screen.getByRole("heading", { name: "Moments" })).toBeTruthy();
  });
});
```

### Create `frontend/Dockerfile`
Exactly:

```dockerfile
FROM node:24-slim AS deps

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY . .

CMD ["npm", "test"]
```

### Create `frontend/.dockerignore`
Exactly:

```
node_modules/
dist/
```

### Change `compose.yaml`
Add these two services under `services:`, after the `backend-lock` service and before the top-level `volumes:` key. Indent them like the existing services. Do not change any existing service or the `volumes:` section.

```yaml
  frontend-test:
    profiles: ["test"]
    build:
      context: ./frontend
      target: deps

  frontend-lock:
    profiles: ["tools"]
    image: node:24-slim
    working_dir: /app
    volumes:
      - ./frontend:/app
    command: ["npm", "install", "--package-lock-only", "--no-audit", "--no-fund"]
```

## Constraints
- Node 24, in the `node:24-slim` image only.
- Dependencies allowed: exactly the packages and versions in `frontend/package.json` above. No others.
- Do not add ESLint, Prettier, CSS files, a router or any other tooling. Do not add a `frontend` runtime service or an nginx configuration; those are a later task.
- Do not create or change any file other than the ones named above and your report. In particular do not change `backend/`, `.env.example`, `.gitignore`, `AGENTS.md`, `.vscode/tasks.json` or anything under `agent/` except your report.
- When you finish there must be no `frontend/node_modules` and no `frontend/dist` folder on the host.

## Settings
- runMinutes: 9
- reason: the dispatch skill requires the coder to run in the foreground, and the supervisor's tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose run --rm frontend-lock`: exit code 0. Afterwards `frontend/package-lock.json` exists and contains the text `"lockfileVersion": 3`.
- `docker compose build frontend-test`: exit code 0. This can take a few minutes the first time.
- `docker compose run --rm frontend-test`: exit code 0, and the output contains `1 passed`. (Before this task it fails, because there is no `frontend-test` service.)
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0.
- `docker compose run --rm frontend-test npm run build`: exit code 0, and the output contains `built in`.
- `docker compose config --services`: prints exactly three lines, `db`, `storage` and `backend`, in any order. The helper and test services stay behind their profiles.
