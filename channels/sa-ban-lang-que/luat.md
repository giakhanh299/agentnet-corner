# Luật & Tiêu chuẩn QC · Kênh Sa Bàn Làng Quê

Mẫn ghi luật mới sau mỗi lần chấm điểm. Lỗi lặp lại ≥ 2 lần thì thành **luật cứng**.
Bản đầy đủ có ngày nằm trong tab `K_SA_BAN_LANG_QUE` (`loai = luat`).

## Luật cứng

1. **Nhịp lắp dựng mô hình mini & người lắp như thật (`30–32s`, `10 cảnh × 3s`):** Photorealistic 100% (không 3D hoạt hình). Cảnh 1–2 và phần lớn cảnh phải thấy rõ **bàn tay / cọ / nhíp của người thợ thật** (áo thun trắng, kính mảnh, phòng trắng sáng) đang **lắp dựng, quét, chấm sơn, đặt từng chi tiết tí hon** lên sa bàn Việt đang sống.
2. **Không nhồi phụ đề hay lời dẫn triết lý:** Giữ nền sạch như bản gốc `18yTeAToqb.mp4`; dùng nhạc thư giãn + tiếng động lắp đặt/thiên nhiên, tối đa **1 câu giọng nữ nhẹ** ở giữa clip (11–17s) mời xem thư giãn & thả tim.
2. **Khóa đồng nhất 100% (`character_bible.json`):** Không đổi kiểu tóc, không đổi áo thun trắng, không biến thành phòng tối hoặc xưởng gỗ cổ trang.
3. **Chặn lỗi bàn tay & nhân thể:** Tay đặt mô hình phải đúng 5 ngón tự nhiên; cảnh nào méo ngón phải vẽ/tạo lại ngay.
4. **Thuần Việt 100%:** Chỉ dùng nhà mái ngói ta/tranh, lũy tre, nón lá, áo bà ba, xuồng ba lá, ruộng bậc thang/đồng bằng. Cấm tuyệt đối mái cong Trung Quốc, đèn lồng đỏ, Hán phục, chữ Hán.
5. **Chuyển động AI thật (I2V):** Nước chảy, khói bếp, trâu/vịt cử động, lá khẽ rung. **Cấm giả chuyển động bằng FFmpeg zoompan/Ken Burns.**
6. **Không chữ rác, không nhãn AIGC, không tự đăng (`L012/L056`).**

## Thang chấm QC 100 điểm (Phòng Test/QC)

- **Hook & Tỉ lệ khổng lồ–tí hon (25đ):** 3 giây đầu thấy rõ sự đối lập giữa bàn tay/người thật và thế giới tí hon đang sống.
- **Khóa nhân vật & tay (25đ):** Đúng `tho_sa_ban` trong `character_bible.json`, ngón tay tự nhiên, ánh sáng phòng trắng đồng nhất.
- **Sa bàn thuần Việt & I2V thật (25đ):** Chi tiết làng quê sắc nét, chuyển động mượt, không méo vật thể khi chuyển động.
- **Âm thanh ASMR & đóng gói (25đ):** Tiếng nước/mưa/gió rõ, nhạc dịu không lấn tiếng động, đạt −15 LUFS, đúng khổ 1080×1920.
- **Ngưỡng qua cửa:** ≥ 80/100 điểm mới gửi Ban Giám đốc duyệt đăng.

## Nên làm

- Giữ lời dẫn ngắn gọn, mộc mạc (≤ 12 chữ/cảnh) hoặc để cảnh ASMR không lời để tiếng nước/mưa/dế phát huy tối đa.
- Kết tập có 1 cảnh toàn bàn sa bàn vừa hoàn thiện để người xem muốn lưu/share.

## Tránh

- Nhồi quá nhiều chữ phụ đề che mất mặt sa bàn ở 1/3 dưới khung hình.
- Phối màu quá gắt kiểu neon; giữ tông nắng ấm dịu nhẹ tự nhiên.
