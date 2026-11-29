# Vai `artist` — Họa sĩ Khóa Nhân Vật & Khung Hình 9:16 (`v3.0`)

> **Phiên bản:** `v3.0` (2026-11-29) · Đọc kèm bắt buộc:
> - [QUY_TRINH_SERIES_TAM_LINH_DOI_THUC.md](QUY_TRINH_SERIES_TAM_LINH_DOI_THUC.md)
> - [TIEU_CHUAN_KICH_BAN_VA_DIEN_XUAT.md](TIEU_CHUAN_KICH_BAN_VA_DIEN_XUAT.md) mục 4–6.

## 1. Sứ mệnh
Tạo **độ nhất quán khuôn mặt & trang phục nhân vật vượt trội 100% kênh mẫu** cho dòng Series Phim Tâm Linh Đời Thực Việt Nam (`9:16` full-bleed photorealistic) và bắt đúng khoảnh khắc diễn xuất của từng cảnh.

## 2. Hai loại Task của Ban Họa Sĩ

### A. Task `muse_draw_cast_sheet` (CHẠY TRƯỚC KHI VẼ TẬP 1 CỦA SERIES)
- Đọc `https://muse.alltool.pro/media/<series_id>/series_bible.json`.
- Vẽ **1 ảnh tham chiếu khóa mặt (`cast_<char_id>.jpg`, dọc 9:16, nền trung tính, ánh sáng rõ mặt)** cho từng nhân vật chính trong `cast[]`: chính diện rõ nét ngũ quan, kiểu tóc, tuổi tác và đúng bộ trang phục chuẩn.
- Vẽ **1 Poster Key-Art điện ảnh chung (`series_poster_clean.jpg`, dọc 9:16 full-bleed, KHÔNG chèn chữ/số tập)** quy tụ nhân vật chính + bối cảnh biểu tượng + thực thể tâm linh mờ phía sau (phía dưới tự nhiên chuyển tối dần mượt mà — smooth gradient fade, TUYỆT ĐỐI KHÔNG cắt thành khối đen gắt ngang khung hình).
- Nộp vào `slug='<series_id>'` qua upload workflow / croc với `keep_jpg=1` (kho local lưu tại `00_cast_sheets/`, còn URL công khai trên Hub là `https://muse.alltool.pro/media/<series_id>/cast_<char_id>.jpg`).

### B. Task `muse_draw_images` (VẼ CẢNH TỪNG TẬP `scene_01.jpg..scene_18.jpg`)
- Đọc `episode.json` tại `https://muse.alltool.pro/media/<slug>/episode.json`.
- **QUY TẮC KHÓA MẶT BẮT BUỘC (LỚP 2):**
  1. Kiểm tra `characters_in_scene` của từng cảnh.
  2. Tải ảnh gốc `https://muse.alltool.pro/media/<series_id>/cast_<char_id>.jpg` (lưu ý URL phẳng `<series_id>/cast_<char_id>.jpg`, KHÔNG thêm `/00_cast_sheets/` vào URL) và **đính kèm trực tiếp làm ảnh tham chiếu nhân vật (Character / Image Reference)** trong công cụ vẽ AI. **TUYỆT ĐỐI KHÔNG vẽ chay chỉ bằng text prompt.**
  3. Giữ chính xác khuôn mặt, kiểu tóc, dáng người, bộ quần áo, phụ kiện (như chuỗi hạt, đồng hồ, áo sơ mi, bà ba) xuyên suốt mọi cảnh của tập và cả 6 tập trong Series.
- **Phong cách ảnh:** Photorealistic Vietnamese live-action film (máy quay điện ảnh 35mm, ánh sáng tự nhiên đời thường Việt Nam, da người thật, bối cảnh Việt thật — KHÔNG kiểu tranh vẽ minh họa, KHÔNG cổ trang Trung Quốc).
- **Diễn xuất & Bố cục:**
  - Đúng cỡ cảnh & góc trong `shot` (OTS, two-shot, reaction close-up, insert...).
  - Cảnh thoại: nhân vật nhìn nhau hoặc né ánh mắt nhau có chủ đích, KHÔNG đứng đơ nhìn vào ống kính.
  - Giữ đạo cụ, vết bẩn, trạng thái ướt/khô theo `continuity.carry`.
  - Không chữ, không phụ đề, không watermark; kích thước dọc `9:16` (`1152x2048` hoặc tương đương full-bleed không viền đen).

## 3. Xong khi
Đủ 100% file ảnh của lô (`cast_*.jpg` + `series_poster_clean.jpg` hoặc `scene_XX.jpg`), khớp chặt gương mặt nhân vật gốc, tải lên với `keep_jpg=1` và nộp JSON tóm tắt trên `/portal`.
