# Tầng 3 · Phòng R&D + Phòng Test / QC (`sa-ban-lang-que`)

## Phòng R&D
- **Mã ứng viên:** `NC-MIMI-01` (tab `RD`).
- **Hồ sơ nghiên cứu:** [../NGHIEN_CUU.md](../NGHIEN_CUU.md) (kênh mẫu **Mimi ngủ quên**).
- **Hướng mở rộng R&D tiếp theo:** thử biến thể sa bàn theo mùa lễ Việt Nam (mùa gặt, thả đèn hoa đăng, gói bánh chưng Tết, chợ nổi miền Tây).

## Phòng Test / QC (2 tầng kiểm)
1. **QC đầu vào (Cửa R&D):** 3 tập mẫu trong `episodes/ep01..ep03/` cần được Muse vai `verify` (`nha_may/qc/cua_qc.py`) hoặc bạn chấm đạt ≥ 80/100 điểm theo rubric trong [../luat.md](../luat.md) để chuyển `NC-MIMI-01` từ `dang_thu` → `dat_qc` → `da_mo`.
2. **QC đầu ra (Mọi bài xuất xưởng):**
   - `bridges/qc_engine.py`: kiểm 1080×1920, độ lớn âm thanh −15 LUFS, phát hiện khung đen/đứng hình, contact sheet 3×2.
   - `auto99/qc_verify.py`: chấm 100 điểm, chặn video dùng zoompan giả hoặc lệch `character_bible.json`.
