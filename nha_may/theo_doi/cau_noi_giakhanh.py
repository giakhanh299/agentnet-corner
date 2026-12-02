"""Cầu nối CHỈ ĐỌC tới dashboard giakhanh.xyz (cổng 3456 hoặc outbox snapshot của fanpage-control-center-v2.0).

Tuyệt đối không ghi vào D:\\0.1_FACE_BOOK (L060), không làm lộ token/đường dẫn nhạy cảm (L065).
  python nha_may/theo_doi/cau_noi_giakhanh.py     # đọc snapshot giakhanh.xyz, ghi snapshot_tong_hop.json & in tóm tắt
"""
from __future__ import annotations

import json
import pathlib
import sys
import urllib.request
from typing import Any

NM = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(NM), str(NM / "theo_doi")]
from so_chung import SoChung, khoi_tao  # noqa: E402

OUTBOX = pathlib.Path(r"D:\0.1_FACE_BOOK\fanpage-control-center-v2.0\runtime\outbox")
OP_FILE = OUTBOX / "online_snapshot.json"
AN_FILE = OUTBOX / "analytics_snapshot.json"
LOCAL_URL = "http://127.0.0.1:3456/api/snapshot"


def loc_sach(obj: Any) -> Any:
    if isinstance(obj, str):
        return "[REDACTED]" if any(p in obj for p in ("EAA", "Bearer ", ":\\Users\\")) else obj
    if isinstance(obj, list):
        return [loc_sach(x) for x in obj]
    if isinstance(obj, dict):
        return {
            k: loc_sach(v)
            for k, v in obj.items()
            if k.lower() not in {"access_token", "user_token", "app_secret", "password", "credential", "authorization", "cookie"}
        }
    return obj


def doc_tu_server(url: str = LOCAL_URL, timeout: float = 1.5) -> dict[str, Any] | None:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:  # noqa: BLE001
        return None


def doc_snapshot(
    url: str = LOCAL_URL,
    op_file: pathlib.Path = OP_FILE,
    an_file: pathlib.Path = AN_FILE,
) -> dict[str, Any]:
    """Đọc từ server giakhanh.xyz (nếu đang bật) hoặc trực tiếp từ outbox JSON trên máy."""
    web = doc_tu_server(url)
    nguon = "server_3456" if web else "outbox_file"
    if web:
        op = web.get("operations") or {}
        an = web.get("analytics") or {}
    else:
        raw_op = json.loads(op_file.read_text(encoding="utf-8-sig")) if op_file.is_file() else {}
        op = raw_op.get("snapshot", raw_op)
        an = json.loads(an_file.read_text(encoding="utf-8-sig")) if an_file.is_file() else {}

    pages = an.get("pages") or []
    loi_meta = [
        {"name": p.get("name"), "error_code": p.get("error_code"), "error_subcode": p.get("error_subcode")}
        for p in pages
        if p.get("status") not in {"OK", "COLLECTED"}
    ]
    chs = [
        {
            "channel_id": c.get("channel_id"),
            "name": c.get("name"),
            "state": c.get("state"),
            "ready_count": c.get("ready_count", 0),
            "review_count": c.get("review_count", 0),
            "public_verified_today": c.get("public_verified_today", 0),
            "schedule_slots": c.get("schedule_slots") or [],
        }
        for c in (op.get("channels") or [])
    ]
    return loc_sach({
        "nguon": nguon,
        "server_3456_dang_bat": bool(web),
        "tunnel_host": "dashboard-tunnel.giakhanh.xyz",
        "date_local": op.get("date_local", ""),
        "automation_score": op.get("automation_score"),
        "observed_at": an.get("observed_at", ""),
        "analytics_status": an.get("status", "UNKNOWN"),
        "tong_page": len(pages),
        "page_loi_meta": len(loi_meta),
        "chi_tiet_loi_meta": loi_meta[:3],
        "channels": chs,
    })


def xuat_tong_hop(so: SoChung, gk: dict[str, Any] | None = None) -> pathlib.Path:
    gk = gk or doc_snapshot()
    tong = {
        "giakhanh_xyz": gk,
        "nha_may_day_chuyen": so.doc("BAN_GIAM_DOC"),
        "theo_doi": so.doc("THEO_DOI"),
    }
    out = so.thu_muc / "dashboard" / "snapshot_tong_hop.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(tong, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    gk = doc_snapshot()
    out = xuat_tong_hop(khoi_tao(), gk)
    print(
        f"giakhanh.xyz ({gk['nguon']}) · ngày {gk['date_local']} · score={gk['automation_score']} · "
        f"Meta={gk['analytics_status']} ({gk['page_loi_meta']}/{gk['tong_page']} page lỗi)"
    )
    print("Đã xuất:", out)


if __name__ == "__main__":
    main()
