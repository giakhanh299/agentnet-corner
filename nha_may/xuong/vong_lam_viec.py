"""Vòng làm việc mỗi ngày của 1 kênh: Minh → Tuệ → Mỹ → Phát → Mẫn.

Chạy trong thư mục nhánh của kênh (agentnet-corner-kenh-<slug>):
  python nha_may/xuong/vong_lam_viec.py <slug>            # xem 5 đề bài hôm nay (không gửi)
  python nha_may/xuong/vong_lam_viec.py <slug> --gui      # giao 5 việc cho Muse trên Hub + ghi vào sổ
  python nha_may/xuong/vong_lam_viec.py <slug> --thu      # gom kết quả về sổ (bài mới, luật mới, số liệu)

Mọi đề bài tự kèm 20 luật mới nhất của kênh, nên kênh càng chạy càng giỏi.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import sys
from typing import Any

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent), str(pathlib.Path(__file__).resolve().parents[1])]
import hub  # noqa: E402
from so_chung import SoChung, khoi_tao, tab_kenh  # noqa: E402

REPO = pathlib.Path(__file__).resolve().parents[2]
NHAN_VIEN = json.loads((REPO / "nha_may" / "xuong" / "nhan_vien.json").read_text(encoding="utf-8"))
MA_BAI_RE = re.compile(r"[^a-z0-9_]+")


def doc_kenh(slug: str, repo: pathlib.Path = REPO) -> dict[str, Any]:
    f = repo / "channels" / slug / "kenh.json"
    if not f.exists():
        raise FileNotFoundError(
            f"không thấy {f}. Hãy chạy trong thư mục nhánh kênh (agentnet-corner-kenh-{slug}) "
            f"hoặc tạo kênh bằng nha_may/xuong/tao_kenh.py"
        )
    return json.loads(f.read_text(encoding="utf-8"))


def nhan_vien_cua(kenh: dict[str, Any]) -> dict[str, dict[str, Any]]:
    ds = json.loads(json.dumps(NHAN_VIEN["nhan_vien"]))
    for k, v in (kenh.get("nhan_vien") or {}).items():
        ds.setdefault(k, {}).update(v)
    return ds


def tom_tat_so(so: SoChung, tab: str, ngay: str) -> dict[str, Any]:
    rows = so.doc(tab)
    moc = (dt.date.fromisoformat(ngay) - dt.timedelta(days=7)).isoformat()
    gan = [r for r in rows if r.get("ngay", "") >= moc]
    luat = [r["tieu_de"] for r in rows if r.get("loai") == "luat" and r.get("trang_thai") != "bo"][-20:]
    bai_cho = [r for r in rows if r.get("loai") == "bai" and r.get("trang_thai") in {"cho_duyet", "da_duyet"}]
    da_dang = [r for r in gan if r.get("loai") == "bai" and r.get("trang_thai") == "da_dang"]
    so_lieu = [
        {"ma": r["ma"], "tieu_de": r["tieu_de"], "luot_xem": r.get("luot_xem", ""), "diem": r.get("diem", "")}
        for r in gan
        if r.get("loai") == "so_lieu"
    ]
    return {
        "luat_kenh": luat,
        "bai_trong_kho": len(bai_cho),
        "bai_da_dang_7_ngay": [{"ma": r["ma"], "tieu_de": r["tieu_de"]} for r in da_dang],
        "so_lieu_7_ngay": so_lieu[-30:],
    }


def tam_dung_video_muse(repo: pathlib.Path = REPO, slug: str = "") -> bool:
    f = repo / "nha_may" / "tu_dong" / "lich.json"
    if not f.exists():
        return False
    cfg = json.loads(f.read_text(encoding="utf-8"))
    if slug and slug in (cfg.get("bo_qua_tao_video_slugs") or []):
        return True
    return bool(cfg.get("tam_dung_tao_video_muse"))


def de_bai_ngay(slug: str, kenh: dict[str, Any], tom_tat: dict[str, Any], ngay: str) -> list[dict[str, Any]]:
    nv = nhan_vien_cua(kenh)
    tam_dung = tam_dung_video_muse(slug=slug)
    luat = [
        "Không bịa số liệu; không chắc thì ghi 'chưa kiểm chứng'.",
        "Không tự đăng bài; mọi bài phải qua chủ page duyệt trên Telegram.",
        "Không vi phạm bản quyền, không câu view bẩn.",
    ]
    if tam_dung:
        luat.insert(
            0,
            "TẠM DỪNG TẠO VIDEO/ẢNH TRÊN MUSE (đang lỗi): CHỈ khảo sát trend, phân tích video mẫu, kiếm content/viết kịch bản episode.json, theo dõi đăng bài & kiểm soát video hiện hữu.",
        )
    specs = []
    for buoc, key in enumerate(NHAN_VIEN["thu_tu_vong"], 1):
        n = nv[key]
        specs.append(
            {
                "dedup": f"mkt:{slug}:{ngay}:{key}",
                "project": "research",
                "assigned_to": n["hub_role"],
                "kind": n["kind"],
                "auto_verify": False,
                "payload": {
                    "phong": "Nhà máy nội dung AI · Xưởng sản xuất · AI thực thi, con người quyết định",
                    "vai": f"{n['so']}. {n['ten']} · {n['chuc_vu']}",
                    "buoc": f"{buoc}/5",
                    "tam_dung_tao_video_muse": tam_dung,
                    "kenh": {
                        "slug": slug,
                        "ten": kenh.get("ten_kenh"),
                        "chu_de": kenh.get("chu_de"),
                        "dinh_dang": kenh.get("dinh_dang"),
                        "lich_dang": kenh.get("lich_dang"),
                        "so_bai_moi_ngay": kenh.get("so_bai_moi_ngay"),
                        "hashtag_co_dinh": kenh.get("hashtag_co_dinh"),
                    },
                    "ngay": ngay,
                    "nhiem_vu": n["nhiem_vu"],
                    "nop_ve": n["nop_ve"],
                    "so_chung": tom_tat,
                    "luat_bat_buoc": luat,
                },
            }
        )
    return specs


def ghi_viec_vao_so(so: SoChung, tab: str, specs: list[dict], tasks: list[dict], ngay: str) -> int:
    id_theo_dedup = {t.get("dedup"): t.get("id") for t in tasks}
    moi = []
    for sp in specs:
        if so.co_ma(tab, sp["dedup"]):
            continue
        moi.append(
            {
                "ma": sp["dedup"],
                "ngay": ngay,
                "gio": dt.datetime.now().strftime("%H:%M"),
                "nhan_vien": sp["payload"]["vai"],
                "loai": "viec",
                "tieu_de": sp["kind"],
                "trang_thai": "dang_lam",
                "ghi_chu": f"task:{id_theo_dedup.get(sp['dedup'], '')}",
            }
        )
    return so.them(tab, moi)


def _ma_bai(s: str) -> str:
    return MA_BAI_RE.sub("_", s.lower()).strip("_")[:60] or "bai"


def nhan_ket_qua(so: SoChung, tab: str, slug: str, viec: dict[str, str], kq: dict[str, Any], repo: pathlib.Path = REPO) -> int:
    """Đưa kết quả của 1 việc vào sổ. Trả số dòng mới."""
    ngay = viec["ngay"]
    nv = viec["ma"].rsplit(":", 1)[-1]
    moi: list[dict[str, str]] = []
    if nv == "my":
        for b in kq.get("bai_moi") or []:
            ma = _ma_bai(str(b.get("ma_bai") or b.get("tieu_de") or ""))
            if so.co_ma(tab, ma):
                continue
            ep = b.get("episode_json")
            if isinstance(ep, dict):
                f = repo / "channels" / slug / "episodes" / ma / "episode.json"
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(json.dumps(ep, ensure_ascii=False, indent=2), encoding="utf-8")
            moi.append({"ma": ma, "ngay": ngay, "nhan_vien": "3. Mỹ", "loai": "bai", "tieu_de": str(b.get("tieu_de", ""))[:200], "trang_thai": "cho_duyet", "ghi_chu": str(b.get("caption", ""))[:500]})
    elif nv == "phat":
        for x in kq.get("xin_duyet") or []:
            ma = f"LD-{_ma_bai(str(x.get('ma_bai', '')))}"
            if not so.co_ma(tab, ma):
                moi.append({"ma": ma, "ngay": ngay, "gio": str(x.get("gio_dang_de_xuat", "")), "nhan_vien": "4. Phát", "loai": "lich_dang", "tieu_de": str(x.get("ma_bai", "")), "trang_thai": "cho_duyet", "ghi_chu": str(x.get("ket_qua_soat", ""))[:300]})
    elif nv == "man":
        dg = kq.get("danh_gia") if isinstance(kq.get("danh_gia"), dict) else kq
        for b in dg.get("bai") or []:
            ma = f"SL-{_ma_bai(str(b.get('ma_bai', '')))}-{ngay}"
            if not so.co_ma(tab, ma):
                moi.append({"ma": ma, "ngay": ngay, "nhan_vien": "5. Mẫn", "loai": "so_lieu", "tieu_de": str(b.get("ma_bai", "")), "trang_thai": "xong", "luot_xem": str(b.get("luot_xem", "")), "diem": str(b.get("diem", ""))})
        for i, l in enumerate(dg.get("luat_moi") or [], 1):
            ma = f"LUAT-{ngay}-{i:02d}"
            if not so.co_ma(tab, ma):
                moi.append({"ma": ma, "ngay": ngay, "nhan_vien": "5. Mẫn", "loai": "luat", "tieu_de": str(l)[:300], "trang_thai": "cho_duyet"})
    n = so.them(tab, moi)
    tom = json.dumps(kq, ensure_ascii=False)[:400]
    so.cap_nhat(tab, viec["ma"], trang_thai="xong", ghi_chu=f"{viec.get('ghi_chu', '')} | {tom}")
    return n


def thu_ket_qua(so: SoChung, slug: str, client=None, repo: pathlib.Path = REPO) -> int:
    tab = tab_kenh(slug)
    dang = [r for r in so.doc(tab) if r.get("loai") == "viec" and r.get("trang_thai") == "dang_lam"]
    id_map = {}
    for r in dang:
        m = re.search(r"task:([\w-]+)", r.get("ghi_chu", ""))
        if m:
            id_map[m.group(1)] = r
    trang = hub.xem_viec(list(id_map), client=client)
    them = 0
    for tid, t in trang.items():
        kq = hub.ket_qua(t)
        if kq and tid in id_map:
            them += nhan_ket_qua(so, tab, slug, id_map[tid], kq, repo=repo)
    return them


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug")
    ap.add_argument("--ngay", default=dt.date.today().isoformat())
    ap.add_argument("--gui", action="store_true")
    ap.add_argument("--thu", action="store_true")
    a = ap.parse_args()

    kenh = doc_kenh(a.slug)
    so = khoi_tao()
    tab = tab_kenh(a.slug)
    so.tao_tab(tab)
    if a.thu:
        print("Thêm", thu_ket_qua(so, a.slug), "dòng vào tab", tab)
        return
    specs = de_bai_ngay(a.slug, kenh, tom_tat_so(so, tab, a.ngay), a.ngay)
    if a.gui:
        tasks = hub.gui_viec(specs)
        print("Đã giao:", [(t.get("kind"), t.get("id")) for t in tasks])
        print("Ghi", ghi_viec_vao_so(so, tab, specs, tasks, a.ngay), "việc vào tab", tab)
    else:
        for sp in specs:
            print(f"- {sp['payload']['vai']:<32} {sp['kind']:<26} → Hub role {sp['assigned_to']}")
        print("\n(Chưa gửi. Thêm --gui để giao cho Muse.)")


if __name__ == "__main__":
    main()
