"""Hậu kỳ thuần trên PC cho các tập đã đủ 11/11 clip .mp4 từ Muse trong E:\\MUSE_MEDIA_STUDIO.

- TUYỆT ĐỐI KHÔNG vẽ ảnh cảnh bằng GPU máy nhà, KHÔNG đăng bài bằng Graph API.
- Dùng đúng 11 clip .mp4 của Muse (02_muse_clips/scene_01..11.mp4) để ghép phim 1080x1920 @ 30fps.
- Dùng ảnh 1152x2048 sắc nét của Muse (01_muse_images/) làm nền cho ảnh bìa 9:16 + mở đầu 0.85s + Logo kênh chuẩn.
- ĐÃ XÓA HOÀN TOÀN nhãn AIGC và hashtag #AIGC; dùng đúng giọng và hashtag chuẩn từng kênh.
- Xếp vào 02_MOI_RENDER_CHO_XAC_NHAN của đúng kênh để người dùng duyệt & đăng theo lịch trình duyệt.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO_CORE = Path(r"D:\AI_AGENT\agentnet-corner-core")
REPO_MA = Path(r"D:\AI_AGENT\agentnet-corner-phim-ma\channels")
REPO_K08 = Path(r"D:\AI_AGENT\agentnet-corner-k08\channels\tap-lam-content-k08\episodes")
MEDIA_ROOT = Path(r"E:\MUSE_MEDIA_STUDIO")
FB_ROOT = Path(r"D:\0.1_FACE_BOOK\videos_upload")

sys.path.insert(0, str(REPO_CORE / "studio"))
sys.path.insert(0, str(REPO_CORE / "studio" / "pipeline"))
import assemble_episode as ae  # noqa: E402
import process_muse_pipeline as pm  # noqa: E402
import production_profiles  # noqa: E402
from daily_ai_limit import reserve_ai_slot  # noqa: E402
from daily_stickman import atomic_json, local_now  # noqa: E402

FB_STAGE_DIRS = {
    "KENH_001": FB_ROOT / "KENH_001_TienVaDoi" / "02_MOI_RENDER_CHO_XAC_NHAN",
    "KENH_002": FB_ROOT / "KENH_002_BatPhimLen" / "02_MOI_RENDER_CHO_XAC_NHAN",
    "KENH_005": FB_ROOT / "KENH_005_VuTruCayPhim" / "02_MOI_RENDER_CHO_XAC_NHAN",
    "KENH_008": FB_ROOT / "KENH_008_ChiDepDiCau" / "02_MOI_RENDER_CHO_XAC_NHAN",
}

CHANNEL_ROUTING = {
    "phim-tam-linh-doi-thuc": ("KENH_005", "tam_linh"),
    "phim-ma-dan-gian": ("KENH_005", "phim_ma"),
    "tap-lam-content": ("KENH_008", ""),
    "tien-va-doi": ("KENH_001", ""),
    "kiem-hiep-co-trang": ("KENH_005", "kiem_hiep"),
}


def measure_qc(mp4: Path) -> dict:
    p = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration,size:stream=codec_name,width,height,r_frame_rate",
         "-of", "json", str(mp4)],
        capture_output=True, text=True, encoding="utf-8",
    )
    info = json.loads(p.stdout or "{}")
    eb = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(mp4), "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    lufs = re.findall(r"I:\s*([-\d.]+)\s*LUFS", eb.stderr)
    peak = re.findall(r"Peak:\s*([-\d.]+)\s*dBFS", eb.stderr)
    v = next((s for s in info.get("streams", []) if s.get("width")), {})
    return {
        "duration_s": round(float((info.get("format") or {}).get("duration") or 0), 2),
        "size_mb": round(int((info.get("format") or {}).get("size") or 0) / (1024 * 1024), 2),
        "res": f"{v.get('width')}x{v.get('height')}",
        "fps": v.get("r_frame_rate"),
        "lufs": float(lufs[-1]) if lufs else None,
        "peak_dbfs": float(peak[-1]) if peak else None,
    }


def stage_to_fb(cid: str, prefix: str, slug: str, final_dir: Path) -> str:
    fb_dir = FB_STAGE_DIRS[cid]
    fb_dir.mkdir(parents=True, exist_ok=True)
    src_mp4 = final_dir / f"{slug}.mp4"
    src_cov = final_dir / f"{slug}_cover_9x16.jpg"
    meta = json.loads((final_dir / f"{slug}_metadata.json").read_text(encoding="utf-8"))
    fname = f"{prefix}_{slug}" if prefix else slug
    dst_mp4 = fb_dir / f"{fname}.mp4"
    dst_cov = fb_dir / f"{fname}_cover.jpg"
    dst_thumb = fb_dir / f"{fname}_thumbnail.jpg"
    dst_cap = dst_mp4.with_suffix(".caption.txt")
    shutil.copy2(src_mp4, dst_mp4)
    if src_cov.is_file():
        shutil.copy2(src_cov, dst_cov)
        shutil.copy2(src_cov, dst_thumb)
    caption = f"{meta['publish_title']}\n\n{meta['description']}".strip() + "\n"
    dst_cap.write_text(caption, encoding="utf-8")
    return str(dst_mp4)


def find_spec(ch_key: str, slug: str) -> Path | None:
    if ch_key == "tien-va-doi":
        original = REPO_MA / ch_key / slug / "episode.json"
        return original if original.is_file() else None
    local_e = MEDIA_ROOT / ch_key / slug / "episode.json"
    if local_e.is_file():
        return local_e
    if ch_key == "tap-lam-content":
        p = REPO_K08 / slug / "episode.json"
    else:
        p = REPO_MA / ch_key / slug / "episode.json"
    return p if p.is_file() else None


def matches_script_revision(report_path: Path, spec_hash: str) -> bool:
    try:
        return json.loads(report_path.read_text(encoding="utf-8")).get("source_spec_sha256") == spec_hash
    except (OSError, ValueError):
        return False


def main() -> None:
    ap = argparse.ArgumentParser(description="Hậu kỳ tự động trên PC từ clip AI thật của Muse")
    ap.add_argument("--channel", choices=sorted(CHANNEL_ROUTING), default=None)
    ap.add_argument(
        "--profile",
        choices=sorted(production_profiles.PRODUCTION_PROFILES),
        default=None,
        help="Nhánh cấu hình: ke_chuyen (Cấu hình 1 - mặc định 1 giọng Góc Nhỏ Phố Núi) | phim_da_vai (Cấu hình 2 - làm phim đa giọng)",
    )
    args = ap.parse_args()
    active_prof = production_profiles.get_profile(explicit=args.profile)

    rendered = []
    skipped = 0
    errors = []

    for ch_key, (cid, prefix) in CHANNEL_ROUTING.items():
        if args.channel and ch_key != args.channel:
            continue
        ch_dir = MEDIA_ROOT / ch_key
        if not ch_dir.is_dir():
            continue
        fb_dir = FB_STAGE_DIRS[cid]
        for ep_dir in sorted(ch_dir.iterdir()):
            if not ep_dir.is_dir():
                continue
            slug = ep_dir.name
            fname = f"{prefix}_{slug}" if prefix else slug
            original_spec = find_spec(ch_key, slug) if ch_key == "tien-va-doi" else None
            if ch_key == "tien-va-doi" and original_spec is None:
                continue
            spec_hash = hashlib.sha256(original_spec.read_bytes()).hexdigest() if original_spec else None
            report_path = ep_dir / "03_final_v2" / "qc_report_v2.json"
            current_revision = spec_hash is None or matches_script_revision(report_path, spec_hash)
            staged_exists = (fb_dir / f"{fname}.mp4").is_file() and (fb_dir / f"{fname}.caption.txt").is_file()
            if staged_exists and current_revision:
                skipped += 1
                continue
            clip_dir = ep_dir / "02_muse_clips"
            img_dir = ep_dir / "01_muse_images"
            final_dir = ep_dir / "03_final_v2"
            out_mp4 = final_dir / f"{slug}.mp4"
            if out_mp4.is_file() and (final_dir / "qc_report_v2.json").is_file() and current_revision:
                if ch_key == "tien-va-doi" and not staged_exists:
                    try:
                        stage_to_fb(cid, prefix, slug, final_dir)
                    except Exception as exc:
                        errors.append({"channel": ch_key, "slug": slug, "err": type(exc).__name__})
                skipped += 1
                continue
            spec_path = find_spec(ch_key, slug)
            if not spec_path:
                continue
            spec_peek = json.loads(spec_path.read_text(encoding="utf-8"))
            n_expected = len(spec_peek.get("scenes", [])) or 11
            # Kênh phim cốt truyện cũ (Phim Ma Cổ Trang & Kiếm Hiệp -> KENH_005): tối thiểu 32 cảnh; Series Đời Thực: 12–22 cảnh
            if ch_key in ("phim-ma-dan-gian", "kiem-hiep-co-trang") and n_expected < 32:
                continue
            if ch_key == "phim-tam-linh-doi-thuc" and n_expected < 12:
                continue
            clips = [
                clip_dir / f"scene_{sid:02d}.mp4"
                for sid in range(1, n_expected + 1)
                if pm.verify_mp4(clip_dir / f"scene_{sid:02d}.mp4")
            ] if clip_dir.is_dir() else []
            if len(clips) < n_expected:
                continue
            ai_slot = reserve_ai_slot(ch_dir, slug) if ch_key == "tien-va-doi" else None
            if ch_key == "tien-va-doi" and ai_slot is None:
                print("AI_DAILY_LIMIT: original AI video quota is 1 per Bangkok day", flush=True)
                break
            try:
                final_dir.mkdir(parents=True, exist_ok=True)
                print(f"POSTPROD_V2 {ch_key}/{slug} -> {cid} ({len(clips)}/{n_expected} Muse .mp4 clips)...", flush=True)
                spec = spec_peek
                spec["target_channel"] = cid
                spec["aigc_label"] = False
                spec["hashtags"] = [h for h in (spec.get("hashtags") or []) if "aigc" not in str(h).lower()]
                ep_prof = active_prof
                if ch_key == "tien-va-doi":
                    # Keep approved narration; AI clips illustrate it, their
                    # generated dialogue must not replace the original content.
                    ep_prof = production_profiles.get_profile(explicit="ke_chuyen")
                if ch_key == "phim-tam-linh-doi-thuc":
                    spec.setdefault("production_profile", "thoai_truc_tiep_da_vai")
                    spec.setdefault("burn_subtitles", False)
                    spec.setdefault("cover_intro_s", 0.0)
                    spec.setdefault("color_grade", "vivid_doc")
                    ep_prof = production_profiles.get_profile(explicit=args.profile, spec=spec)
                    sid_parent = str(spec.get("series_id") or "")
                    poster_clean = MEDIA_ROOT / ch_key / sid_parent / "00_cast_sheets" / "series_poster_clean.jpg"
                    if sid_parent and poster_clean.is_file():
                        spec["cover_image"] = str(poster_clean)
                        ep_no = int(spec.get("episode_number") or 1)
                        ep_tag = "TẬP CUỐI" if spec.get("is_finale") else f"TẬP {ep_no}"
                        spec["cover_subtitle"] = ep_tag
                if not spec.get("cover_image") and img_dir.is_dir():
                    cov_idx = int(spec.get("cover_scene") or 1)
                    cand = img_dir / f"scene_{cov_idx:02d}.jpg"
                    if not cand.is_file():
                        imgs = sorted(img_dir.glob("scene_*.jpg"))
                        cand = imgs[0] if imgs else None
                    if cand and cand.is_file():
                        spec["cover_image"] = str(cand)
                if ch_key != "phim-ma-dan-gian" and spec.get("clean_gemini_logo", True) and clip_dir.is_dir():
                    import xoa_logo_gemini  # noqa: PLC0415
                    logo_rep = xoa_logo_gemini.clean_clips_in_dir(
                        clip_dir,
                        mode=str(spec.get("logo_clean_mode") or "delogo"),
                        corner=str(spec.get("logo_corner") or "br"),
                    )
                    if logo_rep.get("cleaned"):
                        print(f"  DELOGO {slug}: {logo_rep['cleaned']} clip Gemini đã xóa logo", flush=True)
                for sc in spec.get("scenes", []):
                    sid = int(sc["id"])
                    mp4_c = clip_dir / f"scene_{sid:02d}.mp4"
                    if mp4_c.is_file() and mp4_c.stat().st_size > 20_000:
                        sc["clip"] = str(mp4_c)

                work_dir = ep_dir / "03_work_v2"
                if work_dir.is_dir():
                    shutil.rmtree(work_dir)
                rep = ae.assemble(spec, clip_dir, out_mp4, work_dir, profile_name=ep_prof["id"])
                qc = measure_qc(out_mp4)
                if ch_key in ("phim-ma-dan-gian", "kiem-hiep-co-trang") and qc["duration_s"] < 240.0:
                    raise RuntimeError(f"CHẶN PHIM NGẮN: {slug} chỉ dài {qc['duration_s']}s (< 240s tối thiểu cho phim cốt truyện!)")
                if ch_key == "phim-tam-linh-doi-thuc" and qc["duration_s"] < 55.0:
                    raise RuntimeError(f"CHẶN REEL QUÁ NGẮN: {slug} chỉ dài {qc['duration_s']}s (< 55s tối thiểu cho Series Reels!)")
                rec = {
                    "channel": ch_key,
                    "slug": slug,
                    "fb_channel": cid,
                    "production_profile": ep_prof["id"],
                    "voice": rep["voice"],
                    "qc": qc,
                    "staged": str(fb_dir / f"{fname}.mp4"),
                }
                if spec_hash is not None:
                    rec["source_spec_sha256"] = spec_hash
                    rec["rendered_at"] = local_now().isoformat()
                if ai_slot is not None:
                    atomic_json(final_dir / "qc_report_v2.json", rec)
                    ai_slot.commit()
                    staged = stage_to_fb(cid, prefix, slug, final_dir)
                else:
                    staged = stage_to_fb(cid, prefix, slug, final_dir)
                    atomic_json(final_dir / "qc_report_v2.json", rec)
                rendered.append(rec)
                print(f"  OK {slug} -> {cid}/02_MOI_RENDER_CHO_XAC_NHAN | profile={ep_prof['id']} voice={rep['voice']} | {qc['duration_s']}s {qc['res']} {qc['lufs']} LUFS", flush=True)
            except Exception as e:
                errors.append({"channel": ch_key, "slug": slug, "err": str(e)[:300]})
                print(f"  ERR {slug}: {e}", flush=True)
            finally:
                if ai_slot is not None:
                    ai_slot.close()

    print(json.dumps({
        "newly_rendered": len(rendered),
        "already_done": skipped,
        "errors": errors,
        "rendered": rendered,
    }, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
