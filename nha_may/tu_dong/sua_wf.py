"""Sửa quy trình (wf) qua 3 cửa: đề xuất → bạn duyệt → worker áp + test + push.

  python nha_may/tu_dong/sua_wf.py --de-xuat --nhanh feat/kenh-do-vui --file channels/do-vui/luat.md \\
         --kieu them_dong --noi-dung "Hook dưới 3 giây" --ly-do "3 bài hook dài bị lướt"
  python nha_may/tu_dong/sua_wf.py --xem                 # danh sách đề xuất
  python nha_may/tu_dong/sua_wf.py --duyet WF-...        # duyệt bằng lệnh (thay cho đổi ô trên Sheet)
  python nha_may/tu_dong/sua_wf.py --bo WF-...

Kiểu sửa:
  them_dong     thêm 1 dòng "- <noi_dung>" vào cuối file .md
  json_dat      noi_dung = {"duong_dan": "dinh_dang.do_dai_s", "gia_tri": 45}
  thay_toan_bo  thay cả file bằng noi_dung
Chỉ sửa được các file trong DANH_SACH_CHO_PHEP. Không bao giờ sửa code .py.
"""
from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import json
import pathlib
import shutil
import sys
import tempfile
from typing import Any

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent), str(pathlib.Path(__file__).resolve().parents[1])]
import git_an_toan as g  # noqa: E402
from so_chung import SoChung, khoi_tao  # noqa: E402

DANH_SACH_CHO_PHEP = [
    "channels/*/luat.md",
    "channels/*/kenh.json",
    "nha_may/xuong/nhan_vien.json",
    "nha_may/xuong/khuon_kenh/*",
    "nha_may/xuong/khuon_kenh/*/*",
]
KIEU = {"them_dong", "json_dat", "thay_toan_bo"}


def file_duoc_sua(duong_dan: str) -> bool:
    p = duong_dan.replace("\\", "/").lstrip("/")
    if ".." in p.split("/") or p.endswith(".py"):
        return False
    return any(fnmatch.fnmatchcase(p, m) for m in DANH_SACH_CHO_PHEP)


def de_xuat(so: SoChung, nhanh: str, file: str, kieu: str, noi_dung: str, ly_do: str, nguoi: str = "chu_du_an") -> str:
    if kieu not in KIEU:
        raise ValueError(f"kiểu lạ: {kieu}")
    if not file_duoc_sua(file):
        raise PermissionError(f"không được sửa {file} (ngoài danh sách cho phép)")
    if kieu == "json_dat":
        d = json.loads(noi_dung)
        if "duong_dan" not in d or "gia_tri" not in d:
            raise ValueError('json_dat cần {"duong_dan": ..., "gia_tri": ...}')
    n = len(so.doc("SUA_WF")) + 1
    ma = f"WF-{dt.date.today():%Y%m%d}-{n:03d}"
    so.them("SUA_WF", [{
        "ma": ma, "ngay": dt.date.today().isoformat(), "nguoi_de_xuat": nguoi, "nhanh_dich": nhanh, "file": file,
        "kieu": kieu, "noi_dung": noi_dung, "ly_do": ly_do, "trang_thai": "cho_duyet", "ket_qua": "",
    }])
    return ma


def ap_mot(thu_muc: pathlib.Path, file: str, kieu: str, noi_dung: str) -> None:
    f = thu_muc / file
    if kieu == "them_dong":
        if not f.exists():
            raise FileNotFoundError(file)
        cu = f.read_text(encoding="utf-8")
        f.write_text(cu.rstrip("\n") + f"\n- {noi_dung.strip()}\n", encoding="utf-8")
    elif kieu == "json_dat":
        d = json.loads(noi_dung)
        data = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        cho: Any = data
        khoa = d["duong_dan"].split(".")
        for k in khoa[:-1]:
            cho = cho.setdefault(k, {})
        cho[khoa[-1]] = d["gia_tri"]
        f.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    elif kieu == "thay_toan_bo":
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(noi_dung, encoding="utf-8")
    if f.suffix == ".json":
        json.loads(f.read_text(encoding="utf-8"))  # sửa xong phải còn là JSON hợp lệ


def ap_duyet(so: SoChung, repo: pathlib.Path, cho_phep: set[str], lenh_test: list[list[str]], that: bool) -> list[g.KetQua]:
    """Áp mọi đề xuất trạng thái 'duyet'. Làm trên worktree tạm nhánh wf/<ma>, đạt test mới đưa vào nhánh đích."""
    so.keo_ve("SUA_WF")
    out = []
    for r in so.doc("SUA_WF"):
        if r.get("trang_thai") != "duyet":
            continue
        kq = g.KetQua(r["ma"], "ok" if that else "thu")
        out.append(kq)
        if not file_duoc_sua(r["file"]) or r["kieu"] not in KIEU:
            kq.ket_qua = "loi"
            kq.ghi("file hoặc kiểu không được phép")
            so.cap_nhat("SUA_WF", r["ma"], trang_thai="loi", ket_qua="; ".join(kq.chi_tiet))
            continue
        dich = r["nhanh_dich"]
        wt_dich = g.worktree_cua(repo, dich)
        if not that:
            kq.ghi(f"sẽ áp {r['kieu']} vào {r['file']} trên {dich}" + ("" if wt_dich else " (không thấy thư mục nhánh)"))
            continue
        if not wt_dich or not g.sach(wt_dich):
            kq.ket_qua = "bo_qua"
            kq.ghi("không thấy thư mục nhánh đích hoặc đang có file sửa dở, để lần sau")
            continue
        nhanh_wf = f"wf/{r['ma'].lower()}"
        tam = pathlib.Path(tempfile.mkdtemp(prefix="wf_")) / "wt"
        try:
            g.git(repo, "worktree", "add", "-q", "-b", nhanh_wf, str(tam), dich)
            ap_mot(tam, r["file"], r["kieu"], r["noi_dung"])
            g.git(tam, "add", "--", r["file"])
            g.git(tam, "-c", "user.name=NhaMay-Worker", "-c", "user.email=worker@nha-may.local",
                  "commit", "-q", "-m", f"wf({r['ma']}): {r['kieu']} {r['file']} - {r['ly_do'][:60]}")
            dat, ghi_chu = g.chay_test(tam, lenh_test)
            kq.ghi(ghi_chu)
            if not dat:
                kq.ket_qua = "loi"
            else:
                g.git(wt_dich, "merge", "--ff-only", "-q", nhanh_wf)
                kq.ghi(f"đã đưa vào {dich}")
                g.push(wt_dich, dich, cho_phep, True, kq)
        except Exception as e:  # noqa: BLE001 - mọi lỗi đều ghi vào sổ, không làm chết worker
            kq.ket_qua = "loi"
            kq.ghi(str(e)[:300])
        finally:
            g.git(repo, "worktree", "remove", "--force", str(tam), kiem=False)
            shutil.rmtree(tam.parent, ignore_errors=True)
            g.git(repo, "branch", "-D", nhanh_wf, kiem=False)
        so.cap_nhat("SUA_WF", r["ma"], trang_thai="da_ap" if kq.ket_qua == "ok" else "loi", ket_qua="; ".join(kq.chi_tiet)[:400])
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--de-xuat", action="store_true")
    ap.add_argument("--nhanh")
    ap.add_argument("--file")
    ap.add_argument("--kieu", choices=sorted(KIEU))
    ap.add_argument("--noi-dung")
    ap.add_argument("--ly-do", default="")
    ap.add_argument("--xem", action="store_true")
    ap.add_argument("--duyet", metavar="MA")
    ap.add_argument("--bo", metavar="MA")
    a = ap.parse_args()
    so = khoi_tao()
    if a.de_xuat:
        print("Đã ghi đề xuất:", de_xuat(so, a.nhanh, a.file, a.kieu, a.noi_dung, a.ly_do))
    elif a.duyet or a.bo:
        ok = so.cap_nhat("SUA_WF", a.duyet or a.bo, trang_thai="duyet" if a.duyet else "bo")
        print("Xong" if ok else "Không thấy mã")
    else:
        for r in so.doc("SUA_WF"):
            print(f"{r['ma']} [{r['trang_thai']}] {r['nhanh_dich']} · {r['file']} · {r['kieu']} · {r['ly_do']}")


if __name__ == "__main__":
    main()
