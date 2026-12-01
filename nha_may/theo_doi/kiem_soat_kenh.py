"""Phòng Theo dõi · Kiểm soát toàn bộ các kênh Facebook hiện tại & phân tích khung giờ đăng (CHỈ ĐỌC D:\\0.1_FACE_BOOK, L060).

  python nha_may/theo_doi/kiem_soat_kenh.py            # in báo cáo kiểm soát 12 kênh + xuất file .md/.json
  python nha_may/theo_doi/kiem_soat_kenh.py --ghi-so   # ghi đèn xanh/vàng/đỏ của các kênh hiện tại vào tab THEO_DOI
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import sqlite3
import sys
from collections import defaultdict
from typing import Any

NM = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(NM), str(NM / "theo_doi")]
from so_chung import SoChung, khoi_tao  # noqa: E402

FB_ROOT = pathlib.Path(r"D:\0.1_FACE_BOOK")
CFG_CHANNELS = FB_ROOT / "fanpage-control-center-v2.0" / "config" / "channels.json"
CFG_SYSTEM = FB_ROOT / "fanpage-control-center-v2.0" / "config" / "system.json"
DB_AUTOPILOT = FB_ROOT / "fanpage-control-center-v2.0" / "runtime" / "data" / "fanpage_autopilot.db"
UPLOAD_ROOT = FB_ROOT / "videos_upload"

MAP_THU_MUC = {
    "KENH_001": "KENH_001_TienVaDoi",
    "KENH_002": "KENH_002_BatPhimLen",
    "KENH_003": "KENH_003_ReviewSachCoTam",
    "KENH_004": "KENH_004_BoxmanKeChuyen",
    "KENH_005": "KENH_005_VuTruCayPhim",
    "KENH_006": "KENH_006_TieuWuby",
    "KENH_007": "KENH_007_Song1MinhCoGiVui",
    "KENH_008": "KENH_008_ChiDepDiCau",
    "KENH_009": "KENH_009_MindsetSimp",
    "KENH_010": "KENH_010_NguoiDuaTin24H",
    "KENH_011": "KENH_011_Chuyen2Dua",
    "KENH_012": "KENH_012_GocNhoPhoNui",
}


def _phut(hhmm: str) -> int:
    h, m = map(int, hhmm.split(":"))
    return h * 60 + m


def trong_quiet_hours(hhmm: str, start: str, end: str) -> bool:
    p, s, e = _phut(hhmm), _phut(start), _phut(end)
    return (p >= s or p < e) if s > e else (s <= p < e)


def dem_mp4(thu_muc: pathlib.Path) -> dict[str, int]:
    if not thu_muc.is_dir():
        return {}
    return {d.name: len(list(d.glob("*.mp4"))) for d in sorted(thu_muc.iterdir()) if d.is_dir()}


def doc_db(dbp: pathlib.Path = DB_AUTOPILOT) -> dict[str, Any]:
    if not dbp.is_file():
        return {"by_channel": {}, "metrics_non_null": 0, "top_errors": []}
    c = sqlite3.connect(f"file:{dbp}?mode=ro", uri=True)
    by_ch: dict[str, dict[str, int]] = defaultdict(dict)
    for cid, st, cnt in c.execute("SELECT channel_id, status, COUNT(*) FROM posts GROUP BY channel_id, status"):
        by_ch[cid][st] = cnt
    non_null = c.execute("SELECT COUNT(*) FROM daily_metrics WHERE total_views IS NOT NULL").fetchone()[0]
    errs = c.execute(
        "SELECT channel_id, COUNT(*), substr(last_error, 1, 90) FROM posts "
        "WHERE last_error IS NOT NULL AND last_error != '' "
        "GROUP BY channel_id, substr(last_error, 1, 50) ORDER BY COUNT(*) DESC LIMIT 10"
    ).fetchall()
    return {"by_channel": dict(by_ch), "metrics_non_null": non_null, "top_errors": [list(x) for x in errs]}


def quet_hien_trang(
    cfg_channels: pathlib.Path = CFG_CHANNELS,
    cfg_system: pathlib.Path = CFG_SYSTEM,
    upload_root: pathlib.Path = UPLOAD_ROOT,
    db_path: pathlib.Path = DB_AUTOPILOT,
) -> dict[str, Any]:
    sys_cfg = json.loads(cfg_system.read_text(encoding="utf-8-sig")) if cfg_system.is_file() else {}
    qh_on = bool(sys_cfg.get("quiet_hours_enabled"))
    qh_start = str(sys_cfg.get("quiet_hours_start") or "22:30")
    qh_end = str(sys_cfg.get("quiet_hours_end") or "08:00")

    chs = json.loads(cfg_channels.read_text(encoding="utf-8-sig")) if cfg_channels.is_file() else []
    db = doc_db(db_path)
    ds_kenh = []
    khung_gio_video: dict[str, list[str]] = defaultdict(list)

    for item in chs:
        cid = item["channel_id"]
        slots = list(item.get("schedule_slots") or [])
        img_slots = list(item.get("image_schedule_slots") or [])
        for s in slots:
            khung_gio_video[s[:2]].append(f"{cid}({s})")
        thu_muc = upload_root / MAP_THU_MUC.get(cid, cid)
        kho = dem_mp4(thu_muc)
        cho_up = kho.get("03_CHUAN_BI_UP", 0)
        cho_duyet = kho.get("02_MOI_RENDER_CHO_XAC_NHAN", 0) + kho.get("03_CHO_DUYET", 0)
        chua_render = kho.get("01_CHUA_RENDER", 0)
        loi_file = kho.get("99_FAILED", 0)
        canh_bao = []
        active = bool(item.get("active"))
        if active and cho_up == 0:
            canh_bao.append(("do", "rỗng kho 03_CHUAN_BI_UP"))
        elif active and cho_up < 7:
            canh_bao.append(("vang", f"kho 03_CHUAN_BI_UP chỉ còn {cho_up} (<7)"))
        if qh_on and any(trong_quiet_hours(s, qh_start, qh_end) for s in slots):
            canh_bao.append(("vang", f"slot {slots} đụng quiet_hours {qh_start}-{qh_end}"))
        if loi_file >= 4:
            canh_bao.append(("vang", f"{loi_file} file trong 99_FAILED"))
        if not active:
            canh_bao.append(("vang", "chưa bật active trong channels.json"))
        muc = "do" if any(c[0] == "do" for c in canh_bao) else ("vang" if canh_bao else "xanh")
        ds_kenh.append({
            "channel_id": cid, "ten": item.get("name", ""), "active": active,
            "slots_video": slots, "slots_anh": img_slots, "quota": item.get("daily_quota"),
            "cho_up": cho_up, "cho_duyet": cho_duyet, "chua_render": chua_render,
            "da_up_folder": kho.get("04_DA_UP", 0), "failed_folder": loi_file,
            "db_status": db["by_channel"].get(cid, {}),
            "muc_do": muc, "canh_bao": "; ".join(c[1] for c in canh_bao),
        })

    return {
        "ngay": dt.date.today().isoformat(),
        "quiet_hours": {"enabled": qh_on, "start": qh_start, "end": qh_end},
        "max_workers": sys_cfg.get("max_workers"),
        "max_profile_concurrency": sys_cfg.get("max_profile_concurrency"),
        "kenh": ds_kenh,
        "phan_bo_gio_video": dict(sorted(khung_gio_video.items())),
        "metrics_non_null": db["metrics_non_null"],
        "top_errors_db": db["top_errors"],
    }


def bao_cao_md(kq: dict[str, Any]) -> str:
    den = {"xanh": "🟢", "vang": "🟡", "do": "🔴"}
    dong = [
        f"# Kiểm soát 12 kênh hiện tại & giờ đăng · {kq['ngay']}",
        "",
        f"- **Quiet hours tool đăng FB:** `{kq['quiet_hours']['start']} – {kq['quiet_hours']['end']}` (bật={kq['quiet_hours']['enabled']}) · `max_workers={kq['max_workers']}`",
        f"- **Số liệu view trong `daily_metrics`:** `{kq['metrics_non_null']}` dòng có view thật (còn lại null → chưa kéo được view về DB)",
        "",
        "| Đèn | Mã | Kênh | Active | Giờ video | Giờ ảnh | Chờ up (`03`) | Chờ duyệt (`02`) | Lỗi (`99`) | Cảnh báo |",
        "| :-- | :-- | :-- | :-- | :-- | :-- | --: | --: | --: | :-- |",
    ]
    for r in kq["kenh"]:
        dong.append(
            f"| {den[r['muc_do']]} | {r['channel_id']} | {r['ten']} | {'Có' if r['active'] else 'Chưa'} | "
            f"{', '.join(r['slots_video'])} | {', '.join(r['slots_anh'])} | {r['cho_up']} | {r['cho_duyet']} | {r['failed_folder']} | {r['canh_bao'] or 'ổn'} |"
        )
    dong += ["", "## Phân bố giờ đăng video theo khung giờ", ""]
    for hh, ds in kq["phan_bo_gio_video"].items():
        dong.append(f"- **{hh}:xx** ({len(ds)} slot): {', '.join(ds)}")
    dong += ["", "## Top lỗi thật trong `fanpage_autopilot.db`", ""]
    for cid, cnt, msg in kq["top_errors_db"]:
        dong.append(f"- `{cid}` × {cnt}: `{msg}`")
    return "\n".join(dong)


def ghi_vao_so(so: SoChung, kq: dict[str, Any]) -> int:
    ngay = kq["ngay"]
    them = 0
    for r in kq["kenh"]:
        ma = f"TD-{ngay}-{r['channel_id']}"
        dong = {
            "ngay": ngay, "kenh": f"{r['channel_id']} · {r['ten']}",
            "da_dang": str(r["db_status"].get("POSTED_VERIFIED", 0)),
            "muc_tieu": str(len(r["slots_video"])), "kho": str(r["cho_up"]),
            "luot_xem_7_ngay": "", "viec_dang_lam": str(r["cho_duyet"]), "viec_xong": "",
            "muc_do": r["muc_do"], "canh_bao": r["canh_bao"],
        }
        if so.co_ma("THEO_DOI", ma):
            so.cap_nhat("THEO_DOI", ma, **dong)
        else:
            so.them("THEO_DOI", [{"ma": ma, **dong}])
            them += 1
    return them


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    kq = quet_hien_trang()
    so = khoi_tao()
    out_d = so.thu_muc / "dashboard"
    out_d.mkdir(parents=True, exist_ok=True)
    md = bao_cao_md(kq)
    (out_d / "kiem_soat_12_kenh.md").write_text(md, encoding="utf-8")
    (out_d / "kiem_soat_12_kenh.json").write_text(json.dumps(kq, ensure_ascii=False, indent=2), encoding="utf-8")
    if "--ghi-so" in sys.argv:
        ghi_vao_so(so, kq)
    print(md)
    print("\nĐã lưu:", out_d / "kiem_soat_12_kenh.md")


if __name__ == "__main__":
    main()
