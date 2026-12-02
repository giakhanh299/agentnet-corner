"""Vòng tròn vai trò đầy đủ cho KENH_001 Tiền Và Đời (Stickman + Content) qua Muse 9a2a2ceecd (vai engineer).

Tương tự luồng bào & kiểm soát của KENH_004 (bao_content_co_nhan.py), gồm 2 chế độ rõ ràng:
  1. --thao-luan : Gửi Vòng 1 (đủ 4 vai trò: Research + Engineer Stickman + Director + QA) lên làn `engineer`
                   để chính Muse 9a2a2ceecd + Gemini Web phân tích & chốt phương án cải tiến (CHƯA sửa code vội).
  2. --chay      : Thu phản hồi thiết kế / các lô kịch bản Stickman JSON mới -> QC 0-token -> lưu về stickman-shorts/inbox_scripts/.

Chạy xem thử không gửi Hub:
  python nha_may/doi_agent/bao_content_tien_va_doi.py --xem
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html as html_mod
import json
import pathlib
import re
import sys
import unicodedata
from typing import Any, Callable

NM = pathlib.Path(__file__).resolve().parents[1]
REPO = NM.parent
sys.path[:0] = [str(NM), str(REPO / "studio" / "pipeline")]
import hub  # noqa: E402
from so_chung import SoChung, khoi_tao  # noqa: E402

INBOX_DEFAULT = REPO / "stickman-shorts" / "inbox_scripts"
SANDBOX_DEFAULT = REPO / "stickman-shorts" / "_sandbox_test"
STATE_FILE = "bao_content_tien_va_doi_state.json"
TASKS_FILE = "bao_content_tien_va_doi_tasks.json"

CHU_DE_TIEN_VA_DOI = [
    ("bay_luong_thang", "Bẫy lương tháng cố định, hết tiền trước ngày 20 và chi tiêu cảm xúc"),
    ("so_sanh_hai_nguoi", "Cùng mức thu nhập nhưng một người tích lũy được còn một người luôn nợ"),
    ("tai_san_tieu_san", "Nhầm lẫn giữa tài sản và tiêu sản vì sĩ diện bề ngoài"),
    ("quy_du_phong", "Bài học sống còn về quỹ dự phòng khẩn cấp khi thu nhập dừng đột ngột"),
    ("vay_muon_nguoi_quen", "Đòn đau cho người quen vay mượn hoặc hùn hạp không giấy tờ"),
    ("ky_nang_thu_nhap_phu", "Đầu tư vào kỹ năng sinh tiền thay vì chỉ cắt giảm ly cà phê"),
]

# Danh mục năng lực hiện có của stickman-shorts (để kiểm tra đầu ra không lặp cứng 1 khuôn)
CORE_ACTIONS = {
    "surprised_center", "walk_in_sad", "think_to_point", "side_by_side", "wave_payoff",
    "compare_two", "drop_coins", "rise_chart", "hold_bill", "build_jars",
}
CORE_PROPS = {
    "money_bag", "laptop", "clock_wall", "coin_stack",
    "empty_wallet", "bar_chart", "bill_shock", "three_jars", "house_goal", "phone_alert",
}


def _slug(text: str, max_len: int = 36) -> str:
    norm = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", norm).strip("_").lower()
    return (cleaned or "td_bai")[:max_len]


def _chuan_hoa(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "").strip().lower())


def _ngrams4(text: str) -> set[tuple[str, ...]]:
    ws = re.findall(r"[0-9a-zàáâãèéêìíòóôõùúăđĩũơưạ-ỹ]+", _chuan_hoa(text))
    if len(ws) < 4:
        return set()
    return {tuple(ws[i : i + 4]) for i in range(len(ws) - 3)}


def kiem_tra_kich_ban_stickman(item: dict[str, Any]) -> tuple[bool, str]:
    """QC 0-token cho kịch bản Stickman Tiền Và Đời (đủ 5 beat, hook tài chính, không lặp động tác)."""
    if not isinstance(item, dict):
        return False, "không phải dict"
    title = str(item.get("title") or "").strip()
    beats = item.get("beats")
    if not title or len(title.split()) > 14:
        return False, "thiếu title hoặc title quá dài (>14 từ)"
    if not isinstance(beats, list) or len(beats) != 5:
        return False, "cần đủ đúng 5 beat cho video ~50s"

    spoken_parts: list[str] = []
    actions_used: list[str] = []
    props_count = 0
    for idx, b in enumerate(beats, 1):
        if not isinstance(b, dict):
            return False, f"beat {idx} không phải dict"
        card = str(b.get("card_title") or "").strip()
        spoken = str(b.get("spoken") or "").strip()
        action = str(b.get("action") or "").strip()
        props = b.get("props") or []
        if not card or len(card.split()) > 8:
            return False, f"beat {idx} card_title rỗng hoặc >8 từ"
        if len(spoken.split()) < 14:
            return False, f"beat {idx} lời đọc quá ngắn (<14 từ)"
        if "..." in spoken:
            return False, f"beat {idx} bị cắt lửng '...'"
        if not action:
            return False, f"beat {idx} thiếu action Stickman"
        spoken_parts.append(spoken)
        actions_used.append(action)
        if isinstance(props, list) and props:
            props_count += len(props)

    full_text = " ".join(spoken_parts)
    words = full_text.split()
    if not (130 <= len(words) <= 235):
        return False, f"tổng số từ {len(words)} ngoài dải 130–235 (~45–55s)"
    if len(set(actions_used)) < 4:
        return False, f"action lặp quá nhiều ({len(set(actions_used))}/5 khác nhau)"
    if props_count < 2:
        return False, "thiếu đạo cụ trực quan (<2 props trên 5 beat)"

    # Chặn mở đầu sáo rỗng dạy đời; ưu tiên câu hỏi/nỗi đau tài chính đời thật ở beat 1
    first_spoken = spoken_parts[0]
    first_15 = " ".join(first_spoken.split()[:15])
    if ":" not in first_15 and "?" not in first_spoken[:90]:
        return False, "beat 1 thiếu hook nỗi đau/câu hỏi chốt giữ chân trong 3s đầu"
    return True, "đạt"


def _spec_vong_tron_thao_luan(ngay: str, role: str = "verify") -> dict[str, Any]:
    """Task Vòng 1 giao đủ 4 vai trò (Research + Engineer + Director + QA) trên làn riêng `verify` cho KENH_001 Tiền Và Đời."""
    return {
        "dedup": f"kenh001:vong_tron_vai_tro:{ngay}",
        "project": "research",
        "assigned_to": role,
        "kind": "kenh001_vong_tron_cai_tien_stickman",
        "auto_verify": False,
        "payload": {
            "che_do": "VÒNG TRÒN VAI TRÒ ĐẦY ĐỦ CHO KENH_001 TIỀN VÀ ĐỜI — CHỈ CHỐT PHƯƠNG ÁN, CHƯA SỬA CODE VỘI",
            "kenh": "KENH_001 Tiền Và Đời (stickman-shorts)",
            "muse_phu_trach": "Làn riêng verify (tách biệt hoàn toàn khỏi engineer KENH_004 và research)",
            "hien_trang_thuc_te": {
                "code_stickman": {
                    "thu_muc": "stickman-shorts/src/rig/",
                    "bieu_cam_hien_co_6": ["neutral", "happy", "sad", "surprised", "focused", "confused"],
                    "dao_cu_hien_co_4": ["money_bag", "laptop", "clock_wall", "coin_stack"],
                    "diem_nghen": "studio/build_stickman_queue.py đang gán CỨNG đúng 5 action + 4 prop giống hệt nhau cho cả 10 tập td01..td10.",
                },
                "kho_va_so_lieu": {
                    "kho_fb": {"02_cho_duyet": 5, "03_chuan_bi_up": 5, "daily_quota": 3, "schedule_slots": ["11:15"]},
                    "asset_id": "TRỐNG (cần bổ sung để lấy số liệu Meta API tương tự KENH_004)",
                    "muc_tieu": "Xây dựng vòng sản xuất tự động 100% tương tự KENH_004: code Stickman đa dạng + nội dung hook mạnh + bào kịch bản JSON qua Gemini Web + QC 0-token + caption/hashtag/giờ đăng chuẩn.",
                },
            },
            "nhiem_vu_4_vai_tro_trong_cung_1_vong": {
                "1_vai_research_phan_tich": "Chỉ ra điểm yếu khiến nội dung td01..td10 chưa bùng nổ view; đề xuất bộ hook 0-3s tài chính đời thường VN + đề xuất 3-5 khung giờ đăng + cấu trúc caption/hashtag chuẩn.",
                "2_vai_engineer_code_stickman": "Thiết kế danh sách nâng cấp code cho stickman-shorts/src/rig/ (poses, expressions, props tài chính mới, 2 stickman đối lập/so sánh, chuyển cảnh & camera linh hoạt theo ngữ cảnh thay vì hardcode 5 beat).",
                "3_vai_director_bien_kich": "Thiết kế công thức kịch bản 5 beat (~50s, 150-210 từ) + viết thử 2 kịch bản JSON mẫu có đủ card_title, spoken, action, props, expression, camera.",
                "4_vai_qa_kiem_dinh": "Đề xuất luật chấm QC 0-token để đảm bảo 100% tập Stickman sau này không bị lặp điệu bộ hay mở đầu dạy đời.",
                "5_gpt_phan_bien_va_test_an": (
                    "Trên cùng phiên Muse 9a2a2ceecd: để Gemini đề xuất/viết trước, sau đó đưa sang ChatGPT (GPT) "
                    "PHẢN BIỆN CHÉO bắt lỗi (hook yếu, lặp động tác, lỗi logic code rig/Manim, sai định mức thời lượng) "
                    "và dựng kịch bản test/kiểm chứng trong MÔI TRƯỜNG TEST ẨN (_sandbox_test/ hoặc thư mục tạm tách khỏi luồng chính). "
                    "Chỉ sau khi vượt qua phản biện của GPT mới bung kết quả sạch về Hub để Muse QA test tiếp."
                ),
            },
            "nop_ve": {
                "summary": "Chốt thiết kế Vòng tròn vai trò đầy đủ cho KENH_001 Tiền Và Đời (đã qua GPT phản biện)",
                "gpt_phan_bien": {
                    "lo_hong_phat_hien": ["..."],
                    "da_sua_sau_phan_bien": ["..."],
                    "ke_hoach_test_an": "Cách chạy kiểm thử ẩn trong _sandbox_test trước khi bung về Muse test thật",
                },
                "phan_tich_research": {"diem_yeu_hien_tai": ["..."], "hook_0_3s_moi": ["..."], "khung_gio_de_xuat": ["..."], "mau_caption_hashtag": "..."},
                "thiet_ke_code_stickman": {"poses_moi": ["..."], "expressions_moi": ["..."], "props_moi": ["..."], "scenes_va_2_nhan_vat": ["..."], "co_che_chon_action_dong": "..."},
                "cong_thuc_va_2_bai_mau": {
                    "cau_truc_5_beat": ["..."],
                    "scripts_mau": [
                        {
                            "title": "Tiêu đề ngắn <=10 từ",
                            "beats": [
                                {"id": "beat_1", "card_title": "HOOK 2-4 TỪ", "spoken": "...", "action": "compare_two", "props": ["empty_wallet"], "expression": "sad"}
                            ],
                        }
                    ],
                },
                "luat_qc_de_xuat": ["..."],
            },
        },
    }


def _spec_bao_batch_stickman(ngay: str, batch_idx: int, batch_size: int, role: str = "verify") -> dict[str, Any]:
    ma_cd, mo_ta_cd = CHU_DE_TIEN_VA_DOI[(batch_idx - 1) % len(CHU_DE_TIEN_VA_DOI)]
    return {
        "dedup": f"kenh001:bao_stickman:{ngay}:b{batch_idx:03d}:{ma_cd}",
        "project": "research",
        "assigned_to": role,
        "kind": "kenh001_bao_kich_ban_stickman",
        "auto_verify": False,
        "payload": {
            "che_do": "BÀO KỊCH BẢN STICKMAN JSON CHO KENH_001 TIỀN VÀ ĐỜI — KHÔNG SỬA CODE KHI CHƯA DUYỆT",
            "pham_vi_gpt_phan_bien": "CHỈ ÁP DỤNG CHO DỰ ÁN TIỀN VÀ ĐỜI (KENH_001) THÔI — giữ các kênh khác chạy thẳng bình thường.",
            "batch_so": batch_idx,
            "so_luong_can_viet": batch_size,
            "tru_cot_chu_de": mo_ta_cd,
            "quy_cach_bat_buoc": [
                f"Viết ĐỦ {batch_size} kịch bản Stickman JSON hoàn chỉnh, mỗi bài đủ 5 beat (~150-210 từ tổng cộng, đọc ~50s).",
                "Beat 1 PHẢI mở bằng hook nỗi đau hoặc câu hỏi sốc trong 3s đầu (có ':' hoặc '?'), tuyệt đối không mở kiểu dạy đời sáo rỗng.",
                "Mỗi bài dùng ít nhất 4 action khác nhau và >= 2 props minh họa sát nội dung từng beat (không lặp 1 khuôn cho mọi bài).",
                "Cho ChatGPT (GPT) phản biện chéo & kiểm tra trong môi trường test ẩn trước khi nộp về Hub/Muse test (chỉ áp dụng riêng Tiền Và Đời).",
            ],
            "nop_ve": {"gpt_phan_bien": {"loi_da_chan": ["..."], "test_an": "..."}, "scripts": [{"title": "...", "beats": [{"id": "beat_1", "card_title": "...", "spoken": "...", "action": "...", "props": ["..."]}]}]},
        },
    }


def _trich_danh_sach_bai(kq: Any) -> list[dict[str, Any]]:
    if isinstance(kq, list):
        return [x for x in kq if isinstance(x, dict)]
    if not isinstance(kq, dict):
        return []
    for k in ("scripts", "scripts_mau", "bai_viet", "items"):
        v = kq.get(k)
        if isinstance(v, list):
            return [x for x in v if isinstance(x, dict)]
    cong_thuc = kq.get("cong_thuc_va_2_bai_mau")
    if isinstance(cong_thuc, dict) and isinstance(cong_thuc.get("scripts_mau"), list):
        return [x for x in cong_thuc["scripts_mau"] if isinstance(x, dict)]
    return []


def _dem_kho(inbox_dir: pathlib.Path) -> tuple[int, set[str], list[set[tuple[str, ...]]]]:
    seen_titles: set[str] = set()
    seen_grams: list[set[tuple[str, ...]]] = []
    count = 0
    for folder in (inbox_dir, inbox_dir / "done"):
        if not folder.is_dir():
            continue
        for p in folder.glob("*.json"):
            try:
                data = json.loads(p.read_text(encoding="utf-8-sig"))
            except Exception:
                continue
            count += 1
            seen_titles.add(_chuan_hoa(data.get("title", "")))
            full_txt = " ".join(str(b.get("spoken") or "") for b in (data.get("beats") or []) if isinstance(b, dict))
            ng = _ngrams4(full_txt)
            if ng:
                seen_grams.append(ng)
    return count, seen_titles, seen_grams


def promote_sandbox(sandbox_dir: pathlib.Path = SANDBOX_DEFAULT, inbox_dir: pathlib.Path = INBOX_DEFAULT) -> dict[str, int]:
    """Đẩy các kịch bản JSON đã qua phản biện & QC từ thư mục test ẩn (_sandbox_test) ra inbox_scripts thật."""
    sandbox_dir.mkdir(parents=True, exist_ok=True)
    inbox_dir.mkdir(parents=True, exist_ok=True)
    promoted = 0
    rejected = 0
    for p in sorted(sandbox_dir.glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8-sig"))
        except Exception:
            rejected += 1
            continue
        ok, _ = kiem_tra_kich_ban_stickman(data)
        if not ok:
            rejected += 1
            continue
        dst = inbox_dir / p.name
        if not dst.exists():
            dst.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            promoted += 1
        done_sb = sandbox_dir / "promoted"
        done_sb.mkdir(parents=True, exist_ok=True)
        p.replace(done_sb / p.name)
    return {"promoted": promoted, "rejected": rejected}


def chay_nhip(
    so: SoChung,
    that: bool = False,
    *,
    che_do: str = "thao_luan",
    muc_tieu: int = 100,
    batch_size: int = 10,
    role: str = "verify",
    sandbox: bool = False,
    inbox_dir: pathlib.Path = INBOX_DEFAULT,
    sandbox_dir: pathlib.Path = SANDBOX_DEFAULT,
    client=None,
    gui_tin: Callable[[str], bool] | None = None,
    bay_gio: dt.datetime | None = None,
) -> dict[str, Any]:
    """Vòng trao đổi & thu kết quả cho KENH_001 Tiền Và Đời trên làn riêng `engineer` (9a2a2ceecd)."""
    bay_gio = bay_gio or dt.datetime.now()
    ngay = bay_gio.date().isoformat()
    target_dir = sandbox_dir if sandbox else inbox_dir
    target_dir.mkdir(parents=True, exist_ok=True)

    f_tasks = so.thu_muc / TASKS_FILE
    f_state = so.thu_muc / STATE_FILE
    tasks = json.loads(f_tasks.read_text(encoding="utf-8")) if f_tasks.is_file() else []
    state = json.loads(f_state.read_text(encoding="utf-8")) if f_state.is_file() else {}
    da_thu = set(state.get("da_thu_ids") or [])
    next_batch = int(state.get("next_batch", 1))

    da_co, seen_titles, seen_grams = _dem_kho(target_dir)
    moi_ghi = 0
    bi_loai = 0
    dang_cho = 0
    thao_luan_nop: list[str] = []

    if tasks:
        trang = hub.xem_viec([t["id"] for t in tasks if t.get("id")], client=client)
        for t in tasks:
            tid = t.get("id", "")
            info = trang.get(tid) or {}
            stt = info.get("status")
            if stt in {"QUEUED", "RUNNING"}:
                dang_cho += 1
                continue
            kq = hub.ket_qua(info)
            if stt == "SUBMITTED" and kq and tid not in da_thu:
                da_thu.add(tid)
                if info.get("kind") == "kenh001_vong_tron_cai_tien_stickman":
                    thao_luan_nop.append(tid[:8])
                    out_plan = so.thu_muc / "dashboard" / "kenh001_stickman_thiet_ke_muse.json"
                    out_plan.parent.mkdir(parents=True, exist_ok=True)
                    out_plan.write_text(json.dumps(kq, ensure_ascii=False, indent=2), encoding="utf-8")
                items = _trich_danh_sach_bai(kq)
                for idx, item in enumerate(items, 1):
                    ok, _why = kiem_tra_kich_ban_stickman(item)
                    if not ok:
                        bi_loai += 1
                        continue
                    title = str(item["title"]).strip()
                    full_txt = " ".join(str(b.get("spoken") or "") for b in item["beats"])
                    t_key = _chuan_hoa(title)
                    ng = _ngrams4(full_txt)
                    trung = any(
                        (len(ng & prev) / max(1, min(len(ng), len(prev)))) > 0.25
                        for prev in seen_grams
                    ) if ng else False
                    if t_key in seen_titles or trung:
                        bi_loai += 1
                        continue
                    seen_titles.add(t_key)
                    if ng:
                        seen_grams.append(ng)
                    h_key = hashlib.sha1(_chuan_hoa(full_txt)[:120].encode("utf-8")).hexdigest()[:6]
                    b_num = int(t.get("batch_so") or next_batch)
                    fname = f"td_stickman_b{b_num:03d}_{idx:02d}_{_slug(title)}_{h_key}.json"
                    payload_file = {
                        "slug": f"sm_b{b_num:03d}_{idx:02d}_{h_key}",
                        "title": title,
                        "template": "stickman",
                        "target_channel": "KENH_001",
                        "voice": "mms",
                        "duration_target_s": 50,
                        "beats": item["beats"],
                        "source": "muse_9a2a2ceecd_engineer",
                        "hub_task_id": tid,
                        "created_at": bay_gio.isoformat(timespec="seconds"),
                    }
                    (target_dir / fname).write_text(json.dumps(payload_file, ensure_ascii=False, indent=2), encoding="utf-8")
                    moi_ghi += 1
                    da_co += 1

    da_gui = 0
    if that:
        if che_do == "thao_luan":
            da_gui_thao_luan = any(str(t.get("dedup") or "").startswith(f"kenh001:vong_tron_vai_tro:{ngay}") for t in tasks)
            if not da_gui_thao_luan:
                sp = _spec_vong_tron_thao_luan(ngay, role=role)
                moi = hub.gui_viec([sp], client=client)
                for mt in moi:
                    if mt.get("id"):
                        tasks.append(mt)
                        da_gui += 1
                        dang_cho += 1
        elif che_do == "bao_bai" and da_co < muc_tieu and dang_cho == 0:
            sp = _spec_bao_batch_stickman(ngay, next_batch, batch_size, role=role)
            next_batch += 1
            moi = hub.gui_viec([sp], client=client)
            for mt in moi:
                if mt.get("id"):
                    mt["batch_so"] = sp["payload"]["batch_so"]
                    tasks.append(mt)
                    da_gui += 1
                    dang_cho += 1
        f_tasks.write_text(json.dumps(tasks, ensure_ascii=False, indent=2), encoding="utf-8")
        state.update({
            "da_thu_ids": sorted(da_thu),
            "next_batch": next_batch,
            "da_co": da_co,
            "muc_tieu": muc_tieu,
            "cap_nhat": bay_gio.isoformat(timespec="seconds"),
        })
        f_state.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    if gui_tin is not None and (thao_luan_nop or moi_ghi):
        gui_tin(
            f"💡 <b>KENH_001 Tiền Và Đời (Muse 9a2a2ceecd)</b>\n"
            f"• Phương án vòng tròn vai trò mới nộp: <b>{len(thao_luan_nop)}</b>\n"
            f"• Kịch bản Stickman sạch mới thu: <b>+{moi_ghi}</b> (tổng kho {da_co}/{muc_tieu})"
        )

    return {
        "kenh": "KENH_001",
        "role": role,
        "che_do": che_do,
        "kho_hien_tai": da_co,
        "muc_tieu": muc_tieu,
        "moi_ghi": moi_ghi,
        "bi_loai": bi_loai,
        "thao_luan_da_thu": thao_luan_nop,
        "dang_cho_hub": dang_cho,
        "vua_gui": da_gui,
    }


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--xem", action="store_true", help="chỉ xem tiến độ, không gửi Hub")
    ap.add_argument("--thao-luan", action="store_true", help="gửi Vòng 1 thiết kế đủ 4 vai trò lên làn engineer")
    ap.add_argument("--bao-bai", action="store_true", help="chạy bào kịch bản Stickman JSON sau khi đã duyệt thiết kế")
    ap.add_argument("--muc-tieu", type=int, default=100)
    ap.add_argument("--batch-size", type=int, default=10)
    ap.add_argument("--role", default="verify")
    ap.add_argument("--sandbox", action="store_true", help="thu kịch bản vào thư mục test ẩn (_sandbox_test) trước")
    ap.add_argument("--bung-sandbox", action="store_true", help="đẩy kịch bản đạt QC từ _sandbox_test sang inbox_scripts")
    a = ap.parse_args()
    if a.bung_sandbox:
        print(json.dumps(promote_sandbox(), ensure_ascii=False, indent=2))
        return
    that = (a.thao_luan or a.bao_bai) and not a.xem
    che_do = "bao_bai" if a.bao_bai else "thao_luan"
    print(json.dumps(
        chay_nhip(khoi_tao(), that=that, che_do=che_do, muc_tieu=a.muc_tieu, batch_size=a.batch_size, role=a.role, sandbox=a.sandbox),
        ensure_ascii=False,
        indent=2,
    ))


if __name__ == "__main__":
    main()
