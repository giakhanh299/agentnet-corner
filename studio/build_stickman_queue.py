"""Prepare the daily Manim queue from approved original finance scripts.

Preserves every narration line, grouping the eleven scenes into five beats.
No source download or automatic rewriting is involved.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ORIGINALS = Path(r"D:\AI_AGENT\agentnet-corner-phim-ma\channels\tien-va-doi")
VIDEOS = REPO / "stickman-shorts" / "videos"
CARDS = {
    1: ["TIỀN ĐI ĐÂU?", "CHI TIÊU THIẾU KẾ HOẠCH", "BA CHIẾC LỌ", "CHIA TIỀN CÓ CHỦ ĐÍCH", "GIỮ TIỀN TỪ VIỆC NHỎ"],
    2: ["BUỒN LÀ MUỐN MUA?", "CẢM XÚC DẪN LỐI", "DỪNG TRƯỚC KHI MUA", "NIỀM VUI KHÔNG CẦN MUA", "MUA TỈNH TÁO HƠN"],
    3: ["NẾU THU NHẬP DỪNG LẠI?", "BIẾN CỐ BẤT NGỜ", "CHUẨN BỊ KHOẢN DỰ PHÒNG", "BẮT ĐẦU TỪNG CHÚT", "CHỦ ĐỘNG HƠN TRƯỚC BIẾN CỐ"],
    4: ["MỘT KHOẢN NHỎ THÌ SAO?", "ĐỀU ĐẶN THEO THỜI GIAN", "TÍCH LŨY TỪ VIỆC NHỎ", "GIỮ THÓI QUEN", "KIÊN NHẪN VỚI KẾ HOẠCH"],
    5: ["TÀI SẢN HAY TIÊU SẢN?", "NHÌN VÀO DÒNG TIỀN", "CÂN NHẮC TRƯỚC KHI MUA", "HIỂU KHOẢN CHI CỦA MÌNH", "TIÊU TIỀN CÓ CHỦ ĐÍCH"],
    6: ["ĐẦU TƯ VÀO ĐÂU?", "KỸ NĂNG Ở LẠI VỚI BẠN", "HỌC VÀ THỰC HÀNH", "DÀNH THỜI GIAN CHO MÌNH", "TÍCH LŨY NĂNG LỰC"],
    7: ["VAY VÌ AI?", "ÁNH NHÌN CỦA NGƯỜI NGOÀI", "NGƯỜI TRẢ NỢ LÀ MÌNH", "SỐNG VỪA TÚI TIỀN", "BÌNH AN HƠN PHÔ TRƯƠNG"],
    8: ["TIỀN ĐÃ ĐI ĐÂU?", "NHỮNG KHOẢN CHI NHỎ", "GHI LẠI MỖI NGÀY", "NHÌN LẠI MỘT TUẦN", "HIỂU TIỀN CỦA MÌNH"],
    9: ["NẾU CHỈ CÓ MỘT NGUỒN THU?", "CHUẨN BỊ THÊM LỰA CHỌN", "BẮT ĐẦU TỪ KỸ NĂNG", "TẬN DỤNG GIỜ RẢNH", "ĐI TỪNG BƯỚC VỮNG VÀNG"],
    10: ["AI ĐANG LÀM CHỦ?", "KIẾM TIỀN VÀ CUỘC SỐNG", "SỨC KHỎE CŨNG QUAN TRỌNG", "GIỮ ĐIỀU MÌNH TRÂN TRỌNG", "TIỀN LÀ PHƯƠNG TIỆN"],
}


def convert(spec: dict, source_slug: str) -> dict:
    scenes = sorted(spec["scenes"], key=lambda s: int(s["id"]))
    if len(scenes) != 11:
        raise ValueError("Expected the approved eleven-scene original format")
    number = int(source_slug[2:4])
    groups = [scenes[:1], scenes[1:4], scenes[4:7], scenes[7:10], scenes[10:]]
    actions = ["surprised_center", "walk_in_sad", "think_to_point", "side_by_side", "wave_payoff"]
    props = [[], ["clock_wall"], ["laptop", "coin_stack"], ["money_bag"], []]
    beats = [{"id": f"beat_{i + 1}", "card_title": CARDS[number][i],
              "spoken": " ".join(s["voiceover"].strip() for s in group),
              "action": actions[i], "props": props[i]} for i, group in enumerate(groups)]
    return {"slug": f"sm_{source_slug}", "title": spec["title"], "template": "stickman",
            "target_channel": "KENH_001", "source_episode": source_slug,
            "voice": "mms", "duration_target_s": 50, "beats": beats}


def build(write: bool = False) -> dict:
    sample = VIDEOS / "2026-11-15_ep001-cam-dau-lam-viec" / "script.yaml"
    entries = [{"slug": "ep001-cam-dau-lam-viec", "title": "Cùng làm 10 tiếng, sao người giàu, người nghèo?", "spec": str(sample)}]
    for path in sorted(ORIGINALS.glob("td*/episode.json")):
        source = json.loads(path.read_text(encoding="utf-8"))
        manifest = convert(source, path.parent.name)
        manifest["source_spec_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        dst = VIDEOS / manifest["slug"] / "script.json"
        if write:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        entries.append({"slug": manifest["slug"], "title": manifest["title"], "spec": str(dst)})
    queue = {"enabled": True, "daily_limit": 1, "local_time": "20:30", "timezone": "Asia/Bangkok", "episodes": entries}
    if write:
        (REPO / "stickman-shorts" / "daily_queue.json").write_text(json.dumps(queue, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return queue


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    queue = build(write=args.write)
    print(json.dumps({"episodes": len(queue["episodes"]), "written": args.write, "daily_limit": 1, "local_time": "20:30"}))
