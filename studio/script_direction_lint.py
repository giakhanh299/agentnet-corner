"""Kiểm tra tự động chuẩn Kịch bản & Chỉ đạo Diễn xuất v2 cho episode.json (Phim Ma / Kiếm Hiệp).

Chuẩn gốc: docs/roles/TIEU_CHUAN_KICH_BAN_VA_DIEN_XUAT.md
Công cụ chỉ bắt lỗi hình thức có thể đo được; chất lượng diễn vẫn do QA đọc và chấm.

Dùng:
    python studio/script_direction_lint.py path/to/episode.json [--json]
Mã thoát: 0 = đạt (điểm >= 80 và không lỗi nghiêm trọng), 1 = chưa đạt, 2 = lỗi đọc file.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

STANDARD_VERSION = "v3.0"
PASS_SCORE = 80
SERIES_PASS_SCORE = 85

ACTED_TYPES = {"doi_thoai", "hanh_dong"}
ALL_TYPES = ACTED_TYPES | {"dan_truyen"}
MIN_ACTED_RATIO = 0.60
MAX_NARRATION_RATIO = 0.30
SERIES_MIN_ACTED_RATIO = 0.75
SERIES_MAX_NARRATION_RATIO = 0.20
SERIES_MIN_SCENES = 12
SERIES_MAX_SCENES = 28
MAX_LINE_WORDS = 20
SHOT_KEYS = ("size", "angle", "subject", "purpose", "move")

# Chặn tuyệt đối tên & mô-típ rập khuôn từ lô Phim Ma Cổ Trang cũ
CLICHE_CAST_RE = re.compile(
    r"\b(?:ông\s+ba|a\s+sáng|cô\s+hạnh)\b",
    re.IGNORECASE,
)
CLICHE_PLOT_RE = re.compile(
    r"giữ\s+bí\s+mật\s+(?:này\s+)?(?:suốt\s+)?(?:15|mười\s+lăm)\s+năm|"
    r"người\s+kế\s+nghiệp\s+của|"
    r"ở\s+lại\s+giữ\s+[\w\s]{1,30}\s+suốt\s+đêm",
    re.IGNORECASE,
)
CHINESE_COSTUME_RE = re.compile(
    r"\b(?:ancient\s+chinese|chinese\s+dynasty|hanfu|wuxia|qing\s+dynasty|ming\s+dynasty|tang\s+dynasty|imperial\s+palace|martial\s+arts\s+jianghu)\b",
    re.IGNORECASE,
)

# Lời gián tiếp: "cậu nói cậu nghe…", "ông nói canh linh cữu…", "bà kể rằng…", "hắn bảo là…"
_PRONOUNS = r"(?:cậu|ông|bà|cô|anh|chị|em|hắn|nàng|chàng|lão|y|gã|thầy|người đó|họ|nó)"
REPORTED_SPEECH_RE = re.compile(
    rf"\b{_PRONOUNS}\s+(?:nói|bảo|kể|hỏi|đáp|dặn|kêu)\b(?![^\".“,;]{{0,24}}[:\"“])|\b(?:nói|bảo|kể|hỏi|đáp|dặn)\s+(?:rằng|là)\b",
    re.IGNORECASE,
)
# Đọc lại hồ sơ nhân vật: tuổi
AGE_DUMP_RE = re.compile(
    r"\b\d{1,3}\s*tuổi\b|\b(?:mười|hai mươi|ba mươi|bốn mươi|năm mươi|sáu mươi|bảy mươi|tám mươi|chín mươi)(?:\s+\w+)?\s+tuổi\b",
    re.IGNORECASE,
)
# Thoại thuyết minh / gọi tên cảm xúc
EXPOSITION_RE = re.compile(r"\bnhư\s+(?:cậu|anh|em|ông|bà|cô|ngươi|các hạ|huynh|muội)\s+(?:đã\s+)?biết\b|\bđể\s+(?:tôi|ta|con)\s+kể\b", re.IGNORECASE)
NAMED_EMOTION_RE = re.compile(r"\b(?:tôi|ta|con|em|tại hạ)\s+(?:đang\s+)?(?:rất\s+|thật\s+)?(?:sợ|buồn|giận|tức giận|đau khổ|vui)\s*(?:lắm|quá)?\s*[.!…]?$", re.IGNORECASE)
# Máy quay chung chung (chỉ lỗi khi đứng một mình, không có chủ thể/hành động)
GENERIC_CAMERA_RE = re.compile(
    r"\b(?:slow\s+(?:zoom(?:\s+in|\s+out)?|push[- ]in|pan|crane(?:\s+shot)?|tracking(?:\s+shot)?|dolly(?:\s+in)?)|camera\s+moves?\s+forward|cinematic\s+shot|zoom\s+chậm|máy\s+quay\s+tiến\s+vào)\b",
    re.IGNORECASE,
)
ACTION_HINT_RE = re.compile(
    r"\b(?:turns?|looks?|stares?|glances?|grips?|raises?|lowers?|steps?|walks?|runs?|reaches?|grabs?|pulls?|pushes?|taps?|knocks?|leans?|kneels?|swallows?|whispers?|shouts?|speaks?|says?|nods?|shakes?|trembles?|draws?|points?|opens?|closes?|lifts?|drops?|holds?|blinks?|flinches?|freezes?|backs?\s+away|steps?\s+back|recoils?|smiles?|frowns?|cries?|bows?)\b",
    re.IGNORECASE,
)

SEVERE = "severe"
MAJOR = "major"
MINOR = "minor"
PENALTY = {SEVERE: 10, MAJOR: 3, MINOR: 1}


def _words(text: str) -> int:
    return len([w for w in re.split(r"\s+", text.strip()) if w])


def _is_generic_motion(text: str) -> bool:
    t = (text or "").strip()
    if not t:
        return True
    if not GENERIC_CAMERA_RE.search(t):
        return False
    rest = GENERIC_CAMERA_RE.sub(" ", t)
    return not ACTION_HINT_RE.search(rest)


def _is_series_doi_thuc(spec: dict) -> bool:
    return (
        str(spec.get("channel") or "").strip() == "phim-tam-linh-doi-thuc"
        or str(spec.get("format") or "").strip() == "series_doi_thuc"
        or bool(spec.get("series_id"))
    )


def lint_series_bible(bible: dict) -> dict:
    """Kiểm định Hồ sơ Series (series_bible.json) tại Cổng Kiểm Duyệt Cốt Truyện."""
    issues: list[dict] = []

    def add(level: str, code: str, msg: str) -> None:
        issues.append({"level": level, "code": code, "msg": msg})

    for field in ("series_id", "title", "core_mystery", "human_motive", "setting_vn"):
        if not str(bible.get(field) or "").strip():
            add(SEVERE, f"BIBLE_{field.upper()}_MISSING", f"Thiếu trường bắt buộc '{field}' trong series_bible.json")

    raw_text = json.dumps(bible, ensure_ascii=False)
    if CLICHE_CAST_RE.search(raw_text):
        add(SEVERE, "CLICHE_RECYCLED_CAST", "Phát hiện tên nhân vật rập khuôn lô cũ (Ông Ba / A Sáng / Cô Hạnh)")
    if CLICHE_PLOT_RE.search(raw_text):
        add(SEVERE, "CLICHE_RECYCLED_PLOT", "Phát hiện mô-típ cốt truyện nhai lại lô cũ (giữ bí mật 15 năm / kế nghiệp)")
    if CHINESE_COSTUME_RE.search(raw_text):
        add(SEVERE, "CHINESE_COSTUME_LEAK", "Hồ sơ Series Đời Thực Việt Nam chứa từ khóa cổ trang Trung Quốc")

    cast = bible.get("cast") or []
    if len(cast) < 3:
        add(SEVERE, "CAST_TOO_SMALL", f"Series cần tối thiểu 3 nhân vật có xung đột rõ (hiện có {len(cast)})")
    names_seen: set[str] = set()
    for c in cast:
        cid = str(c.get("id") or "").strip()
        cname = str(c.get("name") or "").strip()
        if cname.lower() in names_seen:
            add(MAJOR, "DUPLICATE_CHAR_NAME", f"Trùng tên nhân vật '{cname}'")
        if cname:
            names_seen.add(cname.lower())
        for req in ("id", "name", "visual_anchor", "speech_style", "want", "secret", "voice_id"):
            if not str(c.get(req) or "").strip():
                add(MAJOR, "CAST_FIELD_MISSING", f"Nhân vật '{cid or cname}' thiếu '{req}'")

    eps = bible.get("episodes") or []
    if not (5 <= len(eps) <= 10):
        add(MAJOR, "SERIES_EP_COUNT", f"Series chuẩn dài 5–10 tập (hiện có {len(eps)})")
    for idx, ep in enumerate(eps, 1):
        is_finale = bool(ep.get("is_finale")) or idx == len(eps)
        for req in ("title", "hook", "dramatic_question", "conflict", "twist"):
            if not str(ep.get(req) or "").strip():
                add(MAJOR, "EP_OUTLINE_INCOMPLETE", f"Tập {idx} thiếu '{req}'")
        if not is_finale and not str(ep.get("cliffhanger") or "").strip():
            add(SEVERE, "EP_CLIFFHANGER_MISSING", f"Tập {idx} (không phải tập cuối) thiếu cliffhanger kéo sang tập sau")
        if is_finale and not str(ep.get("resolution") or "").strip():
            add(MAJOR, "FINALE_RESOLUTION_MISSING", f"Tập cuối ({idx}) thiếu resolution (nút mở nhân quả)")

    penalty = sum(PENALTY[i["level"]] for i in issues)
    score = max(0, 100 - min(penalty, 100))
    severe = [i for i in issues if i["level"] == SEVERE]
    return {
        "series_id": bible.get("series_id"),
        "episodes": len(eps),
        "story_approved": bool(bible.get("story_approved")),
        "score": score,
        "passed": score >= SERIES_PASS_SCORE and not severe,
        "severe_count": len(severe),
        "issues": issues,
    }


def lint_episode(spec: dict) -> dict:
    issues: list[dict] = []
    is_series = _is_series_doi_thuc(spec)
    min_acted = SERIES_MIN_ACTED_RATIO if is_series else MIN_ACTED_RATIO
    max_narr = SERIES_MAX_NARRATION_RATIO if is_series else MAX_NARRATION_RATIO
    pass_score = SERIES_PASS_SCORE if is_series else PASS_SCORE

    def add(level: str, code: str, msg: str, scene: int | None = None) -> None:
        issues.append({"level": level, "code": code, "scene": scene, "msg": msg})

    scenes = spec.get("scenes") or []
    chars = ((spec.get("character_bible") or {}).get("characters") or [])
    char_ids = {str(c.get("id")) for c in chars if c.get("id")}

    for c in chars:
        missing = [k for k in ("speech_style", "want", "secret") if not str(c.get(k) or "").strip()]
        if missing:
            add(MINOR, "BIBLE_V2_MISSING", f"Nhân vật '{c.get('id')}' thiếu {', '.join(missing)}")
        if is_series and not str(c.get("cast_ref") or "").strip():
            add(MAJOR, "CAST_REF_MISSING", f"Nhân vật '{c.get('id')}' thiếu cast_ref (ảnh khóa mặt 00_cast_sheets/)")
        if is_series and CLICHE_CAST_RE.search(str(c.get("name") or "")):
            add(SEVERE, "CLICHE_RECYCLED_CAST", f"Cấm dùng lại tên rập khuôn lô cũ: '{c.get('name')}'")

    n = len(scenes)
    if n == 0:
        add(SEVERE, "NO_SCENES", "episode.json không có cảnh nào")
    elif is_series and not (SERIES_MIN_SCENES <= n <= SERIES_MAX_SCENES):
        add(MAJOR, "SERIES_SCENE_COUNT", f"Tập Series Đời Thực cần {SERIES_MIN_SCENES}–{SERIES_MAX_SCENES} cảnh (hiện có {n})")

    # Kiểm tra thứ tự id cảnh tăng liên tục 1..N (không nhảy cóc, không trùng, không đảo ngược hồi)
    if n:
        raw_ids: list[int] = []
        raw_acts: list[int] = []
        for idx, sc in enumerate(scenes, 1):
            try:
                raw_ids.append(int(sc.get("id") or 0))
            except Exception:
                raw_ids.append(-1)
            raw_acts.append(int(sc.get("act") or 0))
        if raw_ids != list(range(1, n + 1)):
            add(SEVERE, "SCENE_ORDER_CORRUPT", f"Thứ tự id cảnh bị đảo/trùng/nhảy cóc (got={raw_ids[:15]}, phải là 1..{n})")
        non_zero_acts = [a for a in raw_acts if a > 0]
        if non_zero_acts and non_zero_acts != sorted(non_zero_acts):
            add(SEVERE, "ACT_ORDER_REGRESSION", f"Thứ tự hồi (act) bị nhảy lùi giữa tập: {non_zero_acts}")

    # Chống lặp vòng cảnh / lặp thoại (như lỗi nhai lại beat giữa các cảnh ở lô cũ)
    seen_beats: list[tuple[int, set[str], str]] = []
    for idx, sc in enumerate(scenes, 1):
        sid = int(sc.get("id") or idx)
        sig_text = " ".join([
            str(sc.get("beat") or ""),
            str(sc.get("action") or ""),
            str(sc.get("voiceover") or ""),
            " ".join(str(d.get("line") or "") for d in (sc.get("dialogue") or []) if isinstance(d, dict)),
        ]).strip().lower()
        tokens = set(re.findall(r"[a-zà-ỹ0-9]{2,}", sig_text))
        if len(tokens) >= 8:
            for prev_sid, prev_tokens, prev_txt in seen_beats:
                overlap = len(tokens & prev_tokens) / max(1, min(len(tokens), len(prev_tokens)))
                if overlap >= 0.72 and abs(len(sig_text) - len(prev_txt)) <= max(len(sig_text), len(prev_txt)) * 0.45:
                    add(SEVERE, "DUPLICATE_SCENE_BEAT", f"Cảnh {sid} bị lặp vòng nội dung/thoại giống cảnh {prev_sid} ({overlap:.0%} trùng) — phải đẩy cốt truyện tiến lên!", sid)
                    break
            seen_beats.append((sid, tokens, sig_text))

    if is_series:
        is_finale = bool(spec.get("is_finale"))
        if not is_finale and not str(spec.get("cliffhanger") or "").strip():
            add(SEVERE, "CLIFFHANGER_MISSING", "Tập Series (không phải tập cuối) bắt buộc có trường 'cliffhanger'")
        if is_finale and not str(spec.get("resolution") or "").strip():
            add(MAJOR, "FINALE_RESOLUTION_MISSING", "Tập cuối Series bắt buộc có trường 'resolution'")

    type_counts = {t: 0 for t in ALL_TYPES}
    untyped = 0
    reported_scenes: list[int] = []
    age_dump_scenes: list[int] = []
    confront_by_act: dict[int, int] = {}
    last_dlg_speaker: dict[int, str] = {}
    acts_seen: set[int] = set()
    is_native_voice_profile = str(spec.get("production_profile") or "").strip() == "thoai_truc_tiep_da_vai"

    for idx, sc in enumerate(scenes, 1):
        sid = int(sc.get("id") or idx)
        act = int(sc.get("act") or 0)
        acts_seen.add(act)
        stype = str(sc.get("scene_type") or "").strip()
        vo = str(sc.get("voiceover") or "")

        if stype not in ALL_TYPES:
            untyped += 1
            add(MAJOR, "SCENE_TYPE_MISSING", "Thiếu/không hợp lệ scene_type (doi_thoai|hanh_dong|dan_truyen)", sid)
        else:
            type_counts[stype] += 1

        if not str(sc.get("beat") or "").strip():
            add(MAJOR, "BEAT_MISSING", "Thiếu beat (trước → chuyện xảy ra → sau)", sid)

        if REPORTED_SPEECH_RE.search(vo):
            reported_scenes.append(sid)
            add(MAJOR, "REPORTED_SPEECH", "voiceover dùng lời gián tiếp — chuyển thành thoại trực tiếp", sid)
        if AGE_DUMP_RE.search(vo):
            age_dump_scenes.append(sid)
            add(MAJOR, "PROFILE_DUMP", "voiceover đọc lại tuổi/hồ sơ nhân vật — đã có trong character_bible và ảnh", sid)

        if is_series:
            all_scene_txt = " ".join([
                vo,
                str(sc.get("beat") or ""),
                " ".join(str(d.get("line") or "") for d in (sc.get("dialogue") or []) if isinstance(d, dict)),
            ])
            if CLICHE_CAST_RE.search(all_scene_txt):
                add(SEVERE, "CLICHE_RECYCLED_CAST", "Dính tên nhân vật rập khuôn lô cũ (Ông Ba / A Sáng / Cô Hạnh)", sid)
            if CLICHE_PLOT_RE.search(all_scene_txt):
                add(SEVERE, "CLICHE_RECYCLED_PLOT", "Dính mô-típ cốt truyện nhai lại lô cũ (15 năm / kế nghiệp / ở lại giữ)", sid)
            img_p = str(sc.get("image_prompt") or "")
            if CHINESE_COSTUME_RE.search(img_p):
                add(SEVERE, "CHINESE_COSTUME_LEAK", "image_prompt chứa bối cảnh/trang phục cổ trang Trung Quốc trong phim đời thực Việt Nam", sid)
            if idx == 1 and stype == "dan_truyen":
                add(MAJOR, "HOOK_TOO_SLOW", "Cảnh 1 (Hook 0–5s) phải là doi_thoai hoặc hanh_dong gây sốc, không mở bằng lời dẫn thụ động", sid)

        shot = sc.get("shot")
        if not isinstance(shot, dict):
            add(MAJOR, "SHOT_MISSING", "Thiếu shot {size, angle, subject, purpose, move}", sid)
        else:
            miss = [k for k in SHOT_KEYS if not str(shot.get(k) or "").strip()]
            if miss:
                add(MINOR, "SHOT_INCOMPLETE", f"shot thiếu {', '.join(miss)}", sid)
            mv = str(shot.get("move") or "")
            if mv and mv.strip().lower() != "static" and _is_generic_motion(mv) and not str(shot.get("purpose") or "").strip():
                add(MAJOR, "GENERIC_CAMERA", f"shot.move chung chung, không động cơ: '{mv[:60]}'", sid)

        motion = str(sc.get("motion") or "")
        if _is_generic_motion(motion):
            add(MAJOR, "GENERIC_MOTION", f"motion chỉ mô tả máy quay, thiếu diễn xuất nhân vật: '{motion[:70]}'", sid)

        if idx > 1:
            cont = sc.get("continuity")
            if not isinstance(cont, dict) or not str(cont.get("from_prev") or "").strip():
                add(MINOR, "CONTINUITY_MISSING", "Thiếu continuity.from_prev", sid)

        if stype in ACTED_TYPES:
            for key in ("blocking", "action"):
                if not str(sc.get(key) or "").strip():
                    add(MAJOR, f"{key.upper()}_MISSING", f"Cảnh {stype} thiếu {key}", sid)

        if stype == "doi_thoai":
            dlg = sc.get("dialogue")
            if not isinstance(dlg, list) or not dlg:
                add(SEVERE, "DIALOGUE_MISSING", "Cảnh doi_thoai không có dialogue", sid)
                dlg = []
            speakers = set()
            for li, d in enumerate(dlg, 1):
                if not isinstance(d, dict):
                    add(MAJOR, "DIALOGUE_FORMAT", f"Lượt thoại {li} sai định dạng", sid)
                    continue
                sp, to, line = str(d.get("speaker") or ""), str(d.get("to") or ""), str(d.get("line") or "")
                speakers.add(sp)
                if char_ids and sp not in char_ids:
                    add(MAJOR, "UNKNOWN_SPEAKER", f"Lượt {li}: speaker '{sp}' không có trong character_bible", sid)
                if not to:
                    add(MINOR, "NO_LISTENER", f"Lượt {li}: thiếu 'to' (nói với ai)", sid)
                if not str(d.get("intent") or "").strip():
                    add(MINOR, "NO_INTENT", f"Lượt {li}: thiếu intent (ý đồ câu thoại)", sid)
                wc = _words(line)
                if wc > MAX_LINE_WORDS:
                    add(MAJOR, "LINE_TOO_LONG", f"Lượt {li} dài {wc} chữ (> {MAX_LINE_WORDS}) — dễ thành thuyết minh", sid)
                if EXPOSITION_RE.search(line):
                    add(MAJOR, "EXPOSITION_LINE", f"Lượt {li} là thoại thuyết minh: '{line[:50]}'", sid)
                if NAMED_EMOTION_RE.search(line.strip()):
                    add(MINOR, "NAMED_EMOTION", f"Lượt {li} gọi tên cảm xúc thay vì thể hiện: '{line[:50]}'", sid)
                if AGE_DUMP_RE.search(line):
                    add(MAJOR, "PROFILE_DUMP_LINE", f"Lượt {li}: nhân vật tự đọc tuổi/hồ sơ", sid)
            rx = sc.get("reaction")
            if not (isinstance(rx, dict) and str(rx.get("what") or "").strip()) and not (isinstance(rx, str) and rx.strip()):
                add(MAJOR, "REACTION_MISSING", "Cảnh thoại thiếu reaction của người nghe", sid)
            clean_speakers = {s for s in speakers if s}
            if len(clean_speakers) >= 2:
                confront_by_act[act] = confront_by_act.get(act, 0) + 1
                if is_native_voice_profile:
                    add(MAJOR, "MULTI_SPEAKER_CLIP", "Mỗi clip thoại trực tiếp chỉ được 1 người nói (<=12 chữ) để giọng AI rõ", sid)
            elif len(clean_speakers) == 1:
                sp_only = next(iter(clean_speakers))
                prev_sp = last_dlg_speaker.get(act)
                if prev_sp and prev_sp != sp_only:
                    confront_by_act[act] = confront_by_act.get(act, 0) + 1
                last_dlg_speaker[act] = sp_only

    if n:
        acted_ratio = (type_counts["doi_thoai"] + type_counts["hanh_dong"]) / n
        narration_ratio = type_counts["dan_truyen"] / n
        if acted_ratio < min_acted:
            add(SEVERE, "ACTED_RATIO_LOW", f"Chỉ {acted_ratio:.0%} cảnh có diễn (cần ≥ {min_acted:.0%})")
        if narration_ratio > max_narr:
            add(SEVERE, "NARRATION_RATIO_HIGH", f"{narration_ratio:.0%} cảnh chỉ lời dẫn (tối đa {max_narr:.0%})")
        if is_series:
            total_confront = sum(confront_by_act.values())
            if total_confront < 2:
                add(SEVERE, "NO_CONFRONTATION", f"Tập Series cần ≥ 2 cảnh đối thoại va chạm giữa ≥ 2 nhân vật (hiện có {total_confront})")
        else:
            for act in sorted(a for a in acts_seen if a > 0):
                if confront_by_act.get(act, 0) == 0:
                    add(SEVERE, "NO_CONFRONTATION", f"Hồi {act} không có cảnh đối đầu ≥ 2 nhân vật thoại qua lại")
        if len(reported_scenes) >= 5:
            add(SEVERE, "REPORTED_SPEECH_WIDESPREAD", f"{len(reported_scenes)} cảnh dùng lời gián tiếp: {reported_scenes[:12]}")
        if len(age_dump_scenes) >= 5:
            add(SEVERE, "PROFILE_DUMP_WIDESPREAD", f"{len(age_dump_scenes)} cảnh đọc lại hồ sơ nhân vật: {age_dump_scenes[:12]}")
    else:
        acted_ratio = narration_ratio = 0.0

    penalty = sum(PENALTY[i["level"]] for i in issues)
    score = max(0, 100 - min(penalty, 100))
    severe = [i for i in issues if i["level"] == SEVERE]
    by_code: dict[str, int] = {}
    for i in issues:
        by_code[i["code"]] = by_code.get(i["code"], 0) + 1
    return {
        "standard": STANDARD_VERSION,
        "mode": "series_doi_thuc" if is_series else "legacy_v2",
        "slug": spec.get("slug"),
        "scenes": n,
        "scene_types": type_counts,
        "acted_ratio": round(acted_ratio, 3),
        "narration_ratio": round(narration_ratio, 3),
        "score": score,
        "passed": score >= pass_score and not severe,
        "severe_count": len(severe),
        "issue_counts": dict(sorted(by_code.items(), key=lambda kv: -kv[1])),
        "issues": issues,
    }


def _print_human(rep: dict) -> None:
    status = "ĐẠT" if rep["passed"] else "CHƯA ĐẠT"
    print(f"[{status}] {rep.get('slug')} — chuẩn {rep['standard']} — điểm {rep['score']}/100 — {rep['severe_count']} lỗi nghiêm trọng")
    print(f"  Cảnh: {rep['scenes']} | loại: {rep['scene_types']} | có diễn {rep['acted_ratio']:.0%} | lời dẫn {rep['narration_ratio']:.0%}")
    print(f"  Thống kê lỗi: {rep['issue_counts']}")
    for i in [x for x in rep["issues"] if x["level"] == SEVERE] + [x for x in rep["issues"] if x["level"] != SEVERE][:25]:
        where = f"cảnh {i['scene']}" if i["scene"] else "toàn tập"
        print(f"  - [{i['level']}] {i['code']} ({where}): {i['msg']}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("episode_json", type=Path)
    ap.add_argument("--json", action="store_true", help="In báo cáo JSON")
    args = ap.parse_args(argv)
    try:
        spec = json.loads(args.episode_json.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        print(f"Không đọc được {args.episode_json}: {e}", file=sys.stderr)
        return 2
    rep = lint_episode(spec)
    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        _print_human(rep)
    return 0 if rep["passed"] else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
