# Hồ sơ R&D · Kênh Sa Bàn Làng Quê (`NC-MIMI-01`)

## 1. Nguồn mẫu & phạm vi quan sát

- **Kênh tham khảo:** **Mimi ngủ quên** (Facebook Reels)
- **Link mẫu:** https://www.facebook.com/share/r/18yTeAToqb/?mibextid=wwXIfr
- **Dữ liệu đo thật từ video `18yTeAToqb.mp4` (`D:\AI_AGENT\nha_may_so_chung\rd_videos\`):**
  - Video ID `2219362118931358` — *"Mô hình xóm quê, rơm khô nhuộm vàng cả con đường"* — **1.6M views · 40K reactions**, `31.55s`, `720×1280`, `30fps` (và các tập ghim trên tab Reels đạt `42,4T`, `10,1T`, `3,9T` lượt xem).
  - **Cấu trúc thật đo từ 16 khung hình & audio:**
    - **10–12 cảnh cắt nhanh (~2.5–3s/cảnh):** Liên tục quay cảnh **người thật lắp dựng mô hình mini** — đặt người gánh rơm, chấm cọ lên mái ngói, đặt xe đạp, đặt chó vàng cạnh đống rơm, thả thuyền gỗ xuống ao bèo hoa súng, quét đường rơm vàng, đặt ông lão câu cá, có cả cột điện bê tông làng quê VN.
    - **Âm thanh & chữ:** Không đốt phụ đề dày; nhạc nền thư giãn + 1 câu thoại nữ nhẹ ở giây `11–17s` mời xem mô hình & thả tim.
    - **Kỹ thuật tái tạo bằng AI:** Dùng AI vẽ ảnh **photorealistic như người thật lắp dựng mô hình mini** (`artist`) + AI I2V tạo chuyển động tay lắp đặt & nước/rơm sống động (`animator`). Khác hẳn kênh 3D hoạt hình `goc-nhin-cuoc-song-3d`.

## 2. Giải mã công thức hút view (từ 9 thumbnail mẫu)

| Yếu tố | Biểu hiện quan sát được | Tác dụng giữ chân |
| :-- | :-- | :-- |
| **1. Không gian xưởng thật** | Phòng trắng sáng tự nhiên, ánh nắng dịu từ cửa sổ bên/sau, bàn gỗ lớn | Tạo cảm giác "người thật làm thủ công tại nhà", không bị giả kiểu AI 100% |
| **2. Nhân vật khóa cứng** | Cô gái Việt tóc buộc nửa/đuôi ngựa, kính gọng mảnh, áo thun trắng trơn, cúi xuống tỉ mỉ | Người xem lướt qua nhận ra ngay kênh quen mặt |
| **3. Hook 0–3s "Bàn tay khổng lồ"** | Cảnh cận bàn tay thật đặt/nhấc mô hình tí hon (con vịt, con trâu, người nông dân) hoặc người thợ đang chỉnh bàn sa bàn | Đánh vào sự tò mò tỉ lệ "khổng lồ – tí hon" ngay giây đầu |
| **4. Sa bàn làng quê Việt sống động** | Đồng lúa chín vàng, bờ ruộng bùn, sông uốn lượn có nước chảy, cầu nhỏ, nhà ngói ba gian, cây đa, cây hoàng yến vàng rực, lũy tre, đàn trâu, đàn vịt, thuyền | Gợi ký ức quê hương Việt Nam, xem chữa lành, dễ lưu & chia sẻ |

## 3. Ánh xạ sang dây chuyền Nhà máy AI

| Bước sản xuất | Công cụ trong repo | Ghi chú kỹ thuật |
| :-- | :-- | :-- |
| Viết kịch bản 8 cảnh (40s) | `nha_may/xuong/vong_lam_viec.py` + Muse `director` | Mỗi tập xoay quanh **1 khoảnh khắc làng quê** + 1 hành động bàn tay ở cảnh 1–2 |
| Khóa nhân vật & bối cảnh | `character_bible.json` + Muse `artist` (9:16) | Bắt buộc bám mô tả thợ nữ áo thun trắng + phòng trắng sáng + sa bàn Việt |
| Tạo chuyển động AI | Muse `animator` (AI I2V thật) | Chuyển động nước chảy, khói bếp, trâu đi, vịt bơi, bàn tay đặt nhẹ. **Cấm zoompan giả** |
| Giọng & âm thanh | `studio/voice.py` (`phonui`), `assets/sfx/` (`water`, `rain`, `leaves_wind`, `night_creatures`), `studio/curiosity_music.py` | Ưu tiên tiếng động thiên nhiên (ASMR) + nhạc nhẹ, lời dẫn ngắn ≤ 12 chữ/cảnh hoặc để im cảm nhận |
| Ghép & QC | `studio/assemble_episode.py`, `bridges/qc_engine.py`, `auto99/qc_verify.py` | Chuẩn 1080×1920, -15 LUFS, không watermark/chữ rác |
| Duyệt 1 chạm | `auto99/telegram_gate.py` / `@Box_man1_bot` | Tuyệt đối không tự đăng (`L012/L056`) |
