from datetime import datetime, timedelta
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
from daily_ai_limit import BANGKOK, reserve_ai_slot
from daily_stickman import decide

TODAY = datetime(2026, 11, 30, 21, 0, tzinfo=BANGKOK)


class DailyAILimitTests(unittest.TestCase):
    def test_one_success_per_day_then_next_day_available(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            slot = reserve_ai_slot(root, "td01", TODAY)
            self.assertIsNotNone(slot)
            slot.commit()
            slot.close()
            self.assertIsNone(reserve_ai_slot(root, "td02", TODAY))
            tomorrow = reserve_ai_slot(root, "td02", TODAY + timedelta(days=1))
            self.assertIsNotNone(tomorrow)
            tomorrow.close()

    def test_parallel_render_blocked_but_failure_can_retry(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            first = reserve_ai_slot(root, "td01", TODAY)
            self.assertIsNone(reserve_ai_slot(root, "td02", TODAY))
            first.close()  # Failed before completion: no quota consumed.
            retry = reserve_ai_slot(root, "td01", TODAY)
            self.assertIsNotNone(retry)
            retry.close()

    def test_existing_output_counts_when_state_file_is_missing(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            final = root / "td01_test" / "03_final_v2"
            final.mkdir(parents=True)
            (final / "td01_test.mp4").write_bytes(b"video")
            (final / "qc_report_v2.json").write_text(json.dumps({"rendered_at": TODAY.isoformat()}))
            self.assertIsNone(reserve_ai_slot(root, "td02", TODAY))

    def test_orphan_report_does_not_consume_quota(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            final = root / "td01_test" / "03_final_v2"
            final.mkdir(parents=True)
            (final / "qc_report_v2.json").write_text(json.dumps({"rendered_at": TODAY.isoformat()}))
            slot = reserve_ai_slot(root, "td02", TODAY)
            self.assertIsNotNone(slot)
            slot.close()

    def test_stickman_and_ai_have_independent_quotas(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            slot = reserve_ai_slot(root, "td01", TODAY)
            slot.commit()
            slot.close()
            queue = {"enabled": True, "daily_limit": 1, "local_time": "20:30", "timezone": "Asia/Bangkok",
                     "episodes": [{"slug": "sm01", "title": "Example", "spec": str(root / "script.json")}]}
            self.assertEqual(decide(queue, {}, TODAY)["status"], "ready")

    def test_midnight_completion_reserves_both_days(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            clock = [TODAY]
            slot = reserve_ai_slot(root, "td01", lambda: clock[0])
            clock[0] += timedelta(days=1)
            slot.commit()
            slot.close()
            self.assertIsNone(reserve_ai_slot(root, "td02", TODAY))
            self.assertIsNone(reserve_ai_slot(root, "td02", clock[0]))

    def test_corrupt_state_defers_ai_and_releases_lock(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "_daily_ai_state.json").write_text("not-json")
            self.assertIsNone(reserve_ai_slot(root, "td01", TODAY))
            (root / "_daily_ai_state.json").write_text("{}")
            slot = reserve_ai_slot(root, "td01", TODAY)
            self.assertIsNotNone(slot)
            slot.close()


if __name__ == "__main__":
    unittest.main()
