"""Offline tests: all rendering/staging is injected and all writes are temporary."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

PIPELINE = Path(__file__).resolve().parents[1] / "pipeline"
sys.path.insert(0, str(PIPELINE))
import daily_stickman as daily


class DailyStickmanTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.queue_path = self.root / "queue.json"
        self.out = self.root / "out"
        self.state_path = self.out / "state.json"
        self.now = datetime(2026, 11, 29, 21, 0, tzinfo=daily.BANGKOK)
        self.spec = self.root / "script.yaml"
        self.spec.write_text("template: stickman\nslug: one\nbeats: []\n", encoding="utf-8")
        self.queue = {"enabled": True, "daily_limit": 1, "local_time": "20:30",
                      "timezone": "Asia/Bangkok", "episodes": [
                          {"slug": slug, "title": "Tiền và đời " + slug, "spec": str(self.spec)}
                          for slug in ("one", "one", "two")]}
        self.write_queue()
        self.staged = []
        self.calls = []

    def write_queue(self):
        self.queue_path.write_text(json.dumps(self.queue), encoding="utf-8")

    def state(self):
        return daily.read_json(self.state_path)

    def render(self, command, **kwargs):
        self.calls.append((command, kwargs))
        # Verify durable reservation and lock exist before subprocess launch.
        self.assertEqual(self.state()["job"]["status"], "running")
        self.assertEqual(self.state()["pid"], os.getpid())
        target = Path(command[command.index("--out") + 1])
        (target / "final.mp4").write_bytes(b"offline fake video")
        (target / "qc_report.json").write_text('{"outcome":"PASS"}', encoding="utf-8")
        kwargs["stdout"].write("offline render\n")
        return subprocess.CompletedProcess(command, 0)

    def stage(self, video, slug, title):
        self.staged.append((video, slug, title))
        return self.root / ("stickman_" + slug + ".mp4")

    def run_daily(self, **kwargs):
        options = dict(queue=self.queue_path, out_root=self.out, now=self.now,
                       runner=self.render, stage=self.stage)
        options.update(kwargs)
        return daily.run(**options)

    def test_success_and_daily_quota_even_run_now_and_high_config_limit(self):
        self.queue["daily_limit"] = 99
        self.write_queue()
        self.assertEqual(self.run_daily()["status"], "completed")
        self.assertEqual(self.run_daily(run_now=True)["status"], "daily_limit")
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(len(self.staged), 1)
        state = self.state()
        self.assertEqual(state["last_completed_day"], "2026-11-29")
        self.assertEqual(state["completed_slugs"], ["one"])
        command, options = self.calls[0]
        self.assertEqual(command, [sys.executable, "-m", "auto99.studio_cli", "run-local",
                                  "--spec", str(self.spec), "--out", str(self.out / "one"),
                                  "--quality", "high"])
        self.assertEqual(options["cwd"], str(daily.REPO))
        self.assertEqual(options["timeout"], 3600)
        self.assertEqual(options["stderr"], subprocess.STDOUT)
        self.assertIn("offline render", Path(state["job"]["log"]).read_text())

    def test_next_day_chooses_next_unique_episode_then_queue_empty(self):
        self.run_daily()
        result = self.run_daily(now=self.now + timedelta(days=1))
        self.assertEqual(result["job"]["slug"], "two")
        self.assertTrue(result["queue_exhausted"])
        self.assertIn("exhausted", self.state()["queue_exhausted_warning"])
        for offset in (2, 3, 30):
            self.assertEqual(self.run_daily(now=self.now + timedelta(days=offset))["status"], "queue_empty")
        self.assertEqual(len(self.calls), 2)

    def test_initial_empty_queue(self):
        self.queue["episodes"] = []
        self.write_queue()
        self.assertEqual(self.run_daily()["status"], "queue_empty")
        self.assertFalse(self.calls)
        self.assertIn("exhausted", self.state()["queue_exhausted_warning"])

    def test_fail_retry_success(self):
        fail = Mock(return_value=subprocess.CompletedProcess([], 1))
        self.assertEqual(self.run_daily(runner=fail)["status"], "failed")
        self.assertEqual(self.state()["failed_attempt_count"], 1)
        self.assertEqual(self.run_daily()["status"], "completed")
        self.assertEqual(self.state()["attempts_by_day"]["2026-11-29"], 2)
        self.assertEqual(self.run_daily()["status"], "daily_limit")

    def test_failures_capped_at_two_and_reset_next_day(self):
        fail = Mock(return_value=subprocess.CompletedProcess([], 7))
        for _ in range(2):
            self.assertEqual(self.run_daily(runner=fail)["status"], "failed")
        self.assertEqual(self.run_daily(runner=fail, run_now=True)["status"], "retry_limit")
        self.assertEqual(fail.call_count, 2)
        self.assertEqual(self.state()["failed_attempt_count"], 2)
        self.assertEqual(self.run_daily(now=self.now + timedelta(days=1))["status"], "completed")

    def test_qc_rejection_even_exit_zero(self):
        def rejected(command, **kwargs):
            self.render(command, **kwargs)
            (self.out / "one" / "qc_report.json").write_text('{"outcome":"FAIL"}')
            return subprocess.CompletedProcess(command, 0)
        self.assertEqual(self.run_daily(runner=rejected)["status"], "failed")
        self.assertFalse(self.staged)
        self.assertNotIn("last_completed_day", self.state())

    def test_missing_video_and_malformed_qc_rejected(self):
        def broken(command, **kwargs):
            self.calls.append(command)
            (self.out / "one" / "qc_report.json").write_text("not json")
            return subprocess.CompletedProcess(command, 0)
        self.assertEqual(self.run_daily(runner=broken)["status"], "failed")
        def bad_qc(command, **kwargs):
            self.render(command, **kwargs)
            (self.out / "one" / "qc_report.json").write_text("not json")
            return subprocess.CompletedProcess(command, 0)
        self.assertEqual(self.run_daily(runner=bad_qc)["status"], "failed")
        self.assertFalse(self.staged)

    def test_stale_artifacts_do_not_turn_noop_into_success(self):
        target = self.out / "one"
        target.mkdir(parents=True)
        (target / "final.mp4").write_bytes(b"old")
        (target / "qc_report.json").write_text('{"outcome":"PASS"}')
        noop = Mock(return_value=subprocess.CompletedProcess([], 0))
        result = self.run_daily(runner=noop)
        self.assertEqual(result["status"], "failed")
        self.assertIn("stale", result["job"]["error"])
        self.assertFalse(self.staged)

    def test_stage_failure_resumes_without_render_even_next_day(self):
        broken_stage = Mock(side_effect=OSError("inbox unavailable"))
        self.assertEqual(self.run_daily(stage=broken_stage)["status"], "stage_failed")
        self.assertEqual(self.state()["job"]["status"], "rendered")
        self.assertEqual(self.run_daily(now=self.now + timedelta(days=1))["status"], "completed")
        self.assertEqual(len(self.calls), 1)

    def test_unknown_exit_on_restart_blocks_duplicate_across_days(self):
        def interrupted(*args, **kwargs):
            raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.run_daily(runner=interrupted)
        for days in (0, 1):
            self.assertEqual(self.run_daily(now=self.now + timedelta(days=days))["status"], "recovery_required")
        self.assertFalse(self.calls)

    def test_reentrant_invocation_during_render_is_locked(self):
        def render(command, **kwargs):
            self.assertEqual(self.run_daily()["status"], "locked")
            return self.render(command, **kwargs)
        self.assertEqual(self.run_daily(runner=render)["status"], "completed")

    def test_cross_process_lock_and_release(self):
        code = ("import sys;sys.path.insert(0,sys.argv[1]);import daily_stickman as d;"
                "from pathlib import Path;"
                "\ntry:\n with d.process_lock(Path(sys.argv[2])): print('acquired')"
                "\nexcept d.LockBusy: print('locked')")
        path = self.root / "cross.lock"
        def child():
            return subprocess.run([sys.executable, "-B", "-c", code, str(PIPELINE), str(path)],
                                  capture_output=True, text=True, timeout=15, check=True).stdout.strip()
        with daily.process_lock(path):
            self.assertEqual(child(), "locked")
        self.assertTrue(path.exists())
        self.assertEqual(child(), "acquired")

    def test_dry_run_is_read_only_even_when_lock_is_held(self):
        absent = self.root / "absent"
        result = self.run_daily(dry_run=True, out_root=absent)
        self.assertEqual(result["status"], "ready")
        self.assertFalse(absent.exists())
        with daily.process_lock(self.out / ".daily_stickman.lock"):
            before = {str(p): (p.stat().st_size, p.stat().st_mtime_ns)
                      for p in self.root.rglob("*") if p.is_file()}
            self.assertEqual(self.run_daily(dry_run=True)["status"], "ready")
            after = {str(p): (p.stat().st_size, p.stat().st_mtime_ns)
                     for p in self.root.rglob("*") if p.is_file()}
            self.assertEqual(before, after)
        self.assertFalse(self.calls)
        self.assertFalse(self.staged)

    def test_fixed_bangkok_threshold_and_run_now(self):
        before = datetime(2026, 11, 29, 13, 29, tzinfo=timezone.utc)
        boundary = before + timedelta(minutes=1)
        self.assertEqual(daily.decide(self.queue, {}, before)["status"], "before_local_time")
        self.assertEqual(daily.decide(self.queue, {}, boundary)["status"], "ready")
        self.assertEqual(self.run_daily(now=before, run_now=True)["status"], "completed")
        self.assertEqual(self.run_daily(now=before, run_now=True)["status"], "daily_limit")
        with self.assertRaises(ValueError):
            daily.decide(self.queue, {}, datetime(2026, 11, 29))

    def test_disabled_and_zero_limit_cannot_be_bypassed(self):
        for key, value, expected in (("enabled", False, "disabled"), ("daily_limit", 0, "daily_limit")):
            queue = {**self.queue, key: value}
            self.assertEqual(daily.decide(queue, {}, self.now, True)["status"], expected)

    def test_unsafe_slug_and_corrupt_state_fail_closed(self):
        for slug in ("../escape", "a/b", "CON", "LPT1", ""):
            queue = {**self.queue, "episodes": [{**self.queue["episodes"][0], "slug": slug}]}
            with self.assertRaises(ValueError):
                daily.decide(queue, {}, self.now)
        self.out.mkdir()
        self.state_path.write_text("{corrupt")
        with self.assertRaises(ValueError):
            self.run_daily()
        self.assertFalse(self.calls)

    def test_render_crossing_midnight_reserves_both_days(self):
        clock = [self.now.replace(hour=23, minute=59)]
        def render(command, **kwargs):
            clock[0] += timedelta(minutes=2)
            return self.render(command, **kwargs)
        self.assertEqual(self.run_daily(now=lambda: clock[0], runner=render)["status"], "completed")
        self.assertEqual(self.run_daily(now=clock[0], run_now=True)["status"], "daily_limit")
        self.assertEqual(self.state()["completed_days"], ["2026-11-29", "2026-11-30"])

    def test_existing_auto99_sample_manifest_is_passed_through(self):
        sample = daily.REPO / "stickman-shorts" / "videos" / "2026-11-15_ep001-cam-dau-lam-viec" / "script.yaml"
        self.assertTrue(sample.is_file())
        self.queue["episodes"][0]["spec"] = str(sample)
        self.write_queue()
        self.assertEqual(self.run_daily()["status"], "completed")
        self.assertEqual(self.calls[0][0][5], str(sample))

    def test_timeout_retains_reservation_for_potential_descendants(self):
        runner = Mock(side_effect=subprocess.TimeoutExpired("offline", 3600))
        self.assertEqual(self.run_daily(runner=runner)["status"], "recovery_required")
        self.assertEqual(self.run_daily()["status"], "recovery_required")
        self.assertEqual(self.state()["failed_attempt_count"], 1)
        self.assertFalse(self.calls)

    def test_real_staging_only_copies_video_and_utf8_caption_to_temp_inbox(self):
        inbox = self.root / "approval-inbox"
        with patch.object(daily, "STAGING_ROOT", inbox):
            result = self.run_daily(stage=daily.stage_video)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(sorted(p.name for p in inbox.iterdir()),
                         ["stickman_one.caption.txt", "stickman_one.mp4"])
        self.assertEqual((inbox / "stickman_one.mp4").read_bytes(), b"offline fake video")
        self.assertEqual((inbox / "stickman_one.caption.txt").read_text(encoding="utf-8"),
                         "Tiền và đời one\n")


if __name__ == "__main__":
    unittest.main()
