import datetime as dt
import json
import pathlib
import sys
import tempfile
import unittest

NM = pathlib.Path(__file__).resolve().parents[1]
for p in ["", "tu_dong", "xuong", "theo_doi", "ban_giam_doc"]:
    sys.path.insert(0, str(NM / p))

import chay  # noqa: E402
import lenh  # noqa: E402
from so_chung import SoChung, khoi_tao  # noqa: E402

CHU = 111
LA = 999


class BotGia(lenh.BotNhaMay):
    def __init__(self, f):
        self.f = f
        self.cfg = {"bot_token": "x", "chu_ids": [], "chat_id": ""}
        lenh.ghi_cau_hinh(self.cfg, f)
        self.hang_doi = []
        self.da_gui = []
        self._id = 0

    def nhan(self, uid, text):
        self._id += 1
        self.hang_doi.append({"update_id": self._id, "message": {
            "from": {"id": uid, "first_name": "Chủ" if uid == CHU else "Lạ"},
            "chat": {"id": uid, "type": "private"}, "text": text}})

    def tin_moi(self, offset):
        ds = [u for u in self.hang_doi if u["update_id"] >= offset]
        return ds

    def gui(self, chat_id, text_html):
        self.da_gui.append((str(chat_id), text_html))
        return True


class TestHopLenh(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        tp = pathlib.Path(self.t.name)
        self.so = khoi_tao(SoChung(thu_muc=tp / "so", sheet_id="", dung_gsheets=False))
        self.bot = BotGia(tp / "bot.json")
        self.luc = dt.datetime(2026, 12, 2, 19, 0)
        self.bc = chay.BoChay(self.so, repo=NM.parent, bay_gio=self.luc, fetch=False,
                              gui_tin=lambda s: True, bot=self.bot)

    def tearDown(self):
        self.t.cleanup()

    def ghep(self):
        (self.so.thu_muc / "lenh_state.json").write_text(json.dumps({"ma_ghep": "123456"}), encoding="utf-8")
        self.bot.nhan(LA, "/start 000000")
        self.bot.nhan(CHU, "/start 123456")
        lenh.nhan_tin(self.so, self.bot, self.luc)

    def test_ghep_chu_va_chan_nguoi_la(self):
        self.ghep()
        self.assertEqual(self.bot.cfg["chu_ids"], [CHU])
        self.assertEqual(json.loads(self.bot.f.read_text(encoding="utf-8"))["chat_id"], str(CHU))
        self.assertIn("chưa được ghép", self.bot.da_gui[0][1])
        self.bot.nhan(LA, "/that")
        lenh.nhan_tin(self.so, self.bot, self.luc)
        self.assertEqual(self.so.doc("LENH"), [])  # người lạ không ra lệnh được

    def test_lenh_worker_agent_va_hen_gio(self):
        self.ghep()
        self.so.them("SUA_WF", [{"ma": "WF-1", "trang_thai": "cho_duyet"}])
        for t in ["/duyet WF-1", "/that", "sửa lỗi merge kênh phim ma", "@22:00 /chay theo_doi", "/lenh"]:
            self.bot.nhan(CHU, t)
        moi = lenh.nhan_tin(self.so, self.bot, self.luc)
        self.assertEqual(len(moi), 5)
        self.assertEqual(lenh.nhan_tin(self.so, self.bot, self.luc), [])  # offset: không nhận lại
        loai = [r["loai"] for r in self.so.doc("LENH")]
        self.assertEqual(loai, ["worker", "worker", "agent", "worker", "worker"])
        self.assertEqual(self.so.doc("LENH")[3]["luc_lam"], "2026-12-02 22:00")

        kq = self.bc.nhan_lenh()
        self.assertEqual(sum(1 for k in kq if k.ket_qua == "ok" and k.doi_tuong.startswith("lệnh")), 3)
        self.assertEqual(self.so.doc("SUA_WF")[0]["trang_thai"], "duyet")
        self.assertTrue(self.bc.that)
        self.assertTrue(chay.BoChay(self.so, repo=NM.parent, fetch=False, gui_tin=lambda s: True).that)  # nhớ chế độ
        tt = {r["noi_dung"]: r["trang_thai"] for r in self.so.doc("LENH")}
        self.assertEqual(tt["@22:00 /chay theo_doi".split(" ", 1)[1]], "cho")  # chưa tới giờ
        self.assertEqual(tt["sửa lỗi merge kênh phim ma"], "cho")  # chờ agent

        cho = lenh.cho_agent(self.so, self.luc)
        self.assertEqual([r["noi_dung"] for r in cho], ["sửa lỗi merge kênh phim ma"])
        self.assertTrue(lenh.ket_thuc(self.so, cho[0]["ma"], "đã sửa, push 1 commit", loi=False, bot=self.bot))
        self.assertIn("đã sửa", self.bot.da_gui[-1][1])

        bc22 = chay.BoChay(self.so, repo=NM.parent, bay_gio=dt.datetime(2026, 12, 2, 22, 1), fetch=False,
                           gui_tin=lambda s: True, bot=self.bot)
        bc22.nhan_lenh()
        self.assertEqual({r["trang_thai"] for r in self.so.doc("LENH")}, {"xong"})

    def test_lenh_sai_bao_loi(self):
        self.ghep()
        self.bot.nhan(CHU, "/chay khong_co")
        lenh.nhan_tin(self.so, self.bot, self.luc)
        self.bc.nhan_lenh()
        self.assertEqual(self.so.doc("LENH")[0]["trang_thai"], "loi")
        self.assertIn("❌", self.bot.da_gui[-1][1])


if __name__ == "__main__":
    unittest.main()
