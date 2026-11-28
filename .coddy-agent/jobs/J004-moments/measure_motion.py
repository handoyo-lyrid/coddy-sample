"""Measure movement in the videos of a running Moments app, read only, and compare with the job 4 analysis.

Not part of the app: a record of the measurement in the J004 journal (entry of S-20261128-1810), kept so
that it can be repeated. Run it from the project root, on the app's network, with an output folder
outside the repository (it writes thumbnails of real videos, which must never be committed):

    docker run --rm --network moments_default --env-file .env.example -e PYTHONPATH=/app -v "<this folder>:/s:ro" -v "<output folder>:/out" -w /app moments-backend python /s/measure_motion.py /out

It runs in a throwaway container from the backend image on the app's network. It only SELECTs from the
database and only GETs previews from the storage. It prints numbers and times only: no file names, no
words, no pictures (the privacy rule). The thumbnails for the owner go to OUT as files on this machine.

Per pair of frames (preview scaled to 320 pixels wide, 10 frames per second, grey):
- raw: mean absolute difference of the two frames (0 to 255), what a plain frame difference sees;
- camera: the shift of the whole picture, found by phase correlation, in pixels;
- subject: mean absolute difference after the earlier frame is moved by that shift, so that a pan
  or a walking camera counts much less and what moves inside the picture counts.
"""
import csv
import html
import json
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy
import sqlalchemy

from app.config import get_settings
from app.db import get_engine
from app.moments import build_candidates, find_events
from app.processing import presigned_url
from app.signals import extract_sound, read_scene_changes, read_sound_windows
from app.speech import transcribe_sound

OUT = Path(sys.argv[1])
WIDTH, HEIGHT, FPS = 320, 180, 10
HALF = FPS // 2  # frames per half second
EDGE = 16  # pixels left out at each edge, where a shift brings in picture that was not there before


def frames(url: str):
    """Yield grey frames of the preview as float arrays, one at a time."""
    command = ["ffmpeg", "-nostdin", "-loglevel", "error", "-i", url, "-an", "-vf",
               f"fps={FPS},scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease,pad={WIDTH}:{HEIGHT}:-1:-1,format=gray",
               "-f", "rawvideo", "-"]
    process = subprocess.Popen(command, stdout=subprocess.PIPE)
    size = WIDTH * HEIGHT
    while True:
        data = process.stdout.read(size)
        if len(data) < size:
            break
        yield numpy.frombuffer(data, numpy.uint8).reshape(HEIGHT, WIDTH).astype(numpy.float32)
    process.wait()


WINDOW = numpy.outer(numpy.hanning(HEIGHT), numpy.hanning(WIDTH)).astype(numpy.float32)


def shift_between(a: numpy.ndarray, b: numpy.ndarray) -> tuple[int, int]:
    """The (dy, dx) by which picture a moved to become b, by phase correlation."""
    fa = numpy.fft.fft2((a - a.mean()) * WINDOW)
    fb = numpy.fft.fft2((b - b.mean()) * WINDOW)
    cross = fb * numpy.conj(fa)
    cross /= numpy.abs(cross) + 1e-6
    peak = numpy.unravel_index(numpy.argmax(numpy.abs(numpy.fft.ifft2(cross))), cross.shape)
    dy, dx = int(peak[0]), int(peak[1])
    if dy > HEIGHT // 2:
        dy -= HEIGHT
    if dx > WIDTH // 2:
        dx -= WIDTH
    return dy, dx


def residual(a: numpy.ndarray, b: numpy.ndarray, dy: int, dx: int) -> float:
    """Mean absolute difference of b and a moved by (dy, dx), over the part both frames cover.

    NaN when the shift leaves less than half the picture in common (a whip pan): then nothing can be
    said about movement inside the picture.
    """
    if abs(dy) > HEIGHT // 4 or abs(dx) > WIDTH // 4:
        return float("nan")
    b_part = b[max(0, dy):HEIGHT + min(0, dy), max(0, dx):WIDTH + min(0, dx)]
    a_part = a[max(0, -dy):HEIGHT + min(0, -dy), max(0, -dx):WIDTH + min(0, -dx)]
    return float(numpy.mean(numpy.abs(b_part - a_part)))


def measure(url: str) -> list[dict]:
    """Half-second rows of raw difference, camera shift and subject movement."""
    rows, previous, bucket = [], None, []
    for index, frame in enumerate(frames(url)):
        if previous is not None:
            dy, dx = shift_between(previous, frame)
            bucket.append((float(numpy.mean(numpy.abs(frame - previous))), (dy * dy + dx * dx) ** 0.5, residual(previous, frame, dy, dx)))
        previous = frame
        if len(bucket) == HALF:
            rows.append({"t": round((index + 1 - HALF) / FPS, 1),
                         "raw": statistics.mean(r[0] for r in bucket),
                         "camera": statistics.mean(r[1] for r in bucket),
                         "subject": float(numpy.nanmean([r[2] for r in bucket])) if any(r[2] == r[2] for r in bucket) else float("nan")})
            bucket = []
    return rows


def runs(rows: list[dict], key: str, factor: float) -> list[tuple[float, float, float]]:
    """Spans of at least 1 second where key is at least factor times its median, joined across 1 second."""
    median = statistics.median(r[key] for r in rows if r[key] == r[key]) or 1e-6
    spans = []
    for r in rows:
        if r[key] == r[key] and r[key] >= factor * median:
            if spans and r["t"] - spans[-1][1] <= 1.0:
                spans[-1] = (spans[-1][0], r["t"] + 0.5, max(spans[-1][2], r[key] / median))
            else:
                spans.append((r["t"], r["t"] + 0.5, r[key] / median))
    return [s for s in spans if s[1] - s[0] >= 1.0]


def thumbnail(url: str, at: float, path: Path) -> None:
    """Save one frame of the preview as a small JPEG for the owner's report page."""
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-ss", str(at), "-i", url,
                    "-frames:v", "1", "-vf", "scale=320:-2", str(path)], check=True)


settings = get_settings()
with get_engine().connect() as connection:
    videos = connection.execute(sqlalchemy.text(
        "SELECT id, duration_seconds, has_audio, preview_key FROM videos WHERE status = 'ready' ORDER BY created_at")).all()

page = ["<!doctype html><meta charset='utf-8'><title>Movement in your videos</title>",
        "<style>body{font-family:sans-serif;margin:2rem}figure{display:inline-block;margin:.3rem;font-size:.8rem}img{width:240px}</style>",
        "<h1>Movement in your videos</h1><p>Made on this machine by the supervisor; it never looked at these pictures. "
        "Each picture is the middle of a span. Compare the two methods: does 'moving in the picture' pick real action?</p>"]
summary = []
for number, (video_id, duration, has_audio, preview_key) in enumerate(videos, start=1):
    name = f"video {chr(64 + number)}"
    url = presigned_url(preview_key)
    began = time.time()
    rows = measure(url)
    motion_seconds = time.time() - began
    with (OUT / f"{name.replace(' ', '-')}.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=["t", "raw", "camera", "subject"])
        writer.writeheader()
        writer.writerows(rows)

    # The job 4 analysis on the same preview, for comparison: times, scores and kinds only.
    began = time.time()
    changes = read_scene_changes(url, 900)
    windows, segments = [], []
    if has_audio:
        with tempfile.TemporaryDirectory() as folder:
            sound = Path(folder) / "sound.raw"
            extract_sound(url, sound, 900)
            windows = read_sound_windows(sound)
            segments = transcribe_sound(sound, settings.transcribe_model_dir, settings.transcribe_threads).segments
    candidates = build_candidates(find_events(windows, changes, segments, duration), duration)
    analysis_seconds = time.time() - began

    raw_spans = runs(rows, "raw", 2.0)
    subject_spans = runs(rows, "subject", 2.0)
    pct = lambda key, q: round(float(numpy.nanpercentile([r[key] for r in rows], q)), 2)
    summary.append({
        "video": name, "seconds": round(duration, 1), "has_audio": has_audio,
        "motion_pass_seconds": round(motion_seconds, 1), "job4_analysis_seconds": round(analysis_seconds, 1),
        "raw_p10_p50_p90_max": [pct("raw", 10), pct("raw", 50), pct("raw", 90), pct("raw", 100)],
        "subject_p10_p50_p90_max": [pct("subject", 10), pct("subject", 50), pct("subject", 90), pct("subject", 100)],
        "camera_shift_px_p50_p90_max": [pct("camera", 50), pct("camera", 90), pct("camera", 100)],
        "share_of_time_camera_moving_over_2px": round(sum(r["camera"] > 2 for r in rows) / len(rows), 2),
        "corr_raw_subject": round(float(numpy.corrcoef([r["raw"] for r in rows if r["subject"] == r["subject"]], [r["subject"] for r in rows if r["subject"] == r["subject"]])[0, 1]), 2),
        "share_whip_pan": round(sum(r["subject"] != r["subject"] for r in rows) / len(rows), 3),
        "corr_camera_raw": round(float(numpy.corrcoef([r["camera"] for r in rows], [r["raw"] for r in rows])[0, 1]), 2),
        "corr_camera_subject": round(float(numpy.corrcoef([r["camera"] for r in rows if r["subject"] == r["subject"]], [r["subject"] for r in rows if r["subject"] == r["subject"]])[0, 1]), 2),
        "raw_spans_2x_median": [(a, b, round(m, 1)) for a, b, m in raw_spans],
        "subject_spans_2x_median": [(a, b, round(m, 1)) for a, b, m in subject_spans],
        "scene_cuts": [round(c.at_seconds, 1) for c in changes],
        "speech_segments": len(segments),
        "job4_candidates": [(c.start_seconds, c.end_seconds, c.score, sorted({e.kind for e in c.events})) for c in candidates],
    })
    page.append(f"<h2>{html.escape(name)} ({duration:.0f} seconds)</h2>")
    for title, spans in (("Moving in the picture (camera movement taken out)", subject_spans),
                         ("Any change between frames (camera movement included)", raw_spans)):
        page.append(f"<h3>{title}</h3>")
        for start, end, strength in spans[:12]:
            image = f"{name.replace(' ', '-')}-{title[:6].strip().replace(' ', '')}-{start:.1f}.jpg"
            thumbnail(url, (start + end) / 2, OUT / image)
            page.append(f"<figure><img src='{image}'><figcaption>{start:.1f} to {end:.1f} s, {strength:.1f} x usual</figcaption></figure>")
(OUT / "movement.html").write_text("\n".join(page), encoding="utf-8")
(OUT / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
