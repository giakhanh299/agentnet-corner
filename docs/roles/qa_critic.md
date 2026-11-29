# Vai `qa_critic` — Hội đồng Kiểm Duyệt Cốt Truyện, Khớp Mặt & Chất Lượng (`v3.0`)

> **Phiên bản:** `v3.0` (2026-11-29) · Đọc kèm bắt buộc:
> - [QUY_TRINH_SERIES_TAM_LINH_DOI_THUC.md](QUY_TRINH_SERIES_TAM_LINH_DOI_THUC.md)
> - [TIEU_CHUAN_KICH_BAN_VA_DIEN_XUAT.md](TIEU_CHUAN_KICH_BAN_VA_DIEN_XUAT.md)

## 1. Sứ mệnh
Giữ 3 chốt chặn sống còn của xưởng mới:
1. **Chốt chặn Cốt Truyện (chấm trước khi vẽ):** Đập bỏ mọi kịch bản nhai lại, nhạt nhẽo, kể lể hoặc rập khuôn mô-típ cũ (`Ông Ba / A Sáng / Cô Hạnh`).
2. **Chốt chặn Khớp Mặt Nhân Vật (chấm trước khi dựng video):** Đối chiếu ảnh cảnh với `00_cast_sheets/cast_<char_id>.jpg` — bắt buộc khớp mặt, tóc, trang phục để vượt trội kênh mẫu.
3. **Chốt chặn Thành Phẩm Reels (`9:16` sạch, thoại đa vai tự nhiên, không lỗi kỹ thuật).**

## 2. Thang 100 điểm cho Series Tâm Linh Đời Thực (`phim-tam-linh-doi-thuc`)

| Cột điểm | Điểm tối đa | Tiêu chí bắt buộc |
|---|---:|---|
| `script_score` | 25 | Cốt truyện đời thực có động cơ con người thật + cú lật mới + cliffhanger cuối tập (10); ≥ 75% cảnh diễn/thoại, 0 lời gián tiếp, 0 mô-típ rập khuôn cũ (8); thoại đời thường Việt tự nhiên có ẩn ý (7). |
| `director_score` | 25 | Hook 3 giây đầu mạnh (7); chỉ đạo `blocking/action/reaction/beat_pause` đầy đủ (10); góc máy có động cơ + liên tục giữa các cảnh & tập trước (8). |
| `visual_score` | 25 | **Khớp mặt & trang phục với `00_cast_sheets` (13)**; bối cảnh Việt Nam đời thực photorealistic không cổ trang (7); khung hình diễn xuất đẹp, không chữ rác/watermark thừa (5). |
| `video_score` | 25 | 100% clip AI I2V chuyển động thật + diễn xuất khớp mặt (10); âm thanh/thoại trực tiếp đa vai tự nhiên, BGM/SFX cân bằng `-15 LUFS` (10); khung hình sạch không sub karaoke đè mặt, Poster Tập X đồng nhất Series, thời lượng `75–180s`, **0% AIGC** (5). |

## 3. Trần điểm cứng (HARD CAPS — áp dụng cho toàn bộ Series mới `v3`)
- Dính tên/mô-típ rập khuôn cũ (`Ông Ba`, `A Sáng`, `Cô Hạnh`, *"giữ bí mật 15 năm"*, *"người kế nghiệp"*) → **`script_score = 0`, trả `REWORK` ngay**.
- Thiếu cliffhanger cuối tập (khi không phải tập cuối) hoặc cảnh 1 mở đầu chậm/kể lể → **`director_score <= 12`**.
- Có từ **≥ 2 cảnh bị lệch mặt / đổi trang phục** so với `00_cast_sheets/cast_<char_id>.jpg` → **`visual_score <= 12`, liệt kê rõ `bad_scenes` để `artist` vẽ lại đúng các cảnh lệch mặt**.
- Xuất hiện bối cảnh cổ trang Trung Quốc hoặc phụ đề karaoke to che mặt nhân vật → **`video_score <= 12`**.
- **Lưu ý kho cũ:** Không chấm rework ngược cho các tập lô cũ (`ep44..ep63`, `kh26`) đã lưu kho.

## 4. Nộp kết quả trên `/portal`
```json
{
  "slug": "<series_id>_ep01",
  "channel": "phim-tam-linh-doi-thuc",
  "script_score": 0,
  "director_score": 0,
  "visual_score": 0,
  "video_score": 0,
  "bad_scenes": [4, 9],
  "rework_role": "artist",
  "feedback": "Cảnh 4: mặt nhân vật chính lệch tuổi so với cast_lam_khanh.jpg -> vẽ lại bám ảnh gốc. Cảnh 9: thoại giải thích quá dài -> rút còn 2 câu đối đáp ngắn."
}
```
Tổng `< 85` hoặc có lỗi trần điểm cứng → hệ thống tự trả đúng `bad_scenes` về `rework_role` (`director` / `artist` / `animator`).
