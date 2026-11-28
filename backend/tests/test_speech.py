import subprocess
from pathlib import Path

import pytest

from app import speech
from app.config import get_settings
from app.signals import extract_sound
from tests.clips import MOMENTS_SPEECH, make_moments_clip, make_plain_clip

TIMEOUT = 120.0


def model_dir() -> str:
    """The folder of the speech model the backend image carries."""
    return get_settings().transcribe_model_dir


def transcribe(path: Path) -> speech.Transcript:
    """Transcribe a raw sound file with the image's model and the configured number of threads."""
    return speech.transcribe_sound(path, model_dir(), get_settings().transcribe_threads)


def make_speech_sound(path: Path, words: str, silence_seconds: float) -> Path:
    """Write raw 16 kHz mono samples, as extract_sound does, of silence followed by a voice saying words."""
    mix = f"[0:a]adelay={int(silence_seconds * 1000)}:all=1,apad=pad_dur=1[a]"
    command = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y"]
    command += ["-f", "lavfi", "-i", f"flite=text='{words}':voice=slt", "-filter_complex", mix, "-map", "[a]"]
    command += ["-ac", "1", "-ar", "16000", "-f", "s16le", "-acodec", "pcm_s16le", str(path)]
    subprocess.run(command, check=True, capture_output=True)
    return path


def test_the_image_carries_the_speech_model() -> None:
    assert speech.model_available(model_dir())


def test_a_folder_without_a_model_is_not_a_model(tmp_path: Path) -> None:
    assert not speech.model_available(str(tmp_path))


def test_the_model_is_loaded_once_per_process() -> None:
    threads = get_settings().transcribe_threads
    assert speech.load_model(model_dir(), threads) is speech.load_model(model_dir(), threads)


def test_the_words_of_the_moments_clip_are_transcribed_where_they_are_said(tmp_path: Path) -> None:
    sound = tmp_path / "sound.raw"
    extract_sound(str(make_moments_clip(tmp_path / "moments.mp4")), sound, TIMEOUT)
    transcript = transcribe(sound)
    assert transcript.language == "en"
    words = " ".join(segment.text for segment in transcript.segments).lower()
    assert "birthday" in words
    assert "dolphins" in words
    first = transcript.segments[0]
    assert abs(first.start_seconds - MOMENTS_SPEECH[0]) < 1.0
    assert first.end_seconds > first.start_seconds


def test_a_tone_has_no_speech_and_no_language(tmp_path: Path) -> None:
    sound = tmp_path / "sound.raw"
    extract_sound(str(make_plain_clip(tmp_path / "plain.mp4", seconds=5)), sound, TIMEOUT)
    assert transcribe(sound) == speech.Transcript(language=None, segments=[])


def test_the_times_of_a_later_chunk_count_from_the_start_of_the_video(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # With chunks of 5 seconds, words said after 6 seconds of silence are in the second chunk.
    monkeypatch.setattr(speech, "CHUNK_SECONDS", 5)
    transcript = transcribe(make_speech_sound(tmp_path / "late.raw", "Look at the dolphins", silence_seconds=6.0))
    assert "dolphins" in " ".join(segment.text for segment in transcript.segments).lower()
    assert 5.5 <= transcript.segments[0].start_seconds <= 7.0
