# Sa Bàn Làng Quê · `channels/sa-ban-lang-que/`

Nhánh `feat/kenh-sa-ban-lang-que`, tách từ khuôn `feat/nha-may` ngày 2026-12-01.
Kênh tham khảo: **Mimi ngủ quên** (https://www.facebook.com/share/r/18yTeAToqb/?mibextid=wwXIfr).
Sổ chung: tab `K_SA_BAN_LANG_QUE` trong Google Sheet *Nhà máy nội dung AI*.

## Cấu trúc đủ 5 phòng ban

- Tầng 1–5 chi tiết tại [phong_ban/README.md](phong_ban/README.md).
- Phân tích kênh mẫu & công thức viral: [NGHIEN_CUU.md](NGHIEN_CUU.md) (ứng viên `NC-MIMI-01`).
- Khóa nhân vật & Visual DNA: [character_bible.json](character_bible.json).
- Luật cứng & thang chấm QC 100 điểm: [luat.md](luat.md).
- 3 kịch bản mẫu đầu tiên (8 cảnh × 5s = 40s): `episodes/ep01…ep03/episode.json`.

## Lệnh chạy nhanh (trong thư mục `D:\AI_AGENT\agentnet-corner-kenh-sa-ban-lang-que`)

```powershell
python nha_may/xuong/vong_lam_viec.py sa-ban-lang-que          # xem 5 đề bài của Minh, Tuệ, Mỹ, Phát, Mẫn
python nha_may/xuong/vong_lam_viec.py sa-ban-lang-que --gui    # giao 5 việc cho Muse trên Hub
python nha_may/xuong/vong_lam_viec.py sa-ban-lang-que --thu    # gom kết quả về tab K_SA_BAN_LANG_QUE
python nha_may/xuong/bang_dieu_khien.py sa-ban-lang-que        # dựng dashboard HTML riêng của kênh
```

> Khi đã tạo Fanpage và thư mục duyệt trên máy, điền `fanpage` và `thu_muc_fb_cho_duyet` trong `kenh.json`. Không tự đăng khi chủ page chưa bấm Duyệt trên Telegram (`L012/L056`).
