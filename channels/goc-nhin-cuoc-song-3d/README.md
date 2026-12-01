# Góc Nhìn Cuộc Sống 3D · `channels/goc-nhin-cuoc-song-3d/`

Nhánh `feat/kenh-goc-nhin-cuoc-song-3d`, tách từ khuôn `feat/nha-may` ngày 2026-12-01.
Chủ đề: **Hoạt hình 3D nhân văn · 5 lát cắt lật góc nhìn cuộc sống (Zack D. Films style, Việt hóa)**. Sổ chung: tab `K_GOC_NHIN_CUOC_SONG_3D` trong Google Sheet *Nhà máy nội dung AI*.

## Vòng làm việc mỗi ngày

```text
1 Minh giao việc → 2 Tuệ soi thị trường → 3 Mỹ sản xuất → 4 Phát xin duyệt & đăng → 5 Mẫn chấm điểm, viết luật
                         ↑_____________________ luật mới quay về Minh ______________________|
```

Chạy: `python nha_may/xuong/vong_lam_viec.py goc-nhin-cuoc-song-3d` (xem trước), thêm `--gui` để giao cho Muse, `--thu` để gom kết quả.

## File trong thư mục này

| File | Việc |
| :--- | :--- |
| `kenh.json` | Cấu hình kênh: fanpage, khổ video, giọng, lịch đăng, số bài/ngày. **Điền `fanpage` và `thu_muc_fb_cho_duyet` khi đã có page.** |
| `luat.md` | Luật riêng của kênh (Mẫn viết, chủ page duyệt). Mỹ đọc trước khi viết. |
| `episodes/<ma_bai>/episode.json` | Kịch bản từng bài, cùng khuôn với kênh Tập Làm Content. |

## Luật chung

- AI làm, người quyết: không bài nào lên page khi chủ page chưa bấm **Duyệt** trên Telegram.
- Chỉ sửa trong `channels/goc-nhin-cuoc-song-3d/` trên nhánh này. Công cụ dùng chung sửa ở `feat/core-shared` hoặc khuôn `feat/nha-may`, rồi `git merge` về đây.
- Không commit media (`.mp4/.wav/.png/.jpg`), token, cookie.
