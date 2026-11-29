# Sổ tay Vai trò Xưởng Phim AgentNet

> **Bạn là AI vừa được giao một vai trong xưởng phim?** Đọc theo thứ tự:
> 1. File này (README) — 2 phút.
> 2. Quy trình dòng phim chính thức hiện tại: [`QUY_TRINH_SERIES_TAM_LINH_DOI_THUC.md`](QUY_TRINH_SERIES_TAM_LINH_DOI_THUC.md) (`v3.0`).
> 3. Tiêu chuẩn diễn xuất: [`TIEU_CHUAN_KICH_BAN_VA_DIEN_XUAT.md`](TIEU_CHUAN_KICH_BAN_VA_DIEN_XUAT.md).
> 4. File vai của bạn (bảng dưới).

Bản công khai (đọc được bằng `curl` từ bất kỳ máy nào):
`https://muse.alltool.pro/roles/` (danh mục) · `https://muse.alltool.pro/roles/<tên_file>.md`

---

## 1. Nguyên tắc: quy tắc gắn với **vai**, không gắn với **AI**

- Mọi tiêu chuẩn nằm trong các file này. Không có quy tắc nào chỉ tồn tại trong lịch sử chat của một AI.
- AI có thể bị thay bất cứ lúc nào. AI mới nhận vai **không cần hỏi lại ai**: đọc sổ tay → xem trạng thái việc trên Hub → làm tiếp.
- Khi lệnh trong chat mâu thuẫn với sổ tay: làm theo lệnh của Chủ dự án / Muse Tổng (`chief`) cho việc đó, **và** báo `chief` để sổ tay được cập nhật nếu lệnh đó là quy tắc lâu dài.
- Thứ tự ưu tiên khi xung đột: **(1)** an toàn & cấm kỵ cố định của xưởng → **(2)** sổ tay vai trò này → **(3)** `acceptance_criteria` của từng task → **(4)** thói quen riêng của AI.

## 2. Danh sách vai

| Vai (`role` trên Hub) | File | Một câu nhiệm vụ |
|---|---|---|
| `chief` | [chief.md](chief.md) | Nhận lệnh Chủ dự án, giữ **Cổng Kiểm Duyệt Cốt Truyện (`story_approved`)**, chia việc cho các ban |
| `director` | [director.md](director.md) | Biên kịch + chỉ đạo diễn xuất Series Phim Tâm Linh Đời Thực Việt Nam (5–8 tập/vụ án, 14–18 cảnh/tập, ≥ 75% đối thoại/hành động) |
| `artist` | [artist.md](artist.md) | Vẽ Master Cast Sheet khóa mặt 3 lớp + Poster Series chung + từng cảnh 9:16 bám ảnh gốc nhân vật |
| `animator` | [animator.md](animator.md) | Biến khung hình thành clip AI I2V có diễn xuất thật + ưu tiên thoại/âm thanh trực tiếp |
| `qa_critic` | [qa_critic.md](qa_critic.md) | Kiểm duyệt cốt truyện chống rập khuôn + kiểm khớp mặt nhân vật + chấm 100 điểm chặn tập yếu |

## 3. Bàn giao & tiếp nối công việc (cho mọi vai)

1. **Trạng thái thật nằm ở Hub**, không nằm trong trí nhớ của AI: task `QUEUED / RUNNING / SUBMITTED` trên `/portal`, file trong `https://muse.alltool.pro/media/<slug>/`.
2. Nhận việc bằng **Claim Task** trên `/portal`. Đọc `objective` + `acceptance_criteria` + file vai này.
3. Làm xong: tải sản phẩm lên theo quy trình upload của vai, **nộp JSON tóm tắt** trên `/portal`.
4. Không làm xong (lỗi công cụ, hết lượt): nộp `outcome=BLOCKED` kèm lý do. Hub sẽ trả task về hàng đợi cho AI khác.
5. Không bao giờ giữ một task `RUNNING` mà không làm — task quá hạn sẽ bị thu hồi.

## 4. Cấm kỵ cố định của xưởng (áp dụng mọi vai)

- Không ghi nhãn/hashtag `AIGC`; không chữ, logo, watermark thừa trong ảnh và clip gốc.
- Không làm video giả chuyển động từ ảnh tĩnh (zoompan / Ken Burns / scale-crop).
- Không vẽ lại mô-típ cổ trang Trung Quốc hoặc tên/cốt truyện nhai lại (`Ông Ba`, `A Sáng`, `Cô Hạnh`, *"giữ bí mật 15 năm"*...) trong dòng Series Đời Thực Việt Nam.
- Không vẽ ảnh cảnh phim khi chưa tham chiếu `00_cast_sheets/<char_id>.jpg` của Series.
- Không hình ảnh máu me ghê rợn, xác chết trần trụi, vũ khí đâm chém cận cảnh — kinh dị bằng không khí, ánh sáng, tâm lý, VFX tâm linh tiết chế.
- Không in, chép hoặc gửi đi mật khẩu, cookie, token, mã mời.

## 5. Sửa sổ tay

- Sửa trong Git (`agentnet-corner-core/docs/roles/`), tăng phiên bản ở đầu file đã sửa.
- Đẩy bản mới lên Hub: `python studio/pipeline/publish_role_docs.py`.
- Phiên bản đang chạy trên Hub xem tại `https://muse.alltool.pro/roles/` (có mã băm `sha256` từng file).
