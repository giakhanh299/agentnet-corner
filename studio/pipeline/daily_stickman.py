"""Daily, local-only Auto99 renderer; scheduling is owned by the caller.

An interrupted ``running`` reservation fails closed: without a recorded exit
code we cannot prove success or safely launch a second renderer. Inspect the
recorded PID/log before manually reconciling that reservation. A ``rendered``
reservation, in contrast, can resume staging without rendering again.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import uuid

REPO = Path(__file__).resolve().parents[2]
DEFAULT_QUEUE = REPO / "stickman-shorts" / "daily_queue.json"
DEFAULT_OUT_ROOT = Path(r"E:\MUSE_MEDIA_STUDIO\stickman_daily")
STAGING_ROOT = Path(r"D:\0.1_FACE_BOOK\videos_upload\KENH_001_TienVaDoi\02_MOI_RENDER_CHO_XAC_NHAN")
BANGKOK = timezone(timedelta(hours=7), "Asia/Bangkok")
MAX_ATTEMPTS = 2


def local_now(now=None):
    value = now() if callable(now) else now
    value = value or datetime.now(timezone.utc)
    if value.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    return value.astimezone(BANGKOK)


def validate_queue(queue):
    if not isinstance(queue, dict):
        raise ValueError("queue must be an object")
    if not isinstance(queue.get("enabled"), bool):
        raise ValueError("enabled must be boolean")
    limit = queue.get("daily_limit", 1)
    if type(limit) is not int or limit < 0:
        raise ValueError("daily_limit must be a nonnegative integer")
    if queue.get("timezone", "Asia/Bangkok") != "Asia/Bangkok":
        raise ValueError("only Asia/Bangkok is supported")
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", queue.get("local_time", "20:30")):
        raise ValueError("local_time must be HH:MM")
    episodes = queue.get("episodes")
    if not isinstance(episodes, list):
        raise ValueError("episodes must be an array")
    for episode in episodes:
        if not isinstance(episode, dict):
            raise ValueError("episode must be an object")
        slug = episode.get("slug", "")
        if not isinstance(slug, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,119}", slug):
            raise ValueError("unsafe episode slug")
        # Windows device names are invalid even with an extension.
        if re.fullmatch(r"(?i:con|prn|aux|nul|com[1-9]|lpt[1-9])", slug):
            raise ValueError("reserved Windows slug")
        if not isinstance(episode.get("title"), str) or not episode["title"].strip():
            raise ValueError("episode title is required")
        spec = episode.get("spec")
        if not isinstance(spec, str) or not Path(spec).is_absolute():
            raise ValueError("episode spec must be an absolute path")
        if Path(spec).suffix.lower() not in {".json", ".yaml", ".yml"}:
            raise ValueError("episode spec must be JSON or YAML")


def decide(queue, state, now=None, run_now=False):
    """Pure scheduling decision. run_now bypasses time, never limits/enabled."""
    validate_queue(queue)
    current = local_now(now)
    day = current.date().isoformat()
    result = {"status": "ready", "day": day}
    pending = state.get("job", {})
    if pending.get("status") == "running":
        return {**result, "status": "recovery_required", "job": pending}
    if not queue["enabled"]:
        return {**result, "status": "disabled"}
    if pending.get("status") == "rendered":
        return {**result, "status": "resume_staging", "job": pending}
    if (queue.get("daily_limit", 1) == 0 or state.get("last_completed_day") == day
            or day in state.get("completed_days", [])):
        return {**result, "status": "daily_limit"}
    if not run_now and current.strftime("%H:%M") < queue.get("local_time", "20:30"):
        return {**result, "status": "before_local_time"}
    if state.get("attempts_by_day", {}).get(day, 0) >= MAX_ATTEMPTS:
        return {**result, "status": "retry_limit"}
    completed = set(state.get("completed_slugs", []))
    episode = next((e for e in queue["episodes"] if e["slug"] not in completed), None)
    if episode is None:
        return {**result, "status": "queue_empty", "warning": "queue exhausted; add new unique episodes"}
    return {**result, "episode": dict(episode)}


def read_json(path, *, missing=None):
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        if missing is not None:
            return missing
        raise
    if not isinstance(value, dict):
        raise ValueError(f"expected JSON object: {path}")
    return value


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     prefix=path.name + ".", suffix=".tmp", delete=False) as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
        temporary = stream.name
    os.replace(temporary, path)


class LockBusy(Exception):
    pass


@contextmanager
def process_lock(path):
    """Persistent, nonblocking lock file; never unlink a lock inode."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as stream:
        # msvcrt can lock a byte beyond EOF, so no initialization race/write.
        stream.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise LockBusy(str(path)) from exc
        try:
            yield
        finally:
            if os.name == "nt":
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def stage_video(video, slug, title):
    """Copy only to the human approval inbox. No publishing APIs or flags."""
    STAGING_ROOT.mkdir(parents=True, exist_ok=True)
    destination = STAGING_ROOT / f"stickman_{slug}.mp4"
    caption = destination.with_suffix(".caption.txt")
    # Each replacement is atomic; retrying after interruption is idempotent.
    for target, source in ((destination, Path(video)), (caption, None)):
        with tempfile.NamedTemporaryFile(dir=STAGING_ROOT, prefix=target.name + ".",
                                         suffix=".tmp", delete=False) as stream:
            if source is not None:
                with source.open("rb") as source_stream:
                    shutil.copyfileobj(source_stream, stream)
            else:
                stream.write((title + "\n").encode("utf-8"))
            stream.flush()
            os.fsync(stream.fileno())
            temporary = stream.name
        os.replace(temporary, target)
    return str(destination)


def fingerprint(path):
    try:
        stat = path.stat()
        return [stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size]
    except FileNotFoundError:
        return None


def verify_artifacts(out, baseline=None):
    for name in ("final.mp4", "qc_report.json"):
        path = out / name
        if not path.is_file():
            raise ValueError(f"missing {name}")
        if baseline is not None and fingerprint(path) == baseline.get(name):
            raise ValueError(f"stale {name} from an earlier attempt")
    if read_json(out / "qc_report.json").get("outcome") != "PASS":
        raise ValueError("QC outcome is not PASS")


def run(queue=DEFAULT_QUEUE, out_root=DEFAULT_OUT_ROOT, state=None, *,
        run_now=False, dry_run=False, now=None, runner=None, stage=None):
    """Run at most one attempt. runner has subprocess.run's signature.

    stage(video_path, slug, title) is injectable; offline callers MUST inject it.
    dry_run performs only reads, including no lock-file or directory creation.
    All invocations sharing an out_root serialize even with alternate state paths.
    """
    out_root = Path(out_root).resolve()
    state_path = Path(state) if state is not None else out_root / "state.json"
    runner = runner or subprocess.run
    stage = stage or stage_video
    if dry_run:
        return {**decide(read_json(queue), read_json(state_path, missing={}), now, run_now),
                "dry_run": True}
    try:
        with process_lock(out_root / ".daily_stickman.lock"):
            # Also guard an explicitly shared state used with different roots.
            with process_lock(state_path.with_name(state_path.name + ".lock")):
                return _run_locked(queue, out_root, state_path, run_now, now, runner, stage)
    except LockBusy:
        return {"status": "locked"}


def _run_locked(queue_path, out_root, state_path, run_now, now, runner, stage):
    queue = read_json(queue_path)
    state = read_json(state_path, missing={})
    decision = decide(queue, state, now, run_now)
    status = decision["status"]
    if status not in {"ready", "resume_staging"}:
        if status == "queue_empty":
            state.update(status=status, queue_exhausted_warning=decision["warning"], pid=os.getpid())
            atomic_json(state_path, state)
        return decision
    if status == "ready":
        episode = decision["episode"]
        day = decision["day"]
        out = out_root / episode["slug"]
        out.mkdir(parents=True, exist_ok=True)
        log = out / f"render_{day}_{uuid.uuid4().hex}.log"
        baseline = {name: fingerprint(out / name) for name in ("final.mp4", "qc_report.json")}
        job = {**episode, "status": "running", "pid": os.getpid(), "day": day,
               "started_at": local_now(now).isoformat(), "out": str(out), "log": str(log)}
        state.setdefault("attempts_by_day", {})[day] = state.get("attempts_by_day", {}).get(day, 0) + 1
        state.update(job=job, status="running", pid=os.getpid(), queue_exhausted_warning=None,
                     failed_attempt_count=state.get("failed_attempts_by_day", {}).get(day, 0))
        atomic_json(state_path, state)
        try:
            if not Path(episode["spec"]).is_file():
                raise ValueError("spec file does not exist")
            command = [sys.executable, "-m", "auto99.studio_cli", "run-local", "--spec",
                       episode["spec"], "--out", str(out), "--quality", "high"]
            with log.open("w", encoding="utf-8") as output:
                result = runner(command, cwd=str(REPO), timeout=3600, stdout=output,
                                stderr=subprocess.STDOUT)
            job["returncode"] = result.returncode
            if result.returncode != 0:
                raise ValueError(f"renderer exited {result.returncode}")
            verify_artifacts(out, baseline)
        except subprocess.TimeoutExpired as exc:
            # subprocess.run kills its immediate child, but render descendants
            # may still exist. Keep the reservation rather than overlap them.
            job["error"] = f"TimeoutExpired: {exc}"
            state["status"] = "recovery_required"
            failures = state.setdefault("failed_attempts_by_day", {})
            failures[day] = failures.get(day, 0) + 1
            state["failed_attempt_count"] = failures[day]
            atomic_json(state_path, state)
            return {"status": "recovery_required", "job": job}
        except Exception as exc:
            job.update(status="failed", error=f"{type(exc).__name__}: {exc}")
            failures = state.setdefault("failed_attempts_by_day", {})
            failures[day] = failures.get(day, 0) + 1
            state.update(status="failed", failed_attempt_count=failures[day])
            atomic_json(state_path, state)
            return {"status": "failed", "job": job}
        # Commit quota before staging: a staging failure must never rerender.
        completion_day = local_now(now).date().isoformat()
        days = state.setdefault("completed_days", [])
        for reserved_day in (day, completion_day):
            if reserved_day not in days:
                days.append(reserved_day)
        state["last_completed_day"] = completion_day
        completed = state.setdefault("completed_slugs", [])
        if episode["slug"] not in completed:
            completed.append(episode["slug"])
        job.update(status="rendered", completed_at=local_now(now).isoformat())
        state["status"] = "rendered"
        atomic_json(state_path, state)
    job = state["job"]
    try:
        verify_artifacts(Path(job["out"]))
        staged = stage(Path(job["out"]) / "final.mp4", job["slug"], job["title"])
    except Exception as exc:
        job["stage_error"] = f"{type(exc).__name__}: {exc}"
        state["status"] = "stage_failed"
        atomic_json(state_path, state)
        return {"status": "stage_failed", "job": job}
    job.pop("stage_error", None)
    job.update(status="completed", staged_path=str(staged), staging_pid=os.getpid())
    exhausted = all(e["slug"] in state["completed_slugs"] for e in queue["episodes"])
    state.update(status="completed", queue_exhausted_warning=(
        "queue exhausted; add new unique episodes" if exhausted else None))
    atomic_json(state_path, state)
    return {"status": "completed", "job": job, "queue_exhausted": exhausted}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", type=Path, default=DEFAULT_QUEUE)
    parser.add_argument("--out-root", type=Path, default=DEFAULT_OUT_ROOT)
    parser.add_argument("--state", type=Path)
    parser.add_argument("--run-now", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = run(**vars(args))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        result = {"status": "error", "error": f"{type(exc).__name__}: {exc}"}
    print(json.dumps(result, ensure_ascii=False))
    return 1 if result["status"] in {"error", "failed", "stage_failed", "recovery_required"} else 0


if __name__ == "__main__":
    sys.exit(main())
