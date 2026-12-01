"""Tầng 1 · Ban Giám đốc: 1 trang tổng toàn nhà máy + danh sách việc cần bạn quyết.

  python nha_may/ban_giam_doc/bao_cao_tong.py          # in báo cáo 1 trang + ghi file HTML, in đường dẫn
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import sys
from typing import Any

sys.path[:0] = [
    str(pathlib.Path(__file__).resolve().parent),
    str(pathlib.Path(__file__).resolve().parents[1]),
    str(pathlib.Path(__file__).resolve().parents[1] / "theo_doi"),
    str(pathlib.Path(__file__).resolve().parents[1] / "xuong"),
]
import theo_doi  # noqa: E402
from so_chung import SoChung, khoi_tao  # noqa: E402

try:
    import cau_noi_giakhanh as gk  # noqa: E402
except Exception:  # noqa: BLE001
    gk = None  # type: ignore[assignment]

KHUON = pathlib.Path(__file__).resolve().parent / "khuon_tong.html"


def tong_hop(so: SoChung, hom_nay: str | None = None, gio: int | None = None) -> dict[str, Any]:
    hom_nay = hom_nay or dt.date.today().isoformat()
    den = {r["kenh"]: r for r in theo_doi.quet(so, hom_nay, gio)}
    day_chuyen = []
    can_quyet: list[dict[str, str]] = []
    tong_cho_duyet = 0
    for d in so.doc("BAN_GIAM_DOC"):
        rows = so.doc(d["tab"]) if d.get("tab") else []
        cho = sum(1 for r in rows if r.get("loai") == "bai" and r.get("trang_thai") == "cho_duyet")
        luat = sum(1 for r in rows if r.get("loai") == "luat" and r.get("trang_thai") == "cho_duyet")
        tong_cho_duyet += cho
        t = den.get(d["slug"], {})
        day_chuyen.append({**d, "muc_do": t.get("muc_do", "-"), "canh_bao": t.get("canh_bao", ""),
                           "da_dang": t.get("da_dang", ""), "muc_tieu": t.get("muc_tieu", ""),
                           "kho": t.get("kho", ""), "cho_duyet": cho})
        if cho:
            can_quyet.append({"muc": "duyet", "noi_dung": f"{d['ten_kenh']}: {cho} bài chờ duyệt trên Telegram"})
        if luat:
            can_quyet.append({"muc": "luat", "noi_dung": f"{d['ten_kenh']}: {luat} luật mới Mẫn đề xuất, cần duyệt"})
        if t.get("muc_do") == "do":
            can_quyet.append({"muc": "do", "noi_dung": f"{d['ten_kenh']}: {t['canh_bao']}"})
    rd = so.doc("RD")
    for r in rd:
        if r.get("trang_thai") == "dat_qc":
            can_quyet.append({"muc": "mo", "noi_dung": f"R&D {r['ma']} «{r['chu_de']}» đã qua QC, chờ bạn mở dây chuyền"})
    for r in so.doc("TU_DONG"):
        if r.get("ket_qua") == "loi" and r.get("luc", "").startswith(hom_nay):
            can_quyet.append({"muc": "do", "noi_dung": f"Worker {r['nhom']}: {r['doi_tuong']} lỗi: {r['chi_tiet'][:150]}"})
    for r in so.doc("SUA_WF"):
        if r.get("trang_thai") == "cho_duyet":
            can_quyet.append({"muc": "luat", "noi_dung": f"Sửa quy trình {r['ma']} ({r['file']}) chờ duyệt: {r['ly_do'][:100]}"})
    gk_info = gk.doc_snapshot() if gk else {}
    if gk_info.get("page_loi_meta"):
        can_quyet.append({
            "muc": "do",
            "noi_dung": f"giakhanh.xyz: {gk_info['page_loi_meta']}/{gk_info['tong_page']} page lỗi Meta ({gk_info['analytics_status']}) — cần làm mới token kéo view",
        })
    thu_tu = {"do": 0, "mo": 1, "duyet": 2, "luat": 3}
    can_quyet.sort(key=lambda x: thu_tu.get(x["muc"], 9))
    dem_tang = {
        "xuong": sum(1 for d in day_chuyen if d.get("tang") == "xuong" and d.get("trang_thai") == "dang_chay"),
        "rd_nhanh": sum(1 for d in day_chuyen if d.get("tang") == "rd"),
        "rd_ung_vien": sum(1 for r in rd if r.get("trang_thai") in {"cho", "dang_thu"}),
        "rd_dat_qc": sum(1 for r in rd if r.get("trang_thai") == "dat_qc"),
        "qc_hom_nay": sum(1 for r in so.doc("QC") if r.get("ngay") == hom_nay),
    }
    return {
        "ngay": hom_nay,
        "tao_luc": dt.datetime.now().strftime("%H:%M %d/%m/%Y"),
        "day_chuyen": day_chuyen,
        "can_quyet": can_quyet,
        "dem": {
            **dem_tang,
            "do": sum(1 for d in day_chuyen if d["muc_do"] == "do"),
            "vang": sum(1 for d in day_chuyen if d["muc_do"] == "vang"),
            "cho_duyet": tong_cho_duyet,
        },
    }


def bao_cao_chu(t: dict[str, Any]) -> str:
    den = {"xanh": "🟢", "vang": "🟡", "do": "🔴", "-": "⚪"}
    d = t["dem"]
    dong = [
        f"🏭 NHÀ MÁY NỘI DUNG AI · {t['ngay']}",
        f"Xưởng: {d['xuong']} dây chuyền · 🔴 {d['do']} · 🟡 {d['vang']} · bài chờ duyệt {d['cho_duyet']}",
        f"R&D: {d['rd_ung_vien']} ứng viên đang xét · {d['rd_dat_qc']} đã qua QC · {d['rd_nhanh']} nhánh thử nghiệm",
        "",
        "VIỆC CẦN BẠN QUYẾT:",
    ]
    dong += [f"  • {x['noi_dung']}" for x in t["can_quyet"]] or ["  (không có)"]
    dong += ["", "DÂY CHUYỀN:"]
    for x in t["day_chuyen"]:
        dong.append(f"  {den.get(x['muc_do'], '⚪')} {x['ten_kenh']} [{x['tang']}/{x['trang_thai']}] {x['canh_bao']}")
    return "\n".join(dong)


def dung_trang(t: dict[str, Any]) -> str:
    js = json.dumps(t, ensure_ascii=False).replace("</", "<\\/")
    return KHUON.read_text(encoding="utf-8").replace("/*__DATA__*/{}", js)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    so = khoi_tao()
    t = tong_hop(so)
    print(bao_cao_chu(t))
    out = so.thu_muc / "dashboard" / "ban_giam_doc.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(dung_trang(t), encoding="utf-8")
    print("\nTrang tổng:", out)


if __name__ == "__main__":
    main()
