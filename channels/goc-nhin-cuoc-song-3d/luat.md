# Luật & Tiêu chuẩn QC · Kênh Góc Nhìn Cuộc Sống 3D

Mẫn cập nhật sau mỗi lần đo view. Lỗi lặp lại ≥ 2 lần trở thành **luật cứng**.

## Luật cứng

1. **Cấu trúc bắt buộc 5 cặp đối lập (10 cảnh × 5s = 50s):**
   - Cảnh lẻ (`1, 3, 5, 7, 9`): Điều nhân vật đang thấy phiền, chán hoặc xem thường.
   - Cảnh chẵn (`2, 4, 6, 8, 10`): Cú lật góc nhìn sang người đang thiếu/mất đi chính điều đó.
   - Cảnh 10 kết thúc bằng 1 câu đúc kết ngắn (≤ 18 chữ), chạm thẳng cảm xúc.
2. **Mở đầu 0–3s vào thẳng hành động gây ức chế/quen thuộc**, không chào hỏi ("Xin chào các bạn..."), không mở bài dài.
3. **Phong cách 3D đồng nhất (`character_bible.json`):** 100% stylized 3D CGI sạch, biểu cảm mặt rõ, bối cảnh đời thường Việt Nam. Không lẫn 2D anime hay ảnh chụp thật.
4. **Chuyển động AI I2V thật:** Biểu cảm mắt/môi, cử động tay, ánh đèn/mưa/khói. Cấm dùng FFmpeg zoompan giả.
5. **Lời dẫn ngắn, vừa hơi thở 5s/cảnh:** Mỗi cảnh `10–15 chữ`, không dồn chữ dày; phụ đề đốt to rõ ở 1/3 dưới (3–4 chữ/nhịp).
6. **Không giảng đạo lý sáo rỗng, không câu view bằng máu me/bệnh tật phản cảm, không tự đăng (`L012/L056`).**

## Thang chấm QC 100 điểm

- **Cấu trúc 5 cặp & cú lật cảm xúc (30đ):** 5 cặp rõ ràng, cặp 1 hút ngay trong 3s đầu, cặp 5 chốt đắt.
- **Việt hóa tự nhiên & lời dẫn mượt (25đ):** Đúng văn phong Việt Nam, mỗi cảnh ≤ 15 chữ, không dịch thô từ tiếng Anh.
- **Visual 3D & diễn xuất biểu cảm (25đ):** Đúng style 3D CGI, ánh sáng cảnh chẵn/lẻ đối lập rõ, I2V mượt không méo mặt.
- **Âm thanh & đóng gói (20đ):** Giọng `phonui` truyền cảm, nhạc nền không lấn thoại, −15 LUFS, 1080×1920, không chữ rác.
- **Ngưỡng qua cửa:** ≥ 80/100 điểm mới gửi Ban Giám đốc duyệt.
