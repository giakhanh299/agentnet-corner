# Tiền Và Đời — hai workflow được giữ lại

Quyết định của chủ ngày 29/11/2026: giữ nội dung cũ và render AI; bỏ content
Douyin/SRT. Khôi phục người que thành một lựa chọn riêng.

## Ảnh và clip AI theo kịch bản gốc

- Nguồn nội dung: `channels/tien-va-doi/td01_*` đến `td10_*` trên nhánh
  `feat/phim-ma-dan-gian`. Không viết lại hoặc thay bằng phần cắt từ SRT.
- `studio/pipeline/auto_refill_tien_va_doi.py` đồng bộ kịch bản lên VPS,
  giao Muse artist bổ sung ảnh thiếu theo `image_prompt` từng cảnh.
- Bước refill được gọi trong tiến trình con `process_muse_pipeline.py`, được
  nạp mới mỗi chu kỳ; không cần dừng lượt Muse đang chạy để cập nhật daemon.
- `process_muse_pipeline.py` nhận ảnh, giao các cảnh thiếu cho animator
  theo lô tối đa sáu clip; cảnh giữ đúng thứ tự kịch bản.
- `postprod_muse_videos.py` ghép clip, lồng giọng Tiền Và Đời, nhạc và phụ đề;
  xuất sang thư mục chờ xác nhận KENH_001. Auto Studio gọi luồng này mỗi chu kỳ.
- Thư mục media: `E:\MUSE_MEDIA_STUDIO\tien-va-doi`.
- Giới hạn theo yêu cầu 30/11/2026: mỗi ngày Bangkok tối đa **1 video AI**,
  độc lập với **1 video người que**. `daily_ai_limit.py` khóa suốt lượt dựng,
  lưu trạng thái ở `_daily_ai_state.json` và đếm cả QC cũ để chống reset quota.
  Video lỗi trước khi hoàn tất không tiêu lượt; lỗi chuyển kho được thử lại
  từ bản dựng đã xong, không render thêm. Các kênh khác không áp dụng hạn mức này.
- Không tạo ảnh cảnh bằng GPU local thay Muse; giữ cách render AI đang dùng.

## Người que

- Rig, đạo cụ, biểu cảm: `stickman-shorts/src/rig`.
- Tập mẫu: `stickman-shorts/videos/2026-11-15_ep001-cam-dau-lam-viec`.
- Python Manim riêng: `stickman-shorts/.venv-win/Scripts/python.exe`.
- Render cảnh: từ `stickman-shorts`, chạy
  `tools\render.bat videos\2026-11-15_ep001-cam-dau-lam-viec\scene.py StickmanScene`.
- Dựng đầy đủ có giọng, phụ đề, QC: `tools\run_episode.bat` với hai tham số
  là đường dẫn tuyệt đối tới `script.yaml` và thư mục đầu ra riêng trên ổ E.
  Lệnh dùng `auto99.studio_cli`, tự tìm Python Manim đã cài.
- Người que là workflow riêng, không tự đăng. Task Windows `AgentNet-Stickman-Daily`
  chạy 20:30 giờ Bangkok mỗi ngày và kiểm tra lại khi đăng nhập máy.
- `studio/pipeline/daily_stickman.py` lấy lần lượt từ `stickman-shorts/daily_queue.json`,
  tối đa một video thành công/ngày, khóa chống chạy trùng, không lặp lại slug đã xong.
  Render phải exit 0 và QC PASS mới chép sang kho chờ xác nhận KENH_001.
- Hàng đợi ban đầu có 11 bài: mẫu người que gốc và 10 bản chuyển thể giữ nguyên
  lời kể của các bài td01..td10. Hết hàng đợi thì báo thiếu bài, không tự chế nội dung
  hoặc render lại cùng video. Cài lại task bằng `stickman-shorts/tools/install_daily_task.ps1`.

## Mở đầu và nguồn biên kịch cũ — cập nhật 30/11/2026

- Chủ muốn mở bài có câu hỏi gợi tò mò, không đi thẳng vào lời khuyên. Mười
  script td01..td10 đã có `intro_question`, nối trước `narration_body` của cảnh 1.
  Sửa câu mở bị cụt của td07; giữ thứ tự và phần nội dung các cảnh còn lại.
- Báo cáo hậu kỳ KENH_001 lưu `source_spec_sha256`; đổi lời kể phải dựng lại,
  không được bỏ qua chỉ vì đã có MP4 của bản cũ.
- Tìm thấy bộ biên kịch đời trước ở
  `D:\02_CONG_CU\Youtubei-Muti-Channel\Kien-Thuc- Tai-Chinh\src\agents\analyst.py`
  và `storyteller.py`: câu hỏi/tình huống gần gũi, ví dụ đời sống, phân tích rồi
  rút bài học. Đây là kho khác với 10 bài ngắn td01..td10; cần đối chiếu đúng
  video chủ nhắc trước khi thay nguồn nội dung đang dùng. Giữ nguyên dự án cũ.

## Phần đã bỏ

- `k1_srt_*` / `tien-va-doi-srt`: 25 kịch bản đã xóa khỏi worktree nội dung;
  không tìm lại từ cache, không nạp lại khi nhận file cũ, không hậu kỳ tiếp.
- KENH_001 trong bộ reup cũ chuyển sang `self_only`, không có nguồn Douyin;
  tắt mục KENH_001 trong riêng registry reup, chặn cả tải mới lẫn giao việc
  re-render video nguồn còn tồn trên đĩa. Luồng Muse gốc hoạt động độc lập.
- Lịch sử kết quả task và media cũ dùng đối chiếu không phải nguồn nội dung mới.

Đây là cấu hình sản xuất; việc đăng công khai vẫn cần luồng duyệt hiện có.
