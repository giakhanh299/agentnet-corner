# Quy trình Chuẩn Series Phim Tâm Linh Đời Thực Việt Nam (`v3.2`)

> **Phiên bản:** `v3.2` (2026-11-29) · **Hiệu lực:** Thay thế hoàn toàn dòng *Phim Ma Cổ Trang Trung Quốc* (`ep*`) và *Kiếm Hiệp* (`kh*`) cho toàn bộ đợt sản xuất mới.
> Đọc kèm: [TIEU_CHUAN_KICH_BAN_VA_DIEN_XUAT.md](TIEU_CHUAN_KICH_BAN_VA_DIEN_XUAT.md) và file vai trò riêng của bạn.

---

## 1. Định vị dòng phim mới: **Tâm Linh Nhân Quả × Nỗi Đau & Tin Tức Nóng Xã Hội Việt Nam**

- **Thể loại:** **Phim Tâm Linh / Nhân Quả Đời Thực Việt Nam dài tập** (`channel: "phim-tam-linh-doi-thuc"`).
- **7 Trục Cốt Truyện Đánh Thẳng Nỗi Đau Xã Hội Việt Nam (ưu tiên bắt mạch tin tức mới nổi):**
  1. *Bắt cóc, lừa đảo "việc nhẹ lương cao" qua biên giới & đường dây phi pháp / nghi vấn buôn người — buôn bán trái phép* **(kể bằng hồi hộp, truy vết, cứu nạn nhân & báo ứng nhân quả; TUYỆT ĐỐI KHÔNG vẽ hình ảnh máu me hay mổ xẻ ghê rợn để an toàn kiểm duyệt Facebook & bộ lọc AI)**.
  2. *Phận "gái hoàn lương" cố sống tử tế nhưng bị nhà chồng khinh rẻ, quá khứ bị kẻ cũ đào bới tống tiền & cái kết công bằng.*
  3. *Gây tai nạn giao thông đêm bỏ trốn + dùng tiền chạy tội / ép người nghèo nhận tội thay.*
  4. *Tín dụng đen & cò đất lừa người già ở quê ký giấy bán nhà, đẩy gia đình vào đường cùng.*
  5. *Bán thuốc giả / thực phẩm bẩn gắn mác nhập ngoại móc túi người bệnh nghèo.*
  6. *Từ thiện giả / ăn chặn tiền cứu trợ bão lũ để sống xa hoa.*
  7. *Con cái bất hiếu bỏ rơi cha mẹ già để tranh đất, giả tạo trước mặt xóm giềng.*
  *(Giữ an toàn cộng đồng Facebook: không đả kích chính trị, không máu me/hình ảnh phản cảm, kết cục nhân quả & pháp luật rõ ràng.)*
- **Phong cách hình ảnh:** **100% Live-Action Photorealistic Việt Nam đương đại & Miền Tây Nam Bộ** (biệt thự hiện đại, chung cư, phòng trọ, cầu đêm xe máy, đường làng hàng dừa, nhà gỗ Nam Bộ, quán nước ghế nhựa đỏ, bệnh viện đêm). **CẤM** bối cảnh cổ trang Trung Quốc, **CẤM** lạm dụng sương mù xanh cyan giả tạo.
- **Định dạng Series gây nghiện:**
  - Mỗi vụ án là **1 Series gồm 5–8 tập** (tập cuối ghi `Tập Cuối`).
  - Mỗi tập dài **90–150 giây** gồm **14–18 cảnh** (`9:16` full-bleed `1080x1920`).
  - **Nhịp cấu trúc mỗi tập bắt buộc:**
    1. **Cảnh 1 (0–5s — Hook sốc):** Vào thẳng bất thường/xung đột/đối thoại căng ngay khung hình đầu tiên. Không chào hỏi, không giới thiệu hồ sơ nhân vật.
    2. **Cảnh 2–15 (Leo thang xung đột & manh mối):** Nhân vật trực tiếp đối thoại, nghi ngờ, che giấu, điều tra, va chạm thực thể tâm linh (VFX chân thực: bóng đứng sau lưng, khói đen, đèn chớp, đồ vật tự dịch chuyển, gương phản chiếu lệch).
    3. **Cảnh cuối (Cliffhanger):** Cắt ngang đúng đỉnh điểm cú lật hoặc thực thể lộ diện để kéo người xem sang tập tiếp theo (riêng tập cuối là nút mở nhân quả trọn vẹn + dư âm ám ảnh).

---

## 2. Cổng Kiểm Duyệt Cốt Truyện 2 Tầng (`STORY_GATE` — BẮT BUỘC)

**TUYỆT ĐỐI KHÔNG cho phép vẽ ảnh hay dựng clip khi cốt truyện chưa qua kiểm duyệt.**

1. **Tầng 1 — Kiểm định tự động & Showrunner (`script_direction_lint.py` + `qa_critic`):**
   - **CẤM TUYỆT ĐỐI kịch bản nhai lại mô-típ cũ:** Cấm dùng tên `Ông Ba`, `A Sáng`, `Cô Hạnh`; cấm công thức *"giữ bí mật 15 năm"*, *"làm người kế nghiệp"*, *"ở lại giữ ... suốt đêm"*. Vi phạm bị đánh **HARD FAIL (`0` điểm)**.
   - **Mọi Series phải có `series_bible.json`** khóa trước toàn bộ:
     - `core_mystery` (bí ẩn trung tâm),
     - `human_motive` (động cơ con người thật: tham lam, phản bội, che tội, oan ức gia đình, nhân quả — yếu tố tâm linh là hệ quả/nhân chứng, KHÔNG phải ma hù vô nghĩa),
     - `cast` (tên Việt tự nhiên, ngoại hình khóa chi tiết, `speech_style`, `want`, `secret`, `voice_id`),
     - `episode_outlines` (5–8 tập, mỗi tập nêu rõ `dramatic_question`, `twist`, `cliffhanger`).
   - Kịch bản từng tập (`episode.json`) phải đạt:
     - **`acted_ratio >= 75%`** (`doi_thoai` + `hanh_dong`), **`narration_ratio <= 20%`**,
     - Thoại đời thường Việt Nam tự nhiên (đúng xưng hô *anh/em, chú/con, mày/tao, cô/tôi*, có ẩn ý, tranh cãi, ngắt lời, mỗi lượt `<= 20` chữ),
     - Lint `script_direction_lint.py` **>= 85 điểm và 0 lỗi nghiêm trọng (`severe`)**.
2. **Tầng 2 — Duyệt Cốt Truyện từ Chủ dự án (`story_approved: true`):**
   - Động cơ nạp hàng đợi (`auto_refill_series_pipeline.py`) **CHỈ** mở khóa tạo task vẽ `00_cast_sheets`, vẽ cảnh (`artist`) và dựng clip (`animator`) cho các Series đã có `"story_approved": true` trong `series_bible.json`.

---

## 3. Quy trình Khóa Mặt Nhân Vật 3 Lớp (Vượt trội kênh mẫu)

| Lớp | Vai thực hiện | Yêu cầu bắt buộc |
|---|---|---|
| **Lớp 1 — Cast Reference Sheet & Series Poster** | `artist` (`muse_draw_cast_sheet`) | Trước khi vẽ tập 1, vẽ **1 ảnh chuẩn khóa mặt + trang phục** cho từng nhân vật chính (`cast_<char_id>.jpg`) và **1 Poster Key-Art điện ảnh chung** cho cả Series (`series_poster_clean.jpg`, full-bleed 9:16 không cắt viền đen gắt, không chữ số tập). Kho local lưu trong `<series_id>/00_cast_sheets/`, trên VPS phát ở `/media/<series_id>/cast_<char_id>.jpg`. |
| **Lớp 2 — Vẽ cảnh có Ảnh Tham Chiếu Bắt Buộc** | `artist` (`muse_draw_images`) | Mọi cảnh `scene_01..scene_18` PHẢI tải và đính kèm `https://muse.alltool.pro/media/<series_id>/cast_<char_id>.jpg` của các nhân vật xuất hiện trong `characters_in_scene` làm ảnh tham chiếu (Image Reference / Character Anchor). **Cấm vẽ chay chỉ từ text prompt.** |
| **Lớp 3 — Cổng Kiểm Khớp Mặt Trước Khi Dựng Clip** | `qa_critic` + Local QC | Đối chiếu từng cảnh với `cast/<char_id>.jpg`. Cảnh nào lệch mặt, đổi kiểu tóc hoặc đổi áo sai mạch truyện bị trả vẽ lại **đúng cảnh đó** trước khi đẩy sang `animator`. |

---

## 4. Âm thanh, Giữ Giọng Gốc AI Không Lỗi & Hậu kỳ Cấu hình 2 (`thoai_truc_tiep_da_vai`)

- **Giữ 100% giọng thoại & âm thanh hiện trường gốc của clip AI (`native_ai` — KHÔNG đè TTS):**
  - Cấu hình 2 (`production_profile: "thoai_truc_tiep_da_vai"`, `"prefer_native_clip_audio": true`, `"allow_bgm": false`, `"allow_horror_music": false`, `"allow_sfx": false`) **giữ nguyên giọng gốc AI tự nhiên và âm thanh hiện trường thật (mưa, gara, động cơ, phòng bệnh)** của từng clip theo đúng tỷ lệ `1:1` khung hình (không tua ngược ping-pong làm lệch khẩu hình).
  - **3 Quy tắc chống lỗi bắt buộc khi sinh clip AI thoại tiếng Việt:**
    1. **`1 Clip = 1 Người Nói <= 12 chữ`:** Cấm nhồi 2 người đối đáp vào chung 1 clip `5s`–`7.5s` (gây méo dấu & cắt cụt câu thứ 2). Muốn 2 nhân vật đối đáp → tách thành **2 shot nối tiếp (Shot A người 1 nói · Shot B cắt góc người 2 đáp)**, giữ nguyên `duration_s` không tự ý cắt `5.000s`.
    2. **`SILENT ACTION` cho cảnh hành động:** Mọi cảnh `hanh_dong` phải khóa prompt `"NO SPEECH, NO SPOKEN WORDS, ONLY NATURAL AMBIENT SOUND"` để AI không tự bịa lời nhảm hay méo mặt hét; hậu kỳ tự lọc bỏ đoạn tạp thoại nếu phát hiện clip hành động vẫn dính tiếng bịa.
    3. **Bắt buộc `native_audio: true` trên cảnh thoại:** Không nộp clip câm ở cảnh `doi_thoai`.
  - **Cấm tuyệt đối** dùng `phonui`, **cấm** trộn nhạc synth Phim Ma (`horror_music.py`), và **cấm** dùng kho SFX của `phim-ma-dan-gian`.
- **Khung hình sạch điện ảnh:**
  - **KHÔNG đốt phụ đề karaoke chữ to che mặt nhân vật** (`burn_subtitles: false`).
  - Đóng **dấu tròn thương hiệu bán trong suốt gọn góc dưới-phải** (`VŨ TRỤ CÀY PHIM`).
  - **Bìa/Thumbnail Reels đồng nhất theo Series:** Dùng chung `series_poster_clean.jpg` của Series và tự động ghép số tập (`TẬP 1`, `TẬP 2`, ..., `TẬP CUỐI`) màu đỏ/vàng nổi bật ở chân ảnh.
  - **Caption Reels chuẩn:** `<Tên Series> - Tập <X> #vutrucayphim #<ma_series>_<tap> #chuyentamlinh #truyenmacothat` + dòng `⚠️ Lưu ý: Nội dung hư cấu mang tính giải trí...`, **0% `AIGC`**.
