# 055: The page check walks through suggested moments and search

## Goal
The page check (a real headless browser walking through a throwaway copy of the app) also covers what job 4 added. A third walk in Chromium uploads a generated video that has speech, a loud part, crowd-like noise and two cuts; waits for the suggested moments; plays one from the bar; dismisses one and checks that the dismissal is still there after the page is loaded again; accepts one under a name and waits for its clip; searches for a spoken word and checks that the video opens at the words. The two existing walks keep working with the moments now in the panel.

## Context
- The check is `e2e/check.mjs`, run in Playwright's image by `compose.e2e.yaml` on top of `compose.yaml` under the project name `moments-e2e` (decision 27 in `.coddy-agent/DECISIONS.md`). The service `e2e-clips` makes the test videos with the helpers in `backend/tests/clips.py`, which has `make_moments_clip` since task 041.
- In the existing walk, `page.getByLabel("Name")` would now also match the field "Clip name" of a moment row, so it becomes an exact match.
- The browser problems (page errors, console errors, answers of 400 and above) are collected the same way in both kinds of walk, so that code moves into a function `openPage`.
- The supervisor ran this exact check against a throwaway copy of the app: `PAGE CHECK PASSED`, with the moments walk printing three moments (0:01.8 to 0:07.0, 0:09.0 to 0:17.0, 0:19.0 to 0:25.0) and the search opening the video at 0:02.8. Both files are given complete.

## Files

### Replace `e2e/check.mjs`
The whole file must be exactly this content:

```javascript
// The page check: a real browser without a window walks through the app the way a person would.
// It uploads a video, waits until it is ready, plays it, marks a clip, exports it and downloads it,
// and looks at the status view. Then it uploads a video with something in it to find, and works with
// the moments the app suggests and with the search over what was said. A screenshot is saved after
// every step.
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

/** Open a browser page that collects what the browser complains about; returns the page and the list. */
async function openPage(browser) {
  const context = await browser.newContext({ viewport: { width: 1280, height: 900 }, acceptDownloads: true });
  const page = await context.newPage();
  const problems = [];
  page.on("pageerror", (error) => problems.push(`page error: ${error.message}`));
  page.on("console", (message) => {
    if (message.type() === "error") problems.push(`console error: ${message.text()}`);
  });
  page.on("response", (response) => {
    if (response.status() >= 400) problems.push(`HTTP ${response.status()} for ${response.url()}`);
  });
  return { page, problems };
}

/** Walk through the app once in one browser. Throws when a step fails or does not finish in time. */
async function walkThrough({ engine, label, file, upright }) {
  const say = (text) => console.log(`[${label}] ${text}`);
  const browser = await engine.launch();
  // Everything the browser itself complains about is collected and judged at the end.
  const { page, problems } = await openPage(browser);
  const shot = (name) => page.screenshot({ path: `${OUT_DIR}/${label}-${name}.png`, fullPage: true });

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
    // Exact, because the moments in the same panel have a field called "Clip name".
    await page.getByLabel("Name", { exact: true }).fill("Page check");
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

/** Where the player of the open panel is, in seconds, once it has settled after a jump. */
async function playerPosition(page) {
  await page.waitForTimeout(800);
  return page.evaluate(() => {
    const video = document.querySelector("video");
    video.pause();
    return video.currentTime;
  });
}

/**
 * Walk through the suggested moments and the search in Chromium, with the generated video that has
 * speech from 0:03, a loud tone from 0:12, crowd-like noise from 0:20 and cuts at 0:10 and 0:20.
 * Throws when a step fails or does not finish in time.
 */
async function walkThroughMoments() {
  const label = "moments";
  const say = (text) => console.log(`[${label}] ${text}`);
  const browser = await chromium.launch();
  const { page, problems } = await openPage(browser);
  const shot = (name) => page.screenshot({ path: `${OUT_DIR}/${label}-${name}.png`, fullPage: true });
  const name = "moments.mp4";

  try {
    await page.goto(BASE_URL);
    await page.setInputFiles('input[type="file"]', {
      name,
      mimeType: "video/mp4",
      buffer: fs.readFileSync(`${CLIPS_DIR}/moments.mp4`),
    });
    await page.getByRole("button", { name: `Play ${name}` }).waitFor({ timeout: WORK_TIMEOUT });
    await page.getByRole("button", { name: `Play ${name}` }).click();

    // The analysis runs after processing; the panel asks again until it is done.
    const firstMark = page.getByRole("button", { name: "Play moment 1" });
    await firstMark.waitFor({ timeout: WORK_TIMEOUT });
    const titles = await page.locator(".moment-title").allInnerTexts();
    const reasons = await page.locator(".moment-reason").allInnerTexts();
    say(`moments found: ${JSON.stringify(titles)}`);
    expect(titles.length >= 2, "fewer than two moments were found");
    expect(reasons.some((reason) => reason.startsWith("Loud:")), "no moment is loud");
    expect(reasons.some((reason) => reason.toLowerCase().includes("dolphins")), "no moment quotes the speech");
    expect((await page.locator(".moment-mark").count()) === titles.length, "the bar does not show every moment");
    await shot("1-moments");

    const firstStart = await page.evaluate(() => {
      const title = document.querySelector(".moment-title").textContent;
      const [minutes, seconds] = title.split(" ")[1].split(":");
      return Number(minutes) * 60 + Number(seconds);
    });
    await firstMark.click();
    const position = await playerPosition(page);
    say(`moment 1 starts at ${firstStart}, the player went to ${position}`);
    expect(Math.abs(position - firstStart) < 1.5, "the player did not go to the moment");

    // Dismiss the second moment; it leaves the bar but stays in the list, also after the page is loaded again.
    await page.locator(".moment").nth(1).getByRole("button", { name: "Dismiss" }).click();
    await page.getByText("Dismissed.").waitFor();
    expect(!(await page.getByRole("button", { name: "Play moment 2" }).isVisible()), "a dismissed moment is still on the bar");
    await shot("2-dismissed");
    await page.reload();
    await page.getByRole("button", { name: `Play ${name}` }).click();
    await page.getByText("Dismissed.").waitFor();
    say("the dismissal is still there after the page was loaded again");

    // Accept the first moment under a name: its clip is exported and can be downloaded.
    const first = page.locator(".moment").first();
    await first.getByLabel("Clip name").fill("Page check moment");
    await first.getByRole("button", { name: "Accept and export" }).click();
    await page.getByText("Accepted: its clip is in the list below.").waitFor();
    const link = page.getByRole("link", { name: "Download Page check moment" });
    await link.waitFor({ timeout: WORK_TIMEOUT });
    say("the accepted moment was exported as a clip");
    await shot("3-accepted");

    // Search for a word that is said, and open the video where it is said.
    await page.getByRole("button", { name: "Close" }).click();
    await page.getByLabel("Search what was said").fill("dolphins");
    await page.getByRole("button", { name: "Search" }).click();
    const found = page.getByRole("button", { name: new RegExp(`^Open ${name} at `) }).first();
    await found.waitFor();
    await shot("4-search");
    const foundLabel = await found.getAttribute("aria-label");
    await found.click();
    await page.getByRole("heading", { name: "Suggested moments" }).waitFor();
    await page.waitForFunction(() => document.querySelector("video").readyState >= 1);
    const opened = await playerPosition(page);
    say(`"${foundLabel}" opened the video at ${opened}`);
    expect(opened > 1.5, "the search did not open the video at the words");
    await page.setViewportSize({ width: 390, height: 844 });
    await shot("5-phone-width");

    expect(problems.length === 0, `the browser reported problems:\n  ${problems.join("\n  ")}`);
  } finally {
    await browser.close();
  }
}

fs.mkdirSync(OUT_DIR, { recursive: true });
for (const run of RUNS) {
  await walkThrough(run);
}
await walkThroughMoments();
console.log("PAGE CHECK PASSED");
```

### Replace `compose.e2e.yaml`
The whole file must be exactly this content (the helper also makes `moments.mp4`):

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

  # Makes the three test videos with the helpers of the backend tests. It runs as root because a
  # fresh volume belongs to root.
  e2e-clips:
    build: ./backend
    user: "0"
    command:
      - python
      - -c
      - |
        from pathlib import Path
        from tests.clips import make_moments_clip, make_phone_clip, make_plain_clip
        make_plain_clip(Path("/clips/plain.mp4"), seconds=6)
        make_phone_clip(Path("/clips/phone.mov"), seconds=4)
        make_moments_clip(Path("/clips/moments.mp4"))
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
  e2e-clips:
```

## Constraints
- Playwright 1.65.1 as pinned in `e2e/package.json`. No new dependencies.
- Do not create or change any file other than the two named above and your report.
- Do not run the page check itself: it builds and starts a whole copy of the app and takes several minutes; the supervisor runs it in review. Never run `docker compose down` without `-p moments-e2e` (the owner's own copy of the app is running under another name).

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root.

- `git grep --no-index -c "async function walkThroughMoments" -- e2e/check.mjs`: prints `1`.
- `git grep --no-index -c "make_moments_clip(Path" -- compose.e2e.yaml`: prints `1`.
- `docker compose -p moments-e2e -f compose.yaml -f compose.e2e.yaml config --quiet`: exit code 0.
