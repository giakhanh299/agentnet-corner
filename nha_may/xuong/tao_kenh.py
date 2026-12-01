"""Tầng 4 · Xưởng: mở 1 dây chuyền (kênh) mới = 1 nhánh git riêng + 1 tab riêng trong Google Sheet.

  # Mở dây chuyền từ ứng viên R&D đã qua cửa QC (bình thường)
  python nha_may/xuong/tao_kenh.py <slug> --ten "Tên kênh" --tu-rd NC-ab12cd-01

  # Ban Giám đốc mở thẳng, bỏ qua cửa QC (phải ghi rõ)
  python nha_may/xuong/tao_kenh.py <slug> --ten "Tên kênh" --chu-de "..." --bo-qua-qc

  # Ghi danh dây chuyền / thử nghiệm ĐÃ CÓ nhánh (không tạo git, chỉ thêm vào sổ)
  python nha_may/xuong/tao_kenh.py tap-lam-content-k08 --ten "Tập Làm Content" --chu-de "..." \\
      --co-san feat/tap-lam-content --thu-muc D:\\AI_AGENT\\agentnet-corner-k08 [--tang rd]

Mở mới làm 4 việc:
  1. git: nhánh feat/kenh-<slug> tách từ feat/nha-may, thư mục D:\\AI_AGENT\\agentnet-corner-kenh-<slug>
  2. tạo channels/<slug>/ từ khuôn nha_may/xuong/khuon_kenh/ rồi commit trên nhánh mới
  3. sổ: thêm dòng vào BAN_GIAM_DOC, tạo tab K_<SLUG>
  4. ứng viên R&D chuyển trạng thái "da_mo"
Không push. Không đụng nhánh khác.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import subprocess
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent), str(pathlib.Path(__file__).resolve().parents[1])]
from so_chung import SoChung, khoi_tao, tab_kenh  # noqa: E402

REPO = pathlib.Path(__file__).resolve().parents[2]
DUONG_KHUON = pathlib.Path("nha_may") / "xuong" / "khuon_kenh"
NHANH_KHUON = "feat/nha-may"
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,30}[a-z0-9]$")


def _git(repo: pathlib.Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args[:3])}: {r.stderr.strip()[:400]}")
    return r.stdout.strip()


def nhanh_cua(slug: str) -> str:
    return f"feat/kenh-{slug}"


def thu_muc_cua(repo: pathlib.Path, slug: str) -> pathlib.Path:
    return repo.parent / f"agentnet-corner-kenh-{slug}"


def dung_thu_muc_kenh(dich: pathlib.Path, slug: str, ten: str, chu_de: str, khuon: pathlib.Path) -> list[pathlib.Path]:
    """Chép khuôn sang channels/<slug>/, thay {{SLUG}} {{TEN}} {{CHU_DE}} {{TAB}} {{NHANH}} {{NGAY}}."""
    thay = {
        "{{SLUG}}": slug,
        "{{TEN}}": ten,
        "{{CHU_DE}}": chu_de,
        "{{TAB}}": tab_kenh(slug),
        "{{NHANH}}": nhanh_cua(slug),
        "{{NGAY}}": dt.date.today().isoformat(),
    }
    goc = dich / "channels" / slug
    if goc.exists():
        raise FileExistsError(f"đã có {goc}")
    tao = []
    for f in sorted(khuon.rglob("*")):
        if f.is_dir():
            continue
        dich_f = goc / f.relative_to(khuon)
        dich_f.parent.mkdir(parents=True, exist_ok=True)
        noi_dung = f.read_text(encoding="utf-8")
        for k, v in thay.items():
            noi_dung = noi_dung.replace(k, v)
        dich_f.write_text(noi_dung, encoding="utf-8")
        tao.append(dich_f)
    json.loads((goc / "kenh.json").read_text(encoding="utf-8"))  # khuôn phải ra JSON hợp lệ
    return tao


def _kiem_slug(so: SoChung, slug: str) -> None:
    if not SLUG_RE.match(slug):
        raise ValueError("slug chỉ gồm a-z, 0-9, dấu '-', dài 3-32 ký tự (vd: do-vui-tri-tue)")
    if so.co_ma("BAN_GIAM_DOC", slug, cot="slug"):
        raise ValueError(f"dây chuyền {slug} đã có trong tab BAN_GIAM_DOC")


def _ghi_so(so: SoChung, slug: str, ten: str, chu_de: str, tang: str, nhanh: str, thu_muc: str, trang_thai: str, ghi_chu: str) -> str:
    tab = tab_kenh(slug)
    so.tao_tab(tab)
    so.them("BAN_GIAM_DOC", [{
        "slug": slug, "ten_kenh": ten, "chu_de": chu_de, "tang": tang, "nhanh": nhanh, "thu_muc": thu_muc,
        "tab": tab, "trang_thai": trang_thai, "ngay_tao": dt.date.today().isoformat(), "fanpage": "", "ghi_chu": ghi_chu,
    }])
    return tab


def kiem_cua_qc(so: SoChung, ma_rd: str) -> dict[str, str]:
    uv = next((r for r in so.doc("RD") if r["ma"] == ma_rd), None)
    if not uv:
        raise ValueError(f"không thấy ứng viên {ma_rd} trong tab RD")
    if uv.get("trang_thai") != "dat_qc":
        raise PermissionError(
            f"{ma_rd} chưa qua cửa QC (trạng thái: {uv.get('trang_thai')}). "
            "Chạy nha_may/qc/cua_qc.py --lam-mau trước, hoặc Ban Giám đốc dùng --bo-qua-qc."
        )
    return uv


def tao_kenh(slug: str, ten: str, chu_de: str, repo: pathlib.Path = REPO, nhanh_goc: str = NHANH_KHUON,
             so: SoChung | None = None, tu_rd: str = "", bo_qua_qc: bool = False) -> dict:
    so = so or khoi_tao()
    _kiem_slug(so, slug)
    if tu_rd:
        uv = kiem_cua_qc(so, tu_rd)
        chu_de = chu_de or uv["chu_de"]
    elif not bo_qua_qc:
        raise PermissionError("mở dây chuyền phải đi từ ứng viên R&D đã qua QC (--tu-rd), hoặc ghi rõ --bo-qua-qc")
    if not chu_de:
        raise ValueError("thiếu chủ đề")

    nhanh = nhanh_cua(slug)
    thu_muc = thu_muc_cua(repo, slug)
    if thu_muc.exists():
        raise FileExistsError(f"đã có thư mục {thu_muc}")
    _git(repo, "worktree", "add", "-b", nhanh, str(thu_muc), nhanh_goc)
    tao = dung_thu_muc_kenh(thu_muc, slug, ten, chu_de, khuon=repo / DUONG_KHUON)
    _git(thu_muc, "add", f"channels/{slug}")
    _git(thu_muc, "commit", "-q", "-m", f"feat(kenh-{slug}): mo day chuyen {slug} tu khuon nha may")

    ghi_chu = f"từ R&D {tu_rd}" if tu_rd else "Ban Giám đốc mở thẳng (bỏ qua QC)"
    tab = _ghi_so(so, slug, ten, chu_de, "xuong", nhanh, str(thu_muc), "dang_chay", ghi_chu)
    if tu_rd:
        so.cap_nhat("RD", tu_rd, trang_thai="da_mo")
    return {"nhanh": nhanh, "thu_muc": str(thu_muc), "tab": tab, "so_file": len(tao)}


def ghi_danh_co_san(slug: str, ten: str, chu_de: str, nhanh: str, thu_muc: str, tang: str = "xuong",
                    so: SoChung | None = None) -> dict:
    """Đưa dây chuyền / thử nghiệm đã có nhánh vào sổ. Không đụng git."""
    so = so or khoi_tao()
    _kiem_slug(so, slug)
    if tang not in {"xuong", "rd"}:
        raise ValueError("tang phải là xuong hoặc rd")
    trang = "dang_chay" if tang == "xuong" else "rd"
    tab = _ghi_so(so, slug, ten, chu_de, tang, nhanh, thu_muc, trang, "nhánh có sẵn")
    return {"nhanh": nhanh, "thu_muc": thu_muc, "tab": tab}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug", help="tên ngắn không dấu, vd: do-vui-tri-tue")
    ap.add_argument("--ten", required=True, help="tên kênh hiển thị")
    ap.add_argument("--chu-de", default="")
    ap.add_argument("--tu-rd", default="", help="mã ứng viên trong tab RD đã qua QC")
    ap.add_argument("--bo-qua-qc", action="store_true", help="Ban Giám đốc mở thẳng")
    ap.add_argument("--co-san", metavar="NHANH", help="ghi danh nhánh đã có (không tạo git)")
    ap.add_argument("--thu-muc", default="", help="thư mục worktree của nhánh có sẵn")
    ap.add_argument("--tang", default="xuong", choices=["xuong", "rd"])
    a = ap.parse_args()

    if a.co_san:
        kq = ghi_danh_co_san(a.slug, a.ten, a.chu_de, a.co_san, a.thu_muc, a.tang)
    else:
        kq = tao_kenh(a.slug, a.ten, a.chu_de, tu_rd=a.tu_rd, bo_qua_qc=a.bo_qua_qc)
    print("Xong:")
    for k, v in kq.items():
        print(f"  {k}: {v}")
    if not a.co_san:
        print(f"\nBước tiếp: cd {kq['thu_muc']} ; python nha_may/xuong/vong_lam_viec.py {a.slug}")


if __name__ == "__main__":
    main()
