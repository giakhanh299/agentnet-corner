# Tầng 2 · Phòng Theo dõi (`sa-ban-lang-que`)

- **Tab sổ chung:** `K_SA_BAN_LANG_QUE` (gom tổng hợp về tab `THEO_DOI`).
- **Chỉ tiêu vận hành (`kenh.json`):**
  - Mục tiêu đăng: **4 Reels/ngày** lúc `06:30`, `11:30`, `17:30`, `20:30`.
  - Kho bài dự trữ tối thiểu: **28 bài** (7 ngày × 4 bài).
- **Ngưỡng đèn tự động (`nha_may/theo_doi/theo_doi.py`):**
  - 🟢 Xanh: kho ≥ 28 bài, đã giao việc hôm nay, đúng lịch đăng.
  - 🟡 Vàng: kho < 28 bài, chưa giao việc hôm nay, hoặc có việc kẹt từ hôm trước.
  - 🔴 Đỏ: kho = 0 bài, hoặc quá 20h chưa đăng bài nào.
- **Lệnh kiểm tra & dựng dashboard kênh:**
  - `python nha_may/theo_doi/theo_doi.py`
  - `python nha_may/xuong/bang_dieu_khien.py sa-ban-lang-que`
