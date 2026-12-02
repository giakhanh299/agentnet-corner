import datetime as dt
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

NM = pathlib.Path(__file__).resolve().parents[1]
for p in ["", "rd", "qc", "xuong", "theo_doi", "ban_giam_doc"]:
    sys.path.insert(0, str(NM / p))

import bang_dieu_khien  # noqa: E402
import bao_cao_tong  # noqa: E402
import cau_noi_giakhanh  # noqa: E402
import cua_qc  # noqa: E402
import kiem_soat_kenh  # noqa: E402
import nghien_cuu_kenh  # noqa: E402
import tai_nguyen  # noqa: E402
import tao_kenh  # noqa: E402
import theo_doi  # noqa: E402
import vong_lam_viec  # noqa: E402
from so_chung import SoChung, khoi_tao, tab_kenh  # noqa: E402


def so_tam(tmp):
    return khoi_tao(SoChung(thu_muc=pathlib.Path(tmp) / "so", sheet_id="", dung_gsheets=False))


class FakeHub:
    """Giả Hub: ket_qua theo task id; gui_viec cấp id tăng dần."""

    def __init__(self, ket_qua=None):
        self.ket_qua = ket_qua or {}
        self.da_gui = []

    def enqueue_specs(self, specs):
        out = []
        for sp in specs:
            tid = f"task{len(self.da_gui)}"
            self.da_gui.append((tid, sp))
            out.append({"id": tid, "dedup": sp["dedup"], "kind": sp["kind"]})
        return out

    def fetch_tasks_status(self, ids):
        return {"tasks": {i: {"id": i, "result": self.ket_qua.get(i)} for i in ids}}


class TestKho(unittest.TestCase):
    def test_tai_nguyen_du_va_khong_trung(self):
        self.assertEqual(tai_nguyen.thieu(), [])
        self.assertTrue(tai_nguyen.cong_cu("qc_video_may").name == "qc_engine.py")
        self.assertTrue(tai_nguyen.cong_cu("doi_agent").exists())
        self.assertEqual(len(tai_nguyen.DANH_MUC), 6)

    def test_so_chung(self):
        with tempfile.TemporaryDirectory() as t:
            so = so_tam(t)
            for tab in ["BAN_GIAM_DOC", "THEO_DOI", "RD", "QC"]:
                self.assertTrue(so.co_tab(tab))
            tab = tab_kenh("do-vui")
            self.assertEqual(tab, "K_DO_VUI")
            so.them(tab, [{"ma": "a", "loai": "bai", "trang_thai": "cho_duyet", "tieu_de": "Có, dấu phẩy"}])
            self.assertTrue(so.cap_nhat(tab, "a", trang_thai="da_duyet"))
            self.assertEqual(so.doc(tab)[0]["tieu_de"], "Có, dấu phẩy")
            with self.assertRaises(ValueError):
                so.them(tab, [{"ma": "b", "loai": "la"}])


class TestRdQc(unittest.TestCase):
    def test_nghien_cuu_roi_qua_cua_qc(self):
        with tempfile.TemporaryDirectory() as t:
            so = so_tam(t)
            sp = nghien_cuu_kenh.de_bai("2026-12-01")
            nghien_cuu_kenh.ghi_task(so, [{"id": "abcdef123", "dedup": sp["dedup"]}])
            kq = {"abcdef123": {"ung_vien": [{"chu_de": "Đố vui", "video_mau": ["x", "y"], "diem": 9}, {"khong": 1}]}}
            self.assertEqual(nghien_cuu_kenh.thu_ket_qua(so, client=FakeHub(kq)), 1)
            self.assertEqual(nghien_cuu_kenh.thu_ket_qua(so, client=FakeHub(kq)), 0)
            ma = "NC-abcdef-01"

            hubf = FakeHub()
            tid = cua_qc.giao_lam_mau(so, ma, client=hubf)
            self.assertEqual(so.doc("RD")[0]["trang_thai"], "dang_thu")
            hubf.ket_qua[tid] = {"mau": [{"tieu_de": f"m{i}"} for i in range(3)]}
            self.assertEqual(cua_qc.thu(so, client=hubf)["mau"], 3)
            tid_cham = hubf.da_gui[-1][0]
            self.assertEqual(hubf.da_gui[-1][1]["assigned_to"], "verify")
            hubf.ket_qua[tid_cham] = {"diem": [{"tieu_de": "m0", "diem": 90}, {"tieu_de": "m1", "diem": 85}, {"tieu_de": "m2", "diem": 60}]}
            self.assertEqual(cua_qc.thu(so, client=hubf)["diem"], 3)
            self.assertFalse(cua_qc.kiem_mau_rd(so, ma)["qua"])  # mới 2 mẫu đạt
            cua_qc.ghi_diem(so, ma, 82, "m3")
            self.assertTrue(cua_qc.kiem_mau_rd(so, ma)["qua"])
            self.assertEqual(so.doc("RD")[0]["trang_thai"], "dat_qc")


class TestXuongTheoDoiBanGiamDoc(unittest.TestCase):
    def _repo(self, t):
        repo = pathlib.Path(t) / "agentnet-corner-nha-may"
        shutil.copytree(NM / "xuong" / "khuon_kenh", repo / "nha_may" / "xuong" / "khuon_kenh")
        g = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)  # noqa: E731
        g("init", "-q", "-b", "feat/nha-may")
        g("config", "user.email", "t@t")
        g("config", "user.name", "t")
        g("add", ".")
        g("commit", "-q", "-m", "khuon")
        return repo

    def test_luong_day_du(self):
        with tempfile.TemporaryDirectory() as t:
            repo = self._repo(t)
            so = so_tam(t)
            so.them("RD", [{"ma": "NC-1", "chu_de": "đố vui", "trang_thai": "dang_thu"}])

            # cửa QC chặn
            with self.assertRaises(PermissionError):
                tao_kenh.tao_kenh("do-vui", "Đố Vui", "", repo=repo, so=so, tu_rd="NC-1")
            with self.assertRaises(PermissionError):
                tao_kenh.tao_kenh("do-vui", "Đố Vui", "x", repo=repo, so=so)
            so.cap_nhat("RD", "NC-1", trang_thai="dat_qc")

            kq = tao_kenh.tao_kenh("do-vui", "Đố Vui", "", repo=repo, so=so, tu_rd="NC-1")
            thu_muc = pathlib.Path(kq["thu_muc"])
            self.assertEqual(kq["nhanh"], "feat/kenh-do-vui")
            kenh = json.loads((thu_muc / "channels/do-vui/kenh.json").read_text(encoding="utf-8"))
            self.assertEqual((kenh["chu_de"], kenh["tab_so_chung"]), ("đố vui", "K_DO_VUI"))
            nhanh = subprocess.run(["git", "-C", str(thu_muc), "branch", "--show-current"], capture_output=True, text=True).stdout.strip()
            self.assertEqual(nhanh, "feat/kenh-do-vui")
            self.assertEqual(so.doc("RD")[0]["trang_thai"], "da_mo")
            with self.assertRaises(ValueError):
                tao_kenh.tao_kenh("do-vui", "x", "y", repo=repo, so=so, bo_qua_qc=True)

            tao_kenh.ghi_danh_co_san("tap-lam-content-k08", "Tập Làm Content", "kiến thức", "feat/tap-lam-content", "", so=so)
            tao_kenh.ghi_danh_co_san("ggmap-scout", "GG Map Scout", "thử", "feat/ggmap-scout", "", tang="rd", so=so)
            self.assertEqual([r["tang"] for r in so.doc("BAN_GIAM_DOC")], ["xuong", "xuong", "rd"])

            # vòng làm việc
            ngay = dt.date.today().isoformat()
            tab = "K_DO_VUI"
            specs = vong_lam_viec.de_bai_ngay("do-vui", kenh, vong_lam_viec.tom_tat_so(so, tab, ngay), ngay)
            self.assertFalse(specs[0]["payload"]["tam_dung_tao_video_muse"])
            self.assertTrue(vong_lam_viec.tam_dung_video_muse(slug="phim-ma-dan-gian"))
            self.assertEqual([s["payload"]["vai"].split(" ·")[0] for s in specs], ["1. Minh", "2. Tuệ", "3. Mỹ", "4. Phát", "5. Mẫn"])
            tasks = [{"id": f"t{i}", "dedup": s["dedup"]} for i, s in enumerate(specs)]
            self.assertEqual(vong_lam_viec.ghi_viec_vao_so(so, tab, specs, tasks, ngay), 5)
            self.assertEqual(vong_lam_viec.ghi_viec_vao_so(so, tab, specs, tasks, ngay), 0)
            ket = {
                "t2": {"bai_moi": [{"ma_bai": "CD-001 Phép tính", "tieu_de": "Phép tính trái cây", "episode_json": {"title": "x"}, "caption": "c"}]},
                "t4": {"danh_gia": {"bai": [{"ma_bai": "cd_001", "luot_xem": 1200, "diem": 8}], "luat_moi": ["Hook dưới 3 giây"]}},
            }
            self.assertEqual(vong_lam_viec.thu_ket_qua(so, "do-vui", client=FakeHub(ket), repo=thu_muc), 3)
            self.assertTrue(any((thu_muc / "channels/do-vui/episodes").glob("cd_001*/episode.json")))

            data = bang_dieu_khien.du_lieu(so, "do-vui", kenh, ngay)
            self.assertEqual((data["kpi"]["luot_xem_7_ngay"], data["kpi"]["kho"], data["kpi"]["viec_hom_nay"]), (1200, 1, 5))
            self.assertIn("Phép tính trái cây", bang_dieu_khien.dung_trang(data))

            # theo dõi: do-vui kho 1 < 35 → vàng; 21h chưa đăng → đỏ; kênh có sẵn chưa ghi sổ → vàng; rd bỏ qua
            den = {r["kenh"]: r for r in theo_doi.quet(so, ngay, gio=21)}
            self.assertEqual(set(den), {"do-vui", "tap-lam-content-k08"})
            self.assertEqual(den["do-vui"]["muc_do"], "do")
            self.assertIn("kho còn 1", den["do-vui"]["canh_bao"])
            self.assertEqual(den["tap-lam-content-k08"]["muc_do"], "vang")
            theo_doi.quet(so, ngay, gio=21)
            self.assertEqual(len(so.doc("THEO_DOI")), 2)  # cập nhật, không nhân đôi

            # ban giám đốc
            so.them("RD", [{"ma": "NC-2", "chu_de": "khoa học", "trang_thai": "dat_qc"}])
            tong = bao_cao_tong.tong_hop(so, ngay, gio=21)
            muc = [q["muc"] for q in tong["can_quyet"]]
            self.assertEqual(muc[0], "do")
            self.assertIn("mo", muc)
            self.assertIn("duyet", muc)
            self.assertIn("luat", muc)
            self.assertEqual(tong["dem"]["xuong"], 2)
            self.assertIn("VIỆC CẦN BẠN QUYẾT", bao_cao_tong.bao_cao_chu(tong))
            self.assertNotIn("/*__DATA__*/", bao_cao_tong.dung_trang(tong))

    def test_kiem_soat_kenh_va_quiet_hours(self):
        with tempfile.TemporaryDirectory() as t:
            tp = pathlib.Path(t)
            cfg_s = tp / "system.json"
            cfg_s.write_text(json.dumps({"quiet_hours_enabled": True, "quiet_hours_start": "22:30", "quiet_hours_end": "08:00", "max_workers": 3}), encoding="utf-8")
            cfg_c = tp / "channels.json"
            cfg_c.write_text(json.dumps([
                {"channel_id": "KENH_010", "name": "Tin", "active": True, "schedule_slots": ["07:00"], "image_schedule_slots": ["17:00"], "daily_quota": 3},
                {"channel_id": "KENH_008", "name": "Content", "active": True, "schedule_slots": ["11:20"], "image_schedule_slots": ["19:15"], "daily_quota": 3},
            ]), encoding="utf-8")
            up = tp / "videos_upload"
            (up / "KENH_008_ChiDepDiCau" / "03_CHUAN_BI_UP").mkdir(parents=True)
            for i in range(7):
                (up / "KENH_008_ChiDepDiCau" / "03_CHUAN_BI_UP" / f"v{i}.mp4").write_text("x", encoding="utf-8")
            kq = kiem_soat_kenh.quet_hien_trang(cfg_c, cfg_s, up, tp / "missing.db")
            self.assertEqual(kq["kenh"][0]["muc_do"], "do")  # KENH_010 rỗng kho 03_CHUAN_BI_UP
            self.assertIn("quiet_hours", kq["kenh"][0]["canh_bao"])
            self.assertEqual(kq["kenh"][1]["muc_do"], "xanh")  # KENH_008 đủ 7 bài và không đụng quiet_hours

    def test_cau_noi_giakhanh_loc_sach(self):
        with tempfile.TemporaryDirectory() as t:
            tp = pathlib.Path(t)
            op = tp / "online_snapshot.json"
            an = tp / "analytics_snapshot.json"
            op.write_text(json.dumps({"snapshot": {
                "date_local": "2026-12-01", "automation_score": 72,
                "channels": [{"channel_id": "KENH_008", "name": "Tập Làm", "ready_count": 7, "access_token": "EAAsecret"}],
            }}), encoding="utf-8")
            an.write_text(json.dumps({
                "status": "PARTIAL", "observed_at": "2026-12-01T15:30:00Z",
                "pages": [
                    {"name": "Page A", "status": "UNAVAILABLE", "error_code": 190, "error_subcode": 467},
                    {"name": "Page B", "status": "COLLECTED"},
                ],
            }), encoding="utf-8")
            gk = cau_noi_giakhanh.doc_snapshot(url="http://127.0.0.1:1/khong_co", op_file=op, an_file=an)
            self.assertEqual((gk["automation_score"], gk["page_loi_meta"], gk["tong_page"]), (72, 1, 2))
            self.assertNotIn("EAAsecret", json.dumps(gk))


if __name__ == "__main__":
    unittest.main()
