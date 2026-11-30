"""Xào nấu ghép tập phim từ clip Muse gửi về + giọng + nhạc + SFX + phụ đề.

Đầu vào: file episode JSON (mỗi kênh tự viết trong channels/<kênh>/), ví dụ:
{
  "title": "Ma Da Kéo Giò", "seed": 1, "voice": "phonui", "aigc_label": true,
  "music": {"generator": "horror", "gain_db": 0},
  "scenes": [
    {"id": 1, "duration_s": 15, "clip": "scene_01.mp4",          # file trong --clips-dir, URL share, hoặc ảnh .png/.jpg
     "voiceover": "Đêm đó, nước sông Hậu rút cạn…", "vo_at": 0.8, "ghost": false,
     "sfx": [{"tag": "rain", "at": 0, "dur": 15, "gain_db": -24}, "tiếng ếch kêu xa"]}
  ]
}
Xử lý:
 1. Lấy clip từng cảnh (tải link share nếu cần) → cắt/lặp đúng thời lượng → 1080x1920 30fps, BỎ TIẾNG GỐC.
    Ảnh tĩnh → Ken Burns (zoompan) để không đứng hình.
 2. Ghép các cảnh theo thứ tự id.
 3. Giọng (mặc định Góc Nhỏ Phố Núi) đọc lời từng cảnh; câu "ghost": true → giọng ma.
 4. Nhạc nền tự sáng tác (studio/horror_music.py, seed theo tập), tự nhỏ lại khi có lời.
 5. SFX lấy từ assets/sfx/manifest.json (Muse tìm về), thiếu thì dùng kho SFX có sẵn của stickman-shorts.
 6. Phụ đề .ass + nhãn AIGC, chuẩn âm -15 LUFS, xuất H.264 (GPU NVENC nếu có).

python studio/assemble_episode.py --spec channels/phim-ma-dan-gian/ep01_ma_da/episode.json \
       --clips-dir D:/clips/ep01 --out D:/render/ep01.mp4
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
import curiosity_music  # noqa: E402
import horror_music  # noqa: E402
import production_profiles  # noqa: E402
import thumbnail as thumb_mod  # noqa: E402
import voice as voice_mod  # noqa: E402
import wuxia_music  # noqa: E402

W, H, FPS = 1080, 1920, 30
SFX_LIB = REPO / "assets" / "sfx"
FALLBACK_SFX_DIR = REPO / "stickman-shorts" / "src" / "assets" / "audio" / "sfx"
FONT_DIR = REPO / "stickman-shorts" / "src" / "assets" / "fonts"
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp"}
VIDEO_EXT = {".mp4", ".mov", ".webm", ".mkv", ".m4v"}

KEYWORD_CATEGORY = [
    (("buoc", "chay", "footstep"), "footsteps"),
    (("mua", "rain", "giot nuoc", "sam"), "rain"),
    (("la ", "la roi", "xao xac", "gio", "luy tre", "leaves", "wind"), "leaves_wind"),
    (("tre keo", "keo ket", "cua go", "vong", "van go", "creak"), "wood_creak"),
    (("nuoc", "song", "cheo", "tom", "bong bong", "water"), "water"),
    (("ech", "de ", "ve sau", "cu keu", "cho", "qua", "ga gay", "con trung"), "night_creatures"),
    (("den dau", "lua", "diem", "nen", "fire"), "fire_lamp"),
    (("thi tham", "cuoi", "tho", "nuc no", "whisper"), "human_eerie"),
    (("drone", "impact", "riser", "whoosh", "trong com", "dan bau", "dan nhi", "stinger", "im lang"), "horror_stinger"),
    (("chuong", "mo ", "chieng", "cong", "go cua", "lon"), "folk_oneshot"),
]
FALLBACK_BY_CATEGORY = {
    "footsteps": "footsteps.ogg",
    "night_creatures": "crickets.ogg",
    "horror_stinger": "suspense_drone.ogg",
    "folk_oneshot": "door_knock.ogg",
    "leaves_wind": "whoosh.ogg",
    "wood_creak": "door_knock.ogg",
}


def fold(text: str) -> str:
    s = unicodedata.normalize("NFKD", (text or "").replace("đ", "d").replace("Đ", "D"))
    return " " + "".join(c for c in s if not unicodedata.combining(c)).lower() + " "


def run(cmd: list[str], cwd: Path | None = None) -> None:
    proc = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    if proc.returncode:
        raise RuntimeError(f"Lệnh lỗi: {' '.join(cmd[:6])}…\n{proc.stderr[-1500:]}")


def has_nvenc() -> bool:
    out = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True)
    return "h264_nvenc" in out.stdout


# ---------- SFX ----------

def category_for(text: str) -> str | None:
    f = fold(text)
    for keys, cat in KEYWORD_CATEGORY:
        if any(k in f for k in keys):
            return cat
    return None


SFX_SYNONYMS = {
    "thi tham": ("whisper", "whispering"),
    "cuoi": ("laugh",),
    "khoc": ("cry", "crying", "weep"),
    "tho": ("breath", "breathing"),
    "bong bong": ("bubble", "bubbles"),
    "song": ("river", "water", "splash", "wave"),
    "cheo": ("oar", "paddle", "rowing"),
    "tom": ("splash", "rock"),
    "cua": ("door", "creak"),
    "vong": ("bed", "creak"),
    "van": ("wood", "creak"),
    "cau": ("wood", "creak"),
    "buoc": ("footstep", "footsteps", "leaves"),
    "la": ("leaves", "rustling", "twig"),
    "gio": ("wind", "leaves"),
    "mua": ("rain", "forest", "light"),
    "sam": ("thunder", "storm"),
    "drone": ("drone",),
    "riser": ("sweep", "terror", "trailer"),
    "impact": ("impact", "hit", "drum"),
    "tim": ("heartbeat", "drum"),
}


SFX_BLACKLIST_RE = re.compile(r"(?:clown|laugh|comedy|cartoon|boing|squeak|applause|cheer|horn|duck)", re.IGNORECASE)


def resolve_sfx(item, manifest: dict) -> Path | None:
    """item: dict {"tag": "rain"} hoặc chuỗi mô tả tiếng Việt. Trả về file âm thanh tốt nhất."""
    tag = item.get("tag") if isinstance(item, dict) else None
    desc = item.get("desc", "") if isinstance(item, dict) else str(item)
    cat = tag if tag else category_for(desc)
    if not cat:
        return None
    fdesc = fold(desc)
    words = set(re.findall(r"[a-z0-9]+", fdesc))
    for vi_key, en_words in SFX_SYNONYMS.items():
        if vi_key in fdesc:
            words.update(en_words)
    best, best_key = None, (-1.0, -1.0)
    for entry in manifest.get("sounds", {}).values():
        if entry.get("category") != cat:
            continue
        fname = str(entry.get("file") or "")
        if SFX_BLACKLIST_RE.search(fname) or SFX_BLACKLIST_RE.search(str(entry.get("name") or "")):
            continue
        p = SFX_LIB / fname
        if not p.is_file():
            continue
        tag_words = set(re.findall(r"[a-z0-9]+", fold(" ".join(entry.get("tags", [])) + " " + entry.get("name", "") + " " + entry["file"])))
        key = (len(words & tag_words), float(entry.get("score") or 0))
        if key > best_key:
            best, best_key = p, key
    if best:
        return best
    fb = FALLBACK_BY_CATEGORY.get(cat)
    return FALLBACK_SFX_DIR / fb if fb and (FALLBACK_SFX_DIR / fb).is_file() else None


def load_sfx_manifest() -> dict:
    mf = SFX_LIB / "manifest.json"
    return json.loads(mf.read_text(encoding="utf-8")) if mf.is_file() else {"sounds": {}}


# ---------- Clip ----------

def fetch_clip(ref: str, clips_dir: Path | None, work: Path, scene_id: int) -> Path | None:
    if not ref:
        if clips_dir:
            for p in sorted(clips_dir.glob(f"scene_{scene_id:02d}.*")):
                return p
        return None
    parts = urlsplit(ref)
    if parts.scheme in ("http", "https"):
        from urllib.request import Request, urlopen
        ext = Path(parts.path).suffix.lower() or ".mp4"
        dst = work / "downloads" / f"scene_{scene_id:02d}{ext}"
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.is_file():
            with urlopen(Request(ref, headers={"User-Agent": "AgentNet-Assembler/1.0"}), timeout=120) as r:
                dst.write_bytes(r.read())
        return dst
    p = Path(ref)
    if not p.is_absolute() and clips_dir:
        p = clips_dir / ref
    return p if p.is_file() else None


def _pick_motion(motion_text: str, idx: int) -> str:
    m = fold(motion_text)
    if any(k in m for k in ("zoom ra", "lui may", "pull out", "mo rong")):
        return "zoom_out"
    if any(k in m for k in ("nghieng xuong", "tilt down", "tu mat", "xuong doi tay")):
        return "tilt_down"
    if any(k in m for k in ("sang trai", "pan left", "troi ngang")):
        return "pan_left"
    if any(k in m for k in ("sang phai", "pan right", "lia ngang")):
        return "pan_right"
    if any(k in m for k in ("day cham", "zoom vao", "push in", "can canh")):
        return "zoom_in"
    return ("zoom_in", "tilt_down", "zoom_out", "pan_right", "pan_left")[idx % 5]


def _probe_duration(src: Path) -> float | None:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
        capture_output=True, text=True,
    )
    try:
        return float((res.stdout or "").strip())
    except ValueError:
        return None


def render_scene(src: Path | None, dur: float, dst: Path, motion: str = "", idx: int = 0, exact_native: bool = False) -> str:
    vf_fit = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},format=yuv420p"
    common = ["-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(dst)]
    if src is None:
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=0x05070a:s={W}x{H}:r={FPS}:d={dur}"] + common)
        return "THIẾU_CLIP→nền đen"
    ext = src.suffix.lower()
    if ext in IMAGE_EXT:
        frames = max(1, int(round(dur * FPS)))
        mode = _pick_motion(motion, idx)
        sw, sh = int(W * 1.18), int(H * 1.18)
        t = f"(on/{frames})"
        if mode == "zoom_out":
            zp = f"zoompan=z='1.12-0.10*{t}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS}"
        elif mode == "pan_left":
            zp = f"zoompan=z='1.10':x='(iw-iw/zoom)*(1-{t})':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS}"
        elif mode == "pan_right":
            zp = f"zoompan=z='1.10':x='(iw/zoom)*(0)+((iw-iw/zoom)*{t})':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS}"
        elif mode == "tilt_down":
            zp = f"zoompan=z='1.10':x='iw/2-(iw/zoom/2)':y='(ih-ih/zoom)*{t}':d={frames}:s={W}x{H}:fps={FPS}"
        else:
            zp = f"zoompan=z='1.00+0.10*{t}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS}"
        vf = (f"scale={sw}:{sh}:force_original_aspect_ratio=increase,crop={sw}:{sh},"
              f"{zp},vignette=PI/6,format=yuv420p")
        run(["ffmpeg", "-y", "-loop", "1", "-i", str(src), "-t", f"{dur}", "-vf", vf] + common)
        return f"ẢNH→{mode}"
    src_dur = _probe_duration(src) or 0.0
    if exact_native or (src_dur > 0 and dur <= src_dur + 0.08):
        run(["ffmpeg", "-y", "-i", str(src), "-t", f"{dur}", "-vf", vf_fit] + common)
        return "CLIP (tiếng gốc chuẩn)" if exact_native else "CLIP (đã tắt tiếng gốc)"
    if dur > 5.3:
        # Seamless cinematic slow-motion + ping-pong (no jump-cut when scene dialogue is 8-14s!)
        pf = (
            f"[0:v]setpts=1.25*PTS,{vf_fit},split[vfwd][vtmp];"
            f"[vtmp]reverse[vrev];"
            f"[vfwd][vrev]concat=n=2:v=1:a=0[vpong]"
        )
        run(["ffmpeg", "-y", "-stream_loop", "-1", "-i", str(src), "-filter_complex", pf, "-map", "[vpong]", "-t", f"{dur}"] + common)
        return "CLIP (ping-pong mượt, đã tắt tiếng gốc)"
    run(["ffmpeg", "-y", "-stream_loop", "-1", "-i", str(src), "-t", f"{dur}", "-vf", vf_fit] + common)
    return "CLIP (đã tắt tiếng gốc)"


# ---------- Phụ đề ----------

def wrap_caption(text: str, width: int = 26) -> str:
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    return r"\N".join(lines[:3])


def ass_time(t: float) -> str:
    h, rem = divmod(max(0.0, t), 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def split_caption_chunks(text: str, start: float, end: float, max_words: int = 12) -> list[tuple[float, float, str]]:
    """Tách câu dài theo dấu ngắt câu (, ; : . ! ? …) và gộp cụm quá ngắn để không bao giờ treo 1-2 chữ lẻ."""
    clean = re.sub(r"\s+", " ", (text or "").strip())
    words = clean.split()
    if len(words) <= max_words:
        return [(start, end, clean)]
    clauses = [p.strip() for p in re.split(r"(?<=[,;:—.!?…])\s+", clean) if p.strip()]
    chunks: list[str] = []
    cur = ""
    for cl in clauses:
        cand = f"{cur} {cl}".strip() if cur else cl
        if len(cand.split()) <= max_words:
            cur = cand
        else:
            if cur:
                chunks.append(cur)
                cur = ""
            cw = cl.split()
            if len(cw) <= max_words:
                cur = cl
            else:
                # Chia đều hai nửa cân đối thay vì để mẩu cuối chỉ còn 1-2 từ
                n_parts = (len(cw) + max_words - 1) // max_words
                step = (len(cw) + n_parts - 1) // n_parts
                for i in range(0, len(cw), step):
                    chunks.append(" ".join(cw[i:i + step]))
    if cur:
        if chunks and len(cur.split()) <= 3 and len(chunks[-1].split()) + len(cur.split()) <= max_words + 2:
            chunks[-1] = f"{chunks[-1]} {cur}"
        else:
            chunks.append(cur)
    total_w = max(1, sum(len(c.split()) for c in chunks))
    dur = max(0.2, end - start)
    t_cur = start
    out = []
    for c in chunks:
        seg = dur * (len(c.split()) / total_w)
        out.append((t_cur, t_cur + seg, c))
        t_cur += seg
    return out


def write_ass(cues: list[tuple[float, float, str]], path: Path) -> None:
    head = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
        "MarginL, MarginR, MarginV, Encoding\n"
        "Style: Default,Be Vietnam Pro,62,&H00F2F2F2,&H000000FF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,4,2,2,70,70,360,1\n"
        "Style: Ghost,Be Vietnam Pro,62,&H00B8E0FF,&H000000FF,&H00200000,&H64000000,-1,1,0,0,100,100,1,0,1,4,2,2,70,70,360,1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    rows = []
    for start, end, text, *style in cues:
        st = style[0] if style else "Default"
        for cs, ce, ct in split_caption_chunks(text, start, end):
            rows.append(f"Dialogue: 0,{ass_time(cs)},{ass_time(ce)},{st},,0,0,0,,{wrap_caption(ct)}")
    path.write_text(head + "\n".join(rows) + "\n", encoding="utf-8")


# ---------- Ghép ----------

def _resolve_scene_voice(
    sc: dict,
    spec: dict,
    voice_override: str | None,
    profile: dict | None = None,
) -> str:
    if voice_override:
        return voice_override

    prof = profile or production_profiles.get_profile(spec=spec)
    cid = str(spec.get("target_channel") or "").upper().strip()
    series_low = str(spec.get("series") or "").lower()
    raw_mus_v = spec.get("music")
    mus_gen = str(raw_mus_v.get("generator", "") if isinstance(raw_mus_v, dict) else (raw_mus_v or "")).lower()
    is_wuxia = mus_gen == "wuxia" or "kiếm hiệp" in series_low or "cổ trang" in series_low
    is_horror = spec.get("color_grade") == "folk_horror" or "phim ma" in series_low

    # Cấu hình 1 (`ke_chuyen` — mặc định): dùng DUY NHẤT 1 giọng kể chuyện `phonui` (Góc Nhỏ Phố Núi)
    # cho toàn bộ nhánh truyện (Phim Ma & Kiếm Hiệp), không chia đa giọng nhân vật.
    if prof.get("voice_mode") == "single_narrator":
        if cid == "KENH_001":
            return "tienvadoi"
        if cid == "KENH_008":
            return "taplamcontent"
        return str(prof.get("story_narrator_voice") or "phonui")

    # Cấu hình 2 (`thoai_truc_tiep_da_vai`): lời dẫn cảnh hành động dùng đúng 1 giọng narrator nhất quán
    # để không lẫn với giọng nhân vật trong dialogue[].
    if prof.get("id") == "thoai_truc_tiep_da_vai":
        return str(prof.get("story_narrator_voice") or "tienvadoi")

    # Cấu hình 2 (`phim_da_vai` — nhánh làm phim thật sự có phân tích cảnh / khẩu hình miệng / phân vai):
    sv = str(sc.get("voice") or "").strip().lower()
    if sv and prof.get("allow_scene_voice_override", True):
        return sv
    gender = str(sc.get("gender") or sc.get("speaker_gender") or "").strip().lower()

    if prof.get("allow_gender_casting", True):
        if gender in ("female", "nu", "nữ"):
            return "kiemhiep_nu"
        if gender in ("male", "nam"):
            return "chautinhtri" if is_wuxia else "kiemhiep_nam"

        if is_wuxia:
            vo_low = (sc.get("voiceover") or "").lower()
            pr_low = (sc.get("image_prompt") or "").lower()
            fem_markers = ("cô nương", "nữ hiệp", "thiếu nữ", "sư muội", "nàng ", "cô gái")
            fem_img = ("swordswoman", "young woman", "female warrior", "maiden", "girl in hanfu")
            if any(m in vo_low for m in fem_markers) or any(m in pr_low for m in fem_img):
                return "kiemhiep_nu"
            return "chautinhtri"

    if is_horror:
        return "phonui"
    if cid == "KENH_001":
        return "tienvadoi"
    if cid == "KENH_008":
        return "taplamcontent"
    raw_v = str(spec.get("voice") or "").strip().lower()
    if raw_v in ("", "maianh") and cid == "KENH_008":
        return "taplamcontent"
    return raw_v or "phonui"


def _extract_native_clip_audio(src: Path | None, dst_wav: Path, min_mean_db: float = -45.0) -> float | None:
    """Ưu tiên trích âm thanh/thoại AI gốc từ clip .mp4 nếu có track audio rõ (mean_volume > min_mean_db)."""
    if src is None or not src.is_file() or src.suffix.lower() in IMAGE_EXT:
        return None
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(src)],
        capture_output=True, text=True,
    )
    if "audio" not in (probe.stdout or "").lower():
        return None
    vol = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(src), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    m = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", vol.stderr or "")
    if not m or float(m.group(1)) <= min_mean_db:
        return None
    dst_wav.parent.mkdir(parents=True, exist_ok=True)
    tmp_raw = dst_wav.with_name(dst_wav.stem + "_raw.wav")
    run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(src),
        "-vn", "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le", str(tmp_raw),
    ])
    d = voice_mod.duration(tmp_raw)
    if d < 0.4:
        tmp_raw.unlink(missing_ok=True)
        return None
    fo = max(0.0, d - 0.05)
    run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(tmp_raw),
        "-af", f"afade=t=in:d=0.04,afade=t=out:st={fo:.2f}:d=0.05",
        "-ar", "48000", "-c:a", "pcm_s16le", str(dst_wav),
    ])
    tmp_raw.unlink(missing_ok=True)
    return d


def _resolve_character_voice(speaker_id: str, spec: dict, prof: dict) -> str:
    sp_key = speaker_id.strip().lower()
    voice_cast = {str(k).strip().lower(): str(v).strip().lower() for k, v in (prof.get("voice_cast") or {}).items()}
    remap = {str(k).strip().lower(): str(v).strip().lower() for k, v in (prof.get("legacy_voice_remap") or {}).items()}
    banned = {str(x).strip().lower() for x in (prof.get("banned_voices") or [])}
    narrator_fallback = str(voice_cast.get("narrator") or prof.get("story_narrator_voice") or "phonui").strip().lower()

    if sp_key in voice_cast and voice_cast[sp_key] in voice_mod.VOICES:
        return voice_cast[sp_key]

    bible_chars = (spec.get("character_bible") or {}).get("characters") or []
    for c in bible_chars:
        if str(c.get("id") or "").strip().lower() == sp_key:
            vid = str(c.get("voice_id") or c.get("voice") or "").strip().lower()
            age = int(c.get("age") or 0) if str(c.get("age") or "").isdigit() else 0
            if vid in remap:
                vid = remap[vid]
            if age >= 55 and vid in ("kiemhiep_nam", "nam_nghiemtuc", "nam_lichsu", "nam_cuonhut"):
                return "nam_lon_tuoi" if "nam_lon_tuoi" not in banned else narrator_fallback
            if vid in voice_mod.VOICES and vid not in banned:
                return vid
            g = str(c.get("gender") or "").strip().lower()
            if g in ("female", "nu", "nữ"):
                return "nu_diudang" if "kiemhiep_nu" in banned else "kiemhiep_nu"
            if g in ("male", "nam"):
                return narrator_fallback if "kiemhiep_nam" in banned else "kiemhiep_nam"
    return narrator_fallback


def _concat_dialogue_wavs(wav_paths: list[Path], out_wav: Path, pause_s: float = 0.26) -> Path:
    if len(wav_paths) == 1:
        shutil.copy2(wav_paths[0], out_wav)
        return out_wav
    inputs: list[str] = []
    chains: list[str] = []
    concat_refs: list[str] = []
    idx = 0
    for li, wp in enumerate(wav_paths):
        inputs += ["-i", str(wp)]
        chains.append(f"[{idx}:a]aformat=sample_rates=48000:channel_layouts=mono[d{li}]")
        concat_refs.append(f"[d{li}]")
        idx += 1
        if li < len(wav_paths) - 1:
            chains.append(f"anullsrc=r=48000:cl=mono:d={pause_s:.2f}[p{li}]")
            concat_refs.append(f"[p{li}]")
    chains.append(f"{''.join(concat_refs)}concat=n={len(concat_refs)}:v=0:a=1[dout]")
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"] + inputs +
        ["-filter_complex", ";".join(chains), "-map", "[dout]", "-ar", "48000", "-c:a", "pcm_s16le", str(out_wav)])
    return out_wav


def assemble(
    spec: dict,
    clips_dir: Path | None,
    out: Path,
    work: Path,
    voice_override: str | None = None,
    profile_name: str | None = None,
) -> dict:
    work.mkdir(parents=True, exist_ok=True)
    raw_scenes = spec.get("scenes") or []
    for idx_s, s in enumerate(raw_scenes, 1):
        s["id"] = int(s.get("id") or idx_s)
    scenes = sorted(raw_scenes, key=lambda s: int(s["id"]))
    expected_ids = list(range(1, len(scenes) + 1))
    actual_ids = [int(s["id"]) for s in scenes]
    if actual_ids != expected_ids:
        raise ValueError(f"Thứ tự id cảnh bị lệch/trùng: got={actual_ids}, expected={expected_ids}")
    prof = production_profiles.get_profile(explicit=profile_name, spec=spec)
    report = {
        "title": spec.get("title"),
        "production_profile": prof["id"],
        "production_profile_label": prof["label"],
        "scene_order_verified": actual_ids,
        "scenes": [],
        "warnings": [],
    }

    # 1. Giọng (Cấu hình 1: 1 giọng kể; Cấu hình 2 thoai_truc_tiep_da_vai: ưu tiên tiếng gốc clip hoặc đa vai theo dialogue[])
    cover_intro_s = float(spec.get("cover_intro_s", prof.get("cover_intro_s", 0.85)))
    burn_subtitles = bool(spec.get("burn_subtitles", prof.get("burn_subtitles", True)))
    prefer_native = bool(prof.get("prefer_native_clip_audio", False))
    multi_dialogue = bool(prof.get("multi_dialogue_tts", False))
    allow_action_narration = bool(prof.get("allow_action_narration", True))
    allow_bgm = bool(prof.get("allow_bgm", True))
    allow_horror_music = bool(prof.get("allow_horror_music", True))
    allow_sfx = bool(prof.get("allow_sfx", True))
    tight_pacing = bool(spec.get("tight_pacing", True))
    cid = str(spec.get("target_channel") or "").upper().strip()

    vo_by_idx: dict[int, tuple[Path, float, float, str]] = {}
    native_clip_durs: dict[int, float] = {}
    voices_used: list[str] = []
    allow_ghost_fx = bool(prof.get("allow_ghost_fx", False))

    # 1a. Giữ giọng & âm thanh hiện trường gốc từ clip AI (Cấu hình 2)
    native_handled: set[int] = set()
    if prefer_native:
        for i, sc in enumerate(scenes):
            src = fetch_clip(sc.get("clip", ""), clips_dir, work, sc["id"])
            nat_wav = work / "voice" / f"native_{sc['id']:02d}.wav"
            min_db = -44.0 if sc.get("scene_type") == "doi_thoai" else -55.0
            nat_dur = _extract_native_clip_audio(src, nat_wav, min_mean_db=min_db)
            if nat_dur is not None:
                native_handled.add(i)
                vid_dur = (_probe_duration(src) if src else None) or nat_dur
                native_clip_durs[i] = round(max(1.0, vid_dur), 2)
                if "native_ai" not in voices_used:
                    voices_used.append("native_ai")
                vo_by_idx[i] = (nat_wav, nat_dur, 0.0, "native_ai")

    # 1b. Thoại đa vai tách theo dialogue[] cho các cảnh không có tiếng gốc (batch 1 lần nạp model VieNeu cho cả tập)
    dialogue_handled: set[int] = set()
    if multi_dialogue:
        dlg_scenes: list[tuple[int, dict, list[tuple[str, str]]]] = []
        flat_pairs: list[tuple[str, str]] = []
        for i, sc in enumerate(scenes):
            if i in native_handled:
                continue
            dlg = [d for d in (sc.get("dialogue") or []) if isinstance(d, dict) and str(d.get("line") or "").strip()]
            if not dlg:
                continue
            pairs = [
                (str(d["line"]).strip(), _resolve_character_voice(str(d.get("speaker") or ""), spec, prof))
                for d in dlg
            ]
            dlg_scenes.append((i, sc, pairs))
            flat_pairs.extend(pairs)
        all_dlg_wavs = voice_mod.synth_multi(flat_pairs, work / "voice" / "dlg_all") if flat_pairs else []
        cursor = 0
        for i, sc, pairs in dlg_scenes:
            line_wavs = all_dlg_wavs[cursor:cursor + len(pairs)]
            cursor += len(pairs)
            merged = _concat_dialogue_wavs(line_wavs, work / "voice" / f"scene_dlg_{sc['id']:02d}.wav")
            for _, vk in pairs:
                if vk not in voices_used:
                    voices_used.append(vk)
            d_dur = voice_mod.duration(merged)
            base_vo_at = 0.10 if tight_pacing else float(sc.get("vo_at", 0.25))
            vo_by_idx[i] = (merged, d_dur, base_vo_at, "+".join(dict.fromkeys(vk for _, vk in pairs)))
            dialogue_handled.add(i)

    # 1c. Lời dẫn voiceover thông thường cho các cảnh còn lại (chỉ bù cảnh thoại bị câm nếu tắt narration hành động)
    vo_items = [
        (i, sc, _resolve_scene_voice(sc, spec, voice_override, profile=prof))
        for i, sc in enumerate(scenes)
        if i not in native_handled
        and i not in dialogue_handled
        and (sc.get("voiceover") or "").strip()
        and (allow_action_narration or sc.get("scene_type") == "doi_thoai")
    ]
    wavs = voice_mod.synth_multi([(sc["voiceover"].strip(), vk) for _, sc, vk in vo_items], work / "voice") if vo_items else []

    for (idx, sc, vk), wav in zip(vo_items, wavs):
        if vk not in voices_used:
            voices_used.append(vk)
        if sc.get("ghost") and allow_ghost_fx:
            wav = voice_mod.ghost_fx(wav, work / "voice" / f"ghost_{sc['id']:02d}.wav", float(sc.get("ghost_semitones", -3)))
        d = voice_mod.duration(wav)
        if idx == 0 and cover_intro_s > 0:
            base_vo_at = max(cover_intro_s + 0.04, 0.88)
        elif tight_pacing:
            base_vo_at = min(float(sc.get("vo_at", 0.12)), 0.16)
        else:
            base_vo_at = float(sc.get("vo_at", 0.35))
        vo_by_idx[idx] = (wav, d, base_vo_at, vk)

    # 2. Hình (giữ 1:1 nhịp gốc cho clip dùng native_ai; co giãn sát thoại với cảnh bù giọng)
    seg_list = work / "segments.txt"
    t_cursor = 0.0
    starts = []
    vo_tracks, cues = [], []
    with seg_list.open("w", encoding="utf-8") as f:
        for i, sc in enumerate(scenes):
            spec_dur = float(sc["duration_s"])
            src = fetch_clip(sc.get("clip", ""), clips_dir, work, sc["id"])
            is_native = i in native_handled
            if is_native:
                dur = native_clip_durs[i]
            elif i in vo_by_idx and tight_pacing:
                wav, d, base_vo_at, vk = vo_by_idx[i]
                tail_pad = 0.22 if i == len(scenes) - 1 else 0.16
                dur = round(max(2.2, base_vo_at + d + tail_pad), 2)
            elif not allow_action_narration and src is not None and src.suffix.lower() in VIDEO_EXT:
                dur = round(_probe_duration(src) or spec_dur, 2)
            else:
                dur = spec_dur
            seg = work / f"seg_{sc['id']:02d}.mp4"
            how = render_scene(src, dur, seg, motion=str(sc.get("motion") or ""), idx=i, exact_native=is_native)
            if how.startswith("THIẾU"):
                report["warnings"].append(f"Cảnh {sc['id']}: thiếu clip, dùng nền đen")
            f.write(f"file '{seg.name}'\n")
            starts.append(t_cursor)
            sc_rec = {"id": sc["id"], "start": round(t_cursor, 2), "dur": dur, "video": how}
            if i in vo_by_idx:
                wav, d, base_vo_at, vk = vo_by_idx[i]
                at = t_cursor + base_vo_at
                vo_tracks.append((wav, at))
                cues.append((at, at + d, sc.get("caption") or sc["voiceover"], "Ghost" if sc.get("ghost") else "Default"))
                sc_rec["voice"] = vk
                sc_rec["vo_dur"] = round(d, 2)
            report["scenes"].append(sc_rec)
            t_cursor += dur
    total = round(t_cursor, 2)
    video_silent = work / "video_silent.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", seg_list.name, "-c", "copy", video_silent.name], cwd=work)
    voice_name = "+".join(voices_used) if voices_used else str(spec.get("voice") or prof.get("story_narrator_voice") or "phonui")

    # 4. Nhạc (tắt sạch nhạc Phim Ma khi allow_bgm=False hoặc allow_horror_music=False)
    music_wav: Path | None = work / "music.wav"
    raw_mus = spec.get("music")
    mus_cfg = raw_mus if isinstance(raw_mus, dict) else {"generator": str(raw_mus or "horror")}
    mus_gen = str(mus_cfg.get("generator", "horror")).lower()
    mus_file = mus_cfg.get("file")
    if not allow_bgm or mus_gen in ("none", "off", "native"):
        music_wav = None
    else:
        if not mus_file and (mus_gen == "finance" or cid == "KENH_001"):
            k1_music_dir = Path(r"D:\02_CONG_CU\Youtubei-Muti-Channel\Kien-Thuc- Tai-Chinh\templates\music")
            cands = sorted(k1_music_dir.glob("bg_*.mp3")) if k1_music_dir.is_dir() else []
            if not cands:
                fb_bgm = Path(r"D:\0.1_FACE_BOOK\Triet Ly Co Nhan\assets\bgm\tinh_dao_bgm.mp3")
                cands = [fb_bgm] if fb_bgm.is_file() else []
            if cands:
                mus_file = str(cands[int(spec.get("seed", 1)) % len(cands)])

        if mus_file and Path(mus_file).is_file():
            fo = max(0.0, total - 1.5)
            run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-stream_loop", "-1", "-i", str(mus_file),
                 "-t", f"{total:.2f}", "-af", f"aformat=sample_rates=48000:channel_layouts=stereo,afade=t=in:d=0.6,afade=t=out:st={fo:.2f}:d=1.5",
                 str(music_wav)])
        elif mus_gen == "curiosity":
            curiosity_music.write_wav(music_wav, curiosity_music.compose(total, int(spec.get("seed", 1))))
        elif mus_gen == "wuxia":
            wuxia_music.write_wav(music_wav, wuxia_music.compose(total, int(spec.get("seed", 1))))
        elif allow_horror_music:
            horror_music.write_wav(music_wav, horror_music.compose(total, int(spec.get("seed", 1))))
        else:
            music_wav = None

    # 5. SFX (tắt sạch kho SFX Phim Ma khi allow_sfx=False)
    sfx_tracks = []
    if allow_sfx:
        manifest = load_sfx_manifest()
        for idx, sc in enumerate(scenes):
            raw_sfx = sc.get("sfx") or []
            if isinstance(raw_sfx, (dict, str)):
                raw_sfx = [raw_sfx]
            elif isinstance(raw_sfx, list) and len(raw_sfx) >= 3 and all(isinstance(x, dict) and len(str(x.get("tag", ""))) == 1 for x in raw_sfx):
                joined_tag = "".join(str(x.get("tag", "")) for x in raw_sfx)
                raw_sfx = [{"tag": joined_tag, "desc": joined_tag, "at": raw_sfx[0].get("at", 0), "gain_db": raw_sfx[0].get("gain_db", -24)}]
            for item in raw_sfx:
                label = item if isinstance(item, str) else item.get("tag") or item.get("desc")
                if str(label) in ("tag", "gain_db", "at", "dur", "desc"):
                    continue
                p = resolve_sfx(item, manifest)
                if not p:
                    report["warnings"].append(f"Cảnh {sc['id']}: chưa có SFX cho '{label}'")
                    continue
                it = item if isinstance(item, dict) else {}
                actual_sc_dur = float(report["scenes"][idx]["dur"])
                rel_at = min(float(it.get("at", 0)), max(0.0, actual_sc_dur - 0.5))
                at = starts[idx] + rel_at
                dur = max(0.5, min(float(it.get("dur", actual_sc_dur - rel_at)), actual_sc_dur - rel_at))
                gain = float(it.get("gain_db", -22))
                sfx_tracks.append((p, at, dur, gain))
                report["scenes"][idx].setdefault("sfx", []).append(f"{label}→{p.name}")

    # 6. Trộn âm
    inputs, chains = [], []
    n = 0
    vo_labels = []
    for wav, at in vo_tracks:
        inputs += ["-i", str(wav)]
        ms = int(at * 1000)
        chains.append(f"[{n}:a]aformat=sample_rates=48000:channel_layouts=stereo,highpass=f=80,adelay={ms}|{ms}[v{n}]")
        vo_labels.append(f"[v{n}]")
        n += 1
    mus_idx = None
    if music_wav is not None:
        inputs += ["-i", str(music_wav)]
        mus_idx = n
        n += 1
    fx_labels = []
    for p, at, dur, gain in sfx_tracks:
        inputs += ["-stream_loop", "-1", "-i", str(p)]
        ms = int(at * 1000)
        fo = max(0.0, dur - 0.6)
        chains.append(f"[{n}:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=0:{dur:.2f},asetpts=PTS-STARTPTS,"
                      f"volume={gain}dB,afade=t=in:d=0.3,afade=t=out:st={fo:.2f}:d=0.6,adelay={ms}|{ms}[f{n}]")
        fx_labels.append(f"[f{n}]")
        n += 1
    if not vo_labels and mus_idx is None:
        sil_wav = work / "silence_bg.wav"
        run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi",
             "-i", f"anullsrc=r=48000:cl=stereo:d={total:.2f}", str(sil_wav)])
        inputs += ["-i", str(sil_wav)]
        mus_idx = n
        n += 1
    if mus_idx is not None:
        music_gain = float(mus_cfg.get("gain_db", 0))
        chains.append(f"[{mus_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={music_gain - 6}dB[mus]")
    if vo_labels:
        chains.append(f"{''.join(vo_labels)}amix=inputs={len(vo_labels)}:normalize=0:duration=longest,apad=whole_dur={total}[vo]")
        if mus_idx is not None:
            chains.append("[vo]asplit=2[vo1][key]")
            chains.append("[mus][key]sidechaincompress=threshold=0.03:ratio=8:attack=150:release=600[duck]")
            bus = ["[vo1]", "[duck]"]
        else:
            bus = ["[vo]"]
    else:
        bus = ["[mus]"]
    if fx_labels:
        chains.append(f"{''.join(fx_labels)}amix=inputs={len(fx_labels)}:normalize=0:duration=longest[fx]")
        bus.append("[fx]")
    if len(bus) == 1:
        chains.append(f"{bus[0]}atrim=0:{total},loudnorm=I=-15:TP=-1.5:LRA=11[out]")
    else:
        chains.append(f"{''.join(bus)}amix=inputs={len(bus)}:normalize=0:duration=first,atrim=0:{total},"
                      "loudnorm=I=-15:TP=-1.5:LRA=11[out]")
    mix_wav = work / "mix.wav"
    run(["ffmpeg", "-y", "-hide_banner"] + inputs + ["-filter_complex", ";".join(chains), "-map", "[out]",
                                                    "-ar", "48000", "-t", f"{total}", str(mix_wav)])

    # 7. Ảnh bìa 9:16 + Logo kênh chuẩn (ĐÃ XÓA NHÃN AIGC) + Đồng màu + Phụ đề + xuất
    write_ass(cues, work / "subs.ass")
    fonts = work / "fonts"
    if not fonts.is_dir():
        shutil.copytree(FONT_DIR, fonts)

    hero_img = None
    if spec.get("cover_image"):
        cand = fetch_clip(spec["cover_image"], clips_dir, work, 0)
        if cand and cand.suffix.lower() in IMAGE_EXT:
            hero_img = cand
    if hero_img is None and clips_dir:
        cov_sc = int(spec.get("cover_scene") or 1)
        for ext in (".png", ".jpg", ".jpeg", ".webp"):
            p_cov = clips_dir / f"scene_{cov_sc:02d}{ext}"
            if p_cov.is_file():
                hero_img = p_cov
                break
    if hero_img is None:
        at_s = float(spec.get("cover_at_s") or 3.5)
        hero_img = thumb_mod.extract_hero_frame(video_silent, work / "hero_frame.jpg", at_s=at_s)

    pre_cover = work / "cover_9x16.jpg"
    thumb_mod.render_cover(hero_img, spec, pre_cover)
    logo_png = work / "logo_overlay.png"
    thumb_mod.render_video_logo_overlay(spec, logo_png)

    vf_parts = []
    grade = spec.get("color_grade", "folk_horror")
    if grade == "folk_horror":
        vf_parts.append(
            "eq=contrast=1.06:saturation=0.92:brightness=-0.02,"
            "colorbalance=rs=0.02:gs=0.0:bs=0.05:rm=0.03:gm=0.0:bm=-0.02,"
            "noise=alls=3:allf=t+u"
        )
    elif grade == "vivid_doc":
        vf_parts.append("eq=contrast=1.06:saturation=1.10:brightness=0.01")
    elif grade == "wuxia":
        vf_parts.append(
            "eq=contrast=1.08:saturation=0.95:brightness=-0.01,"
            "colorbalance=rs=0.04:gs=0.01:bs=-0.02:rm=0.02:gm=0.01:bm=0.03,"
            "noise=alls=2:allf=t+u"
        )
    if burn_subtitles:
        vf_parts.append("ass=subs.ass:fontsdir=fonts")
    base_vf = ",".join(vf_parts) if vf_parts else "null"

    fc_steps = [f"[0:v]{base_vf}[vsub]"]
    extra_inputs = ["-i", logo_png.name]
    if cover_intro_s > 0.05:
        extra_inputs += ["-i", pre_cover.name]
        fc_steps.append(f"[vsub][2:v]overlay=0:0:eof_action=repeat:enable='gte(t,{cover_intro_s:.2f})'[vlogo]")
        fc_steps.append(f"[vlogo][3:v]overlay=0:0:eof_action=repeat:enable='lt(t,{cover_intro_s:.2f})'[vout]")
    else:
        fc_steps.append("[vsub][2:v]overlay=0:0:eof_action=repeat[vout]")

    vcodec = ["-c:v", "h264_nvenc", "-preset", "p5", "-cq", "21"] if has_nvenc() else ["-c:v", "libx264", "-crf", "19"]
    out.parent.mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-y", "-hide_banner", "-i", video_silent.name, "-i", mix_wav.name] + extra_inputs +
        ["-filter_complex", ";".join(fc_steps), "-map", "[vout]", "-map", "1:a"] + vcodec +
        ["-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.2f}", "-movflags", "+faststart", str(out.resolve())],
        cwd=work)

    # 8. Đóng gói ảnh bìa 9:16 + tiêu đề + metadata + contact sheet QC
    pkg = thumb_mod.build_package(spec, out.resolve(), work, hero_image=hero_img, pre_rendered_cover=pre_cover)
    report.update({"output": str(out), "duration_s": round(total, 2), "voice": voice_name,
                   "voice_lines": len(vo_tracks), "sfx_used": len(sfx_tracks),
                   "cover": pkg["cover_path"], "publish_title": pkg["publish_title"],
                   "contact_sheet": pkg["contact_sheet_path"]})
    (work / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description="Ghép tập phim từ clip Muse + giọng + nhạc + SFX")
    ap.add_argument("--spec", type=Path, required=True)
    ap.add_argument("--clips-dir", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--work", type=Path)
    ap.add_argument("--voice", choices=sorted(voice_mod.VOICES), help="ghi đè giọng trong spec")
    ap.add_argument(
        "--profile",
        choices=sorted(production_profiles.PRODUCTION_PROFILES),
        default=None,
        help="Nhánh cấu hình: ke_chuyen (Cấu hình 1 - mặc định 1 giọng Góc Nhỏ Phố Núi) | phim_da_vai (Cấu hình 2 - đa giọng làm phim)",
    )
    a = ap.parse_args()
    spec = json.loads(a.spec.read_text(encoding="utf-8"))
    work = a.work or a.out.with_suffix("").parent / (a.out.stem + "_work")
    rep = assemble(spec, a.clips_dir, a.out, work, a.voice, profile_name=a.profile)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
