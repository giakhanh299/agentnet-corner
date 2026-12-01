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


def spec_phan_tich_gio_dang_va_kiem_soat(ngay: str, bao_cao: dict) -> tuple[str, list[dict]]:
    """Tạo chỉ thị cho Muse Chính + 2 task cho Muse Phụ từ số liệu kiểm kê thật của 12 kênh hiện tại."""
    tom_tat = [
        {
            "id": k["channel_id"], "ten": k["ten"], "active": k["active"],
            "slots_video": k["slots_video"], "slots_anh": k["slots_anh"],
            "cho_up_03": k["cho_up"], "cho_duyet_02": k["cho_duyet"], "failed_99": k["failed_folder"],
            "canh_bao": k["canh_bao"],
        }
        for k in bao_cao.get("kenh", [])
    ]
    chief_cmd = (
        "[TRỌNG TÂM: PHÂN TÍCH GIỜ ĐĂNG & KIỂM SOÁT 12 KÊNH HIỆN TẠI — KHÔNG TẠO VIDEO] "
        f"Kết quả kiểm kê thật ngày {ngay}: "
        "(1) Đầu ra đăng bài bị kẹt do BitBrowser API offline (211+ lần) và file missing (167+ lần); daily_metrics chưa kéo được view thật; "
        "(2) 11/12 kênh dồn slot video vào 11:00–13:30 và 12/12 kênh dồn ảnh vào 17:00–19:50 trong khi max_workers=3; KENH_010 slot 07:00 đụng quiet_hours 22:30–08:00; "
        "(3) 3 kênh active nhưng rỗng kho 03_CHUAN_BI_UP=0: KENH_002 Bật Phim Lên, KENH_009 Mindset Simp, KENH_010 Người Đưa Tin 24H; KENH_007 có 15 file 99_FAILED. "
        "Yêu cầu Muse Chính điều phối Muse Phụ tập trung kiểm soát tồn kho các kênh đang có (không tạo clip mới) và thẩm định phương án giãn giờ đăng 4 khung (08:05-09:30, 11:15-13:30, 17:15-19:30, 20:00-22:00)."
    )
    specs = [
        {
            "dedup": f"nhamay:giodang:{ngay}:research",
            "project": "research",
            "assigned_to": "research",
            "kind": "nha_may_phan_tich_gio_dang",
            "auto_verify": False,
            "payload": {
                "che_do": "KHÔNG TẠO VIDEO — TẬP TRUNG PHÂN TÍCH GIỜ ĐĂNG",
                "quiet_hours": bao_cao.get("quiet_hours"),
                "max_workers": bao_cao.get("max_workers"),
                "kenh_hien_tai": tom_tat,
                "yeu_cau": [
                    "Phân tích lỗi dồn cục 11:00-13:30 (video) và 17:00-19:50 (ảnh), đề xuất lịch đăng mới cho từng kênh trong 12 kênh + 2 kênh mới (sa-ban-lang-que, goc-nhin-cuoc-song-3d).",
                    "Mỗi slot cách nhau >= 20 phút để tránh nghẽn max_workers=3, né quiet_hours 22:30-08:00, khớp hành vi người Việt (tài chính/tin tức sáng, kiến thức trưa, chữa lành chiều, phim/tâm linh tối).",
                ],
                "nop_ve": {"lich_de_xuat": [{"channel_id": "...", "slots_video": ["..."], "slots_anh": ["..."], "ly_do": "..."}]},
            },
        },
        {
            "dedup": f"nhamay:kiemsoat:{ngay}:verify",
            "project": "research",
            "assigned_to": "verify",
            "kind": "nha_may_kiem_soat_kenh_hien_tai",
            "auto_verify": False,
            "payload": {
                "che_do": "KHÔNG TẠO VIDEO — KIỂM SOÁT KÊNH HIỆN TẠI",
                "kenh_hien_tai": tom_tat,
                "top_errors_db": bao_cao.get("top_errors_db"),
                "yeu_cau": [
                    "Lập thứ tự ưu tiên xử lý 12 kênh hiện tại: (a) 3 kênh active rỗng 03_CHUAN_BI_UP (KENH_002, KENH_009, KENH_010), (b) 9 kênh có sẵn 5-10 video chờ up nhưng kẹt BitBrowser/missing file, (c) xử lý 15 file 99_FAILED ở KENH_007.",
                    "Đề xuất quy trình đối chiếu 03_CHUAN_BI_UP với DB để không bao giờ lặp lỗi Video file missing.",
                ],
                "nop_ve": {"thu_tu_uu_tien": [{"channel_id": "...", "hanh_dong": "...", "muc_khan": "cao|trung_binh"}], "checklist_chong_loi": ["..."]},
            },
        },
    ]
    return chief_cmd, specs


def spec_giakhanh_va_chia_vung(ngay: str, gk: dict) -> tuple[str, list[dict]]:
    """Gửi ảnh chụp đã lọc sạch của giakhanh.xyz + sơ đồ chia 4 vùng kiểm soát để Muse Chính & Muse Phụ phối hợp."""
    chief_cmd = (
        "[CẢI TIẾN WORKFLOW v4.2 · NỐI GIAKHANH.XYZ + CHIA 4 VÙNG KIỂM SOÁT] "
        f"Đã nối trang giakhanh.xyz (cổng 3456 / outbox snapshot, ngày {gk.get('date_local')}, score={gk.get('automation_score')}). "
        f"Phát hiện ngay: {gk.get('page_loi_meta')}/{gk.get('tong_page')} fanpage đang lỗi Meta Graph ({gk.get('analytics_status')}, error 190/467 -> cần chủ gia hạn token) và cổng 3456 hiện đang tắt. "
        "Từ nay chia 4 vùng rõ ràng: (1) giakhanh.xyz theo dõi tồn kho FB & Meta; (2) ban_giam_doc.html + @Box_man1_bot duyệt & báo đèn đỏ; "
        "(3) Muse Chính + Muse Phụ lo khảo sát, viết content, tối ưu giờ đăng & kiểm soát kho 12 kênh cũ + 2 kênh mới (KHÔNG tạo video); "
        "(4) Antigravity lo code/git/QC 0-token. Hãy xác nhận và nhận snapshot mới nhất để phân công kiểm soát từng nhóm kênh."
    )
    specs = [
        {
            "dedup": f"nhamay:giakhanh:{ngay}:research",
            "project": "research",
            "assigned_to": "research",
            "kind": "nha_may_chia_vung_giakhanh",
            "auto_verify": False,
            "payload": {
                "che_do": "CẢI TIẾN WF CÙNG GIAKHANH.XYZ — KHÔNG TẠO VIDEO",
                "giakhanh_snapshot_sach": gk,
                "hoi_muse": "Dựa vào dữ liệu thật từ giakhanh.xyz vừa nối (12 kênh, automation_score, lỗi Meta 190/467), đề xuất cách chia 12 kênh cũ + 2 kênh mới thành 3-4 cụm kiểm soát nhỏ (theo nhóm chủ đề hoặc khung giờ) để dễ giao mỗi cụm cho 1-2 Muse phụ trách?",
                "nop_ve": {"cum_kiem_soat": [{"ten_cum": "...", "cac_kenh": ["..."], "muse_phu_trach": "...", "gio_chinh": "..."}]},
            },
        }
    ]
    return chief_cmd, specs


def gui(che_do_giodang: bool = False, che_do_gk: bool = False) -> dict:
    import chief_llm_commander as clc  # nạp khi cần

    ngay = dt.date.today().isoformat()
    so = khoi_tao()
    ket_qua: dict = {"chief": None, "hub_tasks": []}
    if che_do_gk:
        sys.path.insert(0, str(NM / "theo_doi"))
        import cau_noi_giakhanh as cgk

        gk = cgk.doc_snapshot()
        cgk.xuat_tong_hop(so, gk)
        chief_txt, specs = spec_giakhanh_va_chia_vung(ngay, gk)
    elif che_do_giodang:
        sys.path.insert(0, str(NM / "theo_doi"))
        import kiem_soat_kenh as ks

        bao_cao = ks.quet_hien_trang()
        chief_txt, specs = spec_phan_tich_gio_dang_va_kiem_soat(ngay, bao_cao)
    else:
        chief_txt, specs = noi_dung_chief(), spec_trao_doi_muse_phu(ngay)

    try:
        tok = clc.get_invite_token()
        ket_qua["chief"] = clc.send_chief_command(tok, chief_txt, source="owner_cli")
    except Exception as e:  # noqa: BLE001
        ket_qua["chief"] = {"ok": False, "error": str(e)[:200]}

    tasks = hub.gui_viec(specs)
    ket_qua["hub_tasks"] = tasks
    f = so.thu_muc / FILE_TASK
    cu = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    ids = {t.get("id") for t in cu}
    cu += [t for t in tasks if t.get("id") and t["id"] not in ids]
    f.write_text(json.dumps(cu, ensure_ascii=False, indent=2), encoding="utf-8")
    return ket_qua


def thu(client=None) -> list[dict]:
    so = khoi_tao()
    f = so.thu_muc / FILE_TASK
    if not f.exists():
        return []
    tasks = json.loads(f.read_text(encoding="utf-8"))
    trang = hub.xem_viec([t["id"] for t in tasks], client=client)
    out = []
    for tid, t in trang.items():
        out.append({"id": tid, "role": t.get("assigned_to"), "status": t.get("status"), "result": hub.ket_qua(t)})
    return out


RAW_BASE = "https://raw.githubusercontent.com/giakhanh299/agentnet-corner"
LINK_NHANH = {
    "nha_may_readme": f"{RAW_BASE}/feat/nha-may/nha_may/README.md",
    "giao_thuc": f"{RAW_BASE}/feat/nha-may/nha_may/doi_agent/giao_thuc_muse.md",
    "phan_tich_gio_dang": f"{RAW_BASE}/feat/nha-may/nha_may/theo_doi/phan_tich_gio_dang.md",
    "sa_ban_luat": f"{RAW_BASE}/feat/kenh-sa-ban-lang-que/channels/sa-ban-lang-que/luat.md",
    "goc_nhin_luat": f"{RAW_BASE}/feat/kenh-goc-nhin-cuoc-song-3d/channels/goc-nhin-cuoc-song-3d/luat.md",
}


def chu_de_vong_ke(ngay: str, stt: int) -> tuple[str, str, list[dict]]:
    """4 vòng trao đổi nối tiếp theo ngày (15 phút/nhịp, chỉ gửi vòng mới khi vòng trước đã nộp xong).
    Luôn kèm link nhánh thật (không trỏ nhầm main) và giữ chế độ KHÔNG TẠO VIDEO."""
    vong = stt % 4
    if vong == 0:
        ma = f"{ngay}:v1_duyet_luat_link_nhanh"
        chief = (
            "[NHỊP 15P · VÒNG 1/4] Đã gắn link raw trực tiếp tới đúng nhánh (không nằm ở main) để Muse Verify đọc đủ "
            "luat.md của sa-ban-lang-que và goc-nhin-cuoc-song-3d, chốt thang chấm 100đ + danh sách token cấm zoompan. Vẫn TẠM DỪNG tạo video."
        )
        specs = [{
            "dedup": f"nhamay:15p:{ma}:verify", "project": "research", "assigned_to": "verify",
            "kind": "nha_may_duyet_luat_link_nhanh", "auto_verify": False,
            "payload": {
                "che_do": "KHÔNG TẠO VIDEO — ĐỌC ĐÚNG NHÁNH QUA LINK RAW",
                "links_raw": {k: LINK_NHANH[k] for k in ("sa_ban_luat", "goc_nhin_luat", "giao_thuc")},
                "yeu_cau": "Đọc 2 file luat.md từ links_raw (lần trước bạn kiểm main nên chưa thấy), đối chiếu 5 điểm lint bạn vừa góp ý và chốt danh sách rule máy 0-token cần bổ sung.",
                "nop_ve": {"xac_nhan_doc_duoc_link": True, "rule_can_them": ["..."], "diem_chinh_luat": ["..."]},
            },
        }]
    elif vong == 1:
        ma = f"{ngay}:v2_chot_lich_gio_dang"
        chief = (
            "[NHỊP 15P · VÒNG 2/4] Đọc phan_tich_gio_dang.md (link raw nhánh feat/nha-may): ưu tiên GIỜ VÀNG NHIỀU VIEW "
            "(trưa 11:15-13:30 và tối 19:00-22:15, tránh đẩy bài chính vào 14:00-16:00, giữ đa slot cho kênh ngắn) để chốt lịch 14 kênh."
        )
        specs = [{
            "dedup": f"nhamay:15p:{ma}:research", "project": "research", "assigned_to": "research",
            "kind": "nha_may_chot_lich_14_kenh", "auto_verify": False,
            "payload": {
                "che_do": "KHÔNG TẠO VIDEO — CHỐT GIỜ ĐĂNG NHIỀU VIEW 14 KÊNH",
                "link_phan_tich": LINK_NHANH["phan_tich_gio_dang"],
                "yeu_cau": "Tối ưu cho LƯỢT XEM CAO NHẤT (dồn vào khung vàng trưa 11:15-13:30, tan tầm 17:30-18:50, tối vàng 19:00-22:15; giãn >=15-20p; tránh bỏ bài chính vào 14:00-16:00; giữ 2-4 slot cho kênh ngắn) + gợi ý dời khung cuối tuần T7-CN.",
                "nop_ve": {"bang_gio_chot": [{"channel_id": "...", "video": ["..."], "anh": ["..."], "cuoi_tuan": ["..."], "cum": "..."}]},
            },
        }]
    elif vong == 2:
        ma = f"{ngay}:v3_kho_content_k02_k09_k10"
        chief = (
            "[NHỊP 15P · VÒNG 3/4] Ưu tiên 3 kênh rỗng kho 03_CHUAN_BI_UP (KENH_002 Bật Phim Lên, KENH_009 Mindset Simp, KENH_010 Người Đưa Tin 24H) "
            "+ bù đề xuất content cho 2 kênh mới. CHỈ kiếm content & viết kịch bản, chưa tạo video."
        )
        specs = [{
            "dedup": f"nhamay:15p:{ma}:research", "project": "research", "assigned_to": "research",
            "kind": "nha_may_ke_hoach_bu_kho", "auto_verify": False,
            "payload": {
                "che_do": "KHÔNG TẠO VIDEO — BÙ CONTENT 3 KÊNH RỖNG KHO",
                "kenh_trong": ["KENH_002 Bật Phim Lên", "KENH_009 Mindset Simp", "KENH_010 Người Đưa Tin 24H"],
                "yeu_cau": "Đề xuất mỗi kênh 5 ý tưởng content + tiêu đề + hook 3s đầu để sẵn sàng nạp kho ngay khi BitBrowser/video hoạt động lại.",
                "nop_ve": {"k02_bat_phim": ["..."], "k09_mindset": ["..."], "k10_tin_tuc": ["..."]},
            },
        }]
    else:
        ma = f"{ngay}:v4_kiem_soat_99_failed"
        chief = (
            "[NHỊP 15P · VÒNG 4/4] Tổng kết lỗi 99_FAILED (đặc biệt KENH_007 15 file, KENH_002/005/010 mỗi kênh 4 file) "
            "và đề xuất checklist kiểm soát hàng ngày cùng giakhanh.xyz."
        )
        specs = [{
            "dedup": f"nhamay:15p:{ma}:verify", "project": "research", "assigned_to": "verify",
            "kind": "nha_may_tong_ket_kiem_soat", "auto_verify": False,
            "payload": {
                "che_do": "KHÔNG TẠO VIDEO — CHECKLIST KIỂM SOÁT HẰNG NGÀY",
                "link_giao_thuc": LINK_NHANH["giao_thuc"],
                "yeu_cau": "Chốt checklist 5 bước mỗi sáng kiểm tra 14 kênh trên giakhanh.xyz + ban_giam_doc.html để không bao giờ rỗng kho hoặc kẹt missing file.",
                "nop_ve": {"checklist_sang": ["..."], "nguong_bao_dong": "..."},
            },
        }]
    return ma, chief, specs


def nhip_15p(
    so: SoChung,
    that: bool,
    client=None,
    gui_tin=None,
    send_chief=None,
    bay_gio: dt.datetime | None = None,
) -> list[dict[str, str]]:
    """Chạy mỗi 15 phút: (1) thu bài Muse mới nộp về file .md + báo Telegram; (2) nếu vòng trước xong thì gửi vòng kế."""
    import html as html_mod

    bay_gio = bay_gio or dt.datetime.now()
    ngay = bay_gio.date().isoformat()
    f_task = so.thu_muc / FILE_TASK
    f_st = so.thu_muc / "trao_doi_muse_state.json"
    tasks = json.loads(f_task.read_text(encoding="utf-8")) if f_task.exists() else []
    st = json.loads(f_st.read_text(encoding="utf-8")) if f_st.exists() else {}
    da_thu = set(st.get("da_thu_ids") or [])
    vong_da_gui = list(st.get("vong_da_gui") or [])

    ket_qua: list[dict[str, str]] = []
    dang_cho = 0
    moi_nop: list[tuple[str, str, dict]] = []
    if tasks:
        trang = hub.xem_viec([t["id"] for t in tasks if t.get("id")], client=client)
        for tid, t in trang.items():
            stt_hub = t.get("status")
            if stt_hub in {"QUEUED", "RUNNING"}:
                dang_cho += 1
            kq = hub.ket_qua(t)
            if stt_hub == "SUBMITTED" and kq and tid not in da_thu:
                da_thu.add(tid)
                moi_nop.append((tid, str(t.get("assigned_to") or ""), kq))

    if moi_nop:
        out_md = so.thu_muc / "dashboard" / "trao_doi_muse_ket_qua.md"
        out_md.parent.mkdir(parents=True, exist_ok=True)
        dong_md = []
        dong_tg = [f"🤖 <b>Muse vừa trả lời {len(moi_nop)} đề bài</b> ({bay_gio:%H:%M})"]
        for tid, role, kq in moi_nop:
            tom = str(kq.get("summary") or json.dumps(kq, ensure_ascii=False))[:320]
            dong_md.append(f"\n## [{bay_gio:%Y-%m-%d %H:%M}] `{tid[:8]}` ({role} · `{kq.get('kind','')}`)\n{tom}\n")
            dong_tg.append(f"• <b>{html_mod.escape(role)}</b> (<code>{tid[:8]}</code>): {html_mod.escape(tom[:220])}")
        cu_md = out_md.read_text(encoding="utf-8") if out_md.exists() else "# Kết quả trao đổi với Muse\n"
        out_md.write_text(cu_md + "".join(dong_md), encoding="utf-8")
        if gui_tin is not None:
            gui_tin("\n".join(dong_tg))
        ket_qua.append({"doi_tuong": "thu_phan_hoi", "trang_thai": "ok", "chi_tiet": f"thu {len(moi_nop)} câu trả lời mới từ Muse"})

    hom_nay_da_gui = [v for v in vong_da_gui if v.startswith(ngay + ":")]
    if dang_cho > 0:
        ket_qua.append({"doi_tuong": "vong_ke", "trang_thai": "ok" if that else "thu", "chi_tiet": f"còn {dang_cho} task Muse đang xử lý, chờ xong mới gửi vòng tiếp"})
    elif len(hom_nay_da_gui) < 4:
        ma, chief_txt, specs = chu_de_vong_ke(ngay, len(hom_nay_da_gui))
        if not that:
            ket_qua.append({"doi_tuong": ma, "trang_thai": "thu", "chi_tiet": f"sẽ gửi Chief + {len(specs)} task ({specs[0]['kind']})"})
        else:
            if send_chief is None:
                import chief_llm_commander as clc  # noqa: WPS433

                send_chief = lambda txt: clc.send_chief_command(clc.get_invite_token(), txt, source="owner_cli")  # noqa: E731
            try:
                c_res = send_chief(chief_txt)
            except Exception as e:  # noqa: BLE001
                c_res = {"ok": False, "error": str(e)[:120]}
            moi = hub.gui_viec(specs, client=client)
            ids_cu = {t.get("id") for t in tasks}
            tasks += [t for t in moi if t.get("id") and t["id"] not in ids_cu]
            f_task.write_text(json.dumps(tasks, ensure_ascii=False, indent=2), encoding="utf-8")
            vong_da_gui.append(ma)
            ket_qua.append({"doi_tuong": ma, "trang_thai": "ok", "chi_tiet": f"đã gửi Chief ({c_res.get('command_id','ok')}) + {len(moi)} task"})
    else:
        ket_qua.append({"doi_tuong": "vong_ke", "trang_thai": "ok", "chi_tiet": "đã xong đủ 4 vòng trao đổi hôm nay"})

    st["da_thu_ids"] = sorted(da_thu)
    st["vong_da_gui"] = vong_da_gui[-20:]
    st["cap_nhat"] = bay_gio.isoformat(timespec="seconds")
    f_st.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
    return ket_qua


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gui", action="store_true")
    ap.add_argument("--gio-dang", action="store_true", help="gửi nhiệm vụ phân tích giờ đăng & kiểm soát 12 kênh")
    ap.add_argument("--giakhanh", action="store_true", help="gửi cải tiến wf nối giakhanh.xyz & chia cụm kiểm soát")
    ap.add_argument("--thu", action="store_true")
    ap.add_argument("--nhip-15p", action="store_true", help="thu phản hồi mới + gửi vòng kế nếu vòng trước xong")
    a = ap.parse_args()
    if a.nhip_15p:
        print(json.dumps(nhip_15p(khoi_tao(), that=True), ensure_ascii=False, indent=2))
    elif a.gui:
        print(json.dumps(gui(che_do_giodang=a.gio_dang, che_do_gk=a.giakhanh), ensure_ascii=False, indent=2))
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
