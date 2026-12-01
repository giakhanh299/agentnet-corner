# Hồ sơ R&D · Kênh Sa Bàn Làng Quê (`NC-MIMI-01`)

## 1. Nguồn mẫu & phạm vi quan sát

- **Kênh tham khảo:** **Mimi ngủ quên** (Facebook Reels)
- **Link mẫu:** https://www.facebook.com/share/r/18yTeAToqb/?mibextid=wwXIfr
- **Dữ liệu quan sát trực tiếp từ ảnh chụp tab Reels bạn gửi:**
  - Các tập ghim & nổi bật đạt lượt xem rất cao: **42,4T (42,4 triệu)**, **10,1T (10,1 triệu)**, **3,9T (3,9 triệu)**, **570K**, **287K**, **54,8K**, **33,2K**, **22,8K**, **21,6K**.
  - **Lưu ý trung thực (`L016`):** Trình duyệt tự động trên máy bị kẹt hộp thoại xác nhận Chrome Remote Debugging nên chưa mở phát trực tiếp link Reel để nghe âm thanh gốc của tập đó; toàn bộ phân tích hình ảnh dưới đây dựa trên **9 ảnh thumbnail Reels thực tế trong ảnh chụp** và quy trình sản xuất sa bàn AI đã kiểm chứng.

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
