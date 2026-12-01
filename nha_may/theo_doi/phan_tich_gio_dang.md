# Phân tích giờ đăng & phương án kiểm soát 12 kênh hiện tại

> **Nguồn dữ liệu:** Đọc trực tiếp (chỉ đọc, `L060`) từ `D:\0.1_FACE_BOOK\fanpage-control-center-v2.0\config\channels.json`, `system.json`, `fanpage_autopilot.db` và `videos_upload\` ngày 01/12/2026.

## 1. 4 điểm nghẽn tìm thấy ngay lúc này

1. **Tắc đầu ra đăng bài (`BitBrowser API is offline`):**
   - Toàn bộ 752 dòng lịch sử trong `fanpage_autopilot.db` từ 13/10 đến 01/12 chưa ghi nhận thêm lượt `POSTED_VERIFIED` nào; gần đây liên tục lỗi `BitBrowser API is offline` (211+ lần trên `KENH_001, 003, 004, 005, 007, 010`) và `Video file missing / removed from ready folder` (167+ lần).
2. **Dồn cục giờ đăng buổi trưa & chiều tối:**
   - **11/12 kênh** đều đặt slot video vào đúng 2,5 tiếng **`11:00 – 13:30`** (`11:00, 11:15, 11:20, 11:30, 11:45, 12:00, 12:15, 12:30, 12:45, 13:15, 13:30`).
   - **12/12 kênh** đặt slot ảnh dồn vào **`17:00 – 19:50`** cách nhau đúng 15 phút, trong khi `system.json` chỉ cho `max_workers: 3`, `max_profile_concurrency: 1`.
3. **Đụng `quiet_hours` (`22:30 – 08:00`):**
   - `KENH_010` (`Người Đưa Tin 24H`) đặt slot **`07:00`** nhưng `quiet_hours` chặn tới `08:00` mới chạy.
   - Hai kênh mới (`sa-ban-lang-que` `06:30`, `goc-nhin-cuoc-song-3d` `07:00`) cũng cần dời slot sáng sang **`08:15` / `08:30`** (hoặc rút `quiet_hours_end` về `06:00`) để không bị kẹt.
4. **3 kênh đang bật `active: True` nhưng rỗng kho `03_CHUAN_BI_UP = 0` + số liệu view chưa về DB (`daily_metrics` = null):**
   - `KENH_002 Bật Phim Lên` (`0`), `KENH_009 Mindset Simp` (`0`), `KENH_010 Người Đưa Tin 24H` (`0` ở `03_CHUAN_BI_UP`, kẹt `3` ở `03_CHO_DUYET`).

## 2. Đề xuất tái phân bổ khung giờ đăng (dàn đều, đúng tệp khán giả Việt Nam)

*(Lưu ý: giữ nguyên không tự sửa `D:\0.1_FACE_BOOK` theo luật `L060`; bảng này để bạn duyệt và để Muse Research đối chiếu tiếp)*

| Cụm khung giờ (giờ VN) | Nhóm kênh phù hợp | Lý do & dãn tải (`max_workers=3`) |
| :-- | :-- | :-- |
| **Sáng (`08:05 – 09:30`)** *(thoát `quiet_hours` 08:00)* | `KENH_010` (tin tức `08:05`), `KENH_001` (tài chính `08:30`), `sa-ban-lang-que` (`08:45`), `goc-nhin-cuoc-song-3d` (`09:15`) | Đón giờ đi làm / uống cà phê sáng; né kẹt 07:00 |
| **Trưa (`11:15 – 13:30`)** *(giảm từ 11 kênh xuống 5–6 kênh)* | `KENH_008` (`11:20`), `KENH_003` (`11:45`), `KENH_004` (`12:15`), `KENH_010` (`12:30`), `KENH_009` (`13:00`), `KENH_011` (`13:30`) | Giờ nghỉ trưa: kiến thức ngắn, review sách, cổ nhân, tâm lý |
| **Chiều – Tối sớm (`17:15 – 19:30`)** | `KENH_008` (`17:25`), `KENH_010` (`18:00`), `sa-ban-lang-que` (`17:45`), `goc-nhin-cuoc-song-3d` (`18:30`), `KENH_006` (`19:00`), `KENH_007` (`19:20`) | Giờ tan tầm, giải trí nhẹ, chữa lành, truyện ngắn |
| **Tối muộn (`20:00 – 22:00`)** *(đang bỏ trống)* | `KENH_012` (`20:00`), `KENH_005` Cày Phim (`20:30`), `KENH_002` Bật Phim Lên (`21:00`), `KENH_008` (`20:25`), `goc-nhin-cuoc-song-3d` (`21:30`) | Khung vàng xem phim dài (`KENH_005/002`), kể chuyện đêm (`KENH_012`) |

## 3. Lịch trình kiểm soát ngay (không tạo video mới)

1. **Phía máy PC (cần bạn xác nhận/mở):** kiểm tra BitBrowser (`127.0.0.1:54346`) và dọn các job trỏ tới file đã xóa để giải phóng 9 kênh đang có sẵn `5–10` video trong `03_CHUAN_BI_UP`.
2. **Phía Muse có sẵn (giao qua Hub `:8110`):**
   - `research` (Tuệ): phân tích lại hiệu quả khung giờ theo từng ngách 12 kênh + 2 kênh mới, đề xuất bộ slot tách nhau ≥ 20 phút.
   - `verify` (Phát/Mẫn): rà lỗi và phân loại kho `02_MOI_RENDER_CHO_XAC_NHAN` (46 video trên các kênh) + `99_FAILED` (36 video), ưu tiên bù kho kịch bản cho `KENH_002`, `KENH_009`, `KENH_010`.
