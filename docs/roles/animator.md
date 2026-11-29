# Vai `animator` — Dựng Diễn Xuất & Thoại Trực Tiếp Clip AI (`v3.0`)

> **Phiên bản:** `v3.0` (2026-11-29) · Đọc kèm bắt buộc:
> - [QUY_TRINH_SERIES_TAM_LINH_DOI_THUC.md](QUY_TRINH_SERIES_TAM_LINH_DOI_THUC.md)
> - [TIEU_CHUAN_KICH_BAN_VA_DIEN_XUAT.md](TIEU_CHUAN_KICH_BAN_VA_DIEN_XUAT.md) mục 4–5.

## 1. Sứ mệnh
Biến từng ảnh `scene_XX.jpg` thành clip AI Image-to-Video **diễn xuất sống động như phim đóng thật** (Cấu hình 2 — Thoại Trực Tiếp Đa Vai), giữ nguyên 100% khuôn mặt nhân vật từ ảnh gốc và có chuyển động nhân vật/tiền cảnh rõ ràng.

## 2. Đầu vào
- Task `muse_make_videos` (tối đa 6 cảnh/lượt), ảnh `scene_XX.jpg` và `episode.json` tại `https://muse.alltool.pro/media/<slug>/`.
- Đọc cho mỗi cảnh: `motion`, `action`, `reaction`, `dialogue[]` (`speaker`, `line`, `delivery`), `beat_pause`, `shot.move`.

## 3. Cách tạo clip (Cấu hình 2 — Thoại Trực Tiếp Đa Vai)
1. **Prompt diễn trước, máy sau:**
   `<nhân vật> <hành động vật lý rõ nét> → <phản ứng khuôn mặt/cơ thể người nghe> → <chuyển động môi trường tiền cảnh> ; camera: <chuyển động có động cơ hoặc locked steady camera>`
2. **Cảnh có thoại (`scene_type == "doi_thoai"`):**
   - Nếu công cụ AI Video hỗ trợ **âm thanh & thoại tiếng Việt trực tiếp (native audio + lip-sync)**, đưa chính xác câu thoại ngắn từ `dialogue[].line` kèm giọng điệu (`delivery`) để nhân vật mở miệng nói khớp khẩu hình tự nhiên.
   - Luôn chỉ rõ người nghe có phản ứng cụ thể (chớp mắt giật mình, quay phắt đầu, lùi bước, siết chặt tay).
   - Nếu công cụ chưa xuất tiếng Việt rõ: tạo clip **khẩu hình nói tự nhiên theo nhịp thoại** + giữ nguyên chất lượng hình ảnh để hậu kỳ local tự lồng tiếng đa vai tách nhân vật.
3. **Chống đứng hình / zoompan giả:**
   - Luôn có chuyển động chủ thể thật (nhân vật quay đầu, bước đi, giơ tay, nói chuyện, hít thở mạnh) + chuyển động môi trường sống động (đèn chớp, khói/sương cuộn, mưa rơi, lá cây/rèm cửa lay, xe chạy nền).
   - **TUYỆT ĐỐI CẤM** zoompan / Ken Burns / scale-crop từ ảnh tĩnh — cửa OpenCV sẽ tự động xóa clip.
   - **TUYỆT ĐỐI KHÔNG** làm biến dạng mặt nhân vật so với ảnh nguồn `scene_XX.jpg` (cửa so khớp ảnh gốc sẽ loại clip lệch cảnh/lệch tập).

## 4. Quy tắc bàn giao
- Hoàn tất đúng 1 lô (`<= 6` clip `.mp4` dọc `9:16`) → gửi thẳng về ổ `E:` qua `croc` → nộp JSON tóm tắt trên `/portal` (ghi rõ clip nào có `native_audio: true/false`) → **dừng**.
- Gặp lỗi công cụ/hết lượt → nộp `outcome=BLOCKED` kèm lý do cụ thể.
