"""Bước 0 · Tuệ nghiên cứu video để chọn kênh mới.

  python nha_may/rd/nghien_cuu_kenh.py                 # xem đề bài sẽ gửi (không gửi)
  python nha_may/rd/nghien_cuu_kenh.py --gui           # giao đề bài cho Muse trên Hub
  python nha_may/rd/nghien_cuu_kenh.py --thu           # gom kết quả về tab RD
  python nha_may/rd/nghien_cuu_kenh.py --xem           # in bảng ứng viên, điểm cao lên đầu

Chủ dự án chọn 1 ứng viên rồi chạy tao_kenh.py để tách nhánh kênh.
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

FILE_TRANG_THAI = "nghien_cuu_tasks.json"


def de_bai(ngay: str, goi_y: str = "", so_ung_vien: int = 10) -> dict[str, Any]:
    return {
        "dedup": f"mkt:nghien_cuu_kenh:{ngay}:{goi_y or 'mo'}",
        "project": "research",
        "assigned_to": "research",
        "kind": "mkt_tue_nghien_cuu_kenh",
        "auto_verify": False,
        "payload": {
            "vai": "Tuệ · Trinh sát thị trường (Phòng R&D · Nhà máy nội dung AI)",
            "muc_tieu": f"Đề xuất {so_ung_vien} hướng kênh video ngắn 9:16 tiếng Việt cho Facebook Reels (phụ: TikTok, YouTube Shorts) mà đội Muse sản xuất được 2-5 bài/ngày.",
            "goi_y_chu_de": goi_y or "mở, tự đề xuất",
            "viec": [
                "1. Soi video đang lên 30 ngày gần đây ở thị trường Việt Nam. Mỗi hướng kênh kèm 3 link video mẫu có lượt xem cao.",
                "2. Chỉ chọn hướng làm được bằng AI (ảnh AI + giọng đọc + ghép) và không vi phạm bản quyền, không câu view bẩn, không mê tín, không máu me.",
                "3. Ưu tiên hướng có thể làm hàng loạt theo khuôn (giống kênh Tập Làm Content: kịch bản episode.json 8-12 shot).",
                "4. Chấm điểm 1-10 theo: nhu cầu người xem, độ cạnh tranh thấp, dễ sản xuất hàng loạt, khả năng kiếm tiền.",
                "5. Không bịa số liệu; nếu không chắc lượt xem thì ghi 'chưa kiểm chứng'.",
            ],
            "nop_ve": {
                "ung_vien": [
                    {
                        "chu_de": "chuỗi ngắn",
                        "dinh_dang": "vd: video 60s giải thích khoa học / ảnh đố vui",
                        "doi_tuong": "ai xem",
                        "ly_do": "vì sao hút",
                        "video_mau": ["link1", "link2", "link3"],
                        "diem": 8,
                        "de_xuat_ten": "tên kênh gợi ý",
                    }
                ]
            },
        },
    }


def _file_trang_thai(so: SoChung) -> pathlib.Path:
    return so.thu_muc / FILE_TRANG_THAI


def ghi_task(so: SoChung, tasks: list[dict[str, Any]]) -> None:
    f = _file_trang_thai(so)
    cu = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    ids = {t["id"] for t in cu}
    cu += [t for t in tasks if t.get("id") and t["id"] not in ids]
    f.write_text(json.dumps(cu, ensure_ascii=False, indent=2), encoding="utf-8")


def ung_vien_tu_ket_qua(task_id: str, kq: dict[str, Any], ngay: str) -> list[dict[str, str]]:
    ds = kq.get("ung_vien") or []
    out = []
    for i, u in enumerate(ds, 1):
        if not isinstance(u, dict) or not u.get("chu_de"):
            continue
        mau = u.get("video_mau") or []
        out.append(
            {
                "ma": f"NC-{task_id[:6]}-{i:02d}",
                "ngay": ngay,
                "chu_de": str(u.get("chu_de", ""))[:200],
                "dinh_dang": str(u.get("dinh_dang", ""))[:200],
                "doi_tuong": str(u.get("doi_tuong", ""))[:200],
                "ly_do": str(u.get("ly_do", ""))[:500],
                "video_mau": " ".join(mau) if isinstance(mau, list) else str(mau),
                "diem": str(u.get("diem", "")),
                "de_xuat_ten": str(u.get("de_xuat_ten", ""))[:100],
                "trang_thai": "cho",
            }
        )
    return out


def thu_ket_qua(so: SoChung, client=None) -> int:
    f = _file_trang_thai(so)
    if not f.exists():
        return 0
    tasks = json.loads(f.read_text(encoding="utf-8"))
    trang = hub.xem_viec([t["id"] for t in tasks], client=client)
    them = 0
    for tid, t in trang.items():
        kq = hub.ket_qua(t)
        if not kq:
            continue
        ngay = dt.date.today().isoformat()
        moi = [u for u in ung_vien_tu_ket_qua(tid, kq, ngay) if not so.co_ma("RD", u["ma"])]
        them += so.them("RD", moi)
    return them


def _diem(r: dict[str, str]) -> float:
    try:
        return float(r.get("diem") or 0)
    except ValueError:
        return 0.0


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--goi-y", default="", help="gợi ý chủ đề (để trống = Muse tự đề xuất)")
    ap.add_argument("--so-ung-vien", type=int, default=10)
    ap.add_argument("--gui", action="store_true", help="giao đề bài lên Hub")
    ap.add_argument("--thu", action="store_true", help="gom kết quả về tab RD")
    ap.add_argument("--xem", action="store_true", help="in bảng ứng viên")
    a = ap.parse_args()

    so = khoi_tao()
    ngay = dt.date.today().isoformat()
    if a.gui:
        tasks = hub.gui_viec([de_bai(ngay, a.goi_y, a.so_ung_vien)])
        ghi_task(so, tasks)
        print("Đã giao cho Tuệ:", [t.get("id") for t in tasks])
    elif a.thu:
        print("Thêm", thu_ket_qua(so), "ứng viên vào tab RD")
    elif a.xem:
        for r in sorted(so.doc("RD"), key=_diem, reverse=True):
            print(f"[{r['diem']:>3}] {r['ma']}  {r['chu_de']}  ·  {r['dinh_dang']}  ·  tên gợi ý: {r['de_xuat_ten']}  ({r['trang_thai']})")
    else:
        print(json.dumps(de_bai(ngay, a.goi_y, a.so_ung_vien), ensure_ascii=False, indent=2))
        print("\n(Chưa gửi. Thêm --gui để giao cho Muse.)")


if __name__ == "__main__":
    main()
