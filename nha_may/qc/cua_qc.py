"""Phòng Test / QC · cửa kiểm giữa R&D và Xưởng.

Luật: ứng viên R&D phải có ≥ 3 mẫu đạt ≥ 80 điểm (do Muse vai verify chấm, không tự chấm)
thì mới được Ban Giám đốc mở dây chuyền.

  python nha_may/qc/cua_qc.py --lam-mau NC-ab12cd-01     # R&D: giao Muse làm 3 bài mẫu cho ứng viên
  python nha_may/qc/cua_qc.py --thu                      # gom mẫu → tự giao Muse verify chấm → ghi điểm vào tab QC
  python nha_may/qc/cua_qc.py --ghi NC-ab12cd-01 --diem 85 --tieu-de "mẫu 1"   # chấm tay (chủ dự án)
  python nha_may/qc/cua_qc.py --kiem NC-ab12cd-01        # đã qua cửa QC chưa
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import sys
from typing import Any

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent), str(pathlib.Path(__file__).resolve().parents[1])]
import hub  # noqa: E402
from so_chung import SoChung, khoi_tao  # noqa: E402

NGUONG_DIEM = 80
SO_MAU_CAN = 3
FILE_TASK = "qc_tasks.json"


def ghi_diem(so: SoChung, ma_goc: str, diem: float, tieu_de: str = "", nguoi_cham: str = "chu_du_an",
             doi_tuong: str = "mau_rd", kenh: str = "", ghi_chu: str = "") -> str:
    n = sum(1 for r in so.doc("QC") if r.get("ma_goc") == ma_goc) + 1
    ma = f"QC-{ma_goc}-{n:02d}"
    so.them("QC", [{
        "ma": ma, "ngay": dt.date.today().isoformat(), "doi_tuong": doi_tuong, "ma_goc": ma_goc, "kenh": kenh,
        "tieu_de": tieu_de[:200], "diem": f"{float(diem):g}", "ket_qua": "dat" if float(diem) >= NGUONG_DIEM else "truot",
        "nguoi_cham": nguoi_cham, "ghi_chu": ghi_chu[:300],
    }])
    return ma


def kiem_mau_rd(so: SoChung, ma_rd: str) -> dict[str, Any]:
    """Đếm mẫu đạt; cập nhật trạng thái ứng viên trong tab RD (dat_qc / dang_thu)."""
    rows = [r for r in so.doc("QC") if r.get("ma_goc") == ma_rd]
    dat = sum(1 for r in rows if r.get("ket_qua") == "dat")
    qua = dat >= SO_MAU_CAN
    uv = next((r for r in so.doc("RD") if r["ma"] == ma_rd), None)
    if uv and uv.get("trang_thai") not in {"da_mo", "bo"}:
        so.cap_nhat("RD", ma_rd, trang_thai="dat_qc" if qua else "dang_thu")
    return {"ma_rd": ma_rd, "qua": qua, "mau_dat": dat, "da_cham": len(rows), "can": SO_MAU_CAN}


def de_bai_lam_mau(uv: dict[str, str]) -> dict[str, Any]:
    return {
        "dedup": f"rd:lam_mau:{uv['ma']}",
        "project": "research",
        "assigned_to": "research",
        "kind": "rd_lam_mau",
        "auto_verify": False,
        "payload": {
            "vai": "Phòng R&D · làm bài mẫu cho hướng kênh mới",
            "ung_vien": uv,
            "viec": [
                f"Viết {SO_MAU_CAN} bài mẫu hoàn chỉnh cho hướng kênh này theo khuôn episode.json (giống kênh Tập Làm Content).",
                "Mỗi bài: title, cover_text, hook 3 giây, 8-12 scenes (image_prompt, voiceover, sfx), caption, hashtags.",
            ],
            "nop_ve": {"mau": [{"tieu_de": "...", "episode_json": {}, "caption": "..."}]},
        },
    }


def de_bai_cham(ma_rd: str, mau: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "dedup": f"qc:cham_mau:{ma_rd}",
        "project": "research",
        "assigned_to": "verify",
        "kind": "qc_cham_mau",
        "auto_verify": False,
        "payload": {
            "vai": "Phòng Test / QC · chấm bài mẫu R&D",
            "ma_rd": ma_rd,
            "mau": mau,
            "thang_diem": "0-100: hook 3s (25), độ đúng/không bịa (25), dễ hiểu (20), làm hàng loạt được (15), an toàn chính sách FB (15)",
            "luat": "Chấm thẳng tay. Có bịa số liệu hoặc vi phạm chính sách thì dưới 50.",
            "nop_ve": {"diem": [{"tieu_de": "...", "diem": 0, "nhan_xet": "..."}]},
        },
    }


def _tasks(so: SoChung) -> list[dict[str, Any]]:
    f = so.thu_muc / FILE_TASK
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []


def _luu_tasks(so: SoChung, ds: list[dict[str, Any]]) -> None:
    (so.thu_muc / FILE_TASK).write_text(json.dumps(ds, ensure_ascii=False, indent=2), encoding="utf-8")


def giao_lam_mau(so: SoChung, ma_rd: str, client=None) -> str:
    uv = next((r for r in so.doc("RD") if r["ma"] == ma_rd), None)
    if not uv:
        raise ValueError(f"không thấy ứng viên {ma_rd} trong tab RD")
    t = hub.gui_viec([de_bai_lam_mau(uv)], client=client)[0]
    _luu_tasks(so, _tasks(so) + [{"id": t["id"], "loai": "lam_mau", "ma_rd": ma_rd, "xong": False}])
    so.cap_nhat("RD", ma_rd, trang_thai="dang_thu")
    return t["id"]


def thu(so: SoChung, client=None) -> dict[str, int]:
    ds = _tasks(so)
    cho = [t for t in ds if not t["xong"]]
    trang = hub.xem_viec([t["id"] for t in cho], client=client)
    dem = {"mau": 0, "diem": 0}
    for t in cho:
        kq = hub.ket_qua(trang.get(t["id"], {}))
        if not kq:
            continue
        t["xong"] = True
        if t["loai"] == "lam_mau":
            mau = kq.get("mau") or []
            dem["mau"] += len(mau)
            moi = hub.gui_viec([de_bai_cham(t["ma_rd"], mau)], client=client)[0]
            ds.append({"id": moi["id"], "loai": "cham", "ma_rd": t["ma_rd"], "xong": False})
        elif t["loai"] == "cham":
            for d in kq.get("diem") or []:
                ghi_diem(so, t["ma_rd"], float(d.get("diem", 0)), str(d.get("tieu_de", "")), "muse_verify", ghi_chu=str(d.get("nhan_xet", "")))
                dem["diem"] += 1
            kiem_mau_rd(so, t["ma_rd"])
    _luu_tasks(so, ds)
    return dem


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lam-mau", metavar="MA_RD")
    ap.add_argument("--thu", action="store_true")
    ap.add_argument("--ghi", metavar="MA_RD")
    ap.add_argument("--diem", type=float)
    ap.add_argument("--tieu-de", default="")
    ap.add_argument("--kiem", metavar="MA_RD")
    a = ap.parse_args()
    so = khoi_tao()
    if a.lam_mau:
        print("Đã giao làm mẫu:", giao_lam_mau(so, a.lam_mau))
    elif a.thu:
        print(thu(so))
    elif a.ghi:
        if a.diem is None:
            sys.exit("thiếu --diem")
        print("Ghi", ghi_diem(so, a.ghi, a.diem, a.tieu_de))
        print(kiem_mau_rd(so, a.ghi))
    elif a.kiem:
        print(kiem_mau_rd(so, a.kiem))
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
