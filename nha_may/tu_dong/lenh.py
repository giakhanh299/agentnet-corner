"""Hộp lệnh 2 chiều qua Telegram: bạn nhắn lệnh cho bot nhà máy, lệnh nằm chờ ("lệnh treo"),
worker hoặc agent tới lượt thì làm rồi nhắn lại kết quả.

Bot riêng của nhà máy (không dùng chung bot phòng họp, để 2 bên không giành tin nhắn của nhau).
Cấu hình ngoài git: %LOCALAPPDATA%/MuseLoginHelper/nha_may_bot.json
  {"bot_token": "<token từ @BotFather>", "chu_ids": [], "chat_id": ""}
Ghép chủ: chạy `python nha_may/tu_dong/lenh.py --ma-ghep` lấy mã 6 số, rồi nhắn cho bot: /start <mã>.

Lệnh worker tự làm (mỗi nhịp 15 phút):
  /baocao  /trangthai  /lenh  /chay <nhóm>  /duyet <WF-..>  /bo <WF-..>  /huy <mã lệnh>  /that  /thu
Mọi tin khác (vd. "sửa lỗi merge kênh phim ma", "/fix ...") = lệnh cho AGENT: nằm chờ tới lượt agent vào.
Hẹn giờ: thêm "@HH:MM" ở đầu, vd. "@22:00 /chay xuong" hoặc "@08:00 kiểm tra kho tập làm content".

Cho agent:
  python nha_may/tu_dong/lenh.py --cho-agent              # in các lệnh đang chờ agent (JSON)
  python nha_may/tu_dong/lenh.py --xong L.. --ket-qua ".."  # đánh dấu xong + nhắn lại Telegram
  python nha_may/tu_dong/lenh.py --loi L.. --ket-qua ".."
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import pathlib
import random
import re
import sys
from typing import Any, Callable

NM = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(NM), str(NM / "tu_dong"), str(NM.parent / "bridges")]
from so_chung import SoChung, khoi_tao  # noqa: E402

HELPER = pathlib.Path(os.environ.get("LOCALAPPDATA", str(pathlib.Path.home()))) / "MuseLoginHelper"
FILE_BOT = HELPER / "nha_may_bot.json"
LENH_WORKER = {"/baocao", "/trangthai", "/lenh", "/chay", "/duyet", "/bo", "/huy", "/that", "/thu", "/start", "/help"}
GIO_RE = re.compile(r"^@(\d{1,2}):(\d{2})\s+")
HUONG_DAN = (
    "🏭 <b>Bot Nhà máy nội dung AI</b>\n"
    "Worker tự làm (≤ 15 phút): /baocao · /trangthai · /lenh · /chay &lt;nhóm&gt; · /duyet &lt;WF&gt; · /bo &lt;WF&gt; · "
    "/huy &lt;mã&gt; · /that (bật chạy thật) · /thu (về chạy thử)\n"
    "Nhắn chữ bình thường = giao cho <b>agent</b>, tới lượt agent vào sẽ làm và báo lại.\n"
    "Hẹn giờ: <code>@22:00 /chay xuong</code>"
)


# ---------- cấu hình bot ----------
def doc_cau_hinh(f: pathlib.Path = FILE_BOT) -> dict[str, Any]:
    if not f.exists():
        return {}
    cfg = json.loads(f.read_text(encoding="utf-8-sig"))
    if isinstance(cfg, dict) and isinstance(cfg.get("bot_token"), str):
        cfg["bot_token"] = cfg["bot_token"].lstrip("\ufeff").strip()
    return cfg


def ghi_cau_hinh(cfg: dict[str, Any], f: pathlib.Path = FILE_BOT) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def tao_mau_cau_hinh(f: pathlib.Path = FILE_BOT) -> bool:
    if f.exists():
        return False
    ghi_cau_hinh({"_huong_dan": "Dán token bot từ @BotFather vào bot_token rồi lưu. Không gửi token cho ai.",
                  "bot_token": "", "chu_ids": [], "chat_id": ""}, f)
    return True


class BotNhaMay:
    """Gọi Bot API bằng token riêng của nhà máy, đi qua đường truyền có sẵn của TelegramBridge (trực tiếp / VPS)."""

    def __init__(self, f: pathlib.Path = FILE_BOT):
        self.f = f
        self.cfg = doc_cau_hinh(f)

    @property
    def san_sang(self) -> bool:
        return bool(str(self.cfg.get("bot_token") or "").strip())

    def api(self, method: str, payload: dict | None = None, timeout: int = 12) -> dict:
        from muse_telegram_council import TelegramBridge  # nạp chậm

        return TelegramBridge(config_path=self.f).api(method, payload, timeout=timeout)

    def gui(self, chat_id: str, text_html: str) -> bool:
        if not chat_id:
            return False
        try:
            r = self.api("sendMessage", {"chat_id": chat_id, "text": text_html[:4000], "parse_mode": "HTML",
                                         "disable_web_page_preview": True})
            return bool(r.get("ok"))
        except Exception:  # noqa: BLE001
            return False

    def tin_moi(self, offset: int) -> list[dict]:
        r = self.api("getUpdates", {"offset": offset, "timeout": 1, "allowed_updates": ["message"]}, timeout=15)
        return r.get("result") or [] if r.get("ok") else []


# ---------- phân loại lệnh ----------
def phan_tich(text: str, bay_gio: dt.datetime) -> dict[str, str]:
    t = text.strip()
    luc_lam = ""
    m = GIO_RE.match(t)
    if m:
        h, p = int(m.group(1)), int(m.group(2))
        moc = bay_gio.replace(hour=h % 24, minute=p, second=0, microsecond=0)
        if moc < bay_gio - dt.timedelta(minutes=1):
            moc += dt.timedelta(days=1)
        luc_lam = moc.strftime("%Y-%m-%d %H:%M")
        t = t[m.end():].strip()
    lenh = t.split()[0].lower().split("@")[0] if t.startswith("/") else ""
    loai = "worker" if lenh in LENH_WORKER else "agent"
    return {"noi_dung": t, "loai": loai, "luc_lam": luc_lam}


def den_gio(r: dict[str, str], bay_gio: dt.datetime) -> bool:
    return not r.get("luc_lam") or r["luc_lam"] <= bay_gio.strftime("%Y-%m-%d %H:%M")


# ---------- nhận tin ----------
def nhan_tin(so: SoChung, bot: BotNhaMay, bay_gio: dt.datetime | None = None) -> list[str]:
    """Đọc tin mới từ bot → ghi tab LENH. Chỉ nhận từ chủ đã ghép. Trả danh sách mã lệnh mới."""
    if not bot.san_sang:
        return []
    bay_gio = bay_gio or dt.datetime.now()
    f_st = so.thu_muc / "lenh_state.json"
    st = json.loads(f_st.read_text(encoding="utf-8")) if f_st.exists() else {}
    offset = int(st.get("offset") or 0)
    chu = {str(x) for x in bot.cfg.get("chu_ids") or []}
    moi = []
    for u in bot.tin_moi(offset):
        offset = max(offset, int(u.get("update_id") or 0) + 1)
        msg = u.get("message") or {}
        nguoi = msg.get("from") or {}
        chat = str((msg.get("chat") or {}).get("id") or "")
        text = str(msg.get("text") or "").strip()
        if not text or nguoi.get("is_bot") or (msg.get("chat") or {}).get("type") != "private":
            continue
        uid = str(nguoi.get("id") or "")
        if uid not in chu:
            ma_ghep = st.get("ma_ghep")
            if ma_ghep and text == f"/start {ma_ghep}":
                bot.cfg.setdefault("chu_ids", []).append(int(uid))
                bot.cfg["chat_id"] = chat
                ghi_cau_hinh(bot.cfg, bot.f)
                chu.add(uid)
                st.pop("ma_ghep", None)
                bot.gui(chat, "✅ Đã ghép bạn làm chủ nhà máy.\n\n" + HUONG_DAN)
            else:
                bot.gui(chat, "⛔ Bạn chưa được ghép làm chủ nhà máy.")
            continue
        if text in {"/start", "/help"}:
            bot.gui(chat, HUONG_DAN)
            continue
        p = phan_tich(text, bay_gio)
        ma = f"L{bay_gio:%m%d}-{len(so.doc('LENH')) + 1:03d}"
        so.them("LENH", [{"ma": ma, "luc_nhan": bay_gio.strftime("%Y-%m-%d %H:%M"), "nguon": "telegram",
                          "nguoi": " ".join(filter(None, [nguoi.get("first_name"), nguoi.get("last_name")])) or uid,
                          "chat_id": chat, **p, "trang_thai": "cho", "ket_qua": ""}])
        ai = "worker (≤ 15 phút)" if p["loai"] == "worker" else "agent (lượt agent tới)"
        hen = f" · hẹn {p['luc_lam']}" if p["luc_lam"] else ""
        bot.gui(chat, f"📥 Nhận lệnh <b>{ma}</b> → {ai}{hen}")
        moi.append(ma)
    st["offset"] = offset
    f_st.write_text(json.dumps(st), encoding="utf-8")
    return moi


# ---------- worker làm lệnh ----------
def xu_ly_worker(so: SoChung, bc, bot: BotNhaMay, bay_gio: dt.datetime | None = None,
                 dat_che_do: Callable[[str], None] | None = None) -> list[tuple[str, str]]:
    """Làm các lệnh loại worker đã tới giờ. bc = BoChay. Trả [(mã, kết quả)]."""
    bay_gio = bay_gio or dt.datetime.now()
    out = []
    for r in so.doc("LENH"):
        if r.get("trang_thai") != "cho" or r.get("loai") != "worker" or not den_gio(r, bay_gio):
            continue
        phan = r["noi_dung"].split()
        lenh, thamso = phan[0].lower().split("@")[0], phan[1:]
        try:
            if lenh == "/baocao":
                import bao_cao_tong as bctong

                kq = bctong.bao_cao_chu(bctong.tong_hop(so, bay_gio.date().isoformat(), bay_gio.hour))
            elif lenh == "/trangthai":
                cho_agent = sum(1 for x in so.doc("LENH") if x.get("trang_thai") == "cho" and x.get("loai") == "agent")
                lan = bc.state.get("lan_chay", {})
                kq = (f"Chế độ: {'THẬT' if bc.that else 'chạy thử'}\nLệnh chờ agent: {cho_agent}\n"
                      + "\n".join(f"• {k}: {v}" for k, v in sorted(lan.items())))
            elif lenh == "/lenh":
                ds = [x for x in so.doc("LENH") if x.get("trang_thai") == "cho" and x["ma"] != r["ma"]]
                kq = "\n".join(f"• {x['ma']} [{x['loai']}] {x['noi_dung'][:80]}" for x in ds) or "Không có lệnh chờ."
            elif lenh == "/chay":
                if not thamso or thamso[0] not in bc.lich["nhom"]:
                    raise ValueError("nhóm có: " + ", ".join(bc.lich["nhom"]))
                kqs = bc.chay_nhom(thamso[0])
                kq = "\n".join(str(k) for k in kqs)[:3000]
            elif lenh in {"/duyet", "/bo"}:
                if not thamso:
                    raise ValueError("thiếu mã WF")
                if not so.cap_nhat("SUA_WF", thamso[0], trang_thai="duyet" if lenh == "/duyet" else "bo"):
                    raise ValueError(f"không thấy {thamso[0]}")
                kq = f"{thamso[0]} → {'duyet' if lenh == '/duyet' else 'bo'}"
            elif lenh == "/huy":
                if not thamso or not so.cap_nhat("LENH", thamso[0], trang_thai="bo", ket_qua="chủ hủy"):
                    raise ValueError("không thấy mã lệnh")
                kq = f"Đã hủy {thamso[0]}"
            elif lenh in {"/that", "/thu"}:
                (dat_che_do or (lambda c: None))("that" if lenh == "/that" else "thu")
                kq = "Worker chuyển sang CHẠY THẬT (merge/push/gọi Hub)." if lenh == "/that" else "Worker về CHẠY THỬ."
            else:
                raise ValueError("lệnh lạ")
            so.cap_nhat("LENH", r["ma"], trang_thai="xong", ket_qua=kq[:400])
            bot.gui(r.get("chat_id") or bot.cfg.get("chat_id", ""), f"✅ <b>{r['ma']}</b> {html.escape(r['noi_dung'])}\n<pre>{html.escape(kq[:3500])}</pre>")
            out.append((r["ma"], "xong"))
        except Exception as e:  # noqa: BLE001
            so.cap_nhat("LENH", r["ma"], trang_thai="loi", ket_qua=str(e)[:400])
            bot.gui(r.get("chat_id") or bot.cfg.get("chat_id", ""), f"❌ <b>{r['ma']}</b> {html.escape(str(e)[:500])}")
            out.append((r["ma"], "loi"))
    return out


# ---------- cho agent ----------
def cho_agent(so: SoChung, bay_gio: dt.datetime | None = None) -> list[dict[str, str]]:
    bay_gio = bay_gio or dt.datetime.now()
    return [r for r in so.doc("LENH") if r.get("loai") == "agent" and r.get("trang_thai") in {"cho", "dang_lam"} and den_gio(r, bay_gio)]


def ket_thuc(so: SoChung, ma: str, ket_qua: str, loi: bool, bot: BotNhaMay | None = None) -> bool:
    r = next((x for x in so.doc("LENH") if x["ma"] == ma), None)
    if not r:
        return False
    so.cap_nhat("LENH", ma, trang_thai="loi" if loi else "xong", ket_qua=ket_qua[:400])
    bot = bot or BotNhaMay()
    bot.gui(r.get("chat_id") or bot.cfg.get("chat_id", ""),
            f"{'❌' if loi else '🧠✅'} <b>{ma}</b> {html.escape(r['noi_dung'][:200])}\n{html.escape(ket_qua[:3500])}")
    return True


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ma-ghep", action="store_true", help="tạo mã ghép chủ (6 số)")
    ap.add_argument("--nhan", action="store_true", help="đọc tin mới ngay")
    ap.add_argument("--cho-agent", action="store_true")
    ap.add_argument("--dang-lam", metavar="MA")
    ap.add_argument("--xong", metavar="MA")
    ap.add_argument("--loi", metavar="MA")
    ap.add_argument("--ket-qua", default="")
    a = ap.parse_args()
    so = khoi_tao()
    if a.ma_ghep:
        if tao_mau_cau_hinh():
            print(f"Đã tạo file cấu hình: {FILE_BOT} (dán bot_token vào)")
        ma = f"{random.SystemRandom().randint(0, 999999):06d}"
        f_st = so.thu_muc / "lenh_state.json"
        st = json.loads(f_st.read_text(encoding="utf-8")) if f_st.exists() else {}
        st["ma_ghep"] = ma
        f_st.write_text(json.dumps(st), encoding="utf-8")
        print(f"Mã ghép: {ma}  → nhắn cho bot nhà máy:  /start {ma}")
    elif a.nhan:
        print("Lệnh mới:", nhan_tin(so, BotNhaMay()))
    elif a.cho_agent:
        print(json.dumps(cho_agent(so), ensure_ascii=False, indent=2))
    elif a.dang_lam:
        print(so.cap_nhat("LENH", a.dang_lam, trang_thai="dang_lam"))
    elif a.xong or a.loi:
        print(ket_thuc(so, a.xong or a.loi, a.ket_qua, loi=bool(a.loi)))
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
