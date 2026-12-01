# Đội Agent phối hợp (Antigravity + Muse) · `nha_may/doi_agent/`

Giai đoạn đầu lập kênh mới (và khi cần làm lô lớn / sửa lỗi), **Antigravity** và **đội Muse** chia việc theo nguyên tắc:

1. **Việc tư duy / chốt kiến trúc** (chỉ làm 1 lần lúc mở kênh): dùng model mạnh (`Opus 5.5 High` hoặc `Hydrogen High`).
2. **Việc giống nhau lặp lại** (viết 5–10 kịch bản, tạo prompt 30–40 cảnh, soi QC nhiều tập): **chia nhỏ 1–2 tập / agent**, chạy song song bằng `swarm` (sharded `tasks`) hoặc `run_workflow` (`parallel`) trên model vừa/nhẹ (`Sonnet 5.5 Medium`, `Carbon Medium`, `Neon Low`).
3. **Việc đo đạc kỹ thuật** (ffprobe, LUFS, khung đen, zoompan, lint): chạy **Python 0-token**, không đốt quota AI.
4. **Cơ chế chống tự chấm:** agent nào viết kịch bản không được tự chấm QC; dùng agent khác (`Neon Low` / `Sonnet Low` hoặc Muse `verify`) chấm chéo.

```mermaid
flowchart LR
    S["0. Trinh sát mẫu<br/>browser + video-pipeline"] --> K["1. Chốt Visual DNA<br/>Opus / Hydrogen High + image-gen"]
    K --> P["2. Chia nhỏ chạy song song<br/>Sonnet / Carbon (1-2 tập/agent)"]
    P --> M["3. Muse dựng hàng loạt<br/>artist (theo Hồi) · animator (<=6 clip)"]
    M --> Q["4. QC kép<br/>Python 0-token + Neon Low / Muse verify"]
    Q --> T["5. Chủ duyệt 1 chạm<br/>@Box_man1_bot"]
```

Chi tiết từng vai và bảng chọn model xem trong [cau_hinh_agent.json](cau_hinh_agent.json).
Giao thức phối hợp với Muse Chính & Muse Phụ (v4.0): [giao_thuc_muse.md](giao_thuc_muse.md) · Gửi trao đổi lên Hub: `python nha_may/doi_agent/trao_doi_muse.py --gui`.
