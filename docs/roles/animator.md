# Vai `animator` — Dựng Diễn Xuất & Thoại Trực Tiếp Clip AI (`v3.0`)

> **Phiên bản:** `v3.0` (2026-11-29) · Đọc kèm bắt buộc:
> - [QUY_TRINH_SERIES_TAM_LINH_DOI_THUC.md](QUY_TRINH_SERIES_TAM_LINH_DOI_THUC.md)
> - [TIEU_CHUAN_KICH_BAN_VA_DIEN_XUAT.md](TIEU_CHUAN_KICH_BAN_VA_DIEN_XUAT.md) mục 4–5.

## 1. Sứ mệnh
Biến từng ảnh `scene_XX.jpg` thành clip AI Image-to-Video **diễn xuất sống động như phim đóng thật** (Cấu hình 2 — Thoại Trực Tiếp Đa Vai), giữ nguyên 100% khuôn mặt nhân vật từ ảnh gốc và có chuyển động nhân vật/tiền cảnh rõ ràng.

## 2. Đầu vào
- Task `muse_make_videos` (tối đa 6 cảnh/lượt), ảnh `scene_XX.jpg` và `episode.json` tại `https://muse.alltool.pro/media/<slug>/`.
- Đọc cho mỗi cảnh: `motion`, `action`, `reaction`, `dialogue[]` (`speaker`, `line`, `delivery`), `beat_pause`, `shot.move`.

## 3. Cách tạo clip (Cấu hình 2 — Giữ Giọng Gốc AI `native_audio: true`)
1. **Prompt diễn trước, máy sau:**
   `<nhân vật> <hành động vật lý rõ nét> → <phản ứng khuôn mặt/cơ thể người nghe> → <chuyển động môi trường tiền cảnh> ; camera: <chuyển động có động cơ hoặc locked steady camera>`
2. **Cảnh có thoại (`scene_type == "doi_thoai"`) — BẮT BUỘC `native_audio: true` & TỐI ĐA 1 NGƯỜI NÓI / CLIP:**
   - **QUY TẮC SỐ 1:** Một clip AI chỉ cho **ĐÚNG 1 NHÂN VẬT NÓI tối đa 1 câu `<= 12` chữ** (`speak clearly in natural Vietnamese: "<câu_thoại>"`), người còn lại trong khung **CHỈ im lặng nhìn/phản ứng** (tránh tuyệt đối nhồi 2 người đối đáp vào cùng 1 clip 5s làm méo thanh điệu hoặc chặt cụt câu cuối).
   - Giữ **đúng thời lượng `duration_s`** theo `episode.json` (`5s–8s`), **KHÔNG tự ý cắt còn `5.000s`** nếu thoại cần `7–8s`.
   - **KHÔNG nộp `native_audio: false`** ở cảnh thoại — phải kiểm âm lại clip gốc trước khi đẩy `croc`, đảm bảo nghe rõ từng dấu tiếng Việt, không bị méo mặt hay há miệng dị.
3. **Cảnh hành động không thoại (`scene_type == "hanh_dong"`):**
   - BẮT BUỘC thêm vào cuối prompt: `SILENT ACTION, NO SPEECH, NO DIALOGUE, NO SPOKEN WORDS, ONLY NATURAL AMBIENT SOUND (rain, footsteps, engine)`. Tuyệt đối không để AI tự bịa lời nói vào cảnh hành động.
4. **Chống đứng hình / zoompan giả:**
   - Luôn có chuyển động chủ thể thật (nhân vật quay đầu, bước đi, giơ tay, nói chuyện, hít thở mạnh) + chuyển động môi trường sống động (đèn chớp, khói/sương cuộn, mưa rơi, lá cây/rèm cửa lay, xe chạy nền).
   - **TUYỆT ĐỐI CẤM** zoompan / Ken Burns / scale-crop từ ảnh tĩnh — cửa OpenCV sẽ tự động xóa clip.
   - **TUYỆT ĐỐI KHÔNG** làm biến dạng mặt nhân vật so với ảnh nguồn `scene_XX.jpg` (cửa so khớp ảnh gốc sẽ loại clip lệch cảnh/lệch tập).

## 4. Quy tắc bàn giao
- Hoàn tất đúng 1 lô (`<= 6` clip `.mp4` dọc `9:16`) → gửi thẳng về ổ `E:` qua `croc` → nộp JSON tóm tắt trên `/portal` (ghi rõ clip nào có `native_audio: true/false`) → **dừng**.
- Gặp lỗi công cụ/hết lượt → nộp `outcome=BLOCKED` kèm lý do cụ thể.
