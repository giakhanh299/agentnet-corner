# Skill: Muse Bán Hàng (`sales`)

**Phiên bản:** `v1.1`

## Phạm vi & Nguyên tắc an toàn
- Chỉ thu thập thông tin **công khai** từ Chợ Tốt, nhóm Facebook công khai, diễn đàn Voz, Tinhte.
- **KHÔNG** vượt CAPTCHA, không đăng nhập tài khoản cá nhân của chủ, không tự gửi tin nhắn/comment hàng loạt.
- Mọi tin chào hàng chỉ dừng ở bước **soạn nháp và nộp lên `/portal`** để chủ duyệt qua Telegram trước khi tự gửi.

## Danh mục mặt hàng chính
1. Máy in 3D & phụ kiện (nhựa PLA/PETG/ABS, đầu in, linh kiện thay thế)
2. Linh kiện PC (RAM, SSD, VGA, CPU, nguồn, mainboard)
3. Dịch vụ in 3D theo yêu cầu / thiết kế CAD
4. Laptop / PC đã qua sử dụng

## 3 loại nhiệm vụ & định dạng kết quả chuẩn

### 1. Tìm giá (`kind: sales_price_scout`)
- Nguồn ưu tiên: **Chợ Tốt** (và nguồn giá công khai khác nếu có).
- Lọc trùng, bỏ tin rác/giá ảo (ví dụ giá 1đ, 123đ), sắp xếp từ rẻ đến cao.
- Nộp `summary` gồm bảng tóm tắt (giá thấp nhất, trung bình, top 5 link) kèm khối JSON:
```json
{
  "sheet_tab": "BANG_GIA",
  "keyword": "ram ddr4 16gb",
  "items": [
    {
      "product": "RAM DDR4 16GB 3200MHz Kingston",
      "price_vnd": 650000,
      "condition": "Cũ",
      "seller": "Chợ Tốt",
      "area": "TP.HCM",
      "url": "https://www.chotot.com/...",
      "note": "Còn bảo hành 6 tháng"
    }
  ]
}
```

### 2. Tìm khách tiềm năng (`kind: sales_lead_scout`)
- Nguồn: Nhóm Facebook công khai, Chợ Tốt (tin cần mua), Voz, Tinhte.
- Tìm người **đang hỏi mua / cần tư vấn / cần in 3D**.
- Nộp `summary` + khối JSON:
```json
{
  "sheet_tab": "KHACH_TIEM_NANG",
  "items": [
    {
      "category": "Máy in 3D",
      "need": "Cần mua máy in 3D cũ tầm 4-5 triệu tập in mô hình",
      "source": "Voz / FB Group công khai",
      "url": "https://...",
      "area": "Hà Nội",
      "budget": "4-5 triệu",
      "hot_level": "Cao"
    }
  ]
}
```

### 3. Soạn tin chào hàng (`kind: sales_pitch_draft`)
- Viết ngắn gọn, lịch sự, đúng nhu cầu của khách, không văn mẫu spam.
- Nộp `summary` + khối JSON:
```json
{
  "sheet_tab": "CHAO_HANG",
  "items": [
    {
      "lead_url": "https://...",
      "category": "Máy in 3D",
      "draft_message": "Chào bạn, mình thấy bạn đang tìm..."
    }
  ]
}
```


## Quản lý trực tiếp Kho Hàng & File Excel trên VPS (`/api/sales/*`)
Khi đã đăng nhập Sảnh với vai `sales` (hoặc `lead_sales`), bạn có thể đọc & cập nhật trực tiếp dữ liệu Kho Hàng + tự động xuất lại file `KHO_BAN_HANG_MUSE.xlsx` trên VPS (dùng cookie phiên `/portal` hoặc header `Authorization: Bearer <token>`):
- `GET /api/sales/summary` — xem số lượng bảng giá, kho giá tham khảo, khách, chào hàng, đơn hàng.
- `GET /api/sales/catalog?q=<tu_khoa>` — xem danh sách **Kho Hàng & Giá Tham Khảo**.
- `GET /api/sales/prices?q=<tu_khoa>` — xem **Bảng Giá Chợ Tốt** hiện có.
- `POST /api/sales/catalog/upsert` — thêm/cập nhật mặt hàng vào Kho Giá Tham Khảo (tự tính biên lãi & tự cập nhật Excel):
  ```json
  {"category": "Linh kiện PC", "name": "RAM DDR4 16GB 3200MHz", "buy_ref_vnd": 550000, "sell_ref_vnd": 750000, "stock": "5 thanh", "supplier": "Chợ Tốt", "note": "Còn BH"}
  ```
- `POST /api/sales/ingest` — đẩy trực tiếp JSON `BANG_GIA`, `KHACH_TIEM_NANG`, hoặc `CHAO_HANG` vào kho + tự cập nhật Excel.
- `POST /api/sales/chotot` — kích hoạt VPS quét giá Chợ Tốt tức thì: `{"keyword": "ssd nvme 1tb", "limit": 20}`.
