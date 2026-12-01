"""Gửi báo cáo / cảnh báo của nhà máy qua Telegram.

Dùng lại cầu nối Telegram có sẵn (bridges/muse_telegram_council.TelegramBridge): token và chat id đọc từ
%LOCALAPPDATA%/MuseLoginHelper/telegram_council.json, không bao giờ in ra hay ghi vào git (L065).
Chat nhận: khóa "nha_may_chat_id" trong file đó nếu có, không thì dùng "group_chat_id" (nhóm phòng họp).

  python nha_may/ban_giam_doc/bao_telegram.py --thu-gui      # gửi 1 tin thử
"""
from __future__ import annotations

import datetime as dt
import hashlib
import html
import json
import pathlib
import sys
from typing import Any

NM = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(NM), str(NM.parent / "bridges")]


def _bridge():
    from muse_telegram_council import TelegramBridge, load_council_config  # nạp chậm: cần requests

    cfg = load_council_config()
    chat = str(cfg.get("nha_may_chat_id") or cfg.get("group_chat_id") or "").strip()
    if not chat or not str(cfg.get("bot_token") or "").strip():
        raise RuntimeError("chưa cấu hình bot_token / chat id trong telegram_council.json")
    return TelegramBridge(), chat


def gui(html_text: str, bridge=None, chat: str = "") -> bool:
    """Gửi 1 tin HTML. Có bot riêng nhà máy (đã ghép chủ) thì gửi chat riêng; không thì gửi nhóm phòng họp.
    Không ném lỗi ra ngoài (worker không được chết vì Telegram)."""
    try:
        if bridge is None:
            sys.path.insert(0, str(NM / "tu_dong"))
            from lenh import BotNhaMay

            bot = BotNhaMay()
            if bot.san_sang and bot.cfg.get("chat_id"):
                return bot.gui(str(bot.cfg["chat_id"]), html_text)
            bridge, chat = _bridge()
        res = bridge.send_html(chat, html_text)
        return bool(res.get("ok")) if isinstance(res, dict) else bool(res)
    except Exception:  # noqa: BLE001
        return False


def tin_bao_cao(chu: str, that: bool) -> str:
    dong = chu.splitlines()
    dau = html.escape(dong[0] if dong else "NHÀ MÁY")
    than = html.escape("\n".join(dong[1:]))
    nhan = "" if that else "\n<i>(worker đang ở chế độ chạy thử)</i>"
    return f"<b>{dau}</b>\n{than}{nhan}"


def tin_loi(nhom: str, loi: list[dict[str, str]]) -> str:
    dong = [f"🔴 <b>Worker {html.escape(nhom)} gặp lỗi</b>"]
    for r in loi[:8]:
        dong.append(f"• {html.escape(r['doi_tuong'])}: {html.escape(r['chi_tiet'][:200])}")
    if len(loi) > 8:
        dong.append(f"… và {len(loi) - 8} lỗi khác (xem tab TU_DONG)")
    return "\n".join(dong)


class ChongLap:
    """Nhớ lỗi đã báo trong ngày để không gửi lặp mỗi 15 phút."""

    def __init__(self, thu_muc: pathlib.Path):
        self.f = thu_muc / "telegram_state.json"
        self.s: dict[str, Any] = json.loads(self.f.read_text(encoding="utf-8")) if self.f.exists() else {}

    def moi(self, nhom: str, loi: list[dict[str, str]], ngay: str) -> list[dict[str, str]]:
        da = set(self.s.get(ngay, []))
        out = []
        for r in loi:
            k = hashlib.sha1(f"{nhom}|{r['doi_tuong']}|{r['chi_tiet']}".encode()).hexdigest()[:16]
            if k not in da:
                da.add(k)
                out.append(r)
        self.s = {ngay: sorted(da)}  # chỉ giữ hôm nay
        self.f.write_text(json.dumps(self.s), encoding="utf-8")
        return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if "--thu-gui" in sys.argv:
        ok = gui(f"🏭 <b>Nhà máy nội dung AI</b>\nTin thử lúc {dt.datetime.now():%H:%M %d/%m/%Y}. Báo cáo sẽ về đây lúc 07:00 và 21:00.")
        print("Đã gửi" if ok else "Gửi không được (xem cấu hình telegram_council.json / mạng)")
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
