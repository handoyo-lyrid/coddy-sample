# Journal: J002 Library: upload and browse

Append-only. One entry per checkpoint.

## 2026-11-28T03:31Z  S-20261128-0323
- Did: the owner said in the conversation: "create main from the job branch and start job 2". Created `main` at 6bd78f6 from `job/J001-foundation` (a G11 action, granted directly by the owner for this once; not pushed). Created `job/J002-library` from `main`. Opened job J002. Checked the facts the design rests on in scratch (see Learned), then recorded decisions 13 to 18 and the task list.
- Learned:
  - `apt-get install ffmpeg` in the backend image gives ffmpeg 7.1.5 with libx264, libx265, aac, zscale and tonemap. The image grows from 340 MB to 967 MB; the install took about 3 minutes.
  - Test clips can be generated with `testsrc2` and `sine`. Phone-style: encode HEVC with a `select` filter and `-fps_mode vfr` (ffprobe then shows `r_frame_rate` 30/1 but `avg_frame_rate` 2160/89), then remux with `-display_rotation 90 -i in.mov -c copy` to add the rotation; ffprobe reports it as `side_data_list[].rotation` = 90, not as a `rotate` tag. HDR: libx265 needs the colour tags in `-x265-params colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc`; the plain `-color_trc` options alone leave the stream untagged, and zscale then fails with "no path between colorspaces".
  - ffprobe on a text file named `.mp4` exits non-zero with "moov atom not found" and prints an empty JSON object.
  - RustFS multipart facts: decision 13. Presigned URLs carry the host `storage:9000`, which ffmpeg in a container on the Compose network can read.
- Next: write the spec for task 010 (ffmpeg in the image, `probe()`, generated test clips).

## 2026-11-28T03:37Z  S-20261128-0323
- Did: built the backend image with ffmpeg in scratch from the exact Dockerfile of the spec (244 seconds; the coder's build should now reuse the cached layer) and ran a throwaway reference `media.py` with the planned clip generators and tests: 25 backend tests pass (18 existing, 7 new). Wrote the spec for task 010: Dockerfile, clip generators and test file given complete; `media.py` specified by behaviour for the coder to write.
- Learned: `from tests.clips import ...` works with `pythonpath = .` and no `tests/__init__.py`. Generating the four clips and probing them adds about 12 seconds to the backend test run.
- Next: dispatch task 010 attempt 1.
