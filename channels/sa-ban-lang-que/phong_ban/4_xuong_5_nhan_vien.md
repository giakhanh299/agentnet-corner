# Tầng 4 · Xưởng sản xuất · 5 nhân viên (`sa-ban-lang-que`)

Chạy vòng hằng ngày: `python nha_may/xuong/vong_lam_viec.py sa-ban-lang-que --gui` / `--thu`.

| # | Nhân viên (Marketing) | Việc riêng cho kênh Sa Bàn Làng Quê | Phối hợp đội Muse trên Hub |
| :-- | :-- | :-- | :-- |
| **1** | **Minh** · Tổng quản lý | Soi kho 7 ngày (≥ 28 bài), kiểm danh sách bối cảnh đã làm để không trùng, chia chỉ tiêu 4 bài/ngày | `chief` |
| **2** | **Tuệ** · Trinh sát thị trường | Soi trend sa bàn thu nhỏ / ASMR làng quê Việt trên Reels/TikTok/Shorts; đề xuất 5 ý tưởng mới kèm hook bàn tay 0–3s | `research` |
| **3** | **Mỹ** · Sản xuất nội dung | Viết `episode.json` 8 cảnh (40s) + dựng theo `character_bible.json` (khóa mặt thợ, bàn tay 5 ngón, I2V thật) | `director` → `artist` → `animator` |
| **4** | **Phát** · Xin duyệt & đăng | Chạy `qc_engine.py` + `qc_verify.py`, đóng gói caption + hashtag, gửi Telegram xin duyệt 1 chạm | `verify` + `telegram_gate.py` |
| **5** | **Mẫn** · Đo lường & tối ưu | Lấy view & retention 3s đầu (24–48h), chấm điểm từng bối cảnh, ghi luật mới vào `luat.md` | `verify` |
