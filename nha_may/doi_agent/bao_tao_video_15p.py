"""Mở lại tạo video với Muse cho các kênh đang thiếu kho (TRỪ phim-ma-dan-gian) và báo cáo mỗi 15 phút.

  python nha_may/doi_agent/bao_tao_video_15p.py --xem     # xem danh sách kênh thiếu cần tạo video (không gửi)
  python nha_may/doi_agent/bao_tao_video_15p.py --chay    # giao Chief/Hub cho kênh thiếu + báo Telegram
"""
from __future__ import annotations

import argparse
import datetime as dt
import html as html_mod
import json
import pathlib
import sys
from typing import Any, Callable

NM = pathlib.Path(__file__).resolve().parents[1]
REPO = NM.parent
sys.path[:0] = [str(NM), str(NM / "theo_doi"), str(REPO / "studio" / "pipeline")]
import hub  # noqa: E402
import kiem_soat_kenh as ks  # noqa: E402
from so_chung import SoChung, khoi_tao, tab_kenh  # noqa: E402

LOAI_TRU_MAC_DINH = ("phim-ma-dan-gian",)
STATE_FILE = "bao_tao_video_15p_state.json"
TASKS_FILE = "bao_tao_video_15p_tasks.json"


def kenh_can_tao_video(
    so: SoChung,
    *,
    loai_tru: tuple[str, ...] = LOAI_TRU_MAC_DINH,
    bao_cao_12_kenh: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Liệt kê chính xác các kênh xưởng + kênh FB đang thiếu kho (< sàn), trừ phim-ma-dan-gian."""
    loai_set = set(loai_tru)
    xuong_thieu = []
    for row in so.doc("BAN_GIAM_DOC"):
        slug = str(row.get("slug") or "").strip()
        if row.get("tang") != "xuong" or not slug or slug in loai_set:
            continue
        tab = str(row.get("tab") or tab_kenh(slug))
        bai_san = [
            r for r in so.doc(tab)
            if r.get("loai") == "bai" and r.get("trang_thai") in {"cho_duyet", "da_duyet"}
        ]
        can_toi_thieu = 28
        thieu = max(0, can_toi_thieu - len(bai_san))
        if thieu > 0 or row.get("trang_thai") == "dang_chay":
            xuong_thieu.append({
                "slug": slug,
                "ten": row.get("ten_kenh") or slug,
                "kho_hien_tai": len(bai_san),
                "muc_san": can_toi_thieu,
                "con_thieu": thieu,
            })

    if bao_cao_12_kenh is None:
        try:
            bao_cao_12_kenh = ks.quet_hien_trang()
        except Exception:
            bao_cao_12_kenh = {"kenh": []}

    fb_thieu = []
    for k in bao_cao_12_kenh.get("kenh") or []:
        cid = str(k.get("channel_id") or "")
        # KENH_004 (Trí Tuệ Cổ Nhân) do PC tự render bằng TĨNH ĐAO + OmniVoice
        if cid == "KENH_004":
            continue
        cho_up = int(k.get("cho_up") or 0)
        if cho_up < 7:
            fb_thieu.append({
                "channel_id": cid,
                "ten": k.get("ten") or cid,
                "active": bool(k.get("active")),
                "cho_up_03": cho_up,
                "cho_duyet_02": int(k.get("cho_duyet") or 0),
                "thieu_so_voi_7": max(0, 7 - cho_up),
            })

    return {
        "loai_tru": sorted(loai_set),
        "xuong_can_tao_video": xuong_thieu,
        "fb_can_bu_kho": fb_thieu,
    }


def _tao_chief_lenh(ngay: str, ds: dict[str, Any]) -> str:
    xuong_txt = ", ".join(f"{x['slug']} (còn {x['kho_hien_tai']}/{x['muc_san']})" for x in ds["xuong_can_tao_video"])
    fb_txt = ", ".join(f"{x['channel_id']} {x['ten']} (03={x['cho_up_03']})" for x in ds["fb_can_bu_kho"])
    return (
        f"[TẠO VIDEO QUA GEMINI + HẬU KỲ XÓA LOGO · {ngay} · TRỪ PHIM MA DÂN GIAN] "
        "Chủ dự án chỉ thị: mở luồng tạo video qua Gemini (Gemini Web / Veo) cho các kênh đang thiếu kho, báo cáo mỗi 15 phút: "
        f"(1) Kênh Xưởng ưu tiên tạo video: {xuong_txt}; "
        f"(2) Kênh FB đang rỗng/thiếu kho (<7 bài): {fb_txt}. "
        "LUẬT CỨNG: TUYỆT ĐỐI KHÔNG tạo video cho kênh phim-ma-dan-gian (Phim Ma Dân Gian). "
        "Luồng chuẩn: Gemini Web/Veo xuất clip thô (.mp4) -> nộp VPS /media-upload (02_muse_clips/ hoặc raw_gemini_videos/) -> "
        "PC hậu kỳ (xoa_logo_gemini.py + postprod_muse_videos.py) tự xóa logo góc Gemini rồi ghép xuất kênh. "
        "Đồng thời giữ nguyên làn engineer (9a2a2ceecd) chỉ bào kịch bản Gemini Web cho KENH_004 Trí Tuệ Cổ Nhân (PC tự render). "
        "Giữ chuẩn QC >= 80đ, 0% zoompan giả, không nhồi negative_prompt vào prompt dương."
    )


def _tao_spec_giao_viec(ngay: str, dot: int, ds: dict[str, Any]) -> dict[str, Any]:
    return {
        "dedup": f"nhamay:tao_video_thieu:{ngay}:w{dot:02d}",
        "project": "research",
        "assigned_to": "research",
        "kind": "nha_may_dieu_phoi_tao_video_thieu",
        "auto_verify": False,
        "payload": {
            "che_do": "TẠO VIDEO QUA GEMINI + HẬU KỲ XÓA LOGO — TRỪ PHIM MA DÂN GIAN",
            "loai_tru_tuyet_doi": ds["loai_tru"],
            "kenh_xuong_can_tao_video": ds["xuong_can_tao_video"],
            "kenh_fb_thieu_kho": ds["fb_can_bu_kho"],
            "hau_ky_xoa_logo": {
                "cong_cu_pc": "studio/pipeline/xoa_logo_gemini.py",
                "thu_muc_raw": r"E:\MUSE_MEDIA_STUDIO\raw_gemini_videos",
                "thu_muc_sach": r"E:\MUSE_MEDIA_STUDIO\clean_gemini_videos",
                "tu_dong_trong_postprod": True,
            },
            "yeu_cau": [
                "Tạo video clip bằng Gemini (Gemini Web / Veo) ưu tiên cho sa-ban-lang-que và goc-nhin-cuoc-song-3d (mới có 4/28 bài), cùng bù kho cho KENH_002, KENH_009, KENH_010.",
                "Nộp clip .mp4 thô qua /media-upload về đúng thư mục 02_muse_clips/ của tập (PC hậu kỳ sẽ tự xóa logo góc Gemini/Veo trước khi ghép).",
                "KHÔNG giao việc hay tạo video cho phim-ma-dan-gian.",
                "Báo rõ các tập đang dựng/đã xong để antigravity gom báo cáo chủ mỗi 15 phút.",
            ],
            "nop_ve": {
                "summary": "Tóm tắt tiến độ tạo video các kênh thiếu (trừ phim-ma-dan-gian)",
                "tap_dang_tao": [{"slug": "...", "ma_tap": "...", "trang_thai": "..."}],
            },
        },
    }


def chay_nhip(
    so: SoChung,
    that: bool = True,
    *,
    loai_tru: tuple[str, ...] = LOAI_TRU_MAC_DINH,
    bao_cao_12_kenh: dict[str, Any] | None = None,
    client=None,
    gui_tin: Callable[[str], bool] | None = None,
    send_chief: Callable[[str], dict] | None = None,
    bay_gio: dt.datetime | None = None,
) -> dict[str, Any]:
    """Chạy mỗi 15 phút: kiểm kê kênh thiếu (trừ phim ma), giữ giao tiếp Chief/Hub và gửi báo cáo Telegram."""
    bay_gio = bay_gio or dt.datetime.now()
    ngay = bay_gio.date().isoformat()
    ds = kenh_can_tao_video(so, loai_tru=loai_tru, bao_cao_12_kenh=bao_cao_12_kenh)

    f_tasks = so.thu_muc / TASKS_FILE
    f_state = so.thu_muc / STATE_FILE
    tasks = json.loads(f_tasks.read_text(encoding="utf-8")) if f_tasks.is_file() else []
    state = json.loads(f_state.read_text(encoding="utf-8")) if f_state.is_file() else {}
    da_thu = set(state.get("da_thu_ids") or [])
    chief_ngay = str(state.get("chief_ngay") or "")

    dang_cho = 0
    moi_nop: list[str] = []
    if tasks:
        trang = hub.xem_viec([t["id"] for t in tasks if t.get("id")], client=client)
        for t in tasks:
            tid = t.get("id", "")
            info = trang.get(tid) or {}
            stt = info.get("status")
            if stt in {"QUEUED", "RUNNING"}:
                dang_cho += 1
            kq = hub.ket_qua(info)
            if stt == "SUBMITTED" and kq and tid not in da_thu:
                da_thu.add(tid)
                moi_nop.append(f"`{tid[:8]}`: {str(kq.get('summary') or '')[:200]}")

    if moi_nop:
        out_md = so.thu_muc / "dashboard" / "trao_doi_muse_ket_qua.md"
        out_md.parent.mkdir(parents=True, exist_ok=True)
        cu_md = out_md.read_text(encoding="utf-8") if out_md.is_file() else "# Kết quả trao đổi với Muse\n"
        out_md.write_text(
            cu_md + f"\n## [{bay_gio:%Y-%m-%d %H:%M}] Tạo video kênh thiếu (trừ phim ma)\n" + "\n".join(f"- {x}" for x in moi_nop) + "\n",
            encoding="utf-8",
        )

    chief_res = None
    vua_gui = False
    if that and (ds["xuong_can_tao_video"] or ds["fb_can_bu_kho"]):
        if chief_ngay != ngay:
            if send_chief is None:
                import chief_llm_commander as clc  # noqa: WPS433

                send_chief = lambda txt: clc.send_chief_command(clc.get_invite_token(), txt, source="owner_cli")  # noqa: E731
            try:
                chief_res = send_chief(_tao_chief_lenh(ngay, ds))
                chief_ngay = ngay
            except Exception as e:  # noqa: BLE001
                chief_res = {"ok": False, "error": str(e)[:120]}

        if dang_cho == 0:
            dot = len([t for t in tasks if str(t.get("dedup") or "").startswith(f"nhamay:tao_video_thieu:{ngay}:")]) + 1
            spec = _tao_spec_giao_viec(ngay, dot, ds)
            moi = hub.gui_viec([spec], client=client)
            ids_cu = {x.get("id") for x in tasks}
            for mt in moi:
                if mt.get("id") and mt["id"] not in ids_cu:
                    tasks.append(mt)
                    vua_gui = True
                    dang_cho += 1
            f_tasks.write_text(json.dumps(tasks, ensure_ascii=False, indent=2), encoding="utf-8")

    # Báo cáo 15 phút/lần lên Telegram
    if gui_tin is not None:
        xuong_lines = [
            f"• <b>{html_mod.escape(x['ten'])}</b>: kho {x['kho_hien_tai']}/{x['muc_san']} (thiếu {x['con_thieu']})"
            for x in ds["xuong_can_tao_video"]
        ]
        fb_rong = [f"{x['channel_id']} ({x['cho_up_03']})" for x in ds["fb_can_bu_kho"] if x["cho_up_03"] < 7]
        tin = (
            f"⏱ <b>Báo cáo 15p tạo video kênh thiếu</b> ({bay_gio:%H:%M})\n"
            f"🚫 Đã trừ: <code>{', '.join(ds['loai_tru'])}</code>\n"
            + ("\n".join(xuong_lines) + "\n" if xuong_lines else "")
            + (f"📦 Kho FB &lt;7 bài: {', '.join(fb_rong)}\n" if fb_rong else "")
            + f"🤖 Hub điều phối: đang chờ/chạy <b>{dang_cho}</b> lượt"
            + (f" | vừa nộp {len(moi_nop)} báo cáo mới" if moi_nop else "")
            + ("" if that else "\n<i>(Chế độ chạy thử — chưa đẩy lệnh thật)</i>")
        )
        gui_tin(tin)

    if that:
        state.update({
            "da_thu_ids": sorted(da_thu),
            "chief_ngay": chief_ngay,
            "cap_nhat": bay_gio.isoformat(timespec="seconds"),
        })
        f_state.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "loai_tru": ds["loai_tru"],
        "xuong_can_tao_video": len(ds["xuong_can_tao_video"]),
        "fb_can_bu_kho": len(ds["fb_can_bu_kho"]),
        "dang_cho_hub": dang_cho,
        "moi_nop": len(moi_nop),
        "vua_gui_task": vua_gui,
        "chief": chief_res,
    }


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--xem", action="store_true")
    ap.add_argument("--chay", action="store_true")
    a = ap.parse_args()
    if a.xem and not a.chay:
        print(json.dumps(kenh_can_tao_video(khoi_tao()), ensure_ascii=False, indent=2))
        return
    print(json.dumps(chay_nhip(khoi_tao(), that=a.chay), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
