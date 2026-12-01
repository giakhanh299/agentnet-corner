"""One completed original Tiền Và Đời AI render per Bangkok day.

Uses a separate state and lock from the daily Stickman workflow.
Existing QC reports count too, so restarts or a new state file cannot reset quota.
"""
from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path

from daily_stickman import BANGKOK, LockBusy, atomic_json, local_now, process_lock


def completed_today(root: Path, state: dict, day: str) -> bool:
    if day in state.get("completed_days", {}):
        return True
    for report in root.glob("td*/03_final_v2/qc_report_v2.json"):
        # Ignore orphan reports that do not have an actual finished video.
        slug = report.parent.parent.name
        if not (report.parent / f"{slug}.mp4").is_file():
            continue
        try:
            data = json.loads(report.read_text(encoding="utf-8"))
            stamp = data.get("rendered_at")
            when = datetime.fromisoformat(stamp).astimezone(BANGKOK) if stamp else datetime.fromtimestamp(report.stat().st_mtime, BANGKOK)
        except (ValueError, OSError, TypeError):
            # A malformed report may still belong to a successful render.
            when = datetime.fromtimestamp(report.stat().st_mtime, BANGKOK)
        if when.date().isoformat() == day:
            return True
    return False


class AISlot:
    def __init__(self, lock, root: Path, day: str, slug: str, state: dict, now):
        self.lock, self.root, self.day, self.slug = lock, root, day, slug
        self.state, self.now = state, now
        self.closed = False

    def commit(self):
        completion_day = local_now(self.now).date().isoformat()
        days = self.state.setdefault("completed_days", {})
        for day in (self.day, completion_day):
            days[day] = {"slug": self.slug, "completed_at": local_now(self.now).isoformat()}
        self.state.update(daily_limit=1, timezone="Asia/Bangkok")
        atomic_json(self.root / "_daily_ai_state.json", self.state)

    def close(self):
        if not self.closed:
            self.lock.__exit__(None, None, None)
            self.closed = True


def reserve_ai_slot(root: Path, slug: str, now=None) -> AISlot | None:
    root = Path(root)
    lock = process_lock(root / ".daily_ai.lock")
    try:
        lock.__enter__()
    except LockBusy:
        return None
    try:
        path = root / "_daily_ai_state.json"
        state = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        if not isinstance(state, dict) or not isinstance(state.get("completed_days", {}), dict):
            raise ValueError("invalid daily AI state")
        day = local_now(now).date().isoformat()
        if completed_today(root, state, day):
            lock.__exit__(None, None, None)
            return None
        return AISlot(lock, root, day, slug, state, now)
    except (OSError, ValueError, TypeError):
        lock.__exit__(None, None, None)
        print("AI_DAILY_LIMIT: state unavailable; finance render deferred", flush=True)
        return None
