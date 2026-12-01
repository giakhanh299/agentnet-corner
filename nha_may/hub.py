"""Cầu nối nhỏ tới AgentNet Hub :8110 (dùng lại Hub8110Client có sẵn trong bridges/)."""
from __future__ import annotations

import pathlib
import sys
from typing import Any

REPO = pathlib.Path(__file__).resolve().parent.parent


def hub_client():
    bridges = str(REPO / "bridges")
    if bridges not in sys.path:
        sys.path.insert(0, bridges)
    from muse_telegram_council import Hub8110Client  # noqa: WPS433 (nạp chậm: cần requests + SSH VPS)

    return Hub8110Client()


def gui_viec(specs: list[dict[str, Any]], client=None) -> list[dict[str, Any]]:
    """Đẩy task lên Hub. Trả về [{id, dedup, created, ...}]."""
    return (client or hub_client()).enqueue_specs(specs)


def xem_viec(task_ids: list[str], client=None) -> dict[str, dict[str, Any]]:
    """Lấy trạng thái + kết quả task theo id."""
    if not task_ids:
        return {}
    res = (client or hub_client()).fetch_tasks_status(task_ids)
    return res.get("tasks") or {}


def ket_qua(task: dict[str, Any]) -> dict[str, Any] | None:
    """Kết quả Muse đã nộp (dict) hoặc None nếu chưa nộp."""
    r = task.get("result")
    if isinstance(r, dict):
        return r.get("result") if isinstance(r.get("result"), dict) else r
    return None
