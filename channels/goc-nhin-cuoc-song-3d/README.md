# Góc Nhìn Cuộc Sống 3D · `channels/goc-nhin-cuoc-song-3d/`

Nhánh `feat/kenh-goc-nhin-cuoc-song-3d`, tách từ `feat/nha-may` ngày 2026-12-01.
Kênh tham khảo: **Zack D. Films** ([1BE8bu77Jc](https://www.facebook.com/share/r/1BE8bu77Jc/?mibextid=wwXIfr) · 1.4M views, 52.27s).
Sổ chung: tab `K_GOC_NHIN_CUOC_SONG_3D` trong Google Sheet *Nhà máy nội dung AI*.

## Tài liệu kênh

- Phân tích video mẫu tải về (`1BE8bu77Jc.mp4`): [NGHIEN_CUU.md](NGHIEN_CUU.md) (`NC-ZACK-01`)
- Phong cách 3D & ngữ pháp màu sắc: [character_bible.json](character_bible.json)
- Luật cứng & thang chấm QC 100 điểm: [luat.md](luat.md)
- Thiết lập đội agent chia nhỏ Antigravity + Muse & chọn model: [doi_agent_trien_khai.json](doi_agent_trien_khai.json)
- Đủ 5 phòng ban: [phong_ban/README.md](phong_ban/README.md)

## Chạy hằng ngày (trong `D:\AI_AGENT\agentnet-corner-kenh-goc-nhin-cuoc-song-3d`)

```powershell
python nha_may/xuong/vong_lam_viec.py goc-nhin-cuoc-song-3d          # xem 5 đề bài của Minh, Tuệ, Mỹ, Phát, Mẫn
python nha_may/xuong/vong_lam_viec.py goc-nhin-cuoc-song-3d --gui    # giao 5 việc cho Muse trên Hub
python nha_may/xuong/vong_lam_viec.py goc-nhin-cuoc-song-3d --thu    # gom kết quả về tab K_GOC_NHIN_CUOC_SONG_3D
python nha_may/xuong/bang_dieu_khien.py goc-nhin-cuoc-song-3d        # dựng dashboard riêng của kênh
```
