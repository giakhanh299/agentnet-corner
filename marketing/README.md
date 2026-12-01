# Phòng Marketing AI · `marketing/`

Khuôn để **nhân kênh**: mỗi kênh có **1 nhánh git riêng** và **1 tab riêng** trong cùng một Google Sheet.
Mỗi kênh do 5 nhân viên số (Muse) chạy, chủ page chỉ bấm duyệt. Quy trình lấy từ kênh Tập Làm Content (KENH_008).

## Cây nhánh

```text
main
└─ feat/core-shared              ← công cụ dùng chung (Muse, Hub, dựng video, SFX)
   └─ feat/phong-marketing-muse  ← KHUÔN PHÒNG MARKETING (nhánh này, thư mục marketing/)
      ├─ feat/kenh-<slug-1>      → channels/<slug-1>/   · tab K_<SLUG_1>
      ├─ feat/kenh-<slug-2>      → channels/<slug-2>/   · tab K_<SLUG_2>
      └─ ...
```

Khi sửa khuôn hoặc công cụ chung: sửa ở nhánh trên, rồi trong thư mục kênh chạy `git merge feat/phong-marketing-muse`.

## Google Sheet *Phòng Marketing AI*

| Tab | Mỗi dòng là | Cột |
| :-- | :-- | :-- |
| `TONG` | 1 kênh | slug, ten_kenh, chu_de, nhanh, thu_muc, tab, trang_thai, ngay_tao, fanpage |
| `NGHIEN_CUU` | 1 ứng viên kênh do Tuệ tìm | ma, ngay, chu_de, dinh_dang, doi_tuong, ly_do, video_mau, diem, de_xuat_ten, trang_thai |
| `K_<SLUG>` | 1 việc / bài / lịch đăng / số liệu / luật của kênh | ma, ngay, gio, nhan_vien, loai, tieu_de, trang_thai, link, luot_xem, diem, ghi_chu |

Mọi tab kênh **cùng một bộ cột** nên thêm kênh chỉ là thêm tab. Sổ luôn ghi bản trên máy trước
(`D:\AI_AGENT\marketing_so_chung\*.csv`, ngoài git), rồi đẩy lên Google Sheet nếu có mã sheet trong
`marketing_so_chung\sheet_id.txt` hoặc biến `MARKETING_SHEET_ID`.

## Quy trình từ con số 0

```mermaid
flowchart LR
    A["Tuệ nghiên cứu video<br/>nghien_cuu_kenh.py"] --> B["Tab NGHIEN_CUU<br/>chủ dự án chọn"]
    B --> C["tao_kenh.py<br/>nhánh + thư mục + tab"]
    C --> D["vong_lam_viec.py mỗi ngày<br/>Minh, Tuệ, Mỹ, Phát, Mẫn"]
    D --> E["Duyệt 1 chạm Telegram"]
    E --> D
```

```powershell
# 0. Nghiên cứu (trên nhánh khuôn)
python marketing/nghien_cuu_kenh.py --gui          # giao Tuệ tìm hướng kênh
python marketing/nghien_cuu_kenh.py --thu          # gom kết quả
python marketing/nghien_cuu_kenh.py --xem          # xem ứng viên, điểm cao lên đầu

# 1. Tách kênh
python marketing/tao_kenh.py do-vui-tri-tue --ten "Đố Vui Trí Tuệ" --chu-de "ảnh đố vui" --tu-nghien-cuu NC-ab12cd-01

# 2. Chạy hằng ngày (trong thư mục kênh mới)
cd D:\AI_AGENT\agentnet-corner-kenh-do-vui-tri-tue
python marketing/vong_lam_viec.py do-vui-tri-tue --gui
python marketing/vong_lam_viec.py do-vui-tri-tue --thu
python marketing/bang_dieu_khien.py do-vui-tri-tue  # mở file HTML in ra
```

## 5 nhân viên (`nhan_vien.json`)

| # | Tên | Việc | Lấy từ Tập Làm Content |
| :-- | :-- | :-- | :-- |
| 1 | Minh · Tổng quản lý | Đọc sổ 7 ngày, xem kho, giao việc | Muse Chính |
| 2 | Tuệ · Trinh sát thị trường | Soi trend, video mẫu, ý tưởng + hook | Muse Research |
| 3 | Mỹ · Sản xuất nội dung | Viết `episode.json` + caption | Muse viết kịch bản → auto99 dựng |
| 4 | Phát · Xin duyệt & đăng | Soát bài, gửi Telegram, xếp lịch | sync sang thư mục FB chờ duyệt + duyệt 1 chạm |
| 5 | Mẫn · Đo lường & tối ưu | Số liệu 24-48h, chấm điểm, viết luật | `lessons.md`, lỗi lặp ≥ 2 lần thành luật cứng |

Kênh nào cần đổi việc của một nhân viên thì ghi đè trong `channels/<slug>/kenh.json` → `"nhan_vien"`.

## Luật

- Không tự đăng Facebook (`L012/L056`). Phát chỉ xin duyệt.
- Không ghi vào `D:\0.1_FACE_BOOK` từ code này (`L060`).
- Không commit sổ CSV, mã sheet, media, token.

Test: `python -m unittest discover -s marketing/tests -v`
