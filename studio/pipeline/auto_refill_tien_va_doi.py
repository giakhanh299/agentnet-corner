"""Keep original KENH_001 scripts in the Muse image -> AI clip workflow.

No downloads, SRT adaptation, script rewriting, or local scene-image generation.
The general harvester schedules missing AI clips once Muse images have arrived.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

import process_muse_pipeline as pm

ROOT = pm.REPO_MA / "tien-va-doi"
MAX_NEW_IMAGE_TASKS = 2


def discover_specs(root: Path = ROOT) -> list[tuple[str, Path, dict]]:
    records = []
    for path in sorted(root.glob("td*/episode.json")):
        if not re.fullmatch(r"td\d{2}_[a-z0-9_]+", path.parent.name):
            continue
        spec = json.loads(path.read_text(encoding="utf-8"))
        if spec.get("source_srt") or spec.get("target_channel") not in (None, "KENH_001"):
            continue
        if not spec.get("scenes"):
            continue
        records.append((path.parent.name, path, spec))
    return records


def plan_image_tasks(records, existing_tasks, media_root: Path):
    planned = []
    for slug, path, spec in records:
        base_dedup = f"museimg-original-{slug}"
        previous = [t for t in existing_tasks if t.get("kind") == "muse_draw_images"
                    and slug in json.dumps(t.get("payload") or {})]
        # Honour earlier image jobs for the same episode instead of duplicating them.
        if any(t.get("status") in ("QUEUED", "RUNNING") or
               (t.get("status") == "SUBMITTED" and float(t.get("completed_at") or 0) > time.time() - 300)
               for t in previous):
            continue
        missing = []
        for scene in spec["scenes"]:
            sid = int(scene["id"])
            image = media_root / "tien-va-doi" / slug / "01_muse_images" / f"scene_{sid:02d}.jpg"
            if not image.is_file() or image.stat().st_size < 4096:
                missing.append(sid)
        if not missing:
            continue
        used = {str(t.get("dedup") or "") for t in existing_tasks}
        dedup = base_dedup
        attempt = 1
        while dedup in used:
            attempt += 1
            dedup = f"{base_dedup}-retry{attempt}"
        url = f"https://muse.alltool.pro/media/{slug}/episode.json"
        planned.append({
            "project": "research", "kind": "muse_draw_images", "assigned_to": "artist",
            "dedup": dedup, "payload": {
                "slug": slug, "channel": "tien-va-doi", "spec_url": url,
                "objective": f"[{slug}] Vẽ ảnh AI theo kịch bản Tiền Và Đời cũ: {spec['title']}",
                "acceptance_criteria": (
                    f"Read {url}. Preserve the approved Vietnamese story and scene order. "
                    f"Create only missing scene IDs {missing}, vertical 9:16, named scene_NN.jpg. "
                    "Follow each scene image_prompt and motion, consistent characters and props; "
                    "make the image explain that scene, not a generic finance background. "
                    "No Douyin/TikTok source footage, no SRT-derived content, no rewriting the story. "
                    "Use the configured artist upload workflow and submit on /portal."
                ),
            },
        })
        if len(planned) >= MAX_NEW_IMAGE_TASKS:
            break
    return planned


def refill_original_workflow() -> dict:
    records = discover_specs()
    tasks = plan_image_tasks(records, pm.fetch_hub_tasks(), pm.MEDIA_ROOT)
    # Mirror all original scripts so existing images can also advance to AI clips.
    from auto_refill_100_pipeline import mirror_specs_to_vps
    mirrored = mirror_specs_to_vps([(slug, path) for slug, path, _ in records])
    if mirrored != len(records):
        raise RuntimeError("Original scripts were not all mirrored; no new work submitted")
    added = pm.enqueue_hub_tasks(tasks) if tasks else 0
    return {"original_scripts": len(records), "mirrored": mirrored, "new_image_tasks": added}


def main() -> None:
    print(json.dumps(refill_original_workflow(), ensure_ascii=False))


if __name__ == "__main__":
    main()
