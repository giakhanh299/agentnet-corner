"""Sổ chung của Nhà máy nội dung AI: chung 1 file Google Sheet, mỗi tầng/kênh 1 tab.

Tab cố định (theo tầng):
  BAN_GIAM_DOC  Tầng 1 · danh sách dây chuyền (mỗi kênh / thử nghiệm 1 dòng)
  THEO_DOI      Tầng 2 · số liệu + cảnh báo mỗi ngày của từng dây chuyền
  RD            Tầng 3 · ứng viên kênh mới do Tuệ nghiên cứu
  QC            Tầng 3 · điểm chấm mẫu R&D / bài / code
Tab của kênh (Tầng 4):  K_<SLUG>  (việc / bài / lịch đăng / số liệu / luật, chung 1 bảng)

Luôn ghi bản trên máy trước (CSV, ngoài repo), rồi mới đẩy lên Google Sheet nếu đã
cấu hình mã sheet. Không có mạng hoặc chưa đăng nhập thì vẫn chạy bằng bản trên máy.
"""
from __future__ import annotations

import csv
import json
import os
import pathlib
import shutil
import subprocess
import tempfile
from typing import Iterable

REPO = pathlib.Path(__file__).resolve().parent.parent

COT_BAN_GIAM_DOC = ["slug", "ten_kenh", "chu_de", "tang", "nhanh", "thu_muc", "tab", "trang_thai", "ngay_tao", "fanpage", "ghi_chu"]
COT_THEO_DOI = ["ma", "ngay", "kenh", "da_dang", "muc_tieu", "kho", "luot_xem_7_ngay", "viec_dang_lam", "viec_xong", "muc_do", "canh_bao"]
COT_RD = ["ma", "ngay", "chu_de", "dinh_dang", "doi_tuong", "ly_do", "video_mau", "diem", "de_xuat_ten", "trang_thai"]
COT_QC = ["ma", "ngay", "doi_tuong", "ma_goc", "kenh", "tieu_de", "diem", "ket_qua", "nguoi_cham", "ghi_chu"]
COT_KENH = ["ma", "ngay", "gio", "nhan_vien", "loai", "tieu_de", "trang_thai", "link", "luot_xem", "diem", "ghi_chu"]
COT_TU_DONG = ["ma", "luc", "nhom", "viec", "doi_tuong", "ket_qua", "chi_tiet", "che_do"]
COT_SUA_WF = ["ma", "ngay", "nguoi_de_xuat", "nhanh_dich", "file", "kieu", "noi_dung", "ly_do", "trang_thai", "ket_qua"]
COT_LENH = ["ma", "luc_nhan", "nguon", "nguoi", "chat_id", "noi_dung", "loai", "luc_lam", "trang_thai", "ket_qua"]

TAB_CO_DINH = {
    "BAN_GIAM_DOC": COT_BAN_GIAM_DOC, "THEO_DOI": COT_THEO_DOI, "RD": COT_RD, "QC": COT_QC,
    "TU_DONG": COT_TU_DONG, "SUA_WF": COT_SUA_WF, "LENH": COT_LENH,
}

TRANG_THAI_DAY_CHUYEN = {"rd", "dang_chay", "tam_dung", "dong"}
TRANG_THAI_RD = {"cho", "dang_thu", "dat_qc", "truot_qc", "da_mo", "bo"}
LOAI_DONG = {"viec", "bai", "lich_dang", "so_lieu", "luat"}
TRANG_THAI = {"cho", "dang_lam", "xong", "cho_duyet", "da_duyet", "da_dang", "bo"}


def tab_kenh(slug: str) -> str:
    return "K_" + slug.upper().replace("-", "_")


def cot_cua_tab(tab: str) -> list[str]:
    if tab in TAB_CO_DINH:
        return TAB_CO_DINH[tab]
    if tab.startswith("K_"):
        return COT_KENH
    raise ValueError(f"tab lạ: {tab}")


def thu_muc_so() -> pathlib.Path:
    """Thư mục sổ trên máy. Mặc định nằm cạnh các worktree (D:/AI_AGENT/nha_may_so_chung)
    để mọi nhánh cùng đọc chung một sổ."""
    p = pathlib.Path(os.environ.get("NHA_MAY_SO_CHUNG_DIR") or (REPO.parent / "nha_may_so_chung"))
    p.mkdir(parents=True, exist_ok=True)
    return p


def ma_sheet() -> str:
    ma = os.environ.get("NHA_MAY_SHEET_ID", "").strip()
    if ma:
        return ma
    f = thu_muc_so() / "sheet_id.txt"
    return f.read_text(encoding="utf-8").strip() if f.exists() else ""


class SoChung:
    def __init__(self, thu_muc: pathlib.Path | None = None, sheet_id: str | None = None, dung_gsheets: bool = True):
        self.thu_muc = thu_muc or thu_muc_so()
        self.thu_muc.mkdir(parents=True, exist_ok=True)
        self.sheet_id = ma_sheet() if sheet_id is None else sheet_id
        self.gsheets = shutil.which("gsheets") or ""
        self.dung_gsheets = dung_gsheets and bool(self.sheet_id) and bool(self.gsheets)

    # ---------- bản trên máy ----------
    def _file(self, tab: str) -> pathlib.Path:
        return self.thu_muc / f"{tab}.csv"

    def co_tab(self, tab: str) -> bool:
        return self._file(tab).exists()

    def tao_tab(self, tab: str) -> bool:
        """Tạo tab (nếu chưa có) cả trên máy lẫn Google Sheet. Trả True nếu mới tạo."""
        cot = cot_cua_tab(tab)
        moi = not self.co_tab(tab)
        if moi:
            with self._file(tab).open("w", encoding="utf-8-sig", newline="") as f:
                csv.writer(f).writerow(cot)
            if self.dung_gsheets:
                self._gs("mutate", "add-sheet", self.sheet_id, "--title", tab, bo_qua_loi=True)
                self._gs_batch([{"op": "write", "range": f"{tab}!A1", "data": [cot]}])
        return moi

    def doc(self, tab: str) -> list[dict[str, str]]:
        if not self.co_tab(tab):
            return []
        with self._file(tab).open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    def them(self, tab: str, dong: Iterable[dict]) -> int:
        cot = cot_cua_tab(tab)
        self.tao_tab(tab)
        hang = []
        for d in dong:
            la = set(d) - set(cot)
            if la:
                raise ValueError(f"{tab}: cột lạ {sorted(la)}")
            if tab.startswith("K_"):
                if d.get("loai") and d["loai"] not in LOAI_DONG:
                    raise ValueError(f"loai lạ: {d['loai']}")
                if d.get("trang_thai") and d["trang_thai"] not in TRANG_THAI:
                    raise ValueError(f"trang_thai lạ: {d['trang_thai']}")
            hang.append([str(d.get(c, "")) for c in cot])
        if not hang:
            return 0
        with self._file(tab).open("a", encoding="utf-8-sig", newline="") as f:
            csv.writer(f).writerows(hang)
        if self.dung_gsheets:
            self._gs_batch([{"op": "append", "range": f"{tab}!A1", "data": hang}])
        return len(hang)

    def co_ma(self, tab: str, ma: str, cot: str = "ma") -> bool:
        return any(r.get(cot) == ma for r in self.doc(tab))

    def cap_nhat(self, tab: str, ma: str, cot_khoa: str = "ma", **gia_tri: str) -> bool:
        """Sửa 1 dòng theo khóa (vd. đổi trang_thai). Trả False nếu không thấy dòng."""
        cot = cot_cua_tab(tab)
        la = set(gia_tri) - set(cot)
        if la:
            raise ValueError(f"{tab}: cột lạ {sorted(la)}")
        rows = self.doc(tab)
        for i, r in enumerate(rows):
            if r.get(cot_khoa) == ma:
                r.update({k: str(v) for k, v in gia_tri.items()})
                with self._file(tab).open("w", encoding="utf-8-sig", newline="") as f:
                    w = csv.writer(f)
                    w.writerow(cot)
                    w.writerows([[x.get(c, "") for c in cot] for x in rows])
                if self.dung_gsheets:
                    self._gs_batch([{"op": "write", "range": f"{tab}!A{i + 2}", "data": [[r.get(c, "") for c in cot]]}])
                return True
        return False

    # ---------- Google Sheet ----------
    def _gs(self, *args: str, bo_qua_loi: bool = False) -> str:
        r = subprocess.run([self.gsheets, *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0 and not bo_qua_loi:
            raise RuntimeError(f"gsheets {args[:2]} lỗi: {(r.stderr or r.stdout)[:300]}")
        return r.stdout

    def _gs_batch(self, ops: list[dict]) -> None:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(ops, f, ensure_ascii=False)
            ten = f.name
        try:
            self._gs("mutate", "batch", self.sheet_id, "-f", ten)
        finally:
            os.unlink(ten)

    def keo_ve(self, tab: str) -> int:
        """Kéo tab từ Google Sheet đè lên bản trên máy (dùng khi bạn sửa tay trên Sheet, vd. duyệt SUA_WF).
        Không có gsheets thì giữ nguyên bản trên máy, trả -1."""
        if not self.dung_gsheets:
            return -1
        cot = cot_cua_tab(tab)
        out = self._gs("readonly", "read", self.sheet_id, f"{tab}!A1:Z", "--json", bo_qua_loi=True)
        try:
            hang = json.loads(out or "[]")
        except json.JSONDecodeError:
            return -1
        if not hang or [str(x) for x in hang[0][: len(cot)]] != cot:
            return -1
        with self._file(tab).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(cot)
            for h in hang[1:]:
                w.writerow([str(x) for x in h] + [""] * (len(cot) - len(h)))
        return len(hang) - 1

    def day_len_sheet(self, tab: str) -> int:
        """Đẩy lại toàn bộ tab từ bản trên máy lên Google Sheet (dùng khi mới nối sheet)."""
        if not self.dung_gsheets:
            raise RuntimeError("chưa cấu hình NHA_MAY_SHEET_ID / sheet_id.txt hoặc thiếu lệnh gsheets")
        cot = cot_cua_tab(tab)
        hang = [cot] + [[r.get(c, "") for c in cot] for r in self.doc(tab)]
        self._gs("mutate", "add-sheet", self.sheet_id, "--title", tab, bo_qua_loi=True)
        self._gs_batch([{"op": "write", "range": f"{tab}!A1", "data": hang}])
        return len(hang) - 1


def khoi_tao(so: SoChung | None = None) -> SoChung:
    so = so or SoChung()
    for tab in TAB_CO_DINH:
        so.tao_tab(tab)
    return so


if __name__ == "__main__":
    import argparse
    import sys

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Sổ chung Nhà máy nội dung AI")
    ap.add_argument("--khoi-tao", action="store_true", help="tạo các tab cố định")
    ap.add_argument("--day-het", action="store_true", help="đẩy mọi tab trên máy lên Google Sheet")
    a = ap.parse_args()
    s = khoi_tao()
    print("Sổ trên máy:", s.thu_muc)
    print("Google Sheet:", s.sheet_id or "(chưa nối)")
    if a.day_het:
        for f in sorted(s.thu_muc.glob("*.csv")):
            print(f.stem, "->", s.day_len_sheet(f.stem), "dòng")
