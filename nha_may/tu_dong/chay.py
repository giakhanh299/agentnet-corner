"""Bộ chạy worker theo nhóm (tầng).

  python nha_may/tu_dong/chay.py --xem              # nhóm nào đến lượt, vì sao (không chạy)
  python nha_may/tu_dong/chay.py --tu-dong          # nhịp tim: chạy mọi nhóm đến lượt (tác vụ Windows gọi lệnh này)
  python nha_may/tu_dong/chay.py --nhom xuong       # chạy tay 1 nhóm, bỏ qua trigger
  thêm --that hoặc --thu để đè chế độ trong lich.json

Mọi lần chạy ghi vào tab TU_DONG. Lỗi hiện ở báo cáo Ban Giám đốc.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import pathlib
import subprocess
import sys
from typing import Any, Callable

NM = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(NM / "tu_dong"), str(NM), str(NM / "theo_doi"), str(NM / "ban_giam_doc"), str(NM / "xuong")]
import git_an_toan as g  # noqa: E402
import bao_telegram as bt  # noqa: E402
import sua_wf  # noqa: E402
from so_chung import SoChung, khoi_tao  # noqa: E402

REPO = NM.parent
LICH = NM / "tu_dong" / "lich.json"
KHOA_CU_GIAY = 2 * 3600
TRE_TOI_DA = dt.timedelta(hours=3)


class BoChay:
    def __init__(self, so: SoChung, repo: pathlib.Path = REPO, lich: dict | None = None, that: bool | None = None,
                 bay_gio: dt.datetime | None = None, fetch: bool = True, gui_tin: Callable[[str], bool] | None = None,
                 bot=None):
        self.so = so
        self.repo = repo
        self.lich = lich or json.loads(LICH.read_text(encoding="utf-8"))
        self.bay_gio = bay_gio or dt.datetime.now()
        self.fetch = fetch
        self.gui_tin = gui_tin or bt.gui
        self.tg = self.lich.get("telegram", {})
        self.f_state = so.thu_muc / "tu_dong_state.json"
        self.state = json.loads(self.f_state.read_text(encoding="utf-8")) if self.f_state.exists() else {}
        self.state.setdefault("lan_chay", {})
        self.state.setdefault("da_thay", {})
        # /that, /thu từ Telegram ghi đè chế độ trong lich.json (lưu ngoài git để thư mục khuôn luôn sạch)
        che_do = self.state.get("che_do_ghi_de") or self.lich.get("che_do")
        self.that = (che_do == "that") if that is None else that
        self.bot = bot
        self.viec: dict[str, Callable[[], list[g.KetQua]]] = {
            "dong_bo_kho": self.dong_bo_kho,
            "cap_nhat_khuon": self.cap_nhat_khuon,
            "cap_nhat_day_chuyen": self.cap_nhat_day_chuyen,
            "vong_gui": lambda: self.vong(gui=True),
            "vong_thu": lambda: self.vong(gui=False),
            "rd_thu": lambda: [self._lenh(["nha_may/rd/nghien_cuu_kenh.py", "--thu"], "R&D gom kết quả", can_that=True)],
            "qc_thu": lambda: [self._lenh(["nha_may/qc/cua_qc.py", "--thu"], "QC gom kết quả", can_that=True)],
            "theo_doi": self.theo_doi,
            "bao_cao_tong": self.bao_cao_tong,
            "ap_sua_wf": self.ap_sua_wf,
            "nhan_lenh": self.nhan_lenh,
            "trao_doi_muse": self.trao_doi_muse,
            "bao_content_ttcn": self.bao_content_ttcn,
            "bao_tao_video_15p": self.bao_tao_video_15p,
        }

    # ---------- tiện ích ----------
    @property
    def khuon(self) -> str:
        return self.lich.get("nhanh_khuon", "feat/nha-may")

    @property
    def cong_cu(self) -> str:
        return self.lich.get("nhanh_cong_cu", "feat/core-shared")

    def cho_phep(self) -> set[str]:
        return {r["nhanh"] for r in self.so.doc("BAN_GIAM_DOC") if r.get("nhanh")} | {self.khuon}

    def day_chuyen(self) -> list[dict[str, str]]:
        return [r for r in self.so.doc("BAN_GIAM_DOC")
                if r.get("tang") == "xuong" and r.get("trang_thai") == "dang_chay" and r.get("thu_muc")]

    def _env(self) -> dict[str, str]:
        return {**os.environ, "NHA_MAY_SO_CHUNG_DIR": str(self.so.thu_muc), "PYTHONIOENCODING": "utf-8"}

    def _lenh(self, args: list[str], ten: str, cwd: pathlib.Path | None = None, can_that: bool = False) -> g.KetQua:
        kq = g.KetQua(ten, "ok" if self.that else "thu")
        if can_that and not self.that:
            kq.ghi("sẽ chạy " + " ".join(args))
            return kq
        r = subprocess.run([sys.executable, *args], cwd=cwd or self.repo, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env=self._env())
        dong = (r.stdout or r.stderr).strip().splitlines()
        kq.ghi(dong[-1][:200] if dong else "(không in gì)")
        if r.returncode != 0:
            kq.ket_qua = "loi"
        return kq

    # ---------- việc ----------
    def dong_bo_kho(self) -> list[g.KetQua]:
        out = []
        if self.fetch:
            g.git(self.repo, "fetch", "-q", "origin", kiem=False)
        for b in [self.cong_cu, self.khuon]:
            wt = g.worktree_cua(self.repo, b)
            if wt:
                out.append(g.cap_nhat_nhanh(wt, b, [], set(), [], self.that, fetch=False))
                continue
            kq = g.KetQua(b, "ok" if self.that else "thu")
            sau = g.dem(self.repo, b, f"origin/{b}") if g.sha(self.repo, f"origin/{b}") else 0
            if sau and self.that:
                r = g.git(self.repo, "fetch", "-q", "origin", f"{b}:{b}", kiem=False)  # chỉ đi tới được, không ép
                kq.ket_qua = "ok" if r.returncode == 0 else "loi"
                kq.ghi(f"pull {sau} commit" if r.returncode == 0 else r.stderr.strip()[:200])
            else:
                kq.ghi(f"sẽ pull {sau} commit" if sau else "đã mới nhất")
            out.append(kq)
        return out

    def cap_nhat_khuon(self) -> list[g.KetQua]:
        wt = g.worktree_cua(self.repo, self.khuon)
        if not wt:
            return [g.KetQua(self.khuon, "bo_qua", ["không thấy thư mục nhánh khuôn"])]
        return [g.cap_nhat_nhanh(wt, self.khuon, [self.cong_cu], self.cho_phep(), self.lich["lenh_test"], self.that, self.fetch)]

    def cap_nhat_day_chuyen(self) -> list[g.KetQua]:
        cp = self.cho_phep()
        out = []
        for r in self.day_chuyen():
            # dây chuyền tách từ khuôn nhận khuôn; dây chuyền cũ vẫn chỉ nhận công cụ chung như trước
            nguon = [self.khuon] if r["nhanh"].startswith("feat/kenh-") else [self.cong_cu]
            out.append(g.cap_nhat_nhanh(pathlib.Path(r["thu_muc"]), r["nhanh"], nguon, cp, self.lich["lenh_test"], self.that, self.fetch))
        return out

    def vong(self, gui: bool) -> list[g.KetQua]:
        out = []
        bo_qua = set(self.lich.get("bo_qua_tao_video_slugs") or ["phim-ma-dan-gian"])
        for r in self.day_chuyen():
            tm = pathlib.Path(r["thu_muc"])
            slug = r["slug"]
            if slug in bo_qua:
                out.append(g.KetQua(slug, "bo_qua", ["đã trừ khỏi luồng tạo video theo chỉ thị"]))
                continue
            if not (tm / "nha_may/xuong/vong_lam_viec.py").exists() or not (tm / "channels" / slug / "kenh.json").exists():
                out.append(g.KetQua(slug, "bo_qua", ["dây chuyền chưa dùng vòng 5 nhân viên"]))
                continue
            co = ["--gui"] if gui else ["--thu"]
            if not self.that:
                out.append(g.KetQua(slug, "thu", [f"sẽ chạy vong_lam_viec {co[0]}"]))
                continue
            out.append(self._lenh(["nha_may/xuong/vong_lam_viec.py", slug, *co], f"{slug} vòng {co[0]}", cwd=tm))
            if not gui:
                out.append(g.luu_va_day(tm, r["nhanh"], [f"channels/{slug}"], f"auto({slug}): bai moi tu Muse",
                                        self.cho_phep(), self.that))
        return out

    def theo_doi(self) -> list[g.KetQua]:
        import theo_doi as td

        return [g.KetQua(r["kenh"], "ok", [f"đèn {r['muc_do']}", r["canh_bao"] or "ổn"]) for r in td.quet(self.so, bay_gio_ngay(self.bay_gio), self.bay_gio.hour)]

    def bao_cao_tong(self) -> list[g.KetQua]:
        import bao_cao_tong as bc

        t = bc.tong_hop(self.so, bay_gio_ngay(self.bay_gio), self.bay_gio.hour)
        out = self.so.thu_muc / "dashboard" / "ban_giam_doc.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(bc.dung_trang(t), encoding="utf-8")
        (self.so.thu_muc / "dashboard" / "bao_cao.txt").write_text(bc.bao_cao_chu(t), encoding="utf-8")
        kq = g.KetQua("báo cáo tổng", "ok", [f"{len(t['can_quyet'])} việc cần quyết", str(out)])
        if self.tg.get("bao_cao"):
            kq.ghi("đã gửi Telegram" if self.gui_tin(bt.tin_bao_cao(bc.bao_cao_chu(t), self.that)) else "gửi Telegram không được")
        return [kq]

    def ap_sua_wf(self) -> list[g.KetQua]:
        return sua_wf.ap_duyet(self.so, self.repo, self.cho_phep(), self.lich["lenh_test"], self.that)

    def dat_che_do(self, che_do: str) -> None:
        self.state["che_do_ghi_de"] = che_do
        self.that = che_do == "that"
        self.f_state.write_text(json.dumps(self.state, ensure_ascii=False, indent=2), encoding="utf-8")

    def nhan_lenh(self) -> list[g.KetQua]:
        import lenh

        bot = self.bot or lenh.BotNhaMay()
        moi = lenh.nhan_tin(self.so, bot, self.bay_gio)
        lam = lenh.xu_ly_worker(self.so, self, bot, self.bay_gio, dat_che_do=self.dat_che_do)
        out = [g.KetQua(f"lệnh {ma}", "ok" if kq == "xong" else "loi", [kq]) for ma, kq in lam]
        if moi:
            out.append(g.KetQua("hộp lệnh", "ok", [f"nhận {len(moi)} lệnh mới: {', '.join(moi)}"]))
        return out

    def trao_doi_muse(self) -> list[g.KetQua]:
        sys.path.insert(0, str(NM / "doi_agent"))
        import trao_doi_muse as tdm

        ds = tdm.nhip_15p(self.so, self.that, gui_tin=self.gui_tin, bay_gio=self.bay_gio)
        return [g.KetQua(x["doi_tuong"], x["trang_thai"], [x["chi_tiet"]]) for x in ds]

    def bao_content_ttcn(self) -> list[g.KetQua]:
        if not self.that:
            return [g.KetQua("bao_content_ttcn", "thu", ["sẽ thu & đẩy batch Trí Tuệ Cổ Nhân tới 200 bài"])]
        sys.path.insert(0, str(NM / "doi_agent"))
        import bao_content_co_nhan as bcc

        r = bcc.chay_nhip(self.so, True, gui_tin=self.gui_tin, bay_gio=self.bay_gio)
        return [g.KetQua(
            "bao_content_ttcn",
            "ok",
            [f"kho={r['kho_hien_tai']}/{r['muc_tieu']} (+{r['moi_ghi']} mới, chờ={r['dang_cho_hub']})"],
        )]

    def bao_tao_video_15p(self) -> list[g.KetQua]:
        sys.path.insert(0, str(NM / "doi_agent"))
        import bao_tao_video_15p as btv

        loai_tru = tuple(self.lich.get("bo_qua_tao_video_slugs") or ["phim-ma-dan-gian"])
        r = btv.chay_nhip(self.so, self.that, loai_tru=loai_tru, gui_tin=self.gui_tin, bay_gio=self.bay_gio)
        return [g.KetQua(
            "bao_tao_video_15p",
            "ok" if self.that else "thu",
            [f"xuong={r['xuong_can_tao_video']} fb={r['fb_can_bu_kho']} cho={r['dang_cho_hub']} tru={','.join(r['loai_tru'])}"],
        )]

    # ---------- trigger ----------
    def su_kien(self, ten: str, cfg: dict) -> str:
        sk = cfg.get("trigger", {}).get("su_kien", {})
        thay = self.state["da_thay"].get(ten, {})
        for b in sk.get("commit_moi", []):
            s = g.sha(self.repo, f"origin/{b}")
            if s and thay.get(b) != s:
                return f"{b} có commit mới"
        tab = sk.get("sheet_duyet")
        if tab:
            self.so.keo_ve(tab)
            if any(r.get("trang_thai") == "duyet" for r in self.so.doc(tab)):
                return f"tab {tab} có dòng được duyệt"
        return ""

    def den_luot(self, ten: str, cfg: dict) -> str:
        """Trả lý do nếu nhóm đến lượt, chuỗi rỗng nếu chưa."""
        tg = cfg.get("trigger", {})
        lan = self.state["lan_chay"].get(ten)
        lan_dt = dt.datetime.fromisoformat(lan) if lan else None
        if "moi_phut" in tg:
            n = int(tg["moi_phut"])
            if lan_dt is None or self.bay_gio - lan_dt >= dt.timedelta(minutes=max(n - 2, 1)):
                return f"đến chu kỳ {n} phút"
        for hhmm in tg.get("luc", []):
            h, m = map(int, hhmm.split(":"))
            moc = self.bay_gio.replace(hour=h, minute=m, second=0, microsecond=0)
            if moc <= self.bay_gio <= moc + TRE_TOI_DA and (lan_dt is None or lan_dt < moc):
                return f"đến giờ {hhmm}"
        return self.su_kien(ten, cfg)

    # ---------- chạy ----------
    def _khoa(self, ten: str) -> pathlib.Path | None:
        d = self.so.thu_muc / "locks"
        d.mkdir(exist_ok=True)
        f = d / f"{ten}.lock"
        if f.exists() and (dt.datetime.now().timestamp() - f.stat().st_mtime) < KHOA_CU_GIAY:
            return None
        f.write_text(str(os.getpid()), encoding="utf-8")
        return f

    def chay_nhom(self, ten: str) -> list[g.KetQua]:
        cfg = self.lich["nhom"][ten]
        khoa = self._khoa(ten)
        if not khoa:
            return [g.KetQua(ten, "bo_qua", ["nhóm đang chạy ở lần trước"])]
        out: list[g.KetQua] = []
        try:
            for v in cfg["viec"]:
                try:
                    kqs = self.viec[v]()
                except Exception as e:  # noqa: BLE001 - lỗi 1 việc không làm chết cả nhóm
                    kqs = [g.KetQua(v, "loi", [f"{type(e).__name__}: {str(e)[:200]}"])]
                for kq in kqs:
                    kq.viec = v  # type: ignore[attr-defined]
                out += kqs
            self.state["lan_chay"][ten] = self.bay_gio.isoformat(timespec="seconds")
            for b in cfg.get("trigger", {}).get("su_kien", {}).get("commit_moi", []):
                self.state["da_thay"].setdefault(ten, {})[b] = g.sha(self.repo, f"origin/{b}")
            self.f_state.write_text(json.dumps(self.state, ensure_ascii=False, indent=2), encoding="utf-8")
            self._ghi_so(ten, out)
            self._bao_loi(ten, out)
        finally:
            khoa.unlink(missing_ok=True)
        return out

    def _bao_loi(self, ten: str, kqs: list[g.KetQua]) -> None:
        if not self.tg.get("bao_loi"):
            return
        loi = [{"doi_tuong": k.doi_tuong, "chi_tiet": "; ".join(k.chi_tiet)} for k in kqs if k.ket_qua == "loi"]
        moi = bt.ChongLap(self.so.thu_muc).moi(ten, loi, bay_gio_ngay(self.bay_gio)) if loi else []
        if moi:
            self.gui_tin(bt.tin_loi(ten, moi))

    def _ghi_so(self, ten: str, kqs: list[g.KetQua]) -> None:
        luc = self.bay_gio.strftime("%Y-%m-%d %H:%M")
        dau = len(self.so.doc("TU_DONG"))
        self.so.them("TU_DONG", [{
            "ma": f"TD{dau + i + 1:06d}", "luc": luc, "nhom": ten, "viec": getattr(k, "viec", ""),
            "doi_tuong": k.doi_tuong[:120], "ket_qua": k.ket_qua, "chi_tiet": "; ".join(k.chi_tiet)[:400],
            "che_do": "that" if self.that else "thu",
        } for i, k in enumerate(kqs)])

    def tu_dong(self) -> dict[str, list[g.KetQua]]:
        if self.fetch:
            g.git(self.repo, "fetch", "-q", "origin", kiem=False)
        out = {}
        for ten, cfg in self.lich["nhom"].items():
            if self.den_luot(ten, cfg):
                out[ten] = self.chay_nhom(ten)
        return out


def bay_gio_ngay(t: dt.datetime) -> str:
    return t.date().isoformat()


def main() -> None:
    if sys.stdout is None or sys.stderr is None:  # chạy bằng pythonw (tác vụ Windows): ghi ra file nhật ký
        d = khoi_tao().thu_muc / "logs"
        d.mkdir(exist_ok=True)
        f = open(d / f"nhip_tim_{dt.date.today():%Y%m}.log", "a", encoding="utf-8")  # noqa: SIM115
        f.write(f"\n===== {dt.datetime.now():%Y-%m-%d %H:%M:%S} =====\n")
        sys.stdout = sys.stderr = f
    else:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--xem", action="store_true")
    ap.add_argument("--tu-dong", action="store_true")
    ap.add_argument("--nhom")
    ap.add_argument("--that", action="store_true")
    ap.add_argument("--thu", action="store_true")
    a = ap.parse_args()
    that = True if a.that else (False if a.thu else None)
    bc = BoChay(khoi_tao(), that=that)
    print(f"Chế độ: {'THẬT' if bc.that else 'CHẠY THỬ (không merge/push/gọi Hub)'}")
    if a.xem:
        for ten, cfg in bc.lich["nhom"].items():
            ly_do = bc.den_luot(ten, cfg)
            print(f"  {'▶' if ly_do else '·'} {ten:<16} {cfg['tang']:<18} {ly_do or 'chưa đến lượt'}")
        return
    if a.nhom:
        kq = {a.nhom: bc.chay_nhom(a.nhom)}
    elif a.tu_dong:
        kq = bc.tu_dong()
    else:
        ap.print_help()
        return
    for ten, ds in kq.items():
        print(f"\n== {ten} ==")
        for k in ds:
            print("  ", k)


if __name__ == "__main__":
    main()
