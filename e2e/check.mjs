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
