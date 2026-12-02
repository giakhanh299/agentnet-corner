import datetime as dt
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

NM = pathlib.Path(__file__).resolve().parents[1]
for p in ["", "tu_dong", "xuong", "theo_doi", "ban_giam_doc", "doi_agent"]:
    sys.path.insert(0, str(NM / p))

import chay  # noqa: E402
import git_an_toan as g  # noqa: E402
import sua_wf  # noqa: E402
import trao_doi_muse  # noqa: E402
from so_chung import SoChung, khoi_tao  # noqa: E402

TEST_OK = """import pathlib, unittest
class T(unittest.TestCase):
    def test_khong_hong(self):
        self.assertFalse(pathlib.Path(__file__).resolve().parents[1].joinpath("HONG").exists())
"""


def sh(cwd, *a):
    return subprocess.run(["git", "-C", str(cwd), *a], check=True, capture_output=True, text=True).stdout.strip()


class Kho:
    """origin (bare) + thư mục khuôn feat/nha-may + thư mục kênh feat/kenh-do-vui."""

    def __init__(self, t):
        t = pathlib.Path(t)
        self.origin = t / "origin.git"
        sh(t, "init", "-q", "--bare", "-b", "main", str(self.origin))
        seed = t / "seed"
        sh(t, "clone", "-q", str(self.origin), str(seed))
        self.cau_hinh(seed)
        (seed / "t_tests").mkdir()
        (seed / "t_tests/test_ok.py").write_text(TEST_OK, encoding="utf-8")
        (seed / "channels/do-vui").mkdir(parents=True)
        (seed / "channels/do-vui/luat.md").write_text("# Luật\n", encoding="utf-8")
        (seed / "channels/do-vui/kenh.json").write_text('{"dinh_dang": {"do_dai_s": 60}}', encoding="utf-8")
        (seed / "chung.txt").write_text("1\n", encoding="utf-8")
        sh(seed, "checkout", "-q", "-b", "feat/core-shared")
        sh(seed, "add", ".")
        sh(seed, "commit", "-q", "-m", "goc")
        for b in ["feat/core-shared", "feat/nha-may", "feat/kenh-do-vui", "main"]:
            sh(seed, "push", "-q", "origin", f"HEAD:refs/heads/{b}")
        self.seed = seed
        self.nm = t / "nm"
        sh(t, "clone", "-q", "-b", "feat/nha-may", str(self.origin), str(self.nm))
        self.cau_hinh(self.nm)
        self.kenh = t / "kenh"
        sh(self.nm, "worktree", "add", "-q", "-b", "feat/kenh-do-vui", str(self.kenh), "origin/feat/kenh-do-vui")
        sh(self.kenh, "branch", "-q", "--set-upstream-to", "origin/feat/kenh-do-vui")
        self.test = [[sys.executable, "-m", "unittest", "discover", "-s", "t_tests"]]
        self.cho_phep = {"feat/nha-may", "feat/kenh-do-vui"}

    @staticmethod
    def cau_hinh(d):
        sh(d, "config", "user.email", "t@t")
        sh(d, "config", "user.name", "t")

    def commit_cong_cu(self, file="chung.txt", noi_dung="2\n"):
        sh(self.seed, "checkout", "-q", "feat/core-shared")
        (self.seed / file).write_text(noi_dung, encoding="utf-8")
        sh(self.seed, "add", file)
        sh(self.seed, "commit", "-q", "-m", "cong cu moi")
        sh(self.seed, "push", "-q", "origin", "HEAD:refs/heads/feat/core-shared")

    def tren_origin(self, b):
        return sh(self.origin, "rev-parse", b)


class TestLuatChan(unittest.TestCase):
    def test_duoc_push(self):
        cp = {"feat/kenh-a", "main", "feat/core-shared"}
        self.assertFalse(g.duoc_push("main", cp))
        self.assertFalse(g.duoc_push("feat/core-shared", cp))
        self.assertFalse(g.duoc_push("feat/la", cp))
        self.assertTrue(g.duoc_push("feat/kenh-a", cp))
        self.assertTrue(g.duoc_push("wf/wf-1", set()))

    def test_file_duoc_sua(self):
        self.assertTrue(sua_wf.file_duoc_sua("channels/do-vui/luat.md"))
        self.assertTrue(sua_wf.file_duoc_sua("nha_may/xuong/nhan_vien.json"))
        self.assertFalse(sua_wf.file_duoc_sua("channels/do-vui/x.py"))
        self.assertFalse(sua_wf.file_duoc_sua("channels/../bridges/qc_engine.py"))
        self.assertFalse(sua_wf.file_duoc_sua("bridges/README.md"))


class TestGitAnToan(unittest.TestCase):
    def test_thu_roi_that_roi_push(self):
        with tempfile.TemporaryDirectory() as t:
            k = Kho(t)
            k.commit_cong_cu()
            dau = g.sha(k.kenh, "HEAD")
            kq = g.cap_nhat_nhanh(k.kenh, "feat/kenh-do-vui", ["feat/core-shared"], k.cho_phep, k.test, that=False)
            self.assertEqual(kq.ket_qua, "thu")
            self.assertIn("sẽ merge feat/core-shared (1 commit)", str(kq))
            self.assertEqual(g.sha(k.kenh, "HEAD"), dau)  # chạy thử không đổi gì

            kq = g.cap_nhat_nhanh(k.kenh, "feat/kenh-do-vui", ["feat/core-shared"], k.cho_phep, k.test, that=True)
            self.assertEqual(kq.ket_qua, "ok", str(kq))
            self.assertIn("đã push", str(kq))
            self.assertEqual(k.tren_origin("feat/kenh-do-vui"), g.sha(k.kenh, "HEAD"))

    def test_bo_qua_khi_sua_do(self):
        with tempfile.TemporaryDirectory() as t:
            k = Kho(t)
            k.commit_cong_cu()
            (k.kenh / "chung.txt").write_text("dang sua\n", encoding="utf-8")
            kq = g.cap_nhat_nhanh(k.kenh, "feat/kenh-do-vui", ["feat/core-shared"], k.cho_phep, k.test, that=True)
            self.assertEqual(kq.ket_qua, "bo_qua")
            self.assertEqual((k.kenh / "chung.txt").read_text(encoding="utf-8"), "dang sua\n")

    def test_xung_dot_thi_huy(self):
        with tempfile.TemporaryDirectory() as t:
            k = Kho(t)
            k.commit_cong_cu(noi_dung="ben cong cu\n")
            (k.kenh / "chung.txt").write_text("ben kenh\n", encoding="utf-8")
            sh(k.kenh, "commit", "-q", "-am", "kenh sua")
            dau = g.sha(k.kenh, "HEAD")
            kq = g.cap_nhat_nhanh(k.kenh, "feat/kenh-do-vui", ["feat/core-shared"], k.cho_phep, k.test, that=True)
            self.assertEqual(kq.ket_qua, "loi")
            self.assertIn("xung đột", str(kq))
            self.assertEqual(g.sha(k.kenh, "HEAD"), dau)
            self.assertTrue(g.sach(k.kenh))
            self.assertNotEqual(k.tren_origin("feat/kenh-do-vui"), dau)  # không push

    def test_test_truot_thi_quay_ve(self):
        with tempfile.TemporaryDirectory() as t:
            k = Kho(t)
            k.commit_cong_cu(file="HONG", noi_dung="x")
            dau = g.sha(k.kenh, "HEAD")
            kq = g.cap_nhat_nhanh(k.kenh, "feat/kenh-do-vui", ["feat/core-shared"], k.cho_phep, k.test, that=True)
            self.assertEqual(kq.ket_qua, "loi")
            self.assertIn("test trượt", str(kq))
            self.assertEqual(g.sha(k.kenh, "HEAD"), dau)
            self.assertFalse((k.kenh / "HONG").exists())

    def test_khong_push_main(self):
        with tempfile.TemporaryDirectory() as t:
            k = Kho(t)
            sh(k.kenh, "checkout", "-q", "-b", "main-tam")
            kq = g.KetQua("x")
            (k.kenh / "a.txt").write_text("a", encoding="utf-8")
            sh(k.kenh, "add", "a.txt")
            sh(k.kenh, "commit", "-q", "-m", "a")
            g.push(k.kenh, "main", {"main"}, True, kq)
            self.assertIn("không được push main", str(kq))


class TestSuaWf(unittest.TestCase):
    def test_de_xuat_duyet_ap(self):
        with tempfile.TemporaryDirectory() as t:
            k = Kho(t)
            so = khoi_tao(SoChung(thu_muc=pathlib.Path(t) / "so", sheet_id="", dung_gsheets=False))
            with self.assertRaises(PermissionError):
                sua_wf.de_xuat(so, "feat/kenh-do-vui", "bridges/qc_engine.py", "thay_toan_bo", "x", "")
            ma = sua_wf.de_xuat(so, "feat/kenh-do-vui", "channels/do-vui/luat.md", "them_dong", "Hook dưới 3 giây", "lướt nhiều")
            ma2 = sua_wf.de_xuat(so, "feat/kenh-do-vui", "channels/do-vui/kenh.json", "json_dat",
                                 json.dumps({"duong_dan": "dinh_dang.do_dai_s", "gia_tri": 45}), "ngắn hơn")
            self.assertEqual(sua_wf.ap_duyet(so, k.nm, k.cho_phep, k.test, True), [])  # chưa duyệt thì không làm gì
            so.cap_nhat("SUA_WF", ma, trang_thai="duyet")
            so.cap_nhat("SUA_WF", ma2, trang_thai="duyet")
            kq = sua_wf.ap_duyet(so, k.nm, k.cho_phep, k.test, that=True)
            self.assertEqual([x.ket_qua for x in kq], ["ok", "ok"], [str(x) for x in kq])
            self.assertIn("- Hook dưới 3 giây", (k.kenh / "channels/do-vui/luat.md").read_text(encoding="utf-8"))
            self.assertEqual(json.loads((k.kenh / "channels/do-vui/kenh.json").read_text(encoding="utf-8"))["dinh_dang"]["do_dai_s"], 45)
            self.assertEqual(k.tren_origin("feat/kenh-do-vui"), g.sha(k.kenh, "HEAD"))
            self.assertEqual({r["trang_thai"] for r in so.doc("SUA_WF")}, {"da_ap"})
            self.assertNotIn("wf/", sh(k.nm, "branch", "--list", "wf/*"))  # dọn nhánh tạm


class TestBoChay(unittest.TestCase):
    def _bo(self, t, k, bay_gio, that=False):
        so = khoi_tao(SoChung(thu_muc=pathlib.Path(t) / "so", sheet_id="", dung_gsheets=False))
        if not so.doc("BAN_GIAM_DOC"):
            so.them("BAN_GIAM_DOC", [{"slug": "do-vui", "ten_kenh": "Đố Vui", "tang": "xuong", "nhanh": "feat/kenh-do-vui",
                                      "thu_muc": str(k.kenh), "tab": "K_DO_VUI", "trang_thai": "dang_chay"}])
        lich = json.loads(chay.LICH.read_text(encoding="utf-8"))
        lich["lenh_test"] = k.test
        self.tin = getattr(self, "tin", [])
        return chay.BoChay(so, repo=k.nm, lich=lich, that=that, bay_gio=bay_gio,
                           gui_tin=lambda s: self.tin.append(s) or True)

    def test_trao_doi_muse_15p_chong_lap_va_khong_spam(self):
        class HubGia:
            def __init__(self):
                self.tasks = {"t0": {"id": "t0", "assigned_to": "verify", "status": "SUBMITTED", "result": {"summary": "xong 0", "kind": "test"}}}
                self.sent = []

            def fetch_tasks_status(self, ids):
                return {"tasks": {i: self.tasks[i] for i in ids if i in self.tasks}}

            def enqueue_specs(self, specs):
                out = []
                for sp in specs:
                    tid = f"t{len(self.tasks)}"
                    self.tasks[tid] = {"id": tid, "assigned_to": sp["assigned_to"], "status": "QUEUED", "result": None}
                    self.sent.append(sp["dedup"])
                    out.append({"id": tid, "dedup": sp["dedup"], "assigned_to": sp["assigned_to"]})
                return out

        with tempfile.TemporaryDirectory() as t:
            so = khoi_tao(SoChung(thu_muc=pathlib.Path(t) / "so", sheet_id="", dung_gsheets=False))
            (so.thu_muc / "trao_doi_muse_tasks.json").write_text(json.dumps([{"id": "t0"}]), encoding="utf-8")
            tin = []
            hg = HubGia()
            now = dt.datetime(2026, 12, 2, 5, 30)
            # Nhịp 1: thu t0 mới nộp + gửi vòng 1
            r1 = trao_doi_muse.nhip_15p(so, True, client=hg, gui_tin=tin.append, send_chief=lambda x: {"command_id": "c1"}, bay_gio=now)
            self.assertEqual(len(tin), 1)
            self.assertEqual(len(hg.sent), 1)
            self.assertTrue((so.thu_muc / "dashboard" / "trao_doi_muse_ket_qua.md").exists())
            # Nhịp 2 (15p sau): t1 vẫn QUEUED → không spam vòng 2, không báo lại t0
            r2 = trao_doi_muse.nhip_15p(so, True, client=hg, gui_tin=tin.append, send_chief=lambda x: {"command_id": "c2"}, bay_gio=now + dt.timedelta(minutes=15))
            self.assertEqual(len(tin), 1)
            self.assertEqual(len(hg.sent), 1)
            self.assertIn("còn 1 task", r2[0]["chi_tiet"])
            # t1 xong → nhịp 3 thu t1 + gửi vòng 2
            hg.tasks["t1"]["status"] = "SUBMITTED"
            hg.tasks["t1"]["result"] = {"summary": "xong 1"}
            trao_doi_muse.nhip_15p(so, True, client=hg, gui_tin=tin.append, send_chief=lambda x: {"command_id": "c3"}, bay_gio=now + dt.timedelta(minutes=30))
            self.assertEqual(len(tin), 2)
            self.assertEqual(len(hg.sent), 2)

    def test_bao_content_co_nhan_qc_va_thu_gui(self):
        import bao_content_co_nhan as bcc

        body_words_1 = " ".join([f"a{i}" for i in range(185)])
        body_words_2 = " ".join([f"b{i}" for i in range(185)])
        valid_script = (
            "Có một nỗi đau rất thật: nhiều người giữ kín tâm sự lâu ngày đến mức tự cô lập chính mình trong công việc, tiền bạc, gia đình. "
            f"{body_words_1} Vì sao vậy? Người từng trải hiểu rằng người xưa có câu biết người biết ta."
        )
        valid_script_2 = (
            "Có một sự thật phũ phàng: bạn càng nể nang lúc làm ăn chung thì lúc mất tiền càng khó nói chuyện rạch ròi với nhau. "
            f"{body_words_2} Vì sao vậy? Người từng trải hiểu rằng cổ nhân dạy tiền bạc phân minh."
        )
        bad_script = "Có một nỗi đau vô vi " + body_words_1
        bad_ai_name = (
            "Có một nỗi đau rất thật: nhiều người ôm việc quá nhiều rồi mệt mỏi trong công việc, tiền bạc, gia đình. "
            "Chị Mai làm quản lý suốt ngày gánh thay. " + body_words_1 + " Người từng trải hiểu."
        )
        ok_name, why_name = bcc.kiem_tra_kich_ban({"title_1": "A", "title_2": "B", "script": bad_ai_name})
        self.assertFalse(ok_name)
        self.assertIn("nhân vật giả", why_name)

        class HubGia:
            def __init__(self):
                self.tasks = {
                    "b0": {
                        "id": "b0",
                        "assigned_to": "engineer",
                        "status": "SUBMITTED",
                        "result": {
                            "hook_gop_y": ["Hook A", "Hook B"],
                            "scripts": [
                                {"title_1": "Càng Hiền Càng Thiệt", "title_2": "Sự Thật Đắng Lòng", "topic": "T1", "script": valid_script},
                                {"title_1": "Bài Lỗi Cổ", "title_2": "Bị Loại", "topic": "T2", "script": bad_script},
                            ],
                        },
                    }
                }
                self.sent = []

            def fetch_tasks_status(self, ids):
                return {"tasks": {i: self.tasks[i] for i in ids if i in self.tasks}}

            def enqueue_specs(self, specs):
                out = []
                for sp in specs:
                    tid = f"b{len(self.tasks)}"
                    self.tasks[tid] = {"id": tid, "assigned_to": sp["assigned_to"], "status": "QUEUED", "result": None}
                    self.sent.append(sp["dedup"])
                    out.append({"id": tid, "dedup": sp["dedup"], "assigned_to": sp["assigned_to"]})
                return out

        with tempfile.TemporaryDirectory() as t:
            tp = pathlib.Path(t)
            so = khoi_tao(SoChung(thu_muc=tp / "so", sheet_id="", dung_gsheets=False))
            inbox = tp / "inbox_scripts"
            (so.thu_muc / bcc.TASKS_FILE).write_text(json.dumps([{"id": "b0", "batch_so": 1}]), encoding="utf-8")
            tin = []
            hg = HubGia()
            res = bcc.chay_nhip(
                so, True, muc_tieu=200, batch_size=20, song_song=2,
                inbox_dir=inbox, client=hg, gui_tin=tin.append,
                send_chief=lambda x: {"command_id": "cmd1"}, bay_gio=dt.datetime(2026, 12, 2, 9, 5),
            )
            self.assertEqual((res["moi_ghi"], res["bi_loai"], res["vua_gui_batch"]), (1, 1, 2))
            self.assertEqual(len(list(inbox.glob("*.json"))), 1)
            self.assertEqual(len(hg.sent), 2)

            # Ho tro nop JSON Gemini Web qua o summary cua form /portal
            hg.tasks["b1"]["status"] = "SUBMITTED"
            hg.tasks["b1"]["result"] = {
                "summary": "```json\n" + json.dumps([
                    {"title_1": "Tin Nhầm Người Quen", "title_2": "Mất Cả Tiền Tình", "topic": "T3", "script": valid_script_2}
                ], ensure_ascii=False) + "\n```"
            }
            res2 = bcc.chay_nhip(
                so, True, muc_tieu=200, batch_size=20, song_song=2,
                inbox_dir=inbox, client=hg, gui_tin=tin.append,
                send_chief=lambda x: {"command_id": "cmd2"}, bay_gio=dt.datetime(2026, 12, 2, 9, 20),
            )
            self.assertEqual(res2["moi_ghi"], 1)
            self.assertEqual(len(list(inbox.glob("*.json"))), 2)

    def test_bao_tao_video_15p_tru_phim_ma(self):
        import bao_tao_video_15p as btv

        class HubGia:
            def __init__(self):
                self.tasks = {}
                self.sent = []

            def fetch_tasks_status(self, ids):
                return {"tasks": {i: self.tasks[i] for i in ids if i in self.tasks}}

            def enqueue_specs(self, specs):
                out = []
                for sp in specs:
                    tid = f"v{len(self.tasks)}"
                    self.tasks[tid] = {"id": tid, "assigned_to": sp["assigned_to"], "status": "QUEUED", "result": None}
                    self.sent.append(sp)
                    out.append({"id": tid, "dedup": sp["dedup"], "assigned_to": sp["assigned_to"]})
                return out

        with tempfile.TemporaryDirectory() as t:
            so = khoi_tao(SoChung(thu_muc=pathlib.Path(t) / "so", sheet_id="", dung_gsheets=False))
            so.them("BAN_GIAM_DOC", [
                {"slug": "phim-ma-dan-gian", "ten_kenh": "Phim Ma Dân Gian", "tang": "xuong", "trang_thai": "dang_chay", "tab": "K_PM"},
                {"slug": "sa-ban-lang-que", "ten_kenh": "Sa Bàn Làng Quê", "tang": "xuong", "trang_thai": "dang_chay", "tab": "K_SB"},
            ])
            fake_12 = {"kenh": [
                {"channel_id": "KENH_002", "ten": "Bật Phim Lên", "active": True, "cho_up": 0, "cho_duyet": 0},
                {"channel_id": "KENH_004", "ten": "Trí Tuệ Cổ Nhân", "active": False, "cho_up": 6, "cho_duyet": 12},
            ]}
            tin, chiefs, hg = [], [], HubGia()
            r1 = btv.chay_nhip(
                so, True, bao_cao_12_kenh=fake_12, client=hg,
                gui_tin=tin.append, send_chief=lambda txt: (chiefs.append(txt), {"command_id": "c1"})[1],
                bay_gio=dt.datetime(2026, 12, 2, 10, 30),
            )
            self.assertEqual((r1["xuong_can_tao_video"], r1["fb_can_bu_kho"], r1["vua_gui_task"]), (1, 1, True))
            self.assertIn("phim-ma-dan-gian", chiefs[0])
            self.assertIn("Sa Bàn Làng Quê", tin[-1])
            self.assertNotIn("KENH_004", str(hg.sent[0]))

    def test_telegram_bao_cao_va_bao_loi_khong_lap(self):
        with tempfile.TemporaryDirectory() as t:
            k = Kho(t)
            bc = self._bo(t, k, dt.datetime(2026, 12, 2, 21, 5))
            kq = bc.chay_nhom("ban_giam_doc")
            self.assertIn("đã gửi Telegram", str(kq[0]))
            self.assertIn("NHÀ MÁY", self.tin[-1])
            self.assertIn("chạy thử", self.tin[-1])
            # tạo lỗi: kênh có commit riêng xung đột với công cụ
            k.commit_cong_cu(noi_dung="ben cong cu\n")
            (k.kenh / "chung.txt").write_text("ben kenh\n", encoding="utf-8")
            sh(k.kenh, "commit", "-q", "-am", "kenh sua")
            bc_that = self._bo(t, k, dt.datetime(2026, 12, 2, 21, 10), that=True)
            truoc = len(self.tin)
            bc_that.chay_nhom("xuong")
            self.assertEqual(len(self.tin), truoc + 1)
            self.assertIn("gặp lỗi", self.tin[-1])
            self._bo(t, k, dt.datetime(2026, 12, 2, 21, 25), that=True).chay_nhom("xuong")
            self.assertEqual(len(self.tin), truoc + 1)  # cùng lỗi, cùng ngày: không báo lặp

    def test_trigger_va_nhat_ky(self):
        with tempfile.TemporaryDirectory() as t:
            k = Kho(t)
            sau_6h = dt.datetime(2026, 12, 2, 6, 10)
            bc = self._bo(t, k, sau_6h)
            cfg = bc.lich["nhom"]
            self.assertIn("đến giờ 06:00", bc.den_luot("xuong", cfg["xuong"]))
            self.assertIn("chu kỳ", bc.den_luot("kho", cfg["kho"]))
            self.assertEqual(bc.den_luot("ban_giam_doc", cfg["ban_giam_doc"]), "")
            self.assertEqual(bc.den_luot("sua_wf", cfg["sua_wf"]), "")

            kq = bc.chay_nhom("xuong")
            self.assertTrue(all(x.ket_qua in {"thu", "ok", "bo_qua"} for x in kq), [str(x) for x in kq])
            self.assertTrue(bc.so.doc("TU_DONG"))
            self.assertEqual(bc.so.doc("TU_DONG")[0]["che_do"], "thu")

            # chạy rồi thì không chạy lại cùng mốc; có commit mới thì sự kiện bắn
            bc2 = self._bo(t, k, sau_6h + dt.timedelta(minutes=15))
            self.assertEqual(bc2.den_luot("xuong", cfg["xuong"]), "")
            k.commit_cong_cu()
            g.git(k.nm, "fetch", "-q", "origin")
            self.assertIn("có commit mới", bc2.den_luot("xuong", cfg["xuong"]))

    def test_chay_that_merge_va_push_day_chuyen(self):
        with tempfile.TemporaryDirectory() as t:
            k = Kho(t)
            k.commit_cong_cu()
            bc = self._bo(t, k, dt.datetime(2026, 12, 2, 6, 10), that=True)
            kq = bc.chay_nhom("xuong")
            chu = " | ".join(str(x) for x in kq)
            self.assertNotIn("[loi]", chu, chu)
            self.assertEqual(k.tren_origin("feat/nha-may"), g.sha(k.nm, "HEAD"))
            self.assertEqual(k.tren_origin("feat/kenh-do-vui"), g.sha(k.kenh, "HEAD"))
            self.assertEqual(k.tren_origin("feat/core-shared"), sh(k.seed, "rev-parse", "HEAD"))  # core-shared không bị đụng

    def test_khoa_nhom(self):
        with tempfile.TemporaryDirectory() as t:
            k = Kho(t)
            bc = self._bo(t, k, dt.datetime(2026, 12, 2, 6, 10))
            (bc.so.thu_muc / "locks").mkdir(exist_ok=True)
            (bc.so.thu_muc / "locks" / "kho.lock").write_text("1", encoding="utf-8")
            self.assertEqual(bc.chay_nhom("kho")[0].ket_qua, "bo_qua")

    def test_bao_content_tien_va_doi_vong_tron_va_qc(self):
        import bao_content_tien_va_doi as btd

        good_item = {
            "title": "Cùng mức lương sao cuối tháng người dư kẻ nợ",
            "beats": [
                {"id": "beat_1", "card_title": "LƯƠNG VỀ RỒI HẾT", "spoken": "Có một sự thật đau lòng: lương vừa về tài khoản hôm mùng năm thì tới ngày hai mươi đã cạn sạch không còn đồng nào trong ví cả.", "action": "surprised_center", "props": ["empty_wallet"]},
                {"id": "beat_2", "card_title": "HAI NGƯỜI CÙNG LƯƠNG", "spoken": "Cùng thu nhập mười lăm triệu mỗi tháng nhưng người biết tách ba chiếc lọ ngay từ đầu tháng luôn giữ được một khoản dự phòng rất vững.", "action": "compare_two", "props": ["three_jars"]},
                {"id": "beat_3", "card_title": "BẪY SĨ DIỆN", "spoken": "Người còn lại cứ buồn là đặt hàng online liên tục rồi cuối tuần lại rủ bạn bè ăn nhậu sang chảnh chỉ để giữ sĩ diện trước mặt người ngoài.", "action": "walk_in_sad", "props": ["bill_shock"]},
                {"id": "beat_4", "card_title": "KHÁC BIỆT Ở THỨ TỰ", "spoken": "Người từng trải hiểu rằng khác biệt lớn nhất không nằm ở số tiền bạn kiếm được mỗi tháng mà nằm ở thứ tự chia tiền trước hay sau.", "action": "rise_chart", "props": ["bar_chart"]},
                {"id": "beat_5", "card_title": "TRẢ CHO MÌNH TRƯỚC", "spoken": "Hãy trích ngay mười phần trăm bỏ riêng ngay ngày nhận lương trước khi tiêu đồng đầu tiên để cuộc sống của bạn luôn nhẹ nhõm vững vàng.", "action": "wave_payoff", "props": ["money_bag"]},
            ],
        }
        ok, why = btd.kiem_tra_kich_ban_stickman(good_item)
        self.assertTrue(ok, why)

        bad_repeat = {
            **good_item,
            "beats": [{**b, "action": "surprised_center", "props": []} for b in good_item["beats"]],
        }
        ok_bad, _ = btd.kiem_tra_kich_ban_stickman(bad_repeat)
        self.assertFalse(ok_bad)

        class HubGia:
            def __init__(self):
                self.tasks = {}
                self.sent = []

            def fetch_tasks_status(self, ids):
                return {"tasks": {i: self.tasks[i] for i in ids if i in self.tasks}}

            def enqueue_specs(self, specs):
                out = []
                for sp in specs:
                    tid = f"td_{len(self.tasks)}"
                    self.tasks[tid] = {"id": tid, "assigned_to": sp["assigned_to"], "kind": sp["kind"], "status": "QUEUED", "result": None}
                    self.sent.append((sp["assigned_to"], sp["dedup"]))
                    out.append({"id": tid, "dedup": sp["dedup"], "assigned_to": sp["assigned_to"], "kind": sp["kind"]})
                return out

        with tempfile.TemporaryDirectory() as t:
            tp = pathlib.Path(t)
            so = khoi_tao(SoChung(thu_muc=tp / "so", sheet_id="", dung_gsheets=False))
            inbox = tp / "stickman_inbox"
            hg = HubGia()
            now = dt.datetime(2026, 12, 2, 14, 25)
            r1 = btd.chay_nhip(so, True, che_do="thao_luan", role="engineer", inbox_dir=inbox, client=hg, bay_gio=now)
            self.assertEqual(r1["vua_gui"], 1)
            self.assertEqual(hg.sent[0][0], "engineer")

            hg.tasks["td_0"]["status"] = "SUBMITTED"
            hg.tasks["td_0"]["result"] = {"summary": "OK", "cong_thuc_va_2_bai_mau": {"scripts_mau": [good_item]}}
            sb_dir = tp / "stickman_sandbox"
            r2 = btd.chay_nhip(
                so, True, che_do="thao_luan", role="engineer",
                sandbox=True, inbox_dir=inbox, sandbox_dir=sb_dir, client=hg, bay_gio=now,
            )
            self.assertEqual(r2["moi_ghi"], 1)
            self.assertEqual(len(list(sb_dir.glob("*.json"))), 1)
            self.assertEqual(len(list(inbox.glob("*.json"))), 0)  # chưa bung ra thật trước khi test ẩn xong
            prom = btd.promote_sandbox(sb_dir, inbox)
            self.assertEqual(prom, {"promoted": 1, "rejected": 0})
            self.assertEqual(len(list(inbox.glob("*.json"))), 1)
            self.assertTrue((so.thu_muc / "dashboard" / "kenh001_stickman_thiet_ke_muse.json").is_file())


if __name__ == "__main__":
    unittest.main()
