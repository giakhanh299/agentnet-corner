# {{TEN}} · `channels/{{SLUG}}/`

Nhánh `{{NHANH}}`, tách từ khuôn `feat/phong-marketing-muse` ngày {{NGAY}}.
Chủ đề: **{{CHU_DE}}**. Sổ chung: tab `{{TAB}}` trong Google Sheet *Phòng Marketing AI*.

## Vòng làm việc mỗi ngày

```text
1 Minh giao việc → 2 Tuệ soi thị trường → 3 Mỹ sản xuất → 4 Phát xin duyệt & đăng → 5 Mẫn chấm điểm, viết luật
                         ↑_____________________ luật mới quay về Minh ______________________|
```

Chạy: `python marketing/vong_lam_viec.py {{SLUG}}` (xem trước), thêm `--gui` để giao cho Muse, `--thu` để gom kết quả.

## File trong thư mục này

| File | Việc |
| :--- | :--- |
| `kenh.json` | Cấu hình kênh: fanpage, khổ video, giọng, lịch đăng, số bài/ngày. **Điền `fanpage` và `thu_muc_fb_cho_duyet` khi đã có page.** |
| `luat.md` | Luật riêng của kênh (Mẫn viết, chủ page duyệt). Mỹ đọc trước khi viết. |
| `episodes/<ma_bai>/episode.json` | Kịch bản từng bài, cùng khuôn với kênh Tập Làm Content. |

## Luật chung

- AI làm, người quyết: không bài nào lên page khi chủ page chưa bấm **Duyệt** trên Telegram.
- Chỉ sửa trong `channels/{{SLUG}}/` trên nhánh này. Công cụ dùng chung sửa ở `feat/core-shared` hoặc khuôn `feat/phong-marketing-muse`, rồi `git merge` về đây.
- Không commit media (`.mp4/.wav/.png/.jpg`), token, cookie.
