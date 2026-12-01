# 🏭 Nhà máy nội dung AI · `nha_may/`

Cả dự án chạy như **một nhà máy 5 tầng**. Mỗi tầng chỉ lo một việc và báo cáo lên tầng trên.
Bạn ngồi ở Tầng 1, chỉ cần xem **1 trang tổng** rồi ra quyết định.

```mermaid
flowchart TD
    BGD["1 · BAN GIÁM ĐỐC<br/>bạn quyết, duyệt"]
    TD["2 · PHÒNG THEO DÕI<br/>đèn xanh / vàng / đỏ"]
    RD["3 · PHÒNG R&D<br/>nghiên cứu hướng kênh"]
    QC["3 · PHÒNG TEST / QC<br/>cửa kiểm"]
    SX["4 · XƯỞNG<br/>mỗi kênh 1 dây chuyền"]
    KHO["5 · KHO & MÁY MÓC<br/>công cụ dùng chung"]
    BGD -->|"đặt hàng"| RD --> |"3 bài mẫu"| QC
    QC -->|"≥ 3 mẫu đạt 80 điểm"| BGD
    BGD -->|"mở dây chuyền"| SX
    SX -->|"số liệu"| TD -->|"báo cáo 1 trang"| BGD
    SX -->|"bài xin duyệt"| BGD
    KHO -.-> RD & QC & SX
```

## Thư mục theo tầng

| Tầng | Thư mục | Lệnh chính |
| :-- | :-- | :-- |
| 1 · Ban Giám đốc | `ban_giam_doc/` | `python nha_may/ban_giam_doc/bao_cao_tong.py` → báo cáo 1 trang + trang HTML tổng |
| 1 · Đội Agent phối hợp | `doi_agent/` | Bảng chia việc Antigravity + Muse & chọn model (`cau_hinh_agent.json`) |
| 2 · Phòng Theo dõi | `theo_doi/` | `python nha_may/theo_doi/theo_doi.py` → chấm đèn mọi dây chuyền, ghi tab `THEO_DOI` |
| 3 · Phòng R&D | `rd/` | `python nha_may/rd/nghien_cuu_kenh.py --gui / --thu / --xem` |
| 3 · Phòng Test/QC | `qc/` | `python nha_may/qc/cua_qc.py --lam-mau NC-.. / --thu / --ghi / --kiem` |
| 4 · Xưởng | `xuong/` | `tao_kenh.py` (mở dây chuyền), `vong_lam_viec.py` (5 nhân viên/ngày), `bang_dieu_khien.py` (dashboard kênh) |
| 5 · Kho & Máy móc | `so_chung.py`, `hub.py`, `tai_nguyen.py` + thư mục dùng chung ngoài `nha_may/` | `python nha_may/tai_nguyen.py` (xem công cụ theo tầng), `--kiem` (báo thiếu) |

## Công cụ chia theo tầng (`tai_nguyen.json`)

Công cụ dùng chung (`bridges/`, `studio/`, `auto99/`, `core/`, `assets/`…) **không bị dời chỗ**, vì chúng thuộc
`feat/core-shared` và nhiều nhánh kênh đang import. Danh mục `tai_nguyen.json` xếp từng công cụ vào đúng tầng:

| Tầng | Ví dụ công cụ |
| :-- | :-- |
| 1 · Ban Giám đốc | duyệt Telegram `auto99/telegram_gate.py`, phòng họp Muse `bridges/muse_telegram_council.py`, bảng chief |
| 2 · Theo dõi | `studio/hub_results.py`, gửi lại việc kẹt, nhắc Muse, giới hạn AI/ngày |
| 3 · R&D | tải/phân tích video mẫu `video-pipeline/`, `ggmap_scout.py`, `docs/` |
| 3 · QC | `bridges/qc_engine.py`, `auto99/qc_verify.py`, soát kịch bản, test |
| 4 · Xưởng | dựng tập, giọng, vẽ ảnh, bìa, nhạc, stickman, các pipeline bơm bài |
| 5 · Kho & Máy móc | Hub VPS `core/vps_live/`, gọi Muse, gửi file, `assets/`, sổ chung |

Code mới lấy đường dẫn qua `tai_nguyen.cong_cu("<tên>")`, nên sau này dời file chỉ cần sửa danh mục.

## Cây nhánh

```text
main + feat/core-shared         ← Tầng 5 · Kho & Máy móc (sửa công cụ chung ở đây)
└─ feat/nha-may                 ← Tầng 1, 2, 3 + khuôn dây chuyền (nhánh này)
   ├─ feat/kenh-<slug>          ← Tầng 4 · mỗi dây chuyền mới 1 nhánh
feat/tap-lam-content, feat/phim-ma-dan-gian   ← Tầng 4 · dây chuyền có sẵn (chỉ ghi danh vào sổ)
feat/ggmap-scout                               ← Tầng 3 · thử nghiệm R&D
```

## Google Sheet *Nhà máy nội dung AI*

| Tab | Tầng | Mỗi dòng là |
| :-- | :-- | :-- |
| `BAN_GIAM_DOC` | 1 | 1 dây chuyền / thử nghiệm: slug, tên, tầng, nhánh, thư mục, tab, trạng thái |
| `THEO_DOI` | 2 | 1 dây chuyền / 1 ngày: đã đăng, kho, việc, đèn, cảnh báo |
| `RD` | 3 | 1 ứng viên hướng kênh: chủ đề, video mẫu, điểm, trạng thái (`cho → dang_thu → dat_qc → da_mo`) |
| `QC` | 3 | 1 lần chấm: mẫu R&D / bài / code, điểm, đạt/trượt, ai chấm |
| `K_<SLUG>` | 4 | việc / bài / lịch đăng / số liệu / luật của 1 kênh (mọi kênh chung bộ cột) |

Sổ luôn ghi bản trên máy trước (`D:\AI_AGENT\nha_may_so_chung\*.csv`, ngoài git), rồi mới đẩy lên Sheet nếu có
`nha_may_so_chung\sheet_id.txt` (hoặc biến `NHA_MAY_SHEET_ID`) và lệnh `gsheets`. Đẩy bù: `python nha_may/so_chung.py --day-het`.

## Luật qua các tầng

1. **R&D → Xưởng:** ứng viên cần ≥ 3 mẫu đạt ≥ 80 điểm do Muse vai *verify* chấm. Mẫu không được tự chấm. `tao_kenh.py` chặn nếu chưa qua, trừ khi Ban Giám đốc ghi rõ `--bo-qua-qc`.
2. **Xưởng → Page:** không tự đăng (`L012/L056`). Phát chỉ xin duyệt qua Telegram.
3. **Theo dõi → Ban Giám đốc:** đèn đỏ khi kho hết bài hoặc đã 20h mà chưa đăng; đèn vàng khi kho thiếu, chưa giao việc, việc kẹt.
4. **Sửa công cụ:** chỉ ở Tầng 5 (`feat/core-shared`), rồi các nhánh `git merge`.
5. Không ghi vào `D:\0.1_FACE_BOOK` (`L060`). Không commit sổ, mã sheet, media, token.

## 5 nhân viên mỗi dây chuyền (`xuong/nhan_vien.json`)

1 Minh (tổng quản lý) → 2 Tuệ (trinh sát thị trường) → 3 Mỹ (sản xuất, khuôn `episode.json` của Tập Làm Content)
→ 4 Phát (xin duyệt & đăng) → 5 Mẫn (đo lường, viết luật). Mỗi đề bài tự kèm 20 luật mới nhất của kênh.

## 🤖 Worker tự chạy theo nhóm (`tu_dong/`)

Một tác vụ Windows `NhaMay-NhipTim` cứ 15 phút gõ 1 nhịp. Mỗi nhịp, `chay.py` xem nhóm nào đến lượt thì chạy nhóm đó.

| Nhóm | Việc | Trigger |
| :-- | :-- | :-- |
| `kho` | pull `feat/core-shared`, `feat/nha-may` (chỉ đi tới, không push) | 30 phút |
| `xuong` | merge `core-shared` → `nha-may` → test → push; rồi từng dây chuyền: pull → merge (kênh mới nhận `nha-may`, kênh cũ nhận `core-shared`) → test → push | 06:00 + khi `core-shared`/`nha-may` có commit mới |
| `xuong_vong_gui` / `xuong_vong_thu` | giao 5 việc/ngày; gom kết quả, commit `channels/<slug>/` rồi push | 05:30 / 30 phút |
| `rd_qc` | gom kết quả R&D và QC | 30 phút |
| `theo_doi` | chấm đèn | 60 phút |
| `ban_giam_doc` | báo cáo 1 trang (`nha_may_so_chung/dashboard/bao_cao.txt` + HTML) | 07:00, 21:00 |
| `sua_wf` | áp đề xuất sửa quy trình đã duyệt | khi tab `SUA_WF` có dòng `duyet` |

```powershell
python nha_may/tu_dong/chay.py --xem            # nhóm nào đến lượt
python nha_may/tu_dong/chay.py --nhom xuong     # chạy tay
powershell -ExecutionPolicy Bypass -File nha_may/tu_dong/cai_nhip_tim.ps1      # cài nhịp tim (-Go để gỡ)
```

**Chế độ:** `lich.json` → `"che_do": "thu"` chỉ ghi "sẽ làm gì" vào tab `TU_DONG`; đổi thành `"that"` mới merge/push/gọi Hub thật.

**Theo dõi qua Telegram** (`ban_giam_doc/bao_telegram.py`): báo cáo 1 trang lúc 07:00 và 21:00, cộng tin 🔴 ngay khi worker gặp lỗi
(mỗi lỗi chỉ báo 1 lần/ngày). Bật/tắt ở `lich.json` → `"telegram"`. Chat nhận = `nha_may_chat_id` trong `telegram_council.json`
nếu có, không thì nhóm phòng họp (`group_chat_id`). Thử: `python nha_may/ban_giam_doc/bao_telegram.py --thu-gui`.

**Hộp lệnh 2 chiều** (`tu_dong/lenh.py`, tab `LENH`): bot **riêng** của nhà máy (cấu hình `%LOCALAPPDATA%\MuseLoginHelper\nha_may_bot.json`,
ngoài git), chỉ nhận lệnh từ chủ đã ghép bằng `/start <mã>` (`lenh.py --ma-ghep`). Có bot riêng thì báo cáo cũng về chat riêng.

| Bạn nhắn | Ai làm | Khi nào |
| :-- | :-- | :-- |
| `/baocao` `/trangthai` `/lenh` `/chay <nhóm>` `/duyet <WF>` `/bo <WF>` `/huy <mã>` `/that` `/thu` | worker | nhịp tim kế tiếp (≤ 15 phút) |
| chữ bình thường, vd. "sửa lỗi merge kênh phim ma" | **agent** | lượt agent tự vào (8h, 12h, 17h, 22h) |
| thêm `@HH:MM` ở đầu, vd. `@22:00 /chay xuong` | như trên | không sớm hơn giờ hẹn |

Agent lấy việc: `lenh.py --cho-agent`; xong thì `lenh.py --xong <mã> --ket-qua "..."` (tự nhắn lại Telegram).

**Luật git (`git_an_toan.py`):** không push `main`/`feat/core-shared`, không `--force`; chỉ push nhánh trong `BAN_GIAM_DOC`, `feat/nha-may`, `wf/*`;
thư mục có file sửa dở thì bỏ qua; xung đột thì hủy merge; test trượt thì quay về, không push. Lỗi hiện ở báo cáo Ban Giám đốc.

**Sửa quy trình (`sua_wf.py`):** đề xuất (`--de-xuat`) → duyệt (đổi ô `trang_thai` thành `duyet` trên Sheet, hoặc `--duyet MA`) → worker làm trên
nhánh tạm `wf/<mã>`, test đạt mới đưa vào nhánh đích và push. Chỉ sửa được `channels/*/luat.md`, `channels/*/kenh.json`,
`nha_may/xuong/nhan_vien.json`, `nha_may/xuong/khuon_kenh/*`.

> Lệnh `gsheets` chỉ có khi agent chạy. Tác vụ Windows chạy một mình thì ghi sổ trên máy; lần sau agent chạy sẽ đồng bộ lên Sheet
> (`python nha_may/so_chung.py --day-het`). Vì vậy khi worker tự chạy, nên duyệt sửa quy trình bằng `sua_wf.py --duyet`.

Test: `python -m unittest discover -s nha_may/tests -v`
