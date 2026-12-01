"""Offline checks for restoring original KENH_001 content without resurrecting SRT jobs."""
import ast
import json
from pathlib import Path
import sys
import tempfile
import unittest

PIPELINE = Path(__file__).resolve().parents[1] / "pipeline"
sys.path.insert(0, str(PIPELINE))
import process_muse_pipeline as pm
from auto_refill_tien_va_doi import discover_specs, plan_image_tasks


class OriginalWorkflowTests(unittest.TestCase):
    def test_retired_spec_cannot_be_resolved_from_cache(self):
        self.assertIsNone(pm.find_spec("k1_srt_01_vay_cang_giau_hay_ngheo"))

    def test_finance_refill_failure_does_not_stop_other_channels(self):
        import contextlib
        import io
        import os
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as td:
            output = io.StringIO()
            with patch("auto_refill_tien_va_doi.refill_original_workflow", side_effect=TimeoutError), \
                 patch.object(pm, "MEDIA_ROOT", Path(td)), \
                 patch.object(pm, "sync_vps_media_to_E", return_value={"synced_slugs": {}}) as sync, \
                 patch.object(pm, "fetch_hub_tasks", return_value=[]), \
                 patch.object(pm, "enqueue_hub_tasks", return_value=0), \
                 patch.dict(os.environ, {"LOCALAPPDATA": td}), contextlib.redirect_stdout(output):
                pm.main()
            sync.assert_called_once()
            result = json.loads(output.getvalue())
            self.assertFalse(result["original_refill"]["ok"])
            self.assertEqual(result["original_refill"]["error_type"], "TimeoutError")

    def test_original_scripts_are_available_and_have_no_srt_source(self):
        records = discover_specs()
        self.assertEqual(len(records), 10)
        self.assertTrue(all(len(spec["scenes"]) == 11 for _, _, spec in records))
        self.assertTrue(all(pm.find_spec(slug)[0] == "tien-va-doi" for slug, _, _ in records))

    def test_completed_images_and_existing_jobs_are_not_duplicated(self):
        records = discover_specs()[:1]
        slug, _, spec = records[0]
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            tasks = plan_image_tasks(records, [], root)
            self.assertEqual(len(tasks), 1)
            job = {**tasks[0], "status": "QUEUED"}
            self.assertEqual(plan_image_tasks(records, [job], root), [])
            folder = root / "tien-va-doi" / slug / "01_muse_images"
            folder.mkdir(parents=True)
            for scene in spec["scenes"]:
                (folder / f"scene_{scene['id']:02d}.jpg").write_bytes(b"existing" * 1024)
            self.assertEqual(plan_image_tasks(records, [], root), [])

    def test_postproduction_routes_original_content_only(self):
        tree = ast.parse((PIPELINE / "postprod_muse_videos.py").read_text(encoding="utf-8"))
        routing = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                       and any(isinstance(t, ast.Name) and t.id == "CHANNEL_ROUTING" for t in n.targets))
        self.assertEqual(routing["tien-va-doi"][0], "KENH_001")
        self.assertNotIn("tien-va-doi-srt", routing)

    def test_rejected_image_task_can_retry_without_reusing_unique_dedup(self):
        records = discover_specs()[:1]
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            first = plan_image_tasks(records, [], root)[0]
            rejected = {**first, "status": "REJECTED"}
            retry = plan_image_tasks(records, [rejected], root)[0]
            self.assertNotEqual(first["dedup"], retry["dedup"])
            self.assertEqual(first["payload"]["slug"], retry["payload"]["slug"])

    def test_partial_clip_delivery_does_not_overlap_active_batches(self):
        slug = "td01_quy_tac_ba_chiec_lo"
        jobs = [{"status": "RUNNING", "dedup": f"musevid6-s01_06-{slug}", "payload": {}},
                {"status": "QUEUED", "dedup": f"musevid6-s07_11-{slug}", "payload": {}}]
        self.assertEqual(pm.original_clip_batches(slug, list(range(2, 12)), jobs), [])
        jobs[0]["status"] = "SUBMITTED"
        self.assertEqual(pm.original_clip_batches(slug, list(range(2, 12)), jobs), [[2, 3, 4, 5, 6]])

    def test_postproduction_prefers_approved_script_over_media_cache(self):
        path = PIPELINE / "postprod_muse_videos.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "find_spec")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "repo"
            original = repo / "tien-va-doi" / "td01_test" / "episode.json"
            original.parent.mkdir(parents=True)
            original.write_text('{"approved": true}')
            cached = root / "media" / "tien-va-doi" / "td01_test" / "episode.json"
            cached.parent.mkdir(parents=True)
            cached.write_text('{"approved": false}')
            env = {"Path": Path, "REPO_MA": repo, "MEDIA_ROOT": root / "media"}
            exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), "exec"), env)
            self.assertEqual(env["find_spec"]("tien-va-doi", "td01_test"), original)

    def test_received_script_cannot_overwrite_original(self):
        import re
        from types import SimpleNamespace
        path = PIPELINE / "croc_receiver_daemon.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "ingest_received_files")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            received = root / "received"
            received.mkdir()
            (received / "episode.json").write_text('{"title": "unapproved rewrite"}')
            repo = root / "repo"
            original = repo / "tien-va-doi" / "td01_test" / "episode.json"
            original.parent.mkdir(parents=True)
            original.write_text('{"title": "approved original"}')
            env = {"Path": Path, "re": re, "MEDIA_ROOT": root / "media", "log": lambda _: None,
                   "pm": SimpleNamespace(find_spec=lambda _: ("tien-va-doi", original, ""), REPO_MA=repo),
                   "_canonical_channel": lambda slug, fallback: "tien-va-doi"}
            exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), "exec"), env)
            self.assertEqual(env[node.name]("td01_test", received), (0, 0))
            self.assertEqual(json.loads(original.read_text())["title"], "approved original")

    def test_legacy_fetch_rejects_kenh001_even_with_stale_config(self):
        path = Path(r"D:\0.1_FACE_BOOK\macro-tool\reup_daily_3video_pipeline.py")
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        node = next(n for n in tree.body if isinstance(n, ast.FunctionDef)
                    and n.name == "fetch_new_douyin_videos_for_channel")
        env = {"Any": object, "TIKHUB_API_TOKEN": "test-only", "load_reup_hub": lambda: {
            "channels": {"KENH_001": {"enabled": True, "mode": "self_and_reup", "sources": ["old"]}}}}
        exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), "exec"), env)
        self.assertEqual(env[node.name]("KENH_001"), [])


if __name__ == "__main__":
    unittest.main()
