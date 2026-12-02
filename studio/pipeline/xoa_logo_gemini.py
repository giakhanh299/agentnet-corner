"""Xóa logo/watermark góc (Gemini / Veo) trên video clip bằng FFmpeg khi hậu kỳ trên PC.

Chạy độc lập cho thư mục thả clip tải từ Gemini Web:
  python studio/pipeline/xoa_logo_gemini.py --in-dir E:/MUSE_MEDIA_STUDIO/raw_gemini_videos --out-dir E:/MUSE_MEDIA_STUDIO/clean_gemini_videos

Hoặc xóa tại chỗ an toàn (ghi đè atomic + lưu dấu vết để không xóa lặp 2 lần):
  python studio/pipeline/xoa_logo_gemini.py --in-place E:/MUSE_MEDIA_STUDIO/sa-ban-lang-que/tap_05/02_muse_clips

Hoặc xử lý 1 file lẻ:
  python studio/pipeline/xoa_logo_gemini.py --input raw.mp4 --output clean.mp4
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
MARKER_NAME = ".xoa_logo_gemini.json"
DEFAULT_RAW_DIR = Path(r"E:\MUSE_MEDIA_STUDIO\raw_gemini_videos")
DEFAULT_CLEAN_DIR = Path(r"E:\MUSE_MEDIA_STUDIO\clean_gemini_videos")
DEFAULT_CORNER = "br"
DEFAULT_MODE = "delogo"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _file_sig(path: Path) -> dict[str, Any]:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    st = path.stat()
    return {"sha256": h.hexdigest(), "size": st.st_size}


def probe_video(path: Path) -> dict[str, Any]:
    """Đọc width, height, duration, has_audio từ ffprobe."""
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "stream=codec_type,width,height:format=duration",
        "-of", "json", str(path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError(f"ffprobe lỗi cho {path.name}: {res.stderr[-300:]}")
    data = json.loads(res.stdout or "{}")
    streams = data.get("streams") or []
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    if not v_stream:
        raise RuntimeError(f"Không thấy stream video trong {path.name}")
    width = int(v_stream.get("width") or 0)
    height = int(v_stream.get("height") or 0)
    if width < 32 or height < 32:
        raise RuntimeError(f"Kích thước video không hợp lệ ({width}x{height}) trong {path.name}")
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    try:
        duration_s = round(float((data.get("format") or {}).get("duration") or 0.0), 3)
    except (TypeError, ValueError):
        duration_s = 0.0
    return {
        "width": width,
        "height": height,
        "duration_s": duration_s,
        "has_audio": has_audio,
    }


def compute_logo_box(
    width: int,
    height: int,
    corner: str = DEFAULT_CORNER,
    explicit_box: tuple[int, int, int, int] | None = None,
) -> tuple[int, int, int, int]:
    """Tính tọa độ hộp delogo (x, y, w, h) an toàn nằm lọt trong khung hình (>= 2px cách mép)."""
    if explicit_box is not None:
        x, y, w, h = (int(v) for v in explicit_box)
    else:
        portrait = height > width
        box_w = max(48, int(round(width * (0.19 if portrait else 0.13))))
        box_h = max(24, int(round(height * (0.055 if portrait else 0.08))))
        pad_x = max(8, int(round(width * 0.015)))
        pad_y = max(8, int(round(height * 0.015)))

        c = (corner or DEFAULT_CORNER).strip().lower()
        if c not in ("br", "bl", "tr", "tl"):
            raise ValueError(f"corner không hợp lệ: {corner!r} (chọn br, bl, tr, tl)")
        x = (width - box_w - pad_x) if "r" in c else pad_x
        y = (height - box_h - pad_y) if "b" in c else pad_y
        w, h = box_w, box_h

    # FFmpeg delogo yêu cầu x >= 1, y >= 1 và x + w <= W - 1, y + h <= H - 1.
    x = max(2, min(x, width - 10))
    y = max(2, min(y, height - 10))
    w = max(8, min(w, width - x - 2))
    h = max(8, min(h, height - y - 2))
    return (x, y, w, h)


def build_video_filter(
    width: int,
    height: int,
    mode: str = DEFAULT_MODE,
    corner: str = DEFAULT_CORNER,
    explicit_box: tuple[int, int, int, int] | None = None,
) -> tuple[str, tuple[int, int, int, int] | None]:
    """Tạo chuỗi -vf FFmpeg để xóa logo góc (delogo | crop | blur)."""
    m = (mode or DEFAULT_MODE).strip().lower()
    if m == "delogo":
        box = compute_logo_box(width, height, corner=corner, explicit_box=explicit_box)
        x, y, w, h = box
        return f"delogo=x={x}:y={y}:w={w}:h={h}:show=0,format=yuv420p", box

    if m == "crop":
        # Cắt bỏ dải mép chứa logo (~7% chiều cao) rồi scale giữ tỉ lệ và crop đúng (width, height).
        c = (corner or DEFAULT_CORNER).strip().lower()
        if c not in ("br", "bl", "tr", "tl"):
            raise ValueError(f"corner không hợp lệ: {corner!r}")
        cut_h = max(16, int(round(height * 0.07)))
        keep_h = max(32, height - cut_h)
        y_off = cut_h if c.startswith("t") else 0
        vf = (
            f"crop={width}:{keep_h}:0:{y_off},"
            f"scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},setsar=1,format=yuv420p"
        )
        return vf, None

    if m == "blur":
        box = compute_logo_box(width, height, corner=corner, explicit_box=explicit_box)
        x, y, w, h = box
        # Hộp làm mờ cục bộ nhẹ hơn delogo cho trường hợp nền quá phức tạp.
        vf = (
            f"split[base][patch];"
            f"[patch]crop={w}:{h}:{x}:{y},boxblur=8:2[bpatch];"
            f"[base][bpatch]overlay={x}:{y},format=yuv420p"
        )
        return vf, box

    raise ValueError(f"mode không hợp lệ: {mode!r} (chọn delogo, crop, blur)")


def _has_nvenc() -> bool:
    try:
        out = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=5)
        return "h264_nvenc" in (out.stdout or "")
    except Exception:
        return False


def _run_ffmpeg_clean(
    src: Path,
    tmp_out: Path,
    vf: str,
    use_filter_complex: bool,
    has_audio: bool,
    prefer_nvenc: bool = True,
) -> str:
    encoders: list[tuple[str, list[str]]] = []
    if prefer_nvenc and _has_nvenc():
        encoders.append(("h264_nvenc", ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", "19", "-pix_fmt", "yuv420p"]))
    encoders.append(("libx264", ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p"]))

    last_err = ""
    for enc_name, enc_args in encoders:
        cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(src)]
        if use_filter_complex:
            cmd += ["-filter_complex", f"[0:v]{vf}[vout]", "-map", "[vout]"]
            if has_audio:
                cmd += ["-map", "0:a?"]
        else:
            cmd += ["-vf", vf]
        cmd += enc_args
        if has_audio:
            cmd += ["-c:a", "copy"]
        else:
            cmd += ["-an"]
        cmd += ["-movflags", "+faststart", str(tmp_out)]
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if proc.returncode == 0 and tmp_out.is_file() and tmp_out.stat().st_size > 1024:
            return enc_name
        last_err = (proc.stderr or "").strip()[-400:]
    raise RuntimeError(f"FFmpeg xóa logo thất bại cho {src.name}: {last_err}")


def clean_video_file(
    src: Path,
    dst: Path,
    *,
    mode: str = DEFAULT_MODE,
    corner: str = DEFAULT_CORNER,
    explicit_box: tuple[int, int, int, int] | None = None,
    prefer_nvenc: bool = True,
) -> dict[str, Any]:
    """Xóa logo Gemini/Veo trên 1 file video và ghi ra dst an toàn (atomic replace)."""
    if not src.is_file():
        raise FileNotFoundError(f"Không tìm thấy video: {src}")
    meta = probe_video(src)
    vf, box = build_video_filter(
        meta["width"],
        meta["height"],
        mode=mode,
        corner=corner,
        explicit_box=explicit_box,
    )
    use_fc = mode.strip().lower() == "blur"
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp_out = dst.with_name(f".{dst.stem}.cleaning.tmp{dst.suffix or '.mp4'}")
    try:
        encoder = _run_ffmpeg_clean(
            src,
            tmp_out,
            vf,
            use_filter_complex=use_fc,
            has_audio=meta["has_audio"],
            prefer_nvenc=prefer_nvenc,
        )
        os.replace(tmp_out, dst)
    finally:
        if tmp_out.is_file():
            tmp_out.unlink(missing_ok=True)

    return {
        "file": dst.name,
        "width": meta["width"],
        "height": meta["height"],
        "duration_s": meta["duration_s"],
        "has_audio": meta["has_audio"],
        "mode": mode,
        "corner": corner,
        "box": list(box) if box else None,
        "encoder": encoder,
    }


def _load_marker(marker_path: Path) -> dict[str, Any]:
    if not marker_path.is_file():
        return {"version": 1, "cleaned": {}}
    try:
        data = json.loads(marker_path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("cleaned"), dict):
            return data
    except Exception:
        pass
    return {"version": 1, "cleaned": {}}


def _save_marker(marker_path: Path, data: dict[str, Any]) -> None:
    tmp = marker_path.with_name(marker_path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, marker_path)


def clean_clips_in_dir(
    clip_dir: Path,
    *,
    mode: str = DEFAULT_MODE,
    corner: str = DEFAULT_CORNER,
    explicit_box: tuple[int, int, int, int] | None = None,
    prefer_nvenc: bool = True,
    force: bool = False,
) -> dict[str, Any]:
    """Xóa logo tại chỗ cho toàn bộ clip trong thư mục (idempotent qua .xoa_logo_gemini.json)."""
    if not clip_dir.is_dir():
        return {"cleaned": 0, "skipped": 0, "errors": []}
    marker_path = clip_dir / MARKER_NAME
    marker = _load_marker(marker_path)
    cleaned_map: dict[str, Any] = marker["cleaned"]

    cleaned = 0
    skipped = 0
    errors: list[dict[str, str]] = []
    for vid in sorted(clip_dir.iterdir()):
        if not vid.is_file() or vid.suffix.lower() not in VIDEO_EXTS or vid.name.startswith("."):
            continue
        sig = _file_sig(vid)
        prev = cleaned_map.get(vid.name) or {}
        if (
            not force
            and prev.get("sha256") == sig["sha256"]
            and prev.get("mode") == mode
            and prev.get("corner") == corner
        ):
            skipped += 1
            continue
        try:
            rep = clean_video_file(
                vid,
                vid,
                mode=mode,
                corner=corner,
                explicit_box=explicit_box,
                prefer_nvenc=prefer_nvenc,
            )
            after_sig = _file_sig(vid)
            cleaned_map[vid.name] = {
                **after_sig,
                "mode": mode,
                "corner": corner,
                "box": rep["box"],
                "cleaned_at": _now_iso(),
            }
            _save_marker(marker_path, marker)
            cleaned += 1
        except Exception as exc:
            errors.append({"file": vid.name, "error": str(exc)[:200]})
    return {"cleaned": cleaned, "skipped": skipped, "errors": errors}


def clean_inbox_tree(
    in_dir: Path,
    out_dir: Path,
    *,
    mode: str = DEFAULT_MODE,
    corner: str = DEFAULT_CORNER,
    explicit_box: tuple[int, int, int, int] | None = None,
    prefer_nvenc: bool = True,
    force: bool = False,
) -> dict[str, Any]:
    """Quét đệ quy thư mục raw (vd E:\\MUSE_MEDIA_STUDIO\\raw_gemini_videos) sang thư mục sạch."""
    in_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    cleaned = 0
    skipped = 0
    errors: list[dict[str, str]] = []
    outputs: list[str] = []

    for vid in sorted(in_dir.rglob("*")):
        if not vid.is_file() or vid.suffix.lower() not in VIDEO_EXTS or vid.name.startswith("."):
            continue
        rel = vid.relative_to(in_dir)
        dst = (out_dir / rel).with_suffix(".mp4")
        if dst.is_file() and not force and dst.stat().st_size > 1024 and dst.stat().st_mtime >= vid.stat().st_mtime:
            skipped += 1
            continue
        try:
            clean_video_file(
                vid,
                dst,
                mode=mode,
                corner=corner,
                explicit_box=explicit_box,
                prefer_nvenc=prefer_nvenc,
            )
            cleaned += 1
            outputs.append(str(dst))
        except Exception as exc:
            errors.append({"file": str(rel), "error": str(exc)[:200]})

    return {
        "in_dir": str(in_dir),
        "out_dir": str(out_dir),
        "cleaned": cleaned,
        "skipped": skipped,
        "errors": errors,
        "outputs": outputs,
    }


def _parse_box(raw: str | None) -> tuple[int, int, int, int] | None:
    if not raw:
        return None
    parts = [int(x.strip()) for x in raw.split(",")]
    if len(parts) != 4:
        raise ValueError("--box phải có đúng 4 số x,y,w,h")
    return (parts[0], parts[1], parts[2], parts[3])


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Hậu kỳ xóa logo Gemini/Veo khỏi video clip bằng FFmpeg")
    ap.add_argument("--input", type=Path, help="Đường dẫn 1 file video đầu vào")
    ap.add_argument("--output", type=Path, help="Đường dẫn 1 file video đầu ra")
    ap.add_argument("--in-place", type=Path, help="Thư mục clip để xóa logo tại chỗ (idempotent)")
    ap.add_argument("--in-dir", type=Path, default=DEFAULT_RAW_DIR, help="Thư mục thả clip Gemini thô")
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_CLEAN_DIR, help="Thư mục xuất clip đã xóa logo")
    ap.add_argument("--corner", default=DEFAULT_CORNER, choices=["br", "bl", "tr", "tl"], help="Vị trí góc logo")
    ap.add_argument("--mode", default=DEFAULT_MODE, choices=["delogo", "crop", "blur"], help="Kiểu xóa logo")
    ap.add_argument("--box", default=None, help="Tọa độ x,y,w,h tùy chỉnh")
    ap.add_argument("--cpu", action="store_true", help="Ép dùng libx264 thay vì NVENC")
    ap.add_argument("--force", action="store_true", help="Xử lý lại kể cả file đã sạch")
    args = ap.parse_args()

    box = _parse_box(args.box)
    prefer_nvenc = not args.cpu
    if args.input:
        out = args.output or args.input.with_name(f"{args.input.stem}_clean.mp4")
        rep = clean_video_file(
            args.input,
            out,
            mode=args.mode,
            corner=args.corner,
            explicit_box=box,
            prefer_nvenc=prefer_nvenc,
        )
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0
    if args.in_place:
        rep = clean_clips_in_dir(
            args.in_place,
            mode=args.mode,
            corner=args.corner,
            explicit_box=box,
            prefer_nvenc=prefer_nvenc,
            force=args.force,
        )
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0 if not rep["errors"] else 1
    rep = clean_inbox_tree(
        args.in_dir,
        args.out_dir,
        mode=args.mode,
        corner=args.corner,
        explicit_box=box,
        prefer_nvenc=prefer_nvenc,
        force=args.force,
    )
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if not rep["errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
