# Hồ sơ R&D · Góc Nhìn Cuộc Sống 3D (`NC-ZACK-01`)

## 1. Dữ liệu thật phân tích từ video mẫu `1BE8bu77Jc.mp4`

- **Link gốc:** https://www.facebook.com/share/r/1BE8bu77Jc/?mibextid=wwXIfr
- **Page / Tác giả:** **Zack D. Films** (`What You Have Is Someone Else’s Dream 😢`)
- **Chỉ số ghi nhận khi tải:** `1.4M views · 75K reactions` (API metadata: `671,807` views, `1080×1920`, `29.97fps`, `52.27s`, H.264 + AAC).
- **File tải & phân tích lưu ngoài git:** `D:\AI_AGENT\nha_may_so_chung\rd_videos\1BE8bu77Jc.mp4`, contact sheet `1BE8bu77Jc_sheet.jpg`, audio `1BE8bu77Jc.wav`.

## 2. Giải phẫu cấu trúc 52 giây triệu view (quan sát từ contact sheet + Whisper transcript)

Video sử dụng **đúng 5 cặp tình huống đối lập liên hoàn** (~10 giây/cặp), mở đầu ngay không chào hỏi:

| Cặp | Mốc thời gian | Lát cắt A (Điều ta thấy phiền / chán) | Lát cắt B (Cú lật: ước mơ của người khác) |
| :-- | :-- | :-- | :-- |
| **1 (Hook)** | `0.0 – 10.7s` | Bố kể đi kể lại một câu chuyện cũ bên mâm cơm khiến con phát chán | Bàn thờ di ảnh bố & quan tài, con trai gục khóc ước được nghe lại 1 lần |
| **2** | `10.7 – 21.4s` | Đánh trượt, thua trận bóng chày bực bội bỏ đi | Cậu bé mang ống thở oxy ngồi khán đài nhìn xuống ước được ra sân dù thua |
| **3** | `21.4 – 31.9s` | Em trai nhỏ bám theo chạy sau lưng làm phiền | Lớn lên cầm điện thoại nhắn tin, chờ mãi không thấy em trả lời |
| **4** | `31.9 – 42.3s` | Em bé khóc trên máy bay làm cả khoang khó chịu | Người phụ nữ ngồi hàng sau ôm chiếc khăn len hồng trống rỗng (con không qua khỏi ở bệnh viện) |
| **5 (Chốt)** | `42.3 – 50.8s` | Ngón tay bấm từ chối cuộc gọi của mẹ / tin nhắn cũ trên điện thoại | Thông điệp chốt: *"Thứ bạn xem thường mỗi ngày chính là thứ người khác khao khát cả đời"* |

## 3. Đặc trưng hình ảnh & âm thanh

- **Đồ họa:** Hoạt hình 3D stylized sạch (kiểu Pixar/Blender semi-realistic), ánh sáng rõ nét, biểu cảm gương mặt rõ ràng (cau có ↔ đau đáu/nghẹn ngào), tách nền bằng độ sâu trường ảnh (DoF) nhẹ.
- **Nhịp giọng & phụ đề:**
  - Tổng ~115 từ tiếng Anh trong 51 giây (~2.25 từ/giây) — giọng nam trầm ấm, điềm tĩnh, ngắt nhẹ `0.3s` ở mỗi cú lật.
  - Phụ đề chữ trắng không chân đậm, viền/bóng đen, đặt ở 1/3 dưới khung hình, **3–4 chữ mỗi nhịp** nên đọc lướt cực nhanh.

## 4. Chiến lược Việt hóa cho kênh `goc-nhin-cuoc-song-3d`

Không sao chép kịch bản tiếng Anh hay bối cảnh Mỹ (bóng chày, máy bay khoang lớn…), mà giữ **xương sống 5 cặp đối lập 10 cảnh × 5s = 50s** nhưng thay 100% bằng **đời sống Việt Nam**:
- Mâm cơm gia đình, tiếng còi xe đưa đón của bố, cuộc gọi hỏi thăm của mẹ, phòng trọ sinh viên, bữa cơm bụi công nhân, sân bóng đá chiều quê, áo mưa rách, tiếng rao đêm…
- Giọng kể `phonui` (ấm, trầm, giàu cảm xúc) + nhạc `curiosity` giảm gain `-6 dB` + SFX đời thường (`assets/sfx/`).
- Tổ chức **chia nhỏ đội agent Antigravity + Muse** trong [doi_agent_trien_khai.json](doi_agent_trien_khai.json) để tăng tốc lô đầu và giữ chất lượng đồng đều.
