"""Transcribes the speech in a video on this machine, with faster-whisper and a model that is part of
the backend image.

It reads the raw sound file that `app.signals.extract_sound` writes, ten minutes at a time, so a long
video's sound is never held in memory whole. Nothing is sent anywhere: the model runs on the CPU and
the image has no way to download another one while it runs (decision 28).
"""
import functools
from dataclasses import dataclass
from pathlib import Path

import numpy
from faster_whisper import WhisperModel

from app.signals import BYTES_PER_SAMPLE, SAMPLE_RATE

# The sound is transcribed in chunks of this many seconds. Whisper itself works in 30 second
# windows; the chunks only bound how much sound is in memory at once.
CHUNK_SECONDS = 600
# The name of the file every faster-whisper model folder has; its presence means the model is there.
MODEL_FILE = "model.bin"


@dataclass(frozen=True)
class SpeechSegment:
    """A piece of speech: where it starts and ends in the video, in seconds, and the words said."""

    start_seconds: float
    end_seconds: float
    text: str


@dataclass(frozen=True)
class Transcript:
    """Everything said in a video, in order.

    language is the language the model detected, such as "en", or None when no speech was found.
    """

    language: str | None
    segments: list[SpeechSegment]


def model_available(model_dir: str) -> bool:
    """Return whether the folder model_dir holds the speech model.

    The presence of the file MODEL_FILE in the folder is what means the model is there.
    """
    return (Path(model_dir) / MODEL_FILE).is_file()


@functools.cache
def load_model(model_dir: str, threads: int) -> WhisperModel:
    """Return the speech model for model_dir, loading it once per process.

    The cache means the worker keeps the model for every later video. int8 is the fastest way to
    run it on a CPU and loses almost nothing in accuracy.
    """
    return WhisperModel(model_dir, device="cpu", compute_type="int8", cpu_threads=threads)


def transcribe_sound(path: Path, model_dir: str, threads: int) -> Transcript:
    """Return the speech in the raw sound file at path, in order.

    The file is read `CHUNK_SECONDS` at a time and the times are shifted by where each chunk
    starts, so a long video's sound is never held in memory whole and every segment's time is on
    the video's own timeline. The audio is passed as an array rather than the file, because
    faster-whisper's own reading of sound files fails with PyAV 19 and later. The voice activity
    filter is on, so silence, music and noise give no text. The language is the one detected in
    the first chunk that has speech.
    """
    model = load_model(model_dir, threads)
    chunk_bytes = CHUNK_SECONDS * SAMPLE_RATE * BYTES_PER_SAMPLE
    language: str | None = None
    segments: list[SpeechSegment] = []
    chunk_start = 0.0
    with open(path, "rb") as sound:
        while True:
            data = sound.read(chunk_bytes)
            if not data:
                break
            audio = numpy.frombuffer(data, dtype="<i2").astype(numpy.float32) / 32768.0
            # An array, not the file: faster-whisper's own file reading fails with PyAV 19 and later.
            found, info = model.transcribe(audio, vad_filter=True, beam_size=5)
            chunk_segments: list[SpeechSegment] = []
            for segment in found:
                text = segment.text.strip()
                if not text:
                    continue
                chunk_segments.append(
                    SpeechSegment(
                        start_seconds=round(chunk_start + segment.start, 2),
                        end_seconds=round(chunk_start + segment.end, 2),
                        text=text,
                    )
                )
            if chunk_segments and language is None:
                language = info.language
            segments.extend(chunk_segments)
            chunk_start += CHUNK_SECONDS
    return Transcript(language=language, segments=segments)
