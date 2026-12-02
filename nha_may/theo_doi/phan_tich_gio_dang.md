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

## 2. Số liệu VIEW THẬT 14 ngày theo giờ đăng (`meta_views_14d.json` · 10 page, 126 bài)

> Kéo trực tiếp từ Meta Graph API ngày 02/12/2026 (`19:00`–`20:00`, `11:00`, `09:00`, `07:00` là 4 khung nổ view thật trên hệ thống page của bạn; `14:00` và `08:00` tụt sâu).

| Giờ VN | Số bài | View trung bình / bài | View cao nhất | Tổng view | Kết luận thật |
| :-- | --: | --: | --: | --: | :-- |
| **`11:xx`** | 21 | **`470,9`** | `5.263` | `9.888` | **#1 Mạnh nhất ngày** |
| **`09:xx`** | 9 | **`462,0`** | `4.105` | `4.158` | **#2 Đỉnh sáng (bùng nổ hơn hẳn 08h)** |
| **`19:xx`** | 15 | **`400,4`** | `3.777` | `6.006` | **#3 Đỉnh tối** |
| **`07:xx`** | 6 | **`393,2`** | `870` | `2.359` | **#4 Đỉnh sáng sớm** |
| **`20:xx`** | 7 | `253,1` | `371` | `1.772` | Ổn định cho phim/tâm sự (`KENH_005`, `011`) |
| `12:xx` | 8 | `212,0` | `276` | `1.696` | Trung bình khá |
| `06:xx` | 12 | `173,6` | `236` | `2.083` | Đều cho tin sáng (`KENH_010`) |
| `17:xx` / `18:xx` | 15 / 8 | `119,9` / `122,1` | `272` / `331` | `2.776` | **Yếu hơn hẳn `19:xx` (nên dời sang 19h–20h)** |
| `08:xx` | 6 | **`73,8`** | `241` | `443` | **Trũng sáng** (nên chuyển lên `07:xx` hoặc `09:xx`) |
| **`14:xx`** | 6 | **`39,7`** | `115` | `238` | **Đáy ngày — tránh tuyệt đối** |

**Điểm nổi bật từng page (14 ngày qua):**
- **Mạnh nhất:** `Trí Tuệ Cổ Nhân` (`17.327` views / 15 bài · max `5.263` lúc `11:46`, `4.105` lúc `09:14`, `3.777` lúc `19:xx`).
- **Đều tay:** `Review Sách Có Tâm` (`3.548` views), `Người Đưa Tin 24H` (`2.532` views), `Chuyện 2 Đứa` (`2.435` views), `Vũ Trụ Cày Phim` (`2.435` views), `Tập Làm ConTent` (`2.288` views).
- **Yếu nhất cần sửa content:** `Mindset Simp` (`27` views / 6 bài vì đăng tiếng Anh).

## 3. Khung giờ vàng NHIỀU VIEW (kết hợp số liệu thật + hành vi Reels VN 2025–2026)

> **Lưu ý số liệu thật trên máy (`L016`):** Đã kiểm tra `live_edge_analytics.json` (8 bài tháng 10 đều ghi `0` view) và `analytics_snapshot.json` (`11/11` page lỗi Meta `190/467`), nên hiện **chưa có view-theo-giờ thật của từng page**. Khung dưới đây kết hợp hành vi lướt Reels tại Việt Nam với giới hạn `max_workers=3` để **tối đa lượt xem chứ không đẩy bài vào khung vắng `14:00–16:00`**.

| Thứ tự độ mạnh | Khung giờ (ngày thường) | Cuối tuần (T7–CN) | Nhóm kênh hưởng lợi cao nhất |
| :-- | :-- | :-- | :-- |
| **#1 · Đỉnh cao nhất ngày** | **`19:00 – 22:15`** | **`20:00 – 23:00`** | Phim & truyện dài (`KENH_005`, `002`, `012`), Tâm lý/tình cảm (`KENH_011`, `007`, `009`), 3D nhân văn (`goc-nhin-cuoc-song-3d`), Kiến thức (`KENH_008`) |
| **#2 · Đỉnh nghỉ trưa** | **`11:15 – 13:30`** | **`12:00 – 14:00`** | Tin tức (`KENH_010`), Kiến thức (`KENH_008`), Review sách (`KENH_003`), Cổ nhân (`KENH_004`), Giải trí nhanh (`KENH_006`), Sa bàn (`sa-ban-lang-que`) |
| **#3 · Tan tầm / cơm tối** | **`17:30 – 18:50`** | **`17:30 – 19:00`** | Tin tối (`KENH_010`), Kiến thức (`KENH_008`), Sa bàn (`sa-ban-lang-que`), 3D nhân văn (`goc-nhin-cuoc-song-3d`) |
| **#4 · Sáng đi làm** | **`07:00 – 09:00`** *(cần hạ `quiet_hours_end` về `06:00` mới đăng được trước 08:00)* | **`09:00 – 10:30`** | Tin sáng (`KENH_010`), Tài chính (`KENH_001`), Sa bàn chữa lành (`sa-ban-lang-que`) |

### Nguyên tắc chỉnh lại so với đề xuất rải đều cũ (`2083dfca`)
1. **Không cắt kênh ngắn xuống 1 bài/ngày** và **tránh đặt bài chính vào khung trơ `14:00–16:00`** (như `15:00/15:30` mà `2083dfca` đề xuất cho `KENH_009/007`).
2. **Dồn bài chủ lực vào 2 đỉnh `11:15–13:30` và `19:00–22:15`**, mỗi slot cách nhau **`≥ 15–20 phút`** (với `max_workers=3` vẫn tải mượt, không nghẽn như lúc dồn 11 kênh vào 11h–13h30).
3. **Sửa gấp nguồn đo view thật:** gia hạn token Meta Graph (`error 190/467`) và mở lại `BitBrowser` để sau 7 ngày Mẫn lấy view thật từ `daily_metrics`, chốt giờ nổ view riêng của từng page (vì vài phút đầu sau khi đăng quyết định lực đẩy Reels).

### Đề xuất bảng giờ đăng ưu tiên view cao cho 14 kênh

| Kênh | Giờ đăng đề xuất (giãn `≥ 15–20p`, tránh khung trơ `14h–16h`) |
| :-- | :-- |
| `KENH_010 Người Đưa Tin 24H` | **`08:05`**, **`11:15`**, **`18:05`** *(nếu hạ `quiet_hours_end` về `06:00` thì dời slot sáng thành `07:05`)* |
| `KENH_001 Tiền Và Đời` | **`08:25`**, **`12:35`** |
| `KENH_008 Tập Làm ConTent` | **`11:35`**, **`17:35`**, **`20:25`** *(giữ đủ 3 slot/ngày đúng giờ vàng)* |
| `KENH_003 Review Sách Có Tâm` | **`11:55`** |
| `KENH_004 Trí Tuệ Cổ Nhân` | **`07:05`**, **`09:15`**, **`11:50`**, **`19:20`**, **`20:40`** *(chủ chốt 5 bài/ngày; đã nâng `daily_quota=5`, hạ `quiet_hours_end=06:45`, chuyển hook mở đầu sang Nỗi đau / Sự thật + phân tích sâu)* |
| `KENH_006 Tiểu Wuby` | **`12:55`**, **`19:00`** |
| `sa-ban-lang-que` *(mới)* | **`08:45`**, **`12:35`**, **`17:50`**, **`20:15`** |
| `goc-nhin-cuoc-song-3d` *(mới)* | **`09:05`**, **`13:15`**, **`18:30`**, **`21:15`** |
| `KENH_005 Vũ Trụ Cày Phim` | **`19:30`** *(khung vàng cày phim tối)* |
| `KENH_011 Chuyện 2 Đứa` | **`19:50`** |
| `KENH_002 Bật Phim Lên` | **`20:05`** |
| `KENH_012 Góc Nhỏ Phố Núi` | **`20:45`** *(kể chuyện đêm)* |
| `KENH_007 Chị Oai Quyến Rũ` | **`21:30`** *(thay vì `15:30` khung vắng)* |
| `KENH_009 Mindset Simp` | **`21:50`** *(thay vì `15:00` khung vắng)* |

## 4. Lịch trình kiểm soát ngay (không tạo video mới)

1. **Phía máy PC (cần bạn xác nhận/mở):** kiểm tra BitBrowser (`127.0.0.1:54346`) và dọn các job trỏ tới file đã xóa để giải phóng 9 kênh đang có sẵn `5–10` video trong `03_CHUAN_BI_UP`.
2. **Phía Muse có sẵn (giao qua Hub `:8110`):**
   - `research` (Tuệ): phân tích lại hiệu quả khung giờ theo từng ngách 12 kênh + 2 kênh mới, đề xuất bộ slot tách nhau ≥ 20 phút.
   - `verify` (Phát/Mẫn): rà lỗi và phân loại kho `02_MOI_RENDER_CHO_XAC_NHAN` (46 video trên các kênh) + `99_FAILED` (36 video), ưu tiên bù kho kịch bản cho `KENH_002`, `KENH_009`, `KENH_010`.
