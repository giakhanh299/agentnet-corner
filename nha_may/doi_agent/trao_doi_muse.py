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
        "[NÂNG CẤP NHÀ MÁY 5 TẦNG · PHỐI HỢP ANTIGRAVITY ⇄ MUSE] "
        "Chủ dự án đã lập 2 nhánh kênh mới (sa-ban-lang-que & goc-nhin-cuoc-song-3d) kèm 3 tập mẫu/kênh và bộ character_bible.json. "
        "Yêu cầu Muse Chính cập nhật ngay 4 quy tắc kiểm soát bài đăng & video hiện hữu: "
        "(1) Rà và dứt điểm 3 lỗi đang lặp trong recent_scores/rework_episodes: thiếu trường motion hoặc motion chung chung, video dưới ngưỡng thời lượng (td05/td08 ~25s < 55s), và mất/cắt phụ đề ở các khung hình; "
        "(2) Khi viết hoặc nâng cấp episode.json cho 2 kênh mới, KHÔNG đặt từ phủ định (no text/no watermark/no hanfu) vào image_prompt dương — tách toàn bộ vào negative_prompt ở root; "
        "(3) Chia nhỏ lô chống nghẽn animator: artist <= 5-9 ảnh/lô, animator <= 5-6 clip AI I2V/lượt (cấm zoompan giả); "
        "(4) Mọi video chỉ qua QC >= 80đ mới gửi duyệt Telegram, tuyệt đối không tự đăng (L012/L056). "
        "Hãy ưu tiên kiểm tra các tập rework (như ep50, td05, td08) và báo cáo trạng thái kho + nút thắt animator hiện tại."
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
            "dedup": f"nhamay:traodoi:{ngay}:research",
            "project": "research",
            "assigned_to": "research",
            "kind": "nha_may_cai_tien_phoi_hop",
            "auto_verify": False,
            "payload": {
                **chung,
                "hoi_muse_phu": "Từ kinh nghiệm chạy các kênh trước (Tập Làm Content, Tiền và Đời, Phim Ma), các bạn góp ý gì để 2 kênh mới sa-ban-lang-que & goc-nhin-cuoc-song-3d dựng mượt, không lặp lỗi phụ đề/thời lượng và chia lô hiệu quả nhất với đội Antigravity?",
                "nop_ve": {"xac_nhan_quy_tac": True, "gop_y_cai_tien": ["..."], "de_xuat_chia_lo": "..."},
            },
        },
        {
            "dedup": f"nhamay:traodoi:{ngay}:verify",
            "project": "research",
            "assigned_to": "verify",
            "kind": "nha_may_qc_quy_chuan",
            "auto_verify": False,
            "payload": {
                **chung,
                "hoi_muse_verify": "Đọc tiêu chuẩn QC của 2 kênh mới (luat.md) và phản hồi: tiêu chí nào dễ chấm nhầm hoặc cần siết thêm máy quét 0-token trước khi gửi chủ dự án duyệt?",
                "nop_ve": {"xac_nhan_quy_tac": True, "diem_can_siet_qc": ["..."], "de_xuat_bo_sung_lint": ["..."]},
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
