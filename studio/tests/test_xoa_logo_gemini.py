"""Tests cho studio/pipeline/xoa_logo_gemini.py (FFmpeg hậu kỳ xóa logo Gemini/Veo)."""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1] / "pipeline"
sys.path.insert(0, str(PIPELINE))
import xoa_logo_gemini as xl  # noqa: E402

HAS_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


class BoxAndFilterUnitTests(unittest.TestCase):
    def test_compute_logo_box_stays_inside_frame_for_all_corners(self):
        for w, h in ((720, 1280), (1080, 1920), (1280, 720), (160, 120)):
            for corner in ("br", "bl", "tr", "tl"):
                x, y, bw, bh = xl.compute_logo_box(w, h, corner=corner)
                self.assertGreaterEqual(x, 2)
                self.assertGreaterEqual(y, 2)
                self.assertLessEqual(x + bw, w - 2)
                self.assertLessEqual(y + bh, h - 2)
                self.assertGreaterEqual(bw, 8)
                self.assertGreaterEqual(bh, 8)

    def test_build_video_filter_modes(self):
        vf_delogo, box = xl.build_video_filter(1080, 1920, mode="delogo", corner="br")
        self.assertIn("delogo=x=", vf_delogo)
        self.assertIsNotNone(box)

        vf_crop, box_c = xl.build_video_filter(1080, 1920, mode="crop", corner="br")
        self.assertIn("crop=1080:", vf_crop)
        self.assertIsNone(box_c)

        vf_blur, box_b = xl.build_video_filter(1080, 1920, mode="blur", corner="bl")
        self.assertIn("boxblur=", vf_blur)
        self.assertIsNotNone(box_b)


@unittest.skipUnless(HAS_FFMPEG, "cần ffmpeg/ffprobe để test render thật")
class RealFFmpegCleanTests(unittest.TestCase):
    def _make_dummy_clip(self, path: Path, width: int = 360, height: int = 640, with_audio: bool = True) -> None:
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", f"color=c=0x224466:s={width}x{height}:r=24:d=0.8",
        ]
        if with_audio:
            cmd += ["-f", "lavfi", "-i", "sine=frequency=440:duration=0.8"]
        cmd += ["-vf", f"drawbox=x={width - 75}:y={height - 40}:w=65:h=26:color=white:t=fill"]
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p"]
        if with_audio:
            cmd += ["-c:a", "aac", "-shortest"]
        else:
            cmd += ["-an"]
        cmd.append(str(path))
        proc = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)

    def test_clean_dir_idempotent_and_preserves_audio_and_size(self):
        with tempfile.TemporaryDirectory() as td:
            clip_dir = Path(td) / "02_muse_clips"
            clip_dir.mkdir()
            clip = clip_dir / "scene_01.mp4"
            self._make_dummy_clip(clip, width=360, height=640, with_audio=True)

            rep1 = xl.clean_clips_in_dir(clip_dir, mode="delogo", corner="br", prefer_nvenc=False)
            self.assertEqual(rep1["cleaned"], 1)
            self.assertEqual(rep1["skipped"], 0)
            self.assertEqual(rep1["errors"], [])

            meta = xl.probe_video(clip)
            self.assertEqual(meta["width"], 360)
            self.assertEqual(meta["height"], 640)
            self.assertTrue(meta["has_audio"])
            self.assertGreater(meta["duration_s"], 0.6)

            rep2 = xl.clean_clips_in_dir(clip_dir, mode="delogo", corner="br", prefer_nvenc=False)
            self.assertEqual(rep2["cleaned"], 0)
            self.assertEqual(rep2["skipped"], 1)

    def test_crop_mode_and_inbox_tree_preserves_subfolders(self):
        with tempfile.TemporaryDirectory() as td:
            raw_root = Path(td) / "raw_gemini_videos"
            clean_root = Path(td) / "clean_gemini_videos"
            src = raw_root / "sa-ban-lang-que" / "ep05" / "clip1.mp4"
            src.parent.mkdir(parents=True)
            self._make_dummy_clip(src, width=360, height=640, with_audio=False)

            rep = xl.clean_inbox_tree(raw_root, clean_root, mode="crop", corner="br", prefer_nvenc=False)
            self.assertEqual(rep["cleaned"], 1)
            self.assertEqual(rep["errors"], [])
            out_file = clean_root / "sa-ban-lang-que" / "ep05" / "clip1.mp4"
            self.assertTrue(out_file.is_file())
            meta = xl.probe_video(out_file)
            self.assertEqual((meta["width"], meta["height"]), (360, 640))
            self.assertFalse(meta["has_audio"])


if __name__ == "__main__":
    unittest.main()
