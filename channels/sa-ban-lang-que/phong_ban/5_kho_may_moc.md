# Tầng 5 · Kho & Máy móc (`sa-ban-lang-que`)

Dùng chung tài nguyên từ `feat/core-shared` (xem `nha_may/tai_nguyen.json`), không sao chép lại vào thư mục kênh:

- **Ghép tập & âm thanh:** `studio/assemble_episode.py`
  - **Giọng đọc (khi có lời dẫn ngắn):** `phonui` trong `studio/voice.py` (ấm, mộc, hợp ký ức làng quê). Cảnh ASMR thuần để trống `voiceover`.
  - **Nhạc nền:** `studio/curiosity_music.py` (hoặc nhạc acoustic nhẹ giảm gain `gain_db: -6` để nổi tiếng động ASMR).
  - **SFX thiên nhiên sẵn có trong `assets/sfx/manifest.json`:**
    - Nước sông / mương: `water/water_river_splashing_smooth`, `water/water_paddle_splashing_rowing_in_a_canoe`, `water/water_splash_in_lake_05_wav`
    - Mưa rào: `rain/light_rain_loop`, `rain/heavy_rain_over_metal_roof`, `rain/forest_rain_loop`
    - Gió & lá: `leaves_wind/leavesrustling08`, `footsteps/soft_leaves_wav`
    - Đêm quê & bếp lửa: `night_creatures/crickets_and_insects_in_the_wild_ambience`, `fire_lamp/campfire_crackles`
- **Cầu nối Muse & Hub:** `nha_may/hub.py`, `bridges/muse_dispatch.py`, `bridges/file_exchange.py`.
- **QC máy:** `bridges/qc_engine.py`, `auto99/qc_verify.py`.
