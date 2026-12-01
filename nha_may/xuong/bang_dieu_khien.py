"""Dựng trang dashboard (giống hình Phòng Marketing AI, tầng Xưởng) cho 1 kênh từ sổ chung.

  python nha_may/xuong/bang_dieu_khien.py <slug>     # ghi ra <sổ>/dashboard/<slug>.html rồi in đường dẫn
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import sys
from typing import Any

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent), str(pathlib.Path(__file__).resolve().parents[1])]
from so_chung import SoChung, khoi_tao, tab_kenh  # noqa: E402

REPO = pathlib.Path(__file__).resolve().parents[2]
KHUON = REPO / "nha_may" / "xuong" / "dashboard" / "khuon.html"
NV = json.loads((REPO / "nha_may" / "xuong" / "nhan_vien.json").read_text(encoding="utf-8"))


def _so(x: str) -> int:
    try:
        return int(float(str(x).replace(".", "").replace(",", "") or 0))
    except ValueError:
        return 0


def du_lieu(so: SoChung, slug: str, kenh: dict[str, Any], hom_nay: str | None = None) -> dict[str, Any]:
    hom_nay = hom_nay or dt.date.today().isoformat()
    tab = tab_kenh(slug)
    rows = so.doc(tab)
    moc = (dt.date.fromisoformat(hom_nay) - dt.timedelta(days=7)).isoformat()
    viec_nay = [r for r in rows if r.get("loai") == "viec" and r.get("ngay") == hom_nay]
    muc_tieu = int(kenh.get("so_bai_moi_ngay") or 5)
    nhan_vien = []
    for key in NV["thu_tu_vong"]:
        n = NV["nhan_vien"][key]
        v = next((r for r in viec_nay if r["ma"].endswith(":" + key)), None)
        nhan_vien.append(
            {
                "key": key,
                "so": n["so"],
                "ten": n["ten"],
                "chuc_vu": n["chuc_vu"],
                "viec": {"trang_thai": v["trang_thai"], "mo_ta": n["nhiem_vu"][0]} if v else None,
            }
        )
    lich = sorted(
        [r for r in rows if r.get("loai") == "lich_dang" and r.get("ngay") == hom_nay],
        key=lambda r: r.get("gio", ""),
    )
    return {
        "kenh": kenh,
        "tab": tab,
        "tao_luc": dt.datetime.now().strftime("%H:%M %d/%m/%Y"),
        "kpi": {
            "luot_xem_7_ngay": sum(_so(r.get("luot_xem", "")) for r in rows if r.get("loai") == "so_lieu" and r.get("ngay", "") >= moc),
            "da_dang_hom_nay": sum(1 for r in lich if r.get("trang_thai") == "da_dang"),
            "muc_tieu_ngay": muc_tieu,
            "kho": sum(1 for r in rows if r.get("loai") == "bai" and r.get("trang_thai") in {"cho_duyet", "da_duyet"}),
            "kho_toi_thieu_ngay": int(kenh.get("kho_toi_thieu_ngay") or 7),
            "viec_hom_nay": len(viec_nay),
            "viec_xong_hom_nay": sum(1 for r in viec_nay if r.get("trang_thai") == "xong"),
            "so_luat": sum(1 for r in rows if r.get("loai") == "luat" and r.get("trang_thai") != "bo"),
        },
        "nhan_vien": nhan_vien,
        "lich": lich,
        "cho_duyet": [r for r in rows if r.get("loai") == "bai" and r.get("trang_thai") == "cho_duyet"][-8:],
        "luat": [r for r in rows if r.get("loai") == "luat" and r.get("trang_thai") != "bo"][-5:][::-1],
    }


def dung_trang(data: dict[str, Any]) -> str:
    js = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return KHUON.read_text(encoding="utf-8").replace("/*__DATA__*/{}", js)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("slug")
    a = ap.parse_args()
    so = khoi_tao()
    f_kenh = REPO / "channels" / a.slug / "kenh.json"
    if f_kenh.exists():
        kenh = json.loads(f_kenh.read_text(encoding="utf-8"))
    else:
        r = next((x for x in so.doc("BAN_GIAM_DOC") if x["slug"] == a.slug), None)
        if not r:
            sys.exit(f"không thấy kênh {a.slug}")
        kenh = {"ten_kenh": r["ten_kenh"], "chu_de": r["chu_de"]}
    out = so.thu_muc / "dashboard" / f"{a.slug}.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(dung_trang(du_lieu(so, a.slug, kenh)), encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
