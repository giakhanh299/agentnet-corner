"""Bào content liên tục với Muse (Hub :8110) cho Trí Tuệ Cổ Nhân -> dán thẳng vào inbox_scripts/.

  python nha_may/doi_agent/bao_content_co_nhan.py --xem         # xem tiến độ kho & hàng đợi
  python nha_may/doi_agent/bao_content_co_nhan.py --chay        # thu bài SUBMITTED + hỏi & đẩy batch mới (tối đa 500 bài)
  python nha_may/doi_agent/bao_content_co_nhan.py --muc-tieu 500 --song-song 10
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

INBOX_DEFAULT = pathlib.Path(r"D:\0.1_FACE_BOOK\Triet Ly Co Nhan\inbox_scripts")
STATE_FILE = "bao_content_co_nhan_state.json"
TASKS_FILE = "bao_content_co_nhan_tasks.json"

TU_CAM = (
    "vô vi", "vô chấp", "phàm phu", "ngạo khí", "khiêm cung",
    "quy chân", "phục phác", "đại trí nhược ngu", "tri hành hợp nhất",
    "bản lai thị đạo", "tâm vô sở trụ", "ý tại ngôn ngoại",
)

TEN_GIA_AI_RE = re.compile(
    r"\b(?:[Aa]nh|[Cc]hị|[Ôô]ng|[Bb]à|[Cc]ô|[Cc]hú)\s+[A-ZÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚĂĐĨŨƠƯẠ-Ỹ]"
    r"[a-zàáâãèéêìíòóôõùúăđĩũơưạ-ỹ]{1,12}\b"
)
CHOT_CO_NHAN_RE = re.compile(
    r"(?:người xưa\s+(?:có câu|từng dạy|từng nói|từng dặn|dặn rất thẳng)|cổ nhân\s+(?:có câu|từng dạy|dặn))\s*[:\-–]?\s*([^.?!]+)",
    re.IGNORECASE,
)
TU_HIEN_DAI_CAM_GAN_CO_NHAN = (
    "làm thuê", "làm chủ", "nhân viên", "sếp", "cửa hàng",
    "tài khoản", "điện thoại", "hợp đồng", "lương", "công ty",
)

CHU_DE_PILLARS = [
    ("tien_bac_si_dien", "Tiền bạc, bẫy sĩ diện hão và áp lực kiếm tiền của người đi làm"),
    ("ca_ne_long_tot", "Nỗi đau người hiền, cả nể, cho vay mượn và lòng tốt bị lợi dụng"),
    ("giu_kin_an_minh", "Sự thật về lộ bài, giữ kín kế hoạch và thuật im lặng đúng lúc"),
    ("nhin_nguoi_bien_co", "Nhìn thấu lòng người lúc sa cơ, lúc chia tiền và đụng chạm quyền lợi"),
    ("quan_tri_lam_thay", "Nỗi đau ôm việc làm thay người khác, dạy con và dẫn dắt đội nhóm"),
    ("nong_gian_khau_nghiep", "Một phút nóng giận mất khôn, họa từ miệng và giữ cái đầu lạnh"),
    ("chon_ban_moi_truong", "Sự thật về vòng bạn bè, người tiêu cực và chọn môi trường sống"),
    ("gia_dinh_ranh_gioi", "Ranh giới trong gia đình, vợ chồng, họ hàng và tiền bạc người thân"),
    ("lam_an_nguoi_quen", "Đòn đau tin nhầm người quen trong làm ăn, hùn hạp và thiếu giấy tờ"),
    ("tu_lap_ban_linh", "Đừng chờ đời công bằng, vượt so sánh và bản lĩnh tự đứng trên chân mình"),
]


def _slug(text: str, max_len: int = 36) -> str:
    norm = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", norm).strip("_").lower()
    return (cleaned or "bai")[:max_len]


def _chuan_hoa(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "").strip().lower())


def _ngrams4(text: str) -> set[tuple[str, ...]]:
    ws = re.findall(r"[0-9a-zàáâãèéêìíòóôõùúăđĩũơưạ-ỹ]+", _chuan_hoa(text))
    if len(ws) < 4:
        return set()
    return {tuple(ws[i : i + 4]) for i in range(len(ws) - 3)}


def kiem_tra_kich_ban(item: dict[str, Any]) -> tuple[bool, str]:
    """QC 0-token chuyên sâu cho từng kịch bản Trí Tuệ Cổ Nhân."""
    if not isinstance(item, dict):
        return False, "không phải dict"
    t1 = str(item.get("title_1") or "").strip()
    t2 = str(item.get("title_2") or "").strip()
    script = str(item.get("script") or item.get("noi_dung") or "").strip()
    if not t1 or not t2:
        return False, "thiếu title_1 hoặc title_2"
    if len(t1.split()) > 8 or len(t2.split()) > 8:
        return False, "tiêu đề quá dài (>8 từ/dòng)"
    if "..." in script:
        return False, "bị cắt lửng '...'"

    words = script.split()
    if not (190 <= len(words) <= 255):
        return False, f"độ dài {len(words)} từ ngoài khung chuẩn 190–255 từ (~48–54s)"

    low = script.lower()
    for tu in TU_CAM:
        if tu in low or tu in t1.lower() or tu in t2.lower():
            return False, f"dính từ Hán-Việt cấm '{tu}'"

    head_14 = " ".join(words[:14]).lower()
    if not any(m in head_14 for m in ("nỗi đau", "sự thật", "càng ", "đòn đau")) or ":" not in " ".join(words[:12]):
        return False, "mở đầu thiếu cụm hook nỗi đau/sự thật có dấu ':' trong 12 từ đầu"
    if any(b in head_14 for b in ("ở đời, điều khó nhất", "kẻ tầm thường", "muốn nhìn thấu")):
        return False, "mở đầu sáo / giọng dạy đời"

    pos_vs = low.find("vì sao vậy?")
    if pos_vs != -1:
        words_before_vs = len(low[:pos_vs].split())
        if words_before_vs < 24:
            return False, f"'Vì sao vậy?' nhảy quá sớm ({words_before_vs} từ < 24 từ mô tả nỗi đau)"

    m_ten = TEN_GIA_AI_RE.search(script)
    if m_ten:
        return False, f"văn mẫu AI đặt tên nhân vật giả ('{m_ten.group(0)}')"

    for m_co in CHOT_CO_NHAN_RE.finditer(script):
        cau_co = m_co.group(1).lower()
        for tu_hd in TU_HIEN_DAI_CAM_GAN_CO_NHAN:
            if tu_hd in cau_co:
                return False, f"bịa câu 'người xưa' có từ hiện đại ('{tu_hd}')"

    if not any(x in low for x in ("từng trải", "người xưa", "cổ nhân")):
        return False, "thiếu góc nhìn sâu từng trải / cổ nhân"
    if not any(x in low for x in ("công việc", "tiền bạc", "gia đình", "làm ăn", "chỗ làm")):
        return False, "thiếu liên hệ thực tế đời sống"

    return True, "ok"


def _trich_danh_sach_bai(kq: dict[str, Any]) -> list[dict[str, Any]]:
    for key in ("scripts", "videos", "items", "bai_viet", "danh_sach"):
        val = kq.get(key)
        if isinstance(val, list) and val:
            return [x for x in val if isinstance(x, dict)]
    # Ho tro form /portal/submit khi trinh duyet dan JSON Gemini vao o summary
    summary = str(kq.get("summary") or "").strip()
    if summary:
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", summary, flags=re.IGNORECASE | re.DOTALL).strip()
        for candidate in (cleaned, summary[summary.find("[") : summary.rfind("]") + 1] if "[" in summary and "]" in summary else ""):
            if not candidate:
                continue
            try:
                parsed = json.loads(candidate)
            except Exception:
                continue
            if isinstance(parsed, list):
                return [x for x in parsed if isinstance(x, dict)]
            if isinstance(parsed, dict):
                nested = _trich_danh_sach_bai(parsed)
                if nested:
                    return nested
    return []


def _dem_kho_hien_tai(inbox_dir: pathlib.Path) -> tuple[int, set[str], set[str], list[set[tuple[str, ...]]]]:
    seen_titles: set[str] = set()
    seen_hashes: set[str] = set()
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
            seen_titles.add(_chuan_hoa(f"{data.get('title_1', '')} {data.get('title_2', '')}"))
            sc = _chuan_hoa(data.get("script", ""))
            if sc:
                seen_hashes.add(hashlib.sha1(sc[:140].encode("utf-8")).hexdigest()[:16])
                ng = _ngrams4(sc)
                if ng:
                    seen_grams.append(ng)
    return count, seen_titles, seen_hashes, seen_grams


def _chief_prompt(ngay: str, da_co: int, muc_tieu: int) -> str:
    return (
        f"[BÀO CONTENT LIÊN TỤC · TRÍ TUỆ CỔ NHÂN (KENH_004) · MỤC TIÊU {muc_tieu} VIDEO] "
        f"Chào Muse Tổng & Muse đang trực (kho đã có {da_co}/{muc_tieu} kịch bản). "
        "Số liệu thật 14 ngày từ Meta Graph API cho thấy 2 video nhiều view nhất của kênh "
        "(4.105 views và 3.777 views) đều dài 50–51s (221–228 từ), mở ngay 0–1.2s đầu bằng "
        "'Có một sự thật hơi đau lòng:' hoặc 'Có một nỗi đau rất thật:', tiếp bằng cảnh thật -> 'Vì sao vậy?' "
        "-> 1 ẩn dụ đời thường -> 'Người từng trải hiểu rằng...' -> 'Trong công việc, tiền bạc, gia đình...' -> 'Người xưa có câu:'. "
        "Trong khi bài mở kiểu dạy đời ('Kẻ tầm thường...', 'Hàn Phi Tử viết...') rớt xuống 260–285 views. "
        "YÊU CẦU: (1) CHỈ VIẾT KỊCH BẢN CHỮ + TIÊU ĐỀ — TUYỆT ĐỐI KHÔNG tạo video, KHÔNG tạo ảnh, KHÔNG gọi director/artist/animator (máy PC tự render); "
        "(2) Trả lời góp ý thêm các hook 0–3s mạnh hơn nữa để kéo lên 10k+ views; "
        "(3) Điều phối Muse research viết liên tục các lô kịch bản hoàn chỉnh theo đúng công thức 50s này, "
        f"bào đều qua từng nhịp 15 phút cho tới khi đủ {muc_tieu} kịch bản sạch để máy PC tự dán về render 5 video/ngày."
    )


def _tao_spec_batch(ngay: str, batch_idx: int, batch_size: int, muc_tieu: int, role: str = "engineer") -> dict[str, Any]:
    ma_pillar, mo_ta_pillar = CHU_DE_PILLARS[(batch_idx - 1) % len(CHU_DE_PILLARS)]
    hoi_them = (
        "Hãy phân tích ngắn: dựa vào cặp mẫu thắng (4.105 & 3.777 views mở bằng 'Có một sự thật hơi đau lòng:' / "
        "'Có một nỗi đau rất thật:') vs mẫu thua (260–285 views mở dạy đời), đề xuất 5 biến thể hook 0–3s mạnh hơn nữa trong hook_gop_y."
        if batch_idx == 1
        else f"Giữ chuẩn hook Nỗi Đau / Sự Thật 0–3s, viết loạt mới không trùng các batch trước (trụ cột #{batch_idx}: {ma_pillar})."
    )
    return {
        "dedup": f"ttcn:bao_content:{ngay}:b{batch_idx:03d}:{ma_pillar}",
        "project": "research",
        "assigned_to": role,
        "kind": "ttcn_bao_content_hang_loat",
        "auto_verify": False,
        "payload": {
            "che_do": "CHỈ BÀO KỊCH BẢN (CHỮ) — KHÔNG TẠO VIDEO, KHÔNG TẠO ẢNH, MÁY PC TỰ RENDER",
            "kenh": "KENH_004 Trí Tuệ Cổ Nhân",
            "batch_so": batch_idx,
            "so_luong_can_viet": batch_size,
            "muc_tieu_tong": muc_tieu,
            "tru_cot_chu_de": mo_ta_pillar,
            "du_lieu_am_thanh_top_view": {
                "top_4105_views": "50.52s | 228 từ | 0:00 'Có một sự thật hơi đau lòng:' -> cảnh ôm hết việc -> trồng cây -> từng trải -> công việc/tiền bạc/gia đình -> chốt",
                "top_3777_views": "51.46s | 221 từ | 0:00 'Có một nỗi đau rất thật:' -> ôm tâm sự/tiền/quan hệ -> 'Vì sao vậy?' -> hạt giống -> từng trải -> chốt",
                "bai_thap_260_285": "Mở đầu dạy đời 'Kẻ tầm thường...', 'Hàn Phi Tử...' hoặc kể điển tích 15s đầu -> mất giữ chân",
            },
            "cau_hoi_cho_muse": hoi_them,
            "quy_cach_bat_buoc": [
                "CHỈ chuyển yêu cầu sang Gemini Web viết, KHÔNG tự viết, KHÔNG tạo video/ảnh.",
                f"Viết ĐỦ {batch_size} kịch bản hoàn chỉnh, mỗi bài dài 205–235 từ (đọc ~50s), KHÔNG tóm tắt hay để '...'.",
                "0–1.2s đầu PHẢI mở bằng cụm ngắn có dấu hai chấm đánh vào nỗi đau hoặc sự thật phũ phàng, rồi tả đủ cảnh thật (>=25 từ) mới đặt 'Vì sao vậy?'.",
                "Đủ 6 nhịp tự nhiên: Hook + cảnh thật -> 'Vì sao vậy?' -> 1 ẩn dụ ngắn -> 'Người từng trải hiểu rằng...' -> áp dụng công việc/tiền bạc/gia đình linh hoạt -> chốt thấm.",
                "CẤM đặt tên nhân vật giả kiểu AI ('Chị Mai', 'Anh Long', 'Anh Phúc'). Dùng ngôi 'bạn / nhiều người'.",
                "CẤM bịa câu 'Người xưa có câu...' gắn từ hiện đại (làm thuê, làm chủ, nhân viên, sếp, tài khoản). Không lặp ý giữa 20 bài.",
                "100% tiếng Việt đời thường. CẤM dùng từ Hán-Việt cổ (vô vi, vô chấp, phàm phu, ngạo khí, khiêm cung, quy chân, phục phác, đại trí nhược ngu, tri hành hợp nhất).",
                "Khi nộp qua form /portal: dán nguyên mảng JSON từ Gemini Web vào ô summary rồi bấm Nộp Kết Quả.",
            ],
            "nop_ve": {
                "hook_gop_y": ["5 biến thể hook 0-3s nếu có"],
                "scripts": [
                    {
                        "title_1": "3-5 từ hook nỗi đau/sự thật",
                        "title_2": "3-5 từ hệ quả/góc nhìn",
                        "topic": "Tóm tắt chủ đề 1 câu",
                        "hook_type": "noi_dau|su_that",
                        "script": "Lời đọc đầy đủ 205-235 từ đúng 6 nhịp...",
                    }
                ],
            },
        },
    }


def chay_nhip(
    so: SoChung,
    that: bool = True,
    *,
    muc_tieu: int = 500,
    batch_size: int = 20,
    song_song: int = 10,
    role: str = "engineer",
    inbox_dir: pathlib.Path = INBOX_DEFAULT,
    client=None,
    gui_tin: Callable[[str], bool] | None = None,
    send_chief: Callable[[str], dict] | None = None,
    bay_gio: dt.datetime | None = None,
) -> dict[str, Any]:
    """Mỗi nhịp 15p: thu các batch đã SUBMITTED -> QC 0-token -> ghi inbox_scripts/*.json -> giữ queue chạy tiếp tới 200 bài."""
    bay_gio = bay_gio or dt.datetime.now()
    ngay = bay_gio.date().isoformat()
    inbox_dir.mkdir(parents=True, exist_ok=True)

    f_tasks = so.thu_muc / TASKS_FILE
    f_state = so.thu_muc / STATE_FILE
    tasks = json.loads(f_tasks.read_text(encoding="utf-8")) if f_tasks.is_file() else []
    state = json.loads(f_state.read_text(encoding="utf-8")) if f_state.is_file() else {}
    da_thu = set(state.get("da_thu_ids") or [])
    next_batch = int(state.get("next_batch", 1))
    chief_sent = bool(state.get("chief_sent", False))

    da_co, seen_titles, seen_hashes, seen_grams = _dem_kho_hien_tai(inbox_dir)
    moi_ghi = 0
    bi_loai = 0
    dang_cho = 0
    hook_notes: list[str] = []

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
                gopy = kq.get("hook_gop_y") or kq.get("hooks") or kq.get("recommendations") or []
                if isinstance(gopy, list) and gopy:
                    hook_notes.append(f"[{tid[:8]}] " + " | ".join(str(x) for x in gopy[:5]))
                items = _trich_danh_sach_bai(kq)
                for idx, item in enumerate(items, 1):
                    ok, _ly_do = kiem_tra_kich_ban(item)
                    if not ok:
                        bi_loai += 1
                        continue
                    t1 = str(item["title_1"]).strip()
                    t2 = str(item["title_2"]).strip()
                    sc = str(item.get("script") or item.get("noi_dung") or "").strip()
                    t_key = _chuan_hoa(f"{t1} {t2}")
                    h_key = hashlib.sha1(_chuan_hoa(sc)[:140].encode("utf-8")).hexdigest()[:16]
                    ng = _ngrams4(sc)
                    trung_4gram = any(
                        (len(ng & prev) / max(1, min(len(ng), len(prev)))) > 0.25
                        for prev in seen_grams
                    ) if ng else False
                    if t_key in seen_titles or h_key in seen_hashes or trung_4gram:
                        bi_loai += 1
                        continue
                    seen_titles.add(t_key)
                    seen_hashes.add(h_key)
                    if ng:
                        seen_grams.append(ng)
                    b_num = int(t.get("batch_so") or next_batch)
                    fname = f"muse_b{b_num:03d}_{idx:02d}_{_slug(t1)}_{h_key[:6]}.json"
                    payload_file = {
                        "id": f"m{b_num:03d}_{idx:02d}_{h_key[:6]}",
                        "title_1": t1,
                        "title_2": t2,
                        "topic": str(item.get("topic") or f"{t1} — {t2}").strip(),
                        "category": "Trí Tuệ Cổ Nhân · Muse",
                        "hook_type": str(item.get("hook_type") or "noi_dau"),
                        "script": sc,
                        "source": "muse_hub_8110",
                        "hub_task_id": tid,
                        "created_at": bay_gio.isoformat(timespec="seconds"),
                    }
                    (inbox_dir / fname).write_text(json.dumps(payload_file, ensure_ascii=False, indent=2), encoding="utf-8")
                    moi_ghi += 1
                    da_co += 1

    if hook_notes or moi_ghi:
        out_md = so.thu_muc / "dashboard" / "trao_doi_muse_ket_qua.md"
        out_md.parent.mkdir(parents=True, exist_ok=True)
        cu_md = out_md.read_text(encoding="utf-8") if out_md.is_file() else "# Kết quả trao đổi với Muse\n"
        ghi_them = f"\n## [{bay_gio:%Y-%m-%d %H:%M}] Bào content Trí Tuệ Cổ Nhân (+{moi_ghi} bài, kho={da_co}/{muc_tieu})\n"
        if hook_notes:
            ghi_them += "\n".join(f"- Góp ý hook: {n}" for n in hook_notes) + "\n"
        out_md.write_text(cu_md + ghi_them, encoding="utf-8")
        if gui_tin is not None and (moi_ghi or hook_notes):
            gui_tin(
                f"🧠 <b>Muse vừa nộp +{moi_ghi} kịch bản Trí Tuệ Cổ Nhân</b> (loại {bi_loai} bài chưa đạt)\n"
                f"📦 Kho sẵn sàng: <b>{da_co}/{muc_tieu}</b> bài tại <code>inbox_scripts</code>"
            )

    con_thieu = max(0, muc_tieu - da_co)
    da_gui_moi = 0
    chief_res = None
    if that and con_thieu > 0 and dang_cho < song_song:
        can_them = min(song_song - dang_cho, (con_thieu + batch_size - 1) // batch_size)
        specs = []
        for _ in range(can_them):
            specs.append(_tao_spec_batch(ngay, next_batch, batch_size, muc_tieu, role=role))
            next_batch += 1
        if not chief_sent:
            if send_chief is None:
                import chief_llm_commander as clc  # noqa: WPS433

                send_chief = lambda txt: clc.send_chief_command(clc.get_invite_token(), txt, source="owner_cli")  # noqa: E731
            try:
                chief_res = send_chief(_chief_prompt(ngay, da_co, muc_tieu))
                chief_sent = True
            except Exception as e:  # noqa: BLE001
                chief_res = {"ok": False, "error": str(e)[:120]}
        if specs:
            moi_tasks = hub.gui_viec(specs, client=client)
            ids_cu = {x.get("id") for x in tasks}
            for sp, mt in zip(specs, moi_tasks):
                if mt.get("id") and mt["id"] not in ids_cu:
                    mt["batch_so"] = sp["payload"]["batch_so"]
                    tasks.append(mt)
                    da_gui_moi += 1
            f_tasks.write_text(json.dumps(tasks, ensure_ascii=False, indent=2), encoding="utf-8")

    if that:
        state.update({
            "da_thu_ids": sorted(da_thu),
            "next_batch": next_batch,
            "chief_sent": chief_sent,
            "da_co": da_co,
            "muc_tieu": muc_tieu,
            "cap_nhat": bay_gio.isoformat(timespec="seconds"),
        })
        f_state.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "kho_hien_tai": da_co,
        "muc_tieu": muc_tieu,
        "moi_ghi": moi_ghi,
        "bi_loai": bi_loai,
        "dang_cho_hub": dang_cho + da_gui_moi,
        "vua_gui_batch": da_gui_moi,
        "chief": chief_res,
    }


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--xem", action="store_true", help="chỉ xem tiến độ, không gửi Hub")
    ap.add_argument("--chay", action="store_true", help="thu bài đã xong + gửi thêm batch tới mục tiêu")
    ap.add_argument("--muc-tieu", type=int, default=500)
    ap.add_argument("--batch-size", type=int, default=20)
    ap.add_argument("--song-song", type=int, default=10)
    ap.add_argument("--role", default="engineer")
    a = ap.parse_args()
    kq = chay_nhip(
        khoi_tao(),
        that=a.chay and not a.xem,
        muc_tieu=a.muc_tieu,
        batch_size=a.batch_size,
        song_song=a.song_song,
        role=a.role,
    )
    print(json.dumps(kq, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
