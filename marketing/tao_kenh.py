"""Tách 1 kênh mới thành 1 nhánh riêng + 1 tab riêng trong Google Sheet.

  python marketing/tao_kenh.py <slug> --ten "Tên kênh" --chu-de "chủ đề" [--tu-nghien-cuu NC-xxxxxx-01]

Làm 4 việc:
  1. git: nhánh  feat/kenh-<slug>  tách từ khuôn  feat/phong-marketing-muse,
          thư mục  D:\\AI_AGENT\\agentnet-corner-kenh-<slug>  (worktree, giống các kênh cũ)
  2. tạo  channels/<slug>/  từ khuôn  marketing/khuon_kenh/  rồi commit trên nhánh mới
  3. sổ chung: thêm 1 dòng vào tab TONG, tạo tab  K_<SLUG>
  4. nếu chọn từ ứng viên nghiên cứu: đánh dấu ứng viên đó là "xong"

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

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from so_chung import SoChung, khoi_tao, tab_kenh  # noqa: E402

REPO = pathlib.Path(__file__).resolve().parent.parent
KHUON = REPO / "marketing" / "khuon_kenh"
NHANH_KHUON = "feat/phong-marketing-muse"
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


def dung_thu_muc_kenh(dich: pathlib.Path, slug: str, ten: str, chu_de: str, khuon: pathlib.Path = KHUON) -> list[pathlib.Path]:
    """Chép khuôn sang channels/<slug>/, thay {{SLUG}} {{TEN}} {{CHU_DE}} {{TAB}} {{NGAY}}."""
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


def tao_kenh(
    slug: str,
    ten: str,
    chu_de: str,
    repo: pathlib.Path = REPO,
    nhanh_goc: str = NHANH_KHUON,
    so: SoChung | None = None,
    tu_nghien_cuu: str = "",
) -> dict:
    if not SLUG_RE.match(slug):
        raise ValueError("slug chỉ gồm a-z, 0-9, dấu '-', dài 3-32 ký tự (vd: do-vui-tri-tue)")
    so = so or khoi_tao()
    if so.co_ma("TONG", slug, cot="slug"):
        raise ValueError(f"kênh {slug} đã có trong tab TONG")

    nhanh = nhanh_cua(slug)
    thu_muc = thu_muc_cua(repo, slug)
    if thu_muc.exists():
        raise FileExistsError(f"đã có thư mục {thu_muc}")
    _git(repo, "worktree", "add", "-b", nhanh, str(thu_muc), nhanh_goc)

    tao = dung_thu_muc_kenh(thu_muc, slug, ten, chu_de, khuon=repo / "marketing" / "khuon_kenh")
    _git(thu_muc, "add", f"channels/{slug}")
    _git(thu_muc, "commit", "-q", "-m", f"feat(kenh-{slug}): tao kenh {slug} tu khuon Phong Marketing AI")

    tab = tab_kenh(slug)
    so.tao_tab(tab)
    so.them(
        "TONG",
        [
            {
                "slug": slug,
                "ten_kenh": ten,
                "chu_de": chu_de,
                "nhanh": nhanh,
                "thu_muc": str(thu_muc),
                "tab": tab,
                "trang_thai": "dang_lam",
                "ngay_tao": dt.date.today().isoformat(),
                "fanpage": "",
            }
        ],
    )
    if tu_nghien_cuu:
        so.cap_nhat("NGHIEN_CUU", tu_nghien_cuu, trang_thai="xong")
    return {"nhanh": nhanh, "thu_muc": str(thu_muc), "tab": tab, "so_file": len(tao)}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug", help="tên ngắn không dấu, vd: do-vui-tri-tue")
    ap.add_argument("--ten", required=True, help="tên kênh hiển thị")
    ap.add_argument("--chu-de", required=True)
    ap.add_argument("--tu-nghien-cuu", default="", help="mã ứng viên trong tab NGHIEN_CUU (vd NC-ab12cd-03)")
    a = ap.parse_args()

    so = khoi_tao()
    chu_de = a.chu_de
    if a.tu_nghien_cuu:
        uv = next((r for r in so.doc("NGHIEN_CUU") if r["ma"] == a.tu_nghien_cuu), None)
        if not uv:
            sys.exit(f"không thấy ứng viên {a.tu_nghien_cuu}")
        chu_de = chu_de or uv["chu_de"]
    kq = tao_kenh(a.slug, a.ten, chu_de, so=so, tu_nghien_cuu=a.tu_nghien_cuu)
    print("Đã tạo kênh:")
    for k, v in kq.items():
        print(f"  {k}: {v}")
    print(f"\nBước tiếp: cd {kq['thu_muc']} ; python marketing/vong_lam_viec.py {a.slug}")


if __name__ == "__main__":
    main()
