import datetime as dt
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import bang_dieu_khien  # noqa: E402
import nghien_cuu_kenh  # noqa: E402
import tao_kenh  # noqa: E402
import vong_lam_viec  # noqa: E402
from so_chung import SoChung, khoi_tao, tab_kenh  # noqa: E402


def so_tam(tmp):
    return khoi_tao(SoChung(thu_muc=pathlib.Path(tmp) / "so", sheet_id="", dung_gsheets=False))


class FakeHub:
    def __init__(self, ket_qua):
        self.ket_qua = ket_qua

    def fetch_tasks_status(self, ids):
        return {"tasks": {i: {"id": i, "result": self.ket_qua.get(i)} for i in ids}}


class TestSoChung(unittest.TestCase):
    def test_tab_va_them_cap_nhat(self):
        with tempfile.TemporaryDirectory() as t:
            so = so_tam(t)
            self.assertEqual(tab_kenh("do-vui"), "K_DO_VUI")
            tab = tab_kenh("do-vui")
            self.assertTrue(so.tao_tab(tab))
            self.assertFalse(so.tao_tab(tab))
            so.them(tab, [{"ma": "a", "loai": "bai", "trang_thai": "cho_duyet", "tieu_de": "Có, dấu phẩy"}])
            self.assertTrue(so.cap_nhat(tab, "a", trang_thai="da_duyet"))
            self.assertEqual(so.doc(tab)[0]["trang_thai"], "da_duyet")
            self.assertEqual(so.doc(tab)[0]["tieu_de"], "Có, dấu phẩy")
            with self.assertRaises(ValueError):
                so.them(tab, [{"ma": "b", "loai": "la"}])
            with self.assertRaises(ValueError):
                so.them(tab, [{"cot_la": 1}])


class TestNghienCuu(unittest.TestCase):
    def test_de_bai_va_gom(self):
        sp = nghien_cuu_kenh.de_bai("2026-12-01")
        self.assertEqual(sp["assigned_to"], "research")
        with tempfile.TemporaryDirectory() as t:
            so = so_tam(t)
            nghien_cuu_kenh.ghi_task(so, [{"id": "abcdef123", "dedup": sp["dedup"]}])
            kq = {"abcdef123": {"ung_vien": [{"chu_de": "Đố vui", "video_mau": ["x", "y"], "diem": 9}, {"khong": 1}]}}
            self.assertEqual(nghien_cuu_kenh.thu_ket_qua(so, client=FakeHub(kq)), 1)
            self.assertEqual(nghien_cuu_kenh.thu_ket_qua(so, client=FakeHub(kq)), 0)  # không trùng
            r = so.doc("NGHIEN_CUU")[0]
            self.assertEqual((r["ma"], r["video_mau"]), ("NC-abcdef-01", "x y"))


class TestTaoKenhVaVong(unittest.TestCase):
    def _repo(self, t):
        repo = pathlib.Path(t) / "agentnet-corner-marketing"
        (repo / "marketing").mkdir(parents=True)
        shutil.copytree(ROOT / "khuon_kenh", repo / "marketing" / "khuon_kenh")
        g = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)  # noqa: E731
        g("init", "-q", "-b", "feat/phong-marketing-muse")
        g("-c", "user.email=t@t", "-c", "user.name=t", "add", ".")
        g("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "khuon")
        g("config", "user.email", "t@t")
        g("config", "user.name", "t")
        return repo

    def test_tao_kenh_roi_chay_vong(self):
        with tempfile.TemporaryDirectory() as t:
            repo = self._repo(t)
            so = so_tam(t)
            so.them("NGHIEN_CUU", [{"ma": "NC-1", "chu_de": "đố vui", "trang_thai": "cho"}])
            kq = tao_kenh.tao_kenh("do-vui", "Đố Vui", "ảnh đố vui", repo=repo, so=so, tu_nghien_cuu="NC-1")
            thu_muc = pathlib.Path(kq["thu_muc"])
            self.assertEqual(kq["nhanh"], "feat/kenh-do-vui")
            kenh = json.loads((thu_muc / "channels/do-vui/kenh.json").read_text(encoding="utf-8"))
            self.assertEqual((kenh["ten_kenh"], kenh["tab_so_chung"]), ("Đố Vui", "K_DO_VUI"))
            nhanh = subprocess.run(["git", "-C", str(thu_muc), "branch", "--show-current"], capture_output=True, text=True).stdout.strip()
            self.assertEqual(nhanh, "feat/kenh-do-vui")
            self.assertEqual(so.doc("TONG")[0]["tab"], "K_DO_VUI")
            self.assertEqual(so.doc("NGHIEN_CUU")[0]["trang_thai"], "xong")
            with self.assertRaises(ValueError):
                tao_kenh.tao_kenh("do-vui", "x", "y", repo=repo, so=so)
            with self.assertRaises(ValueError):
                tao_kenh.tao_kenh("Sai Slug", "x", "y", repo=repo, so=so)

            ngay = dt.date.today().isoformat()
            tab = "K_DO_VUI"
            specs = vong_lam_viec.de_bai_ngay("do-vui", kenh, vong_lam_viec.tom_tat_so(so, tab, ngay), ngay)
            self.assertEqual([s["payload"]["vai"].split(" ·")[0] for s in specs], ["1. Minh", "2. Tuệ", "3. Mỹ", "4. Phát", "5. Mẫn"])
            self.assertEqual(len({s["dedup"] for s in specs}), 5)
            tasks = [{"id": f"t{i}", "dedup": s["dedup"]} for i, s in enumerate(specs)]
            self.assertEqual(vong_lam_viec.ghi_viec_vao_so(so, tab, specs, tasks, ngay), 5)
            self.assertEqual(vong_lam_viec.ghi_viec_vao_so(so, tab, specs, tasks, ngay), 0)

            ket = {
                "t2": {"bai_moi": [{"ma_bai": "CD-001 Phép tính", "tieu_de": "Phép tính trái cây", "episode_json": {"title": "x"}, "caption": "c"}]},
                "t4": {"danh_gia": {"bai": [{"ma_bai": "cd_001", "luot_xem": 1200, "diem": 8}], "luat_moi": ["Hook dưới 3 giây"]}},
            }
            them = vong_lam_viec.thu_ket_qua(so, "do-vui", client=FakeHub(ket), repo=thu_muc)
            self.assertEqual(them, 3)
            self.assertTrue(any((thu_muc / "channels/do-vui/episodes").glob("cd_001*/episode.json")))
            rows = so.doc(tab)
            self.assertEqual(sum(r["loai"] == "luat" for r in rows), 1)
            self.assertEqual(sum(r["trang_thai"] == "xong" and r["loai"] == "viec" for r in rows), 2)

            data = bang_dieu_khien.du_lieu(so, "do-vui", kenh, ngay)
            self.assertEqual(data["kpi"]["luot_xem_7_ngay"], 1200)
            self.assertEqual(data["kpi"]["kho"], 1)
            self.assertEqual(data["kpi"]["viec_hom_nay"], 5)
            html = bang_dieu_khien.dung_trang(data)
            self.assertIn("Phép tính trái cây", html)
            self.assertNotIn("/*__DATA__*/", html)


if __name__ == "__main__":
    unittest.main()
