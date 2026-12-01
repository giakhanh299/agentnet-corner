# Giao thức cải tiến · Muse Chính Kiểm Soát & Đội Muse Phụ (v4.1)

> **[CẬP NHẬT TẠM THỜI] CHẾ ĐỘ KHÔNG TẠO VIDEO TRÊN MUSE (`tam_dung_tao_video_muse = true`):**
> Công cụ tạo video/ảnh trên Muse đang lỗi nên **chưa xin thêm Muse mới** và **tạm dừng giao việc tạo clip/ảnh (`artist`, `animator`)**.
> Dùng toàn bộ **25 hồ sơ Muse có sẵn** để làm 4 việc nhẹ, ổn định: **(1) Khảo sát thị trường**, **(2) Kiếm content & viết kịch bản `episode.json`**, **(3) Phân tích video mẫu**, **(4) Theo dõi đăng bài & kiểm soát video hiện hữu**.

Bản nâng cấp rút ra từ dữ liệu thật trên Hub `:8110` (`td08`, `td05`, `ep50`) và 2 kênh mới (`sa-ban-lang-que`, `goc-nhin-cuoc-song-3d`).

## 1. Vai mới: Muse Chính Kiểm Soát Bài Đăng & Video Hiện Hữu

Tách riêng với `db93da63` (đang điều phối xưởng phim dài cũ), nhận lệnh qua `/api/chief/inbox` và bảng điều phối Nhà máy:

1. **Soát kho & video hiện hữu trước khi gửi duyệt:**
   - Kiểm tra kho 7 ngày của từng kênh (`K_SA_BAN_LANG_QUE`, `K_GOC_NHIN_CUOC_SONG_3D`, `K_TAP_LAM_CONTENT_K08`, `K_PHIM_MA_DAN_GIAN`).
   - Đọc `recent_scores` + `rework_episodes` trên Hub, bắt buộc sửa dứt điểm 3 lỗi hệ thống vừa phát hiện:
     1. Thiếu `motion` hoặc `motion` chung chung (`slow push-in` không có hành động chủ thể).
     2. Video bị hụt thời lượng (`td05/td08` chỉ ~25s so với sàn 55s) hoặc mất/cắt phụ đề giữa câu (`2/8–5/8` khung hình).
     3. Nhét cụm phủ định (`no text`, `no watermark`, `no hanfu`) vào `image_prompt` dương — phải tách về `negative_prompt` ở root `episode.json`.
2. **Đóng gói bài đăng & xin duyệt 1 chạm:**
   - Chỉ bài đạt QC ≥ 80/100 điểm (`qc_engine.py` + `qc_verify.py` + chấm chéo) mới được xếp vào hàng chờ duyệt Telegram (`@Box_man1_bot`). Tuyệt đối không tự đăng (`L012/L056`).
3. **Điều phối đội Muse Phụ chống nghẽn:**
   - Giữ cổ chai `animator` luôn thông: chia lô tối đa **5–6 clip AI I2V/lượt** (vì giới hạn 6 clip/lượt của Muse).
   - Kênh nào xong kịch bản mới giao `artist` theo từng lô **4–5 ảnh** (9:16), bám tuyệt đối `character_bible.json`.

## 2. Cơ chế phối hợp Antigravity ⇄ Muse

| Giai đoạn | Antigravity làm | Muse Chính + Muse Phụ làm |
| :-- | :-- | :-- |
| **Mở kênh mới** | Tải & mổ xẻ video mẫu (`yt-dlp`), chốt `character_bible.json`, `kenh.json`, `luat.md`, chia nhỏ 3 tập đầu bằng micro-agent + chấm chéo | Nhận `character_bible.json` + 3 tập mẫu, đóng góp ý kiến cải tiến prompt/SFX, chuẩn hóa sản xuất hàng loạt |
| **Sản xuất hằng ngày** | Python 0-token (`chay.py` 15 phút/lần) + cron 4 lần/ngày xử lý lệnh treo & sửa lỗi code/git | `director` viết `episode.json` mới → `artist` vẽ 9:16 → `animator` dựng clip I2V → `qa_critic/verify` chấm ≥ 80đ → Muse Chính soát tổng thể trước khi gửi duyệt |

## 3. Quân số đề xuất cho cụm kênh mới + kiểm soát

- **Đang có:** 25 hồ sơ Chrome (`Accounts/`), 17 đã gắn vai xưởng phim cũ (`chief` 1, `director` 1, `artist` 6, `animator` 8, `qa_critic` 1), hiện còn 14 task `animator` đang xếp hàng.
- **Xin thêm mức tối ưu (chạy độc lập 2 kênh mới = 8 video/ngày, không tranh lượt xưởng cũ):** **10 Muse**
  - **1 Muse Chính** (`chief` kiểm soát bài đăng & video hiện hữu)
  - **1 Muse Phụ Research/Trend** (`tue`: soi video triệu view + 5 chủ đề mới/ngày)
  - **1 Muse Phụ Biên kịch** (`director/my`: viết `episode.json` theo `character_bible.json`)
  - **2 Muse Phụ Họa sĩ 9:16** (`artist`: 1 chuyên Sa bàn làng quê, 1 chuyên 3D CGI)
  - **4 Muse Phụ Dựng clip I2V** (`animator`: gánh ~72 clip/ngày, mỗi lượt 5–6 clip)
  - **1 Muse Phụ QC & Đo lường** (`verify/qa_critic`: chấm ≥ 80đ + rút luật vào `luat.md`)
## 4. Chia 4 vùng kiểm soát gắn với `giakhanh.xyz` (v4.2)

Trang web hiện có `giakhanh.xyz` (`serve_dashboard.py` cổng `3456` / `online_snapshot.json` + `analytics_snapshot.json`) được nối trực tiếp vào Nhà máy qua `nha_may/theo_doi/cau_noi_giakhanh.py` để chia ranh giới kiểm soát rõ ràng:

| Vùng | Trang / Công cụ | Chuyên kiểm soát gì | Ai phụ trách |
| :-- | :-- | :-- | :-- |
| **1. Vận hành FB & Meta** | `giakhanh.xyz` (`online_snapshot` + `analytics_snapshot`) | Tồn kho `03_CHUAN_BI_UP`, trạng thái publish, token Meta Graph (`error 190/467`), `BitBrowser` | Chủ dự án + `cau_noi_giakhanh.py` (chỉ đọc) |
| **2. Tổng chỉ huy & Duyệt** | `ban_giam_doc.html` + `@Box_man1_bot` | Đèn 🟢🟡🔴 của cả **12 kênh cũ + 2 kênh mới**, báo lỗi đỏ, duyệt bài & `SUA_WF` | Chủ dự án + Muse Chính |
| **3. Nghiên cứu, Content & Soát lịch** | Hub `:8110` (`vong_lam_viec.py`, `trao_doi_muse.py`) | Khảo sát trend, phân tích video mẫu, viết kho kịch bản, tối ưu giờ đăng (tách khỏi `quiet_hours`), rà lỗi `td05/td08/ep50` | Muse Chính + Muse Phụ (chưa tạo video) |
| **4. Kỹ thuật & Code** | Git worktrees + `chay.py` (15p) + cron 4 lần/ngày | Merge/test/push an toàn, chạy `qc_engine` 0-token, sửa code/workflow khi chủ duyệt | Antigravity |
