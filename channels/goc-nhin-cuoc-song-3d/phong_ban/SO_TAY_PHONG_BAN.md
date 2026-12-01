# Tầng 1–2–3–4–5 · Vận hành chi tiết (`goc-nhin-cuoc-song-3d`)

## Tầng 1 · Ban Giám đốc
- Duyệt từng video trước khi đăng qua `@Box_man1_bot` (`L012/L056`).
- Theo dõi đèn & việc cần quyết tại `ban_giam_doc.html`. Điền `fanpage` và `thu_muc_fb_cho_duyet` vào `kenh.json` khi lên page thật.

## Tầng 2 · Phòng Theo dõi
- KPI: **4 Reels/ngày** (`07:00`, `12:00`, `18:00`, `21:00`), kho tối thiểu **28 bài** (7 ngày).
- Đo giữ chân ở 3 mốc: 10s (cặp 1), 30s (cặp 3), 50s (câu chốt).

## Tầng 3 · Phòng R&D & Test/QC
- Mỗi video mới phải qua 2 vòng: (1) Python 0-token (`qc_engine.py`, `qc_verify.py`) kiểm 1080×1920, −15 LUFS, chặn zoompan; (2) Agent chấm chéo (`gemini-4-neon-low` / Muse `verify`) đối chiếu `luat.md`, đạt ≥ 80đ.

## Tầng 4 · Xưởng (5 nhân viên + Đội Agent chia nhỏ)
- **Giai đoạn đầu:** Antigravity chia nhỏ 1 tập/agent (`claude-sonnet-5-5-medium`) viết nhanh lô kịch bản chuẩn 5 cặp; Muse `artist` vẽ theo lô 5 cảnh, `animator` tạo ≤ 5 clip AI I2V/lượt.
- **Vòng hằng ngày:** `Minh` (kho & tránh trùng lát cắt) → `Tuệ` (5 chủ đề đối lập mới) → `Mỹ` (`episode.json` 10 cảnh 50s) → `Phát` (QC + xin duyệt Telegram) → `Mẫn` (đo retention & viết luật).

## Tầng 5 · Kho & Máy móc
- Giọng kể `phonui` (`studio/voice.py`), nhạc `curiosity` (`gain_db: -6`), ghép tập `studio/assemble_episode.py`, SFX từ `assets/sfx/manifest.json` (`rain/*`, `footsteps/*`, `fire_lamp/*`, `night_creatures/*`).
