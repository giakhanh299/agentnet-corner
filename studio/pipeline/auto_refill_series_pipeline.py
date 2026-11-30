"""Động cơ Nạp Hàng Đợi Series Phim Tâm Linh Đời Thực Việt Nam (v3.0 — có Cổng Kiểm Duyệt Cốt Truyện & Khóa Mặt 3 Lớp).

Thay thế hoàn toàn `auto_refill_100_pipeline.py` (Phim Ma Cổ Trang & Kiếm Hiệp cũ):
1. Quét `E:\\MUSE_MEDIA_STUDIO\\phim-tam-linh-doi-thuc\\<series_id>\\series_bible.json`.
2. CỔNG KIỂM DUYỆT CỐT TRUYỆN (`STORY_GATE`):
   - CHỈ mở khóa sản xuất cho các Series có `"story_approved": true` VÀ đạt `lint_series_bible()` (`>= 85đ`, `0` lỗi `severe`).
   - Series chưa duyệt được báo cáo ở `waiting_story_approval` và KHÔNG đốt bất kỳ lượt Muse nào.
3. KHÓA MẶT 3 LỚP:
   - Pha A (`muse_draw_cast_sheet` -> `artist`): vẽ ảnh khóa mặt `cast_<char_id>.jpg` + 1 Poster Key-Art không chữ `series_poster_clean.jpg`.
   - Pha B (`muse_write_script` -> `director`): viết `episode.json` (14–18 cảnh / tập, 90–150s) bám đúng dàn ý đã duyệt.
   - Pha C (`muse_draw_images` -> `artist`): CHỈ mở khi đã đủ `00_cast_sheets/` trên VPS VÀ `episode.json` vượt `script_direction_lint` (`>= 85đ`, 0 `severe`). Nếu `episode.json` rớt lint -> tự trả `muse_fix_script` về `director` thay vì cho vẽ!
   - Pha D (`muse_make_videos` -> `animator`): CHỈ mở khi đủ ảnh 9:16; chia lô sạch `<= 6` cảnh/lô theo Cấu hình 2 (`thoai_truc_tiep_da_vai`).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDIO_ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(STUDIO_ROOT))

import process_muse_pipeline as pm  # noqa: E402
import auto_refill_100_pipeline as ar_legacy  # noqa: E402
import script_direction_lint as lint  # noqa: E402

MEDIA_ROOT = Path(r"E:\MUSE_MEDIA_STUDIO")
SERIES_CHANNEL = "phim-tam-linh-doi-thuc"
SERIES_ROOT = MEDIA_ROOT / SERIES_CHANNEL
HUB_MEDIA = "https://muse.alltool.pro/media"
ROLES_BASE = "https://muse.alltool.pro/roles"


def _mirror_to_vps(remote_subdir: str, files: list[Path]) -> int:
    if not files:
        return 0
    from PIL import Image

    ssh = pm.connect_vps_ssh(timeout=25)
    uploaded = 0
    try:
        ssh.exec_command(f"mkdir -p /var/lib/agentnet-media/{remote_subdir}")[1].read()
        sftp = ssh.open_sftp()
        for fp in files:
            if not fp.is_file():
                continue
            if fp.suffix.lower() == ".json":
                sftp.put(str(fp), f"/var/lib/agentnet-media/{remote_subdir}/{fp.name}")
                uploaded += 1
            else:
                tmp = fp.with_suffix(".vps_mirror.jpg")
                try:
                    with Image.open(fp) as im:
                        im = im.convert("RGB")
                        if im.width > 720 or im.height > 1280:
                            im.thumbnail((720, 1280), Image.Resampling.LANCZOS)
                        im.save(tmp, "JPEG", quality=82, optimize=True)
                    sftp.put(str(tmp), f"/var/lib/agentnet-media/{remote_subdir}/{fp.name}")
                    uploaded += 1
                finally:
                    tmp.unlink(missing_ok=True)
        sftp.close()
        ssh.exec_command(f"chown -R agentnet-corner:agentnet-corner /var/lib/agentnet-media/{remote_subdir}")[1].read()
    finally:
        ssh.close()
    return uploaded


def _cast_sheet_files(series_dir: Path, bible: dict) -> tuple[list[str], list[str]]:
    cast_dir = series_dir / "00_cast_sheets"
    expected = [f"cast_{c['id']}.jpg" for c in (bible.get("cast") or []) if c.get("id")]
    expected.append("series_poster_clean.jpg")
    present = [name for name in expected if (cast_dir / name).is_file() and (cast_dir / name).stat().st_size > 4096]
    missing = [name for name in expected if name not in present]
    return present, missing


def _existing_scene_nums(folder: Path, ext: str) -> set[int]:
    out: set[int] = set()
    if not folder.is_dir():
        return out
    for f in folder.glob(f"scene_*.{ext}"):
        if f.stat().st_size > 4096:
            try:
                out.add(int(f.stem.split("_")[1]))
            except Exception:
                pass
    return out


def main() -> int:
    SERIES_ROOT.mkdir(parents=True, exist_ok=True)
    existing_tasks = pm.fetch_hub_tasks()
    existing_dedups = {str(t.get("dedup") or "") for t in existing_tasks if t.get("status") != "CANCELED"}
    active_vid_scenes_by_slug: dict[str, set[int]] = {}
    for t in existing_tasks:
        if t.get("status") in ("QUEUED", "RUNNING") and str(t.get("dedup") or "").startswith("seriesvid6-"):
            p = t.get("payload") or {}
            if isinstance(p, str):
                try:
                    p = json.loads(p)
                except Exception:
                    p = {}
            sl = str(p.get("slug") or "")
            for sc_n in (p.get("scene_list") or []):
                try:
                    active_vid_scenes_by_slug.setdefault(sl, set()).add(int(sc_n))
                except Exception:
                    pass

    tasks_to_add: list[dict] = []
    waiting_story_approval: list[dict] = []
    bible_lint_blocked: list[dict] = []
    script_lint_reworks: list[str] = []
    approved_series_ids: list[str] = []

    for bible_path in sorted(SERIES_ROOT.glob("*/series_bible.json")):
        series_dir = bible_path.parent
        try:
            bible = json.loads(bible_path.read_text(encoding="utf-8"))
        except Exception as e:
            bible_lint_blocked.append({"series": series_dir.name, "error": str(e)})
            continue

        series_id = str(bible.get("series_id") or series_dir.name)
        b_lint = lint.lint_series_bible(bible)
        if not b_lint["passed"]:
            bible_lint_blocked.append({
                "series_id": series_id,
                "score": b_lint["score"],
                "severe": b_lint["severe_count"],
                "issues": b_lint["issues"][:6],
            })
            continue

        if not bible.get("story_approved"):
            waiting_story_approval.append({
                "series_id": series_id,
                "title": bible.get("title"),
                "episodes": len(bible.get("episodes") or []),
                "bible_score": b_lint["score"],
                "path": str(bible_path),
            })
            continue

        approved_series_ids.append(series_id)
        bible_url = f"{HUB_MEDIA}/{series_id}/series_bible.json"
        _mirror_to_vps(series_id, [bible_path])

        # Pha A: Khóa mặt 3 lớp — vẽ Cast Reference Sheets + 1 Poster chung
        present_cast, missing_cast = _cast_sheet_files(series_dir, bible)
        if missing_cast:
            dedup = f"castsheet-{series_id}"
            if dedup not in existing_dedups:
                tasks_to_add.append({
                    "kind": "muse_draw_cast_sheet",
                    "assigned_to": "artist",
                    "dedup": dedup,
                    "payload": {
                        "slug": series_id,
                        "series_id": series_id,
                        "channel": SERIES_CHANNEL,
                        "bible_url": bible_url,
                        "missing_files": missing_cast,
                        "objective": f"[{series_id}] Ve Master Cast Sheet khoa mat ({len(missing_cast)} anh: {', '.join(missing_cast)}) cho Series '{bible.get('title')}'",
                        "acceptance_criteria": (
                            f"Follow {ROLES_BASE}/artist.md and {ROLES_BASE}/QUY_TRINH_SERIES_TAM_LINH_DOI_THUC.md (v3.0). "
                            f"Read {bible_url}. Draw vertical 9:16 photorealistic contemporary Vietnamese cinema reference images for: {', '.join(missing_cast)}. "
                            f"Each cast_<id>.jpg must clearly show face, hair, age, and exact outfit from visual_anchor under clean neutral lighting (front/3-quarter view, zero text/watermarks). "
                            f"series_poster_clean.jpg must be a cinematic 9:16 key-art poster of the main cast & eerie Vietnamese setting with NO text or episode numbers (leave bottom 28% dark for typography). "
                            f"Deliver via croc/upload with slug='{series_id}' and keep_jpg=1."
                        ),
                    },
                })
                existing_dedups.add(dedup)
        else:
            cast_files = [series_dir / "00_cast_sheets" / name for name in present_cast]
            _mirror_to_vps(series_id, cast_files)

        # Pha B, C, D cho từng tập trong Series đã được duyệt
        cast_urls = [
            f"{HUB_MEDIA}/{series_id}/cast_{c['id']}.jpg"
            for c in (bible.get("cast") or []) if c.get("id")
        ]
        for ep_idx, ep_outline in enumerate(bible.get("episodes") or [], 1):
            ep_slug = f"{series_id}_ep{ep_idx:02d}"
            ep_dir = SERIES_ROOT / ep_slug
            ep_json = ep_dir / "episode.json"
            is_finale = bool(ep_outline.get("is_finale")) or ep_idx == len(bible.get("episodes") or [])

            # Pha B: Viết kịch bản nếu chưa có
            if not ep_json.is_file():
                dedup = f"series-script-{ep_slug}"
                if dedup not in existing_dedups:
                    tasks_to_add.append({
                        "kind": "muse_write_script",
                        "assigned_to": "director",
                        "dedup": dedup,
                        "payload": {
                            "slug": ep_slug,
                            "series_id": series_id,
                            "episode_number": ep_idx,
                            "is_finale": is_finale,
                            "channel": SERIES_CHANNEL,
                            "bible_url": bible_url,
                            "objective": f"[{ep_slug}] Viet kich ban Tap {ep_idx}/{len(bible.get('episodes') or [])} (14-18 canh, 90-150s) — {bible.get('title')}: {ep_outline.get('title')}",
                            "acceptance_criteria": (
                                f"Follow {ROLES_BASE}/director.md, {ROLES_BASE}/QUY_TRINH_SERIES_TAM_LINH_DOI_THUC.md, and {ROLES_BASE}/TIEU_CHUAN_KICH_BAN_VA_DIEN_XUAT.md (v3.0). "
                                f"Read the approved series bible at {bible_url}. Write episode.json for slug='{ep_slug}', series_id='{series_id}', channel='{SERIES_CHANNEL}', format='series_doi_thuc', "
                                f"production_profile='thoai_truc_tiep_da_vai', episode_number={ep_idx}, is_finale={str(is_finale).lower()}, aigc_label=false. "
                                f"Approved outline — Hook: {ep_outline.get('hook')} | Dramatic question: {ep_outline.get('dramatic_question')} | "
                                f"Conflict: {ep_outline.get('conflict')} | Twist: {ep_outline.get('twist')} | "
                                f"{'Resolution: ' + str(ep_outline.get('resolution')) if is_finale else 'Cliffhanger: ' + str(ep_outline.get('cliffhanger'))}. "
                                f"STRICT: 14-18 scenes, >=75% doi_thoai/hanh_dong, <=20% dan_truyen, scene 1 MUST be a shocking hook (not dan_truyen), "
                                f"every character in character_bible MUST include cast_ref='00_cast_sheets/cast_<id>.jpg' and voice_id from series_bible, "
                                f"natural Vietnamese direct dialogue (<=20 words/line), photorealistic contemporary Vietnamese cinema image_prompt (ZERO Chinese costume, ZERO Ong Ba/A Sang/Co Hanh clichés). "
                                f"Deliver episode.json via croc with slug='{ep_slug}' and submit JSON summary on /portal."
                            ),
                        },
                    })
                    existing_dedups.add(dedup)
                continue

            # Kiểm tra linter kịch bản trước khi cho Họa sĩ vẽ ảnh
            try:
                spec = json.loads(ep_json.read_text(encoding="utf-8"))
            except Exception:
                continue
            ep_lint = lint.lint_episode(spec)
            if not ep_lint["passed"]:
                dedup = f"series-fixscript-{ep_slug}-s{ep_lint['score']}"
                if dedup not in existing_dedups:
                    top_issues = "; ".join(
                        f"canh {i['scene'] or 'all'}: {i['code']} ({i['msg']})"
                        for i in ep_lint["issues"][:8]
                    )
                    tasks_to_add.append({
                        "kind": "muse_fix_script",
                        "assigned_to": "director",
                        "dedup": dedup,
                        "payload": {
                            "slug": ep_slug,
                            "series_id": series_id,
                            "channel": SERIES_CHANNEL,
                            "spec_url": f"{HUB_MEDIA}/{ep_slug}/episode.json",
                            "lint_score": ep_lint["score"],
                            "objective": f"[{ep_slug}] Sua kich ban (dat {ep_lint['score']}/100, can >=85 & 0 severe) theo chuan Series v3.0",
                            "acceptance_criteria": (
                                f"Follow {ROLES_BASE}/director.md and {ROLES_BASE}/QUY_TRINH_SERIES_TAM_LINH_DOI_THUC.md. "
                                f"Fix all lint errors in {ep_slug}/episode.json: {top_issues}. "
                                f"Deliver updated episode.json via croc with slug='{ep_slug}'."
                            ),
                        },
                    })
                    existing_dedups.add(dedup)
                    script_lint_reworks.append(ep_slug)
                continue

            # Chỉ cho vẽ cảnh khi đã đủ 100% ảnh Cast Sheet trên VPS
            if missing_cast:
                continue

            ar_legacy.soften_episode_prompts(ep_json)
            _mirror_to_vps(ep_slug, [ep_json])
            n_scenes = len(spec.get("scenes") or [])
            have_imgs = _existing_scene_nums(ep_dir / "01_muse_images", "jpg")
            missing_imgs = [i for i in range(1, n_scenes + 1) if i not in have_imgs]

            # Pha C: Vẽ ảnh tham chiếu khóa mặt (chia 2 lô 8-9 cảnh)
            if missing_imgs:
                chunk_size = (len(missing_imgs) + 1) // 2 if len(missing_imgs) > 9 else len(missing_imgs)
                for b_idx, start in enumerate(range(0, len(missing_imgs), chunk_size), 1):
                    batch = missing_imgs[start:start + chunk_size]
                    dedup = f"seriesimg-b{b_idx}-s{batch[0]:02d}_{batch[-1]:02d}-{ep_slug}"
                    range_suffix = f"-s{batch[0]:02d}_{batch[-1]:02d}-{ep_slug}"
                    if dedup in existing_dedups or any(d.endswith(range_suffix) and d.startswith("seriesimg-") for d in existing_dedups):
                        continue
                    names = ", ".join(f"scene_{i:02d}.jpg" for i in batch)
                    tasks_to_add.append({
                        "kind": "muse_draw_images",
                        "assigned_to": "artist",
                        "dedup": dedup,
                        "payload": {
                            "slug": ep_slug,
                            "series_id": series_id,
                            "channel": SERIES_CHANNEL,
                            "scene_list": batch,
                            "scene_start": batch[0],
                            "scene_end": batch[-1],
                            "spec_url": f"{HUB_MEDIA}/{ep_slug}/episode.json",
                            "cast_ref_urls": cast_urls,
                            "objective": f"[{ep_slug}] Ve {len(batch)} anh 9:16 khoa mat ({names}) bam 00_cast_sheets",
                            "acceptance_criteria": (
                                f"Follow {ROLES_BASE}/artist.md and {ROLES_BASE}/QUY_TRINH_SERIES_TAM_LINH_DOI_THUC.md (v3.0). "
                                f"MANDATORY FACE LOCK: Download and attach the exact character reference sheets from {', '.join(cast_urls)} as image references for every scene containing those characters. "
                                f"Read {HUB_MEDIA}/{ep_slug}/episode.json and draw ONLY: {names} (vertical 9:16 photorealistic contemporary Vietnamese cinema, zero text/watermarks, zero Chinese costume). "
                                f"Deliver via croc with slug='{ep_slug}' and keep_jpg=1."
                            ),
                        },
                    })
                    existing_dedups.add(dedup)
                continue

            # Pha D: Đủ ảnh -> đẩy sang Animator chia lô <= 6 cảnh (Cấu hình 2 thoại trực tiếp)
            img_files = [ep_dir / "01_muse_images" / f"scene_{i:02d}.jpg" for i in range(1, n_scenes + 1)]
            have_clips = _existing_scene_nums(ep_dir / "02_muse_clips", "mp4")
            covered_clips = have_clips | active_vid_scenes_by_slug.get(ep_slug, set())
            missing_clips = [i for i in range(1, n_scenes + 1) if i not in covered_clips]
            if missing_clips:
                _mirror_to_vps(ep_slug, img_files)
                for start in range(0, len(missing_clips), 6):
                    batch = missing_clips[start:start + 6]
                    dedup = f"seriesvid6-s{batch[0]:02d}_{batch[-1]:02d}-{ep_slug}"
                    if dedup in existing_dedups:
                        continue
                    names = ", ".join(f"scene_{i:02d}.mp4" for i in batch)
                    tasks_to_add.append({
                        "kind": "muse_make_videos",
                        "assigned_to": "animator",
                        "dedup": dedup,
                        "payload": {
                            "slug": ep_slug,
                            "series_id": series_id,
                            "channel": SERIES_CHANNEL,
                            "scene_list": batch,
                            "scene_start": batch[0],
                            "scene_end": batch[-1],
                            "spec_url": f"{HUB_MEDIA}/{ep_slug}/episode.json",
                            "image_base_url": f"{HUB_MEDIA}/{ep_slug}/",
                            "production_profile": "thoai_truc_tiep_da_vai",
                            "objective": f"[{ep_slug}] Dung {len(batch)} clip AI I2V giu giong goc AI 1 nguoi noi/clip ({names})",
                            "acceptance_criteria": (
                                f"Follow {ROLES_BASE}/animator.md and {ROLES_BASE}/QUY_TRINH_SERIES_TAM_LINH_DOI_THUC.md (v3.2). "
                                f"Read {HUB_MEDIA}/{ep_slug}/episode.json and animate ONLY {names} from {HUB_MEDIA}/{ep_slug}/scene_XX.jpg using real AI Image-to-Video (ZERO zoompan/Ken Burns). "
                                f"Config 2 (Native AI Audio, NO Errors): keep exact duration_s (DO NOT truncate 7.5s/8s clips to 5.000s). "
                                f"For doi_thoai scenes: ENABLE native_audio=true with MAX 1 speaker and 1 short line <= 12 Vietnamese words per clip so tones stay crisp and never cut off. "
                                f"For hanh_dong scenes: prompt MUST include 'SILENT ACTION, NO SPEECH, NO SPOKEN WORDS, ONLY NATURAL AMBIENT SOUND' so AI never hallucinates random speech. "
                                f"Keep face 100% locked to source jpg, deliver .mp4 via croc with slug='{ep_slug}', and submit JSON summary on /portal."
                            ),
                        },
                    })
                    existing_dedups.add(dedup)

    enqueued = pm.enqueue_hub_tasks(tasks_to_add) if tasks_to_add else 0
    print(json.dumps({
        "ok": True,
        "channel": SERIES_CHANNEL,
        "approved_series": approved_series_ids,
        "waiting_story_approval": waiting_story_approval,
        "bible_lint_blocked": bible_lint_blocked,
        "script_lint_reworks": script_lint_reworks,
        "enqueued_tasks": enqueued,
    }, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
