# 037: Page check in a real browser

## Goal
A check that anyone can run with one command: a real browser, without a window, walks through the app the way a person would. It uploads a video, waits until it is ready, plays it, marks a clip, exports it, downloads it, and looks at the status view, in two browser engines, and saves a screenshot after every step. Until now the page is only tested piece by piece with fakes; nothing proves that the pieces work together in a browser. This task adds the check as files that are given complete below, and runs it once.

## Context
- The check runs in a container made from Playwright's image, which brings the browsers. Nothing is installed on the host.
- The check uploads videos, and the app cannot delete a video. So it must never run against the real app. It runs against a second copy of the whole app, started under the Compose project name `moments-e2e`. A project name of its own means containers, a database and an object storage of its own. The copy publishes no ports, so it does not get in the way of the real app, which may be running.
- The two test videos are made by a small helper service with the functions the backend tests already use (`backend/tests/clips.py`). No media file is added to the repository.
- Every file below is given complete and has been run by the supervisor exactly as given. Copy each one character for character. Do not improve them.
- The coder guide says never to run `docker compose down`. This task is the one exception, and only for the exact command in the Acceptance section: with `-p moments-e2e` it removes the copy made for the check and nothing else.

## Files

### Create `e2e/check.mjs`
Exactly this content:

```js
// The page check: a real browser without a window walks through the app the way a person would.
// It uploads a video, waits until it is ready, plays it, marks a clip, exports it and downloads it,
// and looks at the status view. A screenshot is saved after every step.
//
// It adds videos to the library it is pointed at, and a video cannot be deleted. Run it only as the
// README describes: against a copy of the app that is started for the check and thrown away after it.

import fs from "node:fs";
import { chromium, webkit } from "playwright";

/** Where the app is. Inside Docker Compose the frontend is reachable under its service name. */
const BASE_URL = process.env.BASE_URL ?? "http://frontend:8080";
/** Where the generated test videos are. */
const CLIPS_DIR = process.env.CLIPS_DIR ?? "/clips";
/** Where the screenshots and the downloaded clips are written. */
const OUT_DIR = process.env.OUT_DIR ?? "/e2e/out";
/** How long to wait for the worker to process a video or export a clip, in milliseconds. */
const WORK_TIMEOUT = 180000;

/**
 * The runs. Chromium gets a plain landscape video. WebKit, the engine of Safari, gets phone footage
 * (HEVC, recorded sideways, variable frame rate), which must come out upright.
 */
const RUNS = [
  { engine: chromium, label: "chromium", file: "plain.mp4", upright: [640, 360] },
  { engine: webkit, label: "webkit", file: "phone.mov", upright: [360, 640] },
];

/** Stop the check with a message when something is not as it should be. */
function expect(condition, message) {
  if (!condition) throw new Error(message);
}

/** Walk through the app once in one browser. Throws when a step fails or does not finish in time. */
async function walkThrough({ engine, label, file, upright }) {
  const say = (text) => console.log(`[${label}] ${text}`);
  const browser = await engine.launch();
  const context = await browser.newContext({ viewport: { width: 1280, height: 900 }, acceptDownloads: true });
  const page = await context.newPage();
  const shot = (name) => page.screenshot({ path: `${OUT_DIR}/${label}-${name}.png`, fullPage: true });

  // Everything the browser itself complains about is collected and judged at the end.
  const problems = [];
  page.on("pageerror", (error) => problems.push(`page error: ${error.message}`));
  page.on("console", (message) => {
    if (message.type() === "error") problems.push(`console error: ${message.text()}`);
  });
  page.on("response", (response) => {
    if (response.status() >= 400) problems.push(`HTTP ${response.status()} for ${response.url()}`);
  });

  try {
    await page.goto(BASE_URL);
    await page.getByRole("heading", { name: "Library" }).waitFor();
    await shot("1-library");

    // Each run uploads under a name of its own, so the runs cannot mistake each other's videos.
    const name = `${label}-${file}`;
    await page.setInputFiles('input[type="file"]', {
      name,
      mimeType: "video/mp4",
      buffer: fs.readFileSync(`${CLIPS_DIR}/${file}`),
    });
    await page.getByRole("button", { name: `Play ${name}` }).waitFor({ timeout: WORK_TIMEOUT });
    say("the uploaded video is ready");
    await shot("2-video-ready");

    await page.getByRole("button", { name: `Play ${name}` }).click();
    await page.getByRole("heading", { name: "New clip" }).waitFor();
    await page.getByText("No clips yet.").waitFor();
    const played = await page.evaluate(async () => {
      const video = document.querySelector("video");
      await video.play();
      await new Promise((resolve) => setTimeout(resolve, 1500));
      video.pause();
      return { position: video.currentTime, length: video.duration, width: video.videoWidth, height: video.videoHeight };
    });
    say(`the preview plays: ${JSON.stringify(played)}`);
    expect(played.position > 0.5, "the preview did not play");
    expect(played.width === upright[0] && played.height === upright[1], `the picture is ${played.width}x${played.height}`);

    // Mark the clip the way a person does: move the player, then press the button.
    await page.evaluate(() => { document.querySelector("video").currentTime = 1; });
    await page.waitForTimeout(500);
    await page.getByRole("button", { name: "Set start" }).click();
    await page.evaluate(() => { document.querySelector("video").currentTime = 2.5; });
    await page.waitForTimeout(500);
    await page.getByRole("button", { name: "Set end" }).click();
    const range = await page.locator(".clip-range").innerText();
    expect(range === "0:01.0 to 0:02.5 (1.5 seconds)", `the marked range reads "${range}"`);
    await page.getByLabel("Name").fill("Page check");
    await shot("3-clip-marked");

    await page.getByRole("button", { name: "Export clip" }).click();
    const link = page.getByRole("link", { name: "Download Page check" });
    await link.waitFor({ timeout: WORK_TIMEOUT });
    say("the exported clip is ready");
    await shot("4-clip-ready");

    const [download] = await Promise.all([page.waitForEvent("download"), link.click()]);
    const saved = `${OUT_DIR}/${label}-clip.mp4`;
    await download.saveAs(saved);
    const size = fs.statSync(saved).size;
    say(`the clip was downloaded as "${download.suggestedFilename()}", ${size} bytes`);
    expect(download.suggestedFilename().endsWith(".mp4"), "the download is not named as an MP4");
    expect(size > 10000, "the downloaded clip is too small to be a video");

    await page.getByRole("button", { name: "System status" }).click();
    await page.getByText("Object storage").waitFor();
    const status = (await page.locator(".status-list").innerText()).replace(/\s+/g, " ");
    expect(status === "Backend OK Database OK Object storage OK", `the status view reads "${status}"`);
    await shot("5-status");

    // The library was only hidden, so the panel must still be there with its clip.
    await page.getByRole("button", { name: "Library", exact: true }).click();
    expect(await link.isVisible(), "the panel was lost while the status view was shown");
    await page.setViewportSize({ width: 390, height: 844 });
    await shot("6-phone-width");

    expect(problems.length === 0, `the browser reported problems:\n  ${problems.join("\n  ")}`);
  } finally {
    await browser.close();
  }
}

fs.mkdirSync(OUT_DIR, { recursive: true });
for (const run of RUNS) {
  await walkThrough(run);
}
console.log("PAGE CHECK PASSED");
```

### Create `e2e/package.json`
Exactly this content:

```json
{
  "name": "moments-e2e",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "description": "The page check: a headless browser walks through the app.",
  "dependencies": {
    "playwright": "1.65.1"
  }
}
```

### Create `e2e/Dockerfile`
Exactly this content:

```dockerfile
# The page check runs in Playwright's own image, which brings the browsers. The image tag and the
# version of the playwright package in package.json must be the same version.
FROM mcr.microsoft.com/playwright:v1.65.1-noble

WORKDIR /e2e

COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY check.mjs ./

CMD ["node", "check.mjs"]
```

### Create `e2e/.dockerignore`
Exactly this content (two lines):

```
node_modules/
out/
```

### Create `compose.e2e.yaml`
At the repository root. Exactly this content:

```yaml
# The page check. Used together with compose.yaml, under a project name of its own:
#
#   docker compose -p moments-e2e -f compose.yaml -f compose.e2e.yaml run --build --rm page-check
#   docker compose -p moments-e2e -f compose.yaml -f compose.e2e.yaml down -v
#
# The project name gives the check its own database and object storage, so it never touches the
# videos of the real app. The second command throws that copy away.

services:
  # No ports on the host: the check reaches the app inside Docker, and the real app may be running.
  backend:
    ports: !reset []

  frontend:
    ports: !reset []

  # Makes the two test videos with the helpers of the backend tests. It runs as root because a
  # fresh volume belongs to root.
  e2e-clips:
    build: ./backend
    user: "0"
    command:
      - python
      - -c
      - |
        from pathlib import Path
        from tests.clips import make_phone_clip, make_plain_clip
        make_plain_clip(Path("/clips/plain.mp4"), seconds=6)
        make_phone_clip(Path("/clips/phone.mov"), seconds=4)
    volumes:
      - e2e-clips:/clips

  # The browser. Screenshots and the downloaded clips land in e2e/out on the host.
  page-check:
    build: ./e2e
    depends_on:
      frontend:
        condition: service_healthy
      worker:
        condition: service_started
      e2e-clips:
        condition: service_completed_successfully
    volumes:
      - e2e-clips:/clips:ro
      - ./e2e/out:/e2e/out

volumes:
  e2e-clips:```

### Change `compose.yaml`
Add this service under `services:`, after the `frontend-lock` service and before the `volumes:` section at the end of the file, with one empty line before it and one after it. Indent it like the other services. Change nothing else.

```yaml
  e2e-lock:
    profiles: ["tools"]
    image: node:24-slim
    working_dir: /e2e
    volumes:
      - ./e2e:/e2e
    command: ["npm", "install", "--package-lock-only", "--no-audit", "--no-fund"]
```

### Change `.gitignore`
Add one line at the end of the file: `e2e/out/`. The check writes its screenshots there; they are not part of the repository.

### Generated: `e2e/package-lock.json`
Do not write this file by hand. The first acceptance command creates it. It belongs to the repository.

## Constraints
- Images allowed: `mcr.microsoft.com/playwright:v1.65.1-noble` (already on this machine) and `node:24-slim` (already used). No others.
- Dependencies allowed: the npm package `playwright` in version `1.65.1`, exactly as in the `package.json` above. No others.
- Do not create or change any file other than the seven named above, the generated lock file, and your report. In particular do not change anything under `backend/` or `frontend/`.
- When you finish there must be no `e2e/node_modules` folder on the host. The folder `e2e/out` with screenshots may stay; git ignores it.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose run --rm e2e-lock`: exit code 0. Afterwards the file `e2e/package-lock.json` exists.
- `docker compose -p moments-e2e -f compose.yaml -f compose.e2e.yaml run --build --rm page-check`: exit code 0, and the output contains the line `PAGE CHECK PASSED`. It takes three to four minutes: it builds the images of the copy, starts its services, makes the test videos and runs the browser. Wait for it; do not start it a second time.
- `docker compose -p moments-e2e -f compose.yaml -f compose.e2e.yaml down -v`: exit code 0. This removes the copy that the check started. Type it exactly like this, with `-p moments-e2e`.
- `docker compose ps --format "{{.Service}} {{.State}}"`: still prints the five lines of the real app (`backend running`, `db running`, `frontend running`, `storage running`, `worker running`), which shows that the real app was not touched.
