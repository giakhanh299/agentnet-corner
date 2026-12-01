"""Tầng 2 · Phòng Theo dõi: gom số liệu mọi dây chuyền đang chạy, chấm đèn xanh / vàng / đỏ.

  python nha_may/theo_doi/theo_doi.py          # quét hôm nay, ghi tab THEO_DOI, in bảng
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
    str(pathlib.Path(__file__).resolve().parents[1] / "xuong"),
]
import bang_dieu_khien  # noqa: E402
from so_chung import SoChung, khoi_tao  # noqa: E402

THU_TU = {"xanh": 0, "vang": 1, "do": 2}
MAC_DINH_KENH = {"so_bai_moi_ngay": 5, "kho_toi_thieu_ngay": 7}


def doc_kenh(dong: dict[str, str]) -> dict[str, Any]:
    f = pathlib.Path(dong.get("thu_muc") or "") / "channels" / dong["slug"] / "kenh.json"
    kenh = dict(MAC_DINH_KENH, ten_kenh=dong["ten_kenh"], chu_de=dong["chu_de"])
    if dong.get("thu_muc") and f.exists():
        kenh.update(json.loads(f.read_text(encoding="utf-8")))
    return kenh


def cham_den(so: SoChung, dong: dict[str, str], hom_nay: str, gio: int) -> dict[str, Any]:
    kenh = doc_kenh(dong)
    d = bang_dieu_khien.du_lieu(so, dong["slug"], kenh, hom_nay)
    k = d["kpi"]
    rows = so.doc(dong["tab"])
    canh_bao: list[tuple[str, str]] = []
    if not rows:
        canh_bao.append(("vang", "dây chuyền chưa ghi gì vào sổ"))
    else:
        can = k["muc_tieu_ngay"] * k["kho_toi_thieu_ngay"]
        if k["kho"] == 0:
            canh_bao.append(("do", "kho hết bài"))
        elif k["kho"] < can:
            canh_bao.append(("vang", f"kho còn {k['kho']} bài (cần ≥ {can})"))
        if k["viec_hom_nay"] == 0:
            canh_bao.append(("vang", "hôm nay chưa giao việc"))
        ket = sum(1 for r in rows if r.get("loai") == "viec" and r.get("trang_thai") == "dang_lam" and r.get("ngay", "") < hom_nay)
        if ket:
            canh_bao.append(("vang", f"{ket} việc kẹt từ hôm trước"))
        if gio >= 20 and k["da_dang_hom_nay"] == 0:
            canh_bao.append(("do", "đã 20h mà chưa đăng bài nào"))
    muc = max((c[0] for c in canh_bao), key=THU_TU.get, default="xanh")
    return {
        "ma": f"TD-{hom_nay}-{dong['slug']}",
        "ngay": hom_nay,
        "kenh": dong["slug"],
        "da_dang": str(k["da_dang_hom_nay"]),
        "muc_tieu": str(k["muc_tieu_ngay"]),
        "kho": str(k["kho"]),
        "luot_xem_7_ngay": str(k["luot_xem_7_ngay"]),
        "viec_dang_lam": str(k["viec_hom_nay"] - k["viec_xong_hom_nay"]),
        "viec_xong": str(k["viec_xong_hom_nay"]),
        "muc_do": muc,
        "canh_bao": "; ".join(c[1] for c in canh_bao),
    }


def quet(so: SoChung, hom_nay: str | None = None, gio: int | None = None) -> list[dict[str, Any]]:
    hom_nay = hom_nay or dt.date.today().isoformat()
    gio = dt.datetime.now().hour if gio is None else gio
    out = []
    for dong in so.doc("BAN_GIAM_DOC"):
        if dong.get("trang_thai") != "dang_chay":
            continue
        kq = cham_den(so, dong, hom_nay, gio)
        if so.co_ma("THEO_DOI", kq["ma"]):
            so.cap_nhat("THEO_DOI", kq["ma"], **{k: v for k, v in kq.items() if k != "ma"})
        else:
            so.them("THEO_DOI", [kq])
        out.append(kq)
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    den = {"xanh": "🟢", "vang": "🟡", "do": "🔴"}
    for r in quet(khoi_tao()):
        print(f"{den[r['muc_do']]} {r['kenh']:<24} đăng {r['da_dang']}/{r['muc_tieu']} · kho {r['kho']} · {r['canh_bao'] or 'ổn'}")


if __name__ == "__main__":
    main()
