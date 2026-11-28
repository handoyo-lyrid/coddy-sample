import uuid

import pytest
from fastapi.testclient import TestClient

from app.clips import ascii_file_name, utf8_file_name
from app.config import get_settings
from app.db import get_session_factory
from app.main import app
from app.models import Clip, Video
from app.storage import get_s3_client

pytestmark = pytest.mark.usefixtures("clean_library")

client = TestClient(app)

# Stands in for an exported file. The route only passes bytes on, so they need not be a video.
CONTENT = bytes(range(256)) * 8


def add_clip(name: str = "First steps", status: str = "ready", stored: bool = True) -> str:
    """Store a clip row and, unless told otherwise, its file in the storage. Return the clip's id."""
    clip_id = uuid.uuid4()
    key = f"clips/{clip_id}.mp4"
    with get_session_factory()() as session:
        video = Video(filename="a.mov", size_bytes=1, original_key=f"originals/{clip_id}/original.mov", part_size=1)
        session.add(video)
        session.flush()
        session.add(
            Clip(
                id=clip_id,
                video_id=video.id,
                name=name,
                start_seconds=0.0,
                end_seconds=1.0,
                status=status,
                export_key=key if status == "ready" else None,
            )
        )
        session.commit()
    if stored:
        get_s3_client().put_object(Bucket=get_settings().s3_bucket, Key=key, Body=CONTENT, ContentType="video/mp4")
    return str(clip_id)


def test_the_file_of_a_ready_clip_is_served_whole() -> None:
    response = client.get(f"/api/clips/{add_clip()}/file")
    assert response.status_code == 200
    assert response.content == CONTENT
    assert response.headers["content-type"] == "video/mp4"
    assert response.headers["content-length"] == str(len(CONTENT))
    assert response.headers["accept-ranges"] == "bytes"
    assert "content-disposition" not in response.headers


def test_a_byte_range_of_the_file() -> None:
    response = client.get(f"/api/clips/{add_clip()}/file", headers={"Range": "bytes=100-199"})
    assert response.status_code == 206
    assert response.content == CONTENT[100:200]
    assert response.headers["content-range"] == f"bytes 100-199/{len(CONTENT)}"


def test_a_range_that_cannot_be_served() -> None:
    response = client.get(f"/api/clips/{add_clip()}/file", headers={"Range": f"bytes={len(CONTENT)}-"})
    assert response.status_code == 416


def test_a_download_is_an_attachment_named_after_the_clip() -> None:
    response = client.get(f"/api/clips/{add_clip()}/file", params={"download": "true"})
    assert response.status_code == 200
    assert response.content == CONTENT
    assert response.headers["content-disposition"] == (
        "attachment; filename=\"First steps.mp4\"; filename*=UTF-8''First%20steps.mp4"
    )


def test_a_download_name_is_safe_whatever_the_clip_is_called() -> None:
    clip_id = add_clip(name='Ni\u00f1os: "la playa" 1/2')
    response = client.get(f"/api/clips/{clip_id}/file", params={"download": "true"})
    assert response.headers["content-disposition"] == (
        "attachment; filename=\"Ni_os_ _la playa_ 1_2.mp4\"; filename*=UTF-8''Ni%C3%B1os%20la%20playa%2012.mp4"
    )


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("First steps", "First steps.mp4"),
        ("day-1_take.2", "day-1_take.2.mp4"),
        ("Ni\u00f1os", "Ni_os.mp4"),
        ('a/b\\c:d*e?f"g<h>i|j', "a_b_c_d_e_f_g_h_i_j.mp4"),
        ("  . trimmed . ", "trimmed.mp4"),
        ("\u6d77", "_.mp4"),
        ("...", "clip.mp4"),
        ("x" * 150, "x" * 100 + ".mp4"),
    ],
)
def test_the_plain_file_name(name: str, expected: str) -> None:
    assert ascii_file_name(name) == expected


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("First steps", "First%20steps.mp4"),
        ("Ni\u00f1os", "Ni%C3%B1os.mp4"),
        ('a/b\\c:d*e?f"g<h>i|j', "abcdefghij.mp4"),
        ("line\nbreak", "linebreak.mp4"),
        ("\u6d77", "%E6%B5%B7.mp4"),
        ('?"*', "clip.mp4"),
        ("x" * 150, "x" * 100 + ".mp4"),
    ],
)
def test_the_file_name_for_clients_that_understand_utf8(name: str, expected: str) -> None:
    assert utf8_file_name(name) == expected


@pytest.mark.parametrize("status", ["processing", "failed"])
def test_the_file_of_a_clip_that_is_not_ready_is_not_found(status: str) -> None:
    response = client.get(f"/api/clips/{add_clip(status=status, stored=False)}/file")
    assert response.status_code == 404
    assert response.json() == {"detail": "clip is not ready"}


def test_the_file_of_an_unknown_clip_is_not_found() -> None:
    response = client.get(f"/api/clips/{uuid.uuid4()}/file")
    assert response.status_code == 404
    assert response.json() == {"detail": "clip not found"}


def test_a_file_that_is_missing_in_the_storage_is_not_found() -> None:
    response = client.get(f"/api/clips/{add_clip(stored=False)}/file")
    assert response.status_code == 404
    assert response.json() == {"detail": "file not found"}
