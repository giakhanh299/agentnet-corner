"""Trao đổi & gửi chỉ thị cải tiến v4.0 tới Muse Chính (/api/chief/command) và Muse Phụ (Hub :8110).

  python nha_may/doi_agent/trao_doi_muse.py          # xem nội dung sẽ gửi (không gửi)
  python nha_may/doi_agent/trao_doi_muse.py --gui    # gửi cho Muse Chính + tạo task trao đổi cho Muse Phụ
  python nha_may/doi_agent/trao_doi_muse.py --thu    # đọc phản hồi từ Muse Phụ (nếu đã nộp)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import sys

NM = pathlib.Path(__file__).resolve().parents[1]
REPO = NM.parent
sys.path[:0] = [str(NM), str(REPO / "studio" / "pipeline")]
import hub  # noqa: E402
from so_chung import khoi_tao  # noqa: E402

FILE_TASK = "trao_doi_muse_tasks.json"


def noi_dung_chief() -> str:
    return (
        "[CẬP NHẬT KHẨN v4.1 · CHỈ KHẢO SÁT, KIẾM CONTENT, PHÂN TÍCH & THEO DÕI — TẠM DỪNG TẠO VIDEO] "
        "Chủ dự án chỉ thị: công cụ tạo video trên Muse đang lỗi, KHÔNG xin thêm Muse mới và TẠM DỪNG giao task tạo video/ảnh (artist/animator) cho tới khi có lệnh mở lại. "
        "Chuyển toàn bộ đội Muse có sẵn sang 4 việc chính: "
        "(1) Khảo sát trend & phân tích video mẫu triệu view cho các kênh (sa-ban-lang-que, goc-nhin-cuoc-song-3d, tap-lam-content-k08, phim-ma-dan-gian); "
        "(2) Kiếm content & viết kho kịch bản episode.json + caption sạch (nhớ tách toàn bộ từ phủ định vào negative_prompt ở root, không nhét vào image_prompt dương); "
        "(3) Theo dõi đăng bài & kiểm soát video hiện hữu: rà lỗi hệ thống đã thấy trên Hub (td05/td08 thiếu motion & dưới 55s, ep50 cắt phụ đề & kể gián tiếp), đối chiếu kho 7 ngày và lịch đăng (không tự đăng L012/L056); "
        "(4) Đo số liệu bài đã đăng và cập nhật luat.md. "
        "Hãy điều phối các Muse Phụ rảnh sang vai research/verify/director để phục vụ 4 việc trên và báo cáo lại tình hình video hiện hữu."
    )


def spec_trao_doi_muse_phu(ngay: str) -> list[dict]:
    chung = {
        "tu_nha_may": "Nhà máy 5 tầng + Antigravity Coordinator",
        "giao_thuc": "nha_may/doi_agent/giao_thuc_muse.md (v4.0)",
        "kenh_moi": [
            {"slug": "sa-ban-lang-que", "mau": "Mimi ngủ quên", "format": "8 cảnh × 5s = 40s, hook bàn tay 0-3s + sa bàn Việt + ASMR"},
            {"slug": "goc-nhin-cuoc-song-3d", "mau": "Zack D. Films 1BE8bu77Jc", "format": "10 cảnh × 5s = 50s, 5 cặp đối lập Việt hóa, 3D CGI sạch, phụ đề 3-4 từ/nhịp"},
        ],
        "loi_can_tranh": [
            "Không để trống hoặc viết motion chung chung (slow push-in).",
            "Không nhét 'no text/no watermark/no hanfu' vào image_prompt dương (dùng negative_prompt ở root).",
            "Không cắt phụ đề giữa câu, không giả chuyển động zoompan.",
            "Không nhận quá 6 clip animator trong 1 lượt chat.",
        ],
    }
    return [
        {
            "dedup": f"nhamay:traodoi:{ngay}:v41:research",
            "project": "research",
            "assigned_to": "research",
            "kind": "nha_may_khao_sat_content",
            "auto_verify": False,
            "payload": {
                **chung,
                "che_do": "TẠM DỪNG TẠO VIDEO/ẢNH — CHỈ KHẢO SÁT, PHÂN TÍCH VIDEO, KIẾM CONTENT & VIẾT KỊCH BẢN",
                "hoi_muse_phu": "Tạm thời không tạo video do lỗi công cụ Muse. Các bạn tập trung 100% vào khảo sát trend, phân tích video mẫu và viết kho kịch bản sạch. Góp ý gì để kho content & phân tích đạt chuẩn ngay trước khi mở lại khâu dựng video?",
                "nop_ve": {"xac_nhan_quy_tac": True, "gop_y_cai_tien": ["..."], "ke_hoach_content": "..."},
            },
        },
        {
            "dedup": f"nhamay:traodoi:{ngay}:v41:verify",
            "project": "research",
            "assigned_to": "verify",
            "kind": "nha_may_theo_doi_bai_dang",
            "auto_verify": False,
            "payload": {
                **chung,
                "che_do": "TẠM DỪNG TẠO VIDEO/ẢNH — CHỈ THEO DÕI ĐĂNG BÀI & KIỂM SOÁT VIDEO/CONTENT HIỆN HỮU",
                "hoi_muse_verify": "Rà giúp các video/kịch bản hiện hữu (td05, td08, ep50 và kho bài các kênh), đồng thời góp ý cách theo dõi lịch đăng + siết QC 0-token trong lúc tạm dừng tạo video mới.",
                "nop_ve": {"xac_nhan_quy_tac": True, "loi_hien_huu_can_sua": ["..."], "de_xuat_theo_doi": ["..."]},
            },
        },
    ]


def gui() -> dict:
    import chief_llm_commander as clc  # nạp khi cần

    ngay = dt.date.today().isoformat()
    so = khoi_tao()
    ket_qua: dict = {"chief": None, "hub_tasks": []}
    try:
        tok = clc.get_invite_token()
        ket_qua["chief"] = clc.send_chief_command(tok, noi_dung_chief(), source="owner_cli")
    except Exception as e:  # noqa: BLE001
        ket_qua["chief"] = {"ok": False, "error": str(e)[:200]}

    tasks = hub.gui_viec(spec_trao_doi_muse_phu(ngay))
    ket_qua["hub_tasks"] = tasks
    f = so.thu_muc / FILE_TASK
    cu = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    ids = {t.get("id") for t in cu}
    cu += [t for t in tasks if t.get("id") and t["id"] not in ids]
    f.write_text(json.dumps(cu, ensure_ascii=False, indent=2), encoding="utf-8")
    return ket_qua


def thu() -> list[dict]:
    so = khoi_tao()
    f = so.thu_muc / FILE_TASK
    if not f.exists():
        return []
    tasks = json.loads(f.read_text(encoding="utf-8"))
    trang = hub.xem_viec([t["id"] for t in tasks])
    out = []
    for tid, t in trang.items():
        out.append({"id": tid, "role": t.get("assigned_to"), "status": t.get("status"), "result": hub.ket_qua(t)})
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gui", action="store_true")
    ap.add_argument("--thu", action="store_true")
    a = ap.parse_args()
    if a.gui:
        print(json.dumps(gui(), ensure_ascii=False, indent=2))
    elif a.thu:
        print(json.dumps(thu(), ensure_ascii=False, indent=2))
    else:
        print("=== CHỈ THỊ CHO MUSE CHÍNH ===")
        print(noi_dung_chief())
        print("\n=== TASK TRAO ĐỔI CHO MUSE PHỤ ===")
        print(json.dumps(spec_trao_doi_muse_phu(dt.date.today().isoformat()), ensure_ascii=False, indent=2))
        print("\n(Chưa gửi. Thêm --gui để gửi lên Hub.)")


if __name__ == "__main__":
    main()
