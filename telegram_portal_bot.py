#!/usr/bin/env python3
"""
AgentNet Corner <-> Telegram 2-Way Portal Bot (Ultra-lightweight, stdlib-only).
Includes Phòng Bán Hàng commands (/tim, /khach, /chaohang, /sheet) and
pure-stdlib Google Sheets sync on Approve.
"""

import hashlib
import html
import json
import os
import re
import signal
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path('/opt/agentnet-corner')
sys.path.insert(0, str(ROOT))

from research_queue import ResearchQueue, QueueError  # noqa: E402
import corner as corner_mod  # noqa: E402
from hub_portal import HubManager  # noqa: E402
import sales_board  # noqa: E402

STATE_DIR = ROOT / 'state'
BOT_STATE_FILE = STATE_DIR / 'tele_bot_state.json'
GOOGLE_TOKEN_FILE = Path(os.environ.get('GOOGLE_SALES_TOKEN_FILE', str(STATE_DIR / 'google_sales_token.json')))

BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN', '').strip()
PUBLIC_BASE_URL = os.environ.get('AGENTNET_PUBLIC_URL', 'https://muse.alltool.pro').rstrip('/')
POLL_INTERVAL_DB = max(3, int(os.environ.get('POLL_INTERVAL_DB', '8')))
N100_VIDEO_TARGET = os.environ.get('N100_VIDEO_TARGET', 'vpsadmin@100.76.220.41:/opt/bots/video-warehouse/muse').strip()
SALES_SHEET_ID = os.environ.get('SALES_SHEET_ID', '').strip()
SALES_SHEET_URL = os.environ.get('SALES_SHEET_URL', '').strip()


def _parse_chat_ids(raw: str) -> set[int]:
    out = set()
    for part in (raw or '').replace(';', ',').split(','):
        part = part.strip()
        if part and part.lstrip('-').isdigit():
            out.add(int(part))
    return out


ADMIN_CHAT_IDS = _parse_chat_ids(os.environ.get('ADMIN_CHAT_IDS', ''))
WORKER_CHAT_IDS = _parse_chat_ids(os.environ.get('WORKER_CHAT_IDS', '')) | ADMIN_CHAT_IDS

STOP_EVENT = threading.Event()


def log(msg: str) -> None:
    ts = time.strftime('%Y-%m-%d %H:%M:%S')
    print(f'[{ts}] {msg}', flush=True)


def esc(val: object) -> str:
    return html.escape(str(val if val is not None else ''), quote=False)


def trunc(text: object, limit: int = 900) -> str:
    s = str(text if text is not None else '').strip()
    return s if len(s) <= limit else s[: limit - 1] + '…'


def _extract_json_block(text: str) -> dict | None:
    if not text:
        return None
    m = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.DOTALL)
    candidates = [m.group(1)] if m else []
    if not candidates and '{' in text and '}' in text:
        candidates.append(text[text.find('{'): text.rfind('}') + 1])
    for raw in candidates:
        try:
            obj = json.loads(raw)
            if isinstance(obj, dict):
                return obj
        except Exception:
            continue
    return None


class GoogleSheetsLite:
    """Zero-dependency OAuth2 refresh + Google Sheets values:append client."""

    def __init__(self, token_path: Path, sheet_id: str):
        self.token_path = token_path
        self.sheet_id = sheet_id

    def enabled(self) -> bool:
        return bool(self.sheet_id and self.token_path.exists())

    def _get_access_token(self) -> str:
        tok = json.loads(self.token_path.read_text(encoding='utf-8'))
        form = urllib.parse.urlencode({
            'client_id': tok['client_id'],
            'client_secret': tok['client_secret'],
            'refresh_token': tok['refresh_token'],
            'grant_type': 'refresh_token',
        }).encode('utf-8')
        req = urllib.request.Request(
            tok.get('token_uri', 'https://oauth2.googleapis.com/token'),
            data=form,
            headers={'Content-Type': 'application/x-www-form-urlencoded'},
            method='POST',
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode('utf-8'))
        return data['access_token']

    def append_rows(self, tab: str, rows: list[list]) -> int:
        if not self.enabled() or not rows:
            return 0
        access_token = self._get_access_token()
        rng = urllib.parse.quote(f'{tab}!A1')
        url = f'https://sheets.googleapis.com/v4/spreadsheets/{self.sheet_id}/values/{rng}:append?valueInputOption=USER_ENTERED&insertDataOption=INSERT_ROWS'
        body = json.dumps({'values': rows}, ensure_ascii=False).encode('utf-8')
        req = urllib.request.Request(
            url,
            data=body,
            headers={
                'Authorization': f'Bearer {access_token}',
                'Content-Type': 'application/json; charset=utf-8',
            },
            method='POST',
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            resp.read()
        return len(rows)


class TelegramAPI:
    def __init__(self, token: str):
        self.base = f'https://api.telegram.org/bot{token}'

    def call(self, method: str, payload: dict | None = None, timeout: int = 35) -> dict:
        url = f'{self.base}/{method}'
        data = json.dumps(payload or {}, ensure_ascii=False).encode('utf-8')
        req = urllib.request.Request(
            url,
            data=data,
            headers={'Content-Type': 'application/json; charset=utf-8'},
            method='POST',
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode('utf-8', errors='replace'))
        except urllib.error.HTTPError as e:
            body = e.read().decode('utf-8', errors='replace')[:300]
            log(f'TG HTTP {e.code} on {method}: {body}')
            return {'ok': False, 'error_code': e.code, 'description': body}
        except Exception as e:
            log(f'TG ERR on {method}: {e}')
            return {'ok': False, 'description': str(e)}

    def send(self, chat_id: int, text: str, reply_markup: dict | None = None) -> dict:
        if len(text) > 3900:
            text = text[:3880] + '\n…(rút gọn)'
        body = {
            'chat_id': chat_id,
            'text': text,
            'parse_mode': 'HTML',
            'disable_web_page_preview': True,
        }
        if reply_markup:
            body['reply_markup'] = reply_markup
        return self.call('sendMessage', body, timeout=20)

    def send_document(self, chat_id: int, file_path: Path, caption: str = '') -> dict:
        boundary = f'----MuseBoundary{int(time.time() * 1000)}'
        parts = []
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\n{chat_id}\r\n'.encode('utf-8'))
        if caption:
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="caption"\r\n\r\n{caption}\r\n'.encode('utf-8'))
        fname = file_path.name
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="document"; filename="{fname}"\r\n'
            f'Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet\r\n\r\n'.encode('utf-8')
        )
        parts.append(file_path.read_bytes())
        parts.append(f'\r\n--{boundary}--\r\n'.encode('utf-8'))
        body = b''.join(parts)
        req = urllib.request.Request(
            f'{self.base}/sendDocument',
            data=body,
            headers={'Content-Type': f'multipart/form-data; boundary={boundary}'},
            method='POST',
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode('utf-8', errors='replace'))
        except Exception as e:
            log(f'TG sendDocument ERR: {e}')
            return {'ok': False, 'description': str(e)}

    def answer_cb(self, callback_query_id: str, text: str = '', alert: bool = False) -> dict:
        return self.call(
            'answerCallbackQuery',
            {'callback_query_id': callback_query_id, 'text': text[:190], 'show_alert': alert},
            timeout=15,
        )

    def set_commands(self) -> None:
        cmds = [
            {'command': 'status', 'description': 'Tổng quan Sảnh /portal & worker'},
            {'command': 'tim', 'description': 'Tìm giá mặt hàng (Chợ Tốt & công khai)'},
            {'command': 'khach', 'description': 'Tìm khách đang hỏi mua (FB, Voz, Tinhte)'},
            {'command': 'chaohang', 'description': 'Soạn tin chào hàng để duyệt'},
            {'command': 'bang', 'description': 'Mở bảng Kho Bán Hàng trực quan (/sales)'},
            {'command': 'kho', 'description': 'Xem Kho Hàng & Giá Tham Khảo'},
            {'command': 'themkho', 'description': 'Thêm/sửa mặt hàng trong kho giá tham khảo'},
            {'command': 'excel', 'description': 'Gửi file Excel 5 sheet KHO_BAN_HANG_MUSE.xlsx'},
            {'command': 'queue', 'description': 'Xem task đang chờ (QUEUED)'},
            {'command': 'submitted', 'description': 'Xem bài nộp chờ duyệt'},
            {'command': 'newtask', 'description': 'Đẩy nhiệm vụ mới lên /portal'},
            {'command': 'claim', 'description': 'Nhận 1 việc từ /portal qua Tele'},
            {'command': 'submit', 'description': 'Nộp kết quả cho việc đang giữ'},
            {'command': 'invite', 'description': 'Tạo link mời /j/<CODE> mới'},
            {'command': 'help', 'description': 'Hướng dẫn lệnh Sảnh Muse'},
        ]
        self.call('setMyCommands', {'commands': cmds}, timeout=15)


class PortalBridge:
    def __init__(self, tg: TelegramAPI):
        self.tg = tg
        self.queue = ResearchQueue(ROOT)
        self.registry = corner_mod.Registry()
        self.hub = HubManager(
            self.registry, self.queue, corner_mod.connect, corner_mod.capacity, corner_mod.LOCK
        )
        self.sheets = GoogleSheetsLite(GOOGLE_TOKEN_FILE, SALES_SHEET_ID)
        self.admin_actor = {'id': 'tele-admin', 'role': 'controller'}
        self.state_lock = threading.Lock()
        self.state = self._load_state()

    def _load_state(self) -> dict:
        if BOT_STATE_FILE.exists():
            try:
                return json.loads(BOT_STATE_FILE.read_text(encoding='utf-8'))
            except Exception:
                pass
        return {'offset': 0, 'known_tasks': {}, 'seeded': False}

    def _save_state(self) -> None:
        with self.state_lock:
            tmp = BOT_STATE_FILE.with_suffix('.tmp')
            tmp.write_text(json.dumps(self.state, ensure_ascii=False), encoding='utf-8')
            tmp.replace(BOT_STATE_FILE)

    def _worker_actor(self, chat_id: int, role: str = 'research') -> dict:
        return {'id': f'tele-{chat_id}', 'role': role}

    def _find_task_by_prefix(self, prefix: str) -> dict | None:
        p = prefix.strip()
        if not p:
            return None
        with self.queue.db() as c:
            row = c.execute(
                'SELECT * FROM tasks WHERE id = ? OR id LIKE ? ORDER BY created_at DESC LIMIT 1',
                (p, f'{p}%'),
            ).fetchone()
            return self.queue.decode(row) if row else None

    def _requeue_task(self, tid: str) -> bool:
        with self.queue.db() as c:
            c.execute('BEGIN IMMEDIATE')
            row = c.execute('SELECT id FROM tasks WHERE id=?', (tid,)).fetchone()
            if not row:
                return False
            c.execute(
                "UPDATE tasks SET status='QUEUED', lease=NULL, lease_until=NULL, owner_node=NULL WHERE id=?",
                (tid,),
            )
            return True

    def _cancel_task(self, tid: str) -> bool:
        with self.queue.db() as c:
            c.execute('BEGIN IMMEDIATE')
            row = c.execute('SELECT id FROM tasks WHERE id=?', (tid,)).fetchone()
            if not row:
                return False
            c.execute(
                "UPDATE tasks SET status='CANCELED', lease=NULL, lease_until=NULL WHERE id=?",
                (tid,),
            )
            return True

    def _get_running_for_worker(self, chat_id: int) -> dict | None:
        wid = f'tele-{chat_id}'
        with self.queue.db() as c:
            row = c.execute(
                "SELECT * FROM tasks WHERE status='RUNNING' AND owner_node=? ORDER BY started_at DESC LIMIT 1",
                (wid,),
            ).fetchone()
            return self.queue.decode(row) if row else None

    def _sync_approved_sales_to_sheet(self, t: dict) -> str:
        res = t.get('result') or {}
        summary = str(res.get('summary', ''))
        data = _extract_json_block(summary)
        if not data or not isinstance(data.get('items'), list):
            return ''
        kw_fb = (t.get('payload') or {}).get('keyword', '')
        tab_label, n_local = sales_board.ingest_sales_json(data, t['id'], fallback_keyword=kw_fb)
        local_msg = f' | 🛒 Đã lưu {n_local} dòng vào Kho Bán Hàng ({tab_label})' if n_local else ''
        if not self.sheets.enabled():
            return local_msg
        tab = str(data.get('sheet_tab', '')).strip()
        today = time.strftime('%Y-%m-%d %H:%M')
        short_id = t['id'][:8]
        rows = []
        if tab == 'BANG_GIA':
            kw = data.get('keyword') or (t.get('payload') or {}).get('keyword', '')
            for it in data['items'][:30]:
                rows.append([
                    today, kw, it.get('product', ''), it.get('price_vnd', ''),
                    it.get('condition', ''), it.get('seller', ''), it.get('area', ''),
                    it.get('url', ''), short_id, it.get('note', ''),
                ])
        elif tab == 'KHACH_TIEM_NANG':
            for it in data['items'][:30]:
                rows.append([
                    today, it.get('category', ''), it.get('need', ''), it.get('source', ''),
                    it.get('url', ''), it.get('area', ''), it.get('budget', ''),
                    it.get('hot_level', ''), 'Mới', short_id,
                ])
        elif tab == 'CHAO_HANG':
            for it in data['items'][:20]:
                rows.append([
                    today, it.get('lead_url', ''), it.get('category', ''),
                    it.get('draft_message', ''), 'Đã duyệt', 'Chưa gửi', '', short_id,
                ])
        else:
            return ''
        try:
            n = self.sheets.append_rows(tab, rows)
            return f' | 📊 Đã ghi {n} dòng vào Sheet `{tab}`'
        except Exception as e:
            log(f'Sheet sync error: {e}')
            return f' | ⚠️ Lỗi ghi Sheet: {e}'

    def _format_task_brief(self, t: dict) -> str:
        payload = t.get('payload') or {}
        obj = payload.get('objective') or payload.get('title') or payload.get('prompt') or json.dumps(payload, ensure_ascii=False)
        return (
            f"<code>{esc(t['id'][:8])}</code> | <b>{esc(t['assigned_to'])}</b> | <i>{esc(t['status'])}</i>\n"
            f"  {esc(trunc(obj, 180))}"
        )

    def _format_task_detail(self, t: dict) -> str:
        payload = t.get('payload') or {}
        result = t.get('result') or {}
        obj = payload.get('objective') or payload.get('title') or json.dumps(payload, ensure_ascii=False)
        crit = payload.get('acceptance_criteria', '')
        lines = [
            f"📋 <b>Task</b> <code>{esc(t['id'][:8])}</code> ({esc(t['status'])})",
            f"• <b>Vai trò:</b> {esc(t['assigned_to'])} | <b>Loại:</b> {esc(t['kind'])}",
        ]
        if t.get('owner_node'):
            lines.append(f"• <b>Worker:</b> <code>{esc(t['owner_node'])}</code>")
        lines.append(f"\n<b>Đề bài:</b>\n{esc(trunc(obj, 1400))}")
        if crit:
            lines.append(f"\n<b>Tiêu chí:</b>\n{esc(trunc(crit, 400))}")
        if result:
            lines.append(f"\n<b>Kết quả ({esc(result.get('outcome', 'ok'))}):</b>")
            if result.get('summary'):
                lines.append(esc(trunc(result['summary'], 1200)))
            srcs = result.get('sources') or result.get('evidence_links') or []
            if srcs:
                lines.append('\n<b>Nguồn:</b>\n' + '\n'.join(f'• {esc(s)}' for s in srcs[:6]))
        return '\n'.join(lines)

    def _review_buttons(self, tid: str) -> dict:
        short = tid[:8]
        return {
            'inline_keyboard': [
                [
                    {'text': '✅ Duyệt', 'callback_data': f'approve:{short}'},
                    {'text': '🔄 Làm lại', 'callback_data': f'requeue:{short}'},
                    {'text': '❌ Hủy', 'callback_data': f'cancel:{short}'},
                ],
                [
                    {'text': '📄 Xem chi tiết', 'callback_data': f'detail:{short}'},
                ],
            ]
        }

    # ---------------- DB WATCHER (REALTIME ALERTS) ----------------
    def poll_db_loop(self) -> None:
        log(f'DB watcher started (interval={POLL_INTERVAL_DB}s)')
        while not STOP_EVENT.is_set():
            try:
                self._check_db_changes()
            except Exception as e:
                log(f'DB watcher error: {e}')
            STOP_EVENT.wait(POLL_INTERVAL_DB)

    def _check_db_changes(self) -> None:
        with self.queue.db() as c:
            rows = c.execute(
                "SELECT id, status, assigned_to, kind, owner_node, payload, result, created_at, started_at, completed_at "
                "FROM tasks WHERE status IN ('RUNNING', 'SUBMITTED') ORDER BY COALESCE(completed_at, started_at, created_at) DESC LIMIT 200"
            ).fetchall()

        if not self.state.get('seeded'):
            known = {r['id']: r['status'] for r in rows}
            with self.state_lock:
                self.state['known_tasks'] = known
                self.state['seeded'] = True
            self._save_state()
            log(f'Seeded {len(known)} active/recent tasks (no historical spam)')
            return

        changed = False
        known: dict = self.state.setdefault('known_tasks', {})
        for r in rows:
            tid = r['id']
            st = r['status']
            prev = known.get(tid)
            if prev == st:
                continue
            known[tid] = st
            changed = True
            t = self.queue.decode(r)
            if st == 'RUNNING':
                self._notify_admins_claimed(t)
            elif st == 'SUBMITTED':
                self._notify_admins_submitted(t)

        if changed:
            if len(known) > 600:
                keep = {r['id']: r['status'] for r in rows}
                with self.state_lock:
                    self.state['known_tasks'] = keep
            self._save_state()

    def _notify_admins_claimed(self, t: dict) -> None:
        payload = t.get('payload') or {}
        obj = payload.get('objective') or payload.get('title') or json.dumps(payload, ensure_ascii=False)
        msg = (
            f"🎯 <b>Worker vừa nhận việc trên Sảnh</b>\n"
            f"• ID: <code>{esc(t['id'][:8])}</code> | Vai: <b>{esc(t['assigned_to'])}</b>\n"
            f"• Worker: <code>{esc(t.get('owner_node', '?'))}</code>\n\n"
            f"<b>Đề bài:</b>\n{esc(trunc(obj, 1200))}"
        )
        kb = {
            'inline_keyboard': [[
                {'text': '🔄 Trả lại hàng đợi', 'callback_data': f"requeue:{t['id'][:8]}"},
                {'text': '❌ Hủy', 'callback_data': f"cancel:{t['id'][:8]}"},
            ]]
        }
        for cid in ADMIN_CHAT_IDS:
            self.tg.send(cid, msg, reply_markup=kb)

    def _notify_admins_submitted(self, t: dict) -> None:
        res = t.get('result') or {}
        payload = t.get('payload') or {}
        obj = payload.get('objective') or payload.get('title') or ''
        msg = (
            f"📥 <b>Có bài nộp mới chờ duyệt!</b>\n"
            f"• ID: <code>{esc(t['id'][:8])}</code> | Vai: <b>{esc(t['assigned_to'])}</b>\n"
            f"• Worker: <code>{esc(t.get('owner_node', '?'))}</code> | Trạng thái: <b>{esc(res.get('outcome', 'ok'))}</b>\n"
            f"• Đề bài: {esc(trunc(obj, 220))}\n\n"
            f"<b>Tóm tắt kết quả:</b>\n{esc(trunc(res.get('summary', '(trống)'), 1200))}"
        )
        for cid in ADMIN_CHAT_IDS:
            self.tg.send(cid, msg, reply_markup=self._review_buttons(t['id']))

    # ---------------- COMMAND HANDLERS ----------------
    def handle_update(self, upd: dict) -> None:
        if 'callback_query' in upd:
            self._handle_callback(upd['callback_query'])
            return
        msg = upd.get('message') or upd.get('edited_message')
        if not msg:
            return
        chat_id = msg.get('chat', {}).get('id')
        if chat_id is None:
            return
        if chat_id not in WORKER_CHAT_IDS:
            log(f'Ignored unauthorized chat_id={chat_id}')
            return

        is_admin = chat_id in ADMIN_CHAT_IDS
        text = (msg.get('text') or msg.get('caption') or '').strip()
        if not text:
            return

        if text.startswith('/'):
            parts = text.split(None, 1)
            cmd = parts[0].split('@', 1)[0].lower()
            arg = parts[1].strip() if len(parts) > 1 else ''
            self._dispatch_cmd(chat_id, is_admin, cmd, arg)

    def _create_sales_task(self, chat_id: int, role: str, kind: str, keyword: str, objective: str, criteria: str) -> None:
        stamp = int(time.time())
        dedup = f"sales-{kind}-{stamp}-{hashlib.sha256(keyword.encode()).hexdigest()[:10]}"
        try:
            created = self.queue.post(
                self.admin_actor,
                '/tasks',
                {
                    'project': 'research',
                    'assigned_to': role,
                    'kind': kind,
                    'dedup': dedup,
                    'payload': {
                        'keyword': keyword,
                        'objective': objective,
                        'acceptance_criteria': criteria,
                        'skill_doc': f'{PUBLIC_BASE_URL}/roles/{role}.md',
                    },
                },
            )
            tid = created['id']
            self.tg.send(
                chat_id,
                f"🛒 <b>Đã giao việc cho Phòng Bán Hàng ({esc(role)})</b>\n"
                f"• ID: <code>{esc(tid[:8])}</code> | Loại: <code>{esc(kind)}</code>\n"
                f"• Từ khóa: <b>{esc(keyword)}</b>\n"
                f"• Khi Muse nộp bài, bot sẽ gửi về đây để bạn bấm <b>✅ Duyệt</b> (và tự ghi vào Google Sheet).",
            )
        except QueueError as e:
            self.tg.send(chat_id, f'❌ Lỗi giao việc bán hàng: {esc(e.message)}')

    def _dispatch_cmd(self, chat_id: int, is_admin: bool, cmd: str, arg: str) -> None:
        if cmd in ('/start', '/help'):
            lines = [
                '🤖 <b>AgentNet Corner — Sảnh Nhiệm Vụ & Phòng Bán Hàng</b>',
                f'🔗 Web Sảnh: {esc(PUBLIC_BASE_URL)}/portal',
                '',
                '<b>1. Phòng Bán Hàng (Sales):</b>',
                '• <code>/tim &lt;từ khóa&gt;</code> — Tìm giá trên Chợ Tốt (vd: <code>/tim ram ddr4 16gb</code>)',
                '• <code>/khach &lt;mặt hàng&gt;</code> — Tìm người đang hỏi mua trên FB công khai, Chợ Tốt, Voz, Tinhte',
                '• <code>/chaohang &lt;mô tả/link khách&gt;</code> — Soạn tin chào hàng gửi bạn duyệt',
                '• <code>/sheet</code> — Mở Google Sheet <code>KHO_BAN_HANG_MUSE</code>',
                '',
                '<b>2. Điều phối & Duyệt (Admin):</b>',
                '• <code>/status</code> | <code>/queue [role]</code> | <code>/submitted</code> | <code>/task &lt;id&gt;</code>',
                '• <code>/newtask [role |] &lt;đề bài&gt;</code> — Đẩy việc lên /portal',
                '• <code>/approve &lt;id&gt;</code> | <code>/requeue &lt;id&gt;</code> | <code>/cancel &lt;id&gt;</code> | <code>/invite [phút]</code>',
                '',
                '<b>3. Nhận việc & Nộp bài ngay trên Tele:</b>',
                '• <code>/claim [role]</code> | <code>/my</code> | <code>/submit &lt;kết quả&gt;</code> | <code>/release</code>',
            ]
            self.tg.send(chat_id, '\n'.join(lines))
            return

        if cmd == '/kho':
            items = sales_board.list_catalog(arg, limit=20)
            if not items:
                self.tg.send(chat_id, '📚 Kho giá tham khảo chưa có mặt hàng khớp. Thêm nhanh bằng:\n<code>/themkho RAM DDR4 16GB | 550000 | 750000 | Có sẵn 5 thanh</code>')
                return
            lines = [f'📚 <b>Kho Hàng & Giá Tham Khảo</b> ({len(items)} mục):']
            for i, it in enumerate(items, 1):
                lines.append(
                    f"{i}. <b>{esc(it['name'])}</b> [{esc(it['category'])}]\n"
                    f"   Nhập: {esc(sales_board._fmt_vnd(it['buy_ref_vnd']))} | Bán: <b>{esc(sales_board._fmt_vnd(it['sell_ref_vnd']))}</b> | Lãi: <b>{esc(sales_board._fmt_vnd(it['margin_vnd']))}</b>"
                    + (f" | Kho: {esc(it['stock'])}" if it.get('stock') else '')
                )
            lines.append(f'\n🔗 Quản lý trên web: {esc(PUBLIC_BASE_URL)}/sales?tab=catalog')
            self.tg.send(chat_id, '\n'.join(lines))
            return

        if cmd == '/themkho':
            if not is_admin:
                self.tg.send(chat_id, '⛔ Chỉ Admin mới sửa kho giá tham khảo.')
                return
            parts = [p.strip() for p in arg.split('|')]
            if len(parts) < 3 or not parts[0]:
                self.tg.send(
                    chat_id,
                    '📝 Cú pháp thêm/cập nhật kho giá tham khảo:\n'
                    '<code>/themkho Tên hàng | Giá nhập | Giá bán | Tồn kho (tùy chọn) | Danh mục (tùy chọn)</code>\n'
                    'Ví dụ: <code>/themkho SSD NVMe 1TB | 1100000 | 1450000 | 3 cái | Linh kiện PC</code>',
                )
                return
            name = parts[0]
            buy_p = sales_board._to_int(parts[1])
            sell_p = sales_board._to_int(parts[2])
            stock = parts[3] if len(parts) > 3 else ''
            cat = parts[4] if len(parts) > 4 else 'Linh kiện PC'
            sales_board.add_catalog_item(cat, name, buy_p, sell_p, stock=stock)
            self.tg.send(
                chat_id,
                f'✅ <b>Đã lưu vào Kho Giá Tham Khảo + Excel!</b>\n'
                f'• Hàng: <b>{esc(name)}</b> ({esc(cat)})\n'
                f'• Giá nhập: {esc(sales_board._fmt_vnd(buy_p))} | Giá bán: <b>{esc(sales_board._fmt_vnd(sell_p))}</b> | Lãi dự kiến: <b>{esc(sales_board._fmt_vnd(sell_p - buy_p))}</b>',
            )
            return

        if cmd == '/excel':
            if not is_admin:
                self.tg.send(chat_id, '⛔ Chỉ Admin mới tải được file Excel.')
                return
            fp = sales_board.build_xlsx_file()
            st = sales_board.summary_counts()
            cap = f'📗 KHO_BAN_HANG_MUSE.xlsx (5 sheet) — {st["prices"]} giá | {st["catalog"]} kho TK | {st["leads"]} khách | {st["pitches"]} chào hàng | {st["orders"]} đơn'
            self.tg.send_document(chat_id, fp, caption=cap)
            return

        if cmd in ('/bang', '/sheet'):
            st = sales_board.summary_counts()
            msg = (
                f'🛒 <b>Kho Bán Hàng Muse (Web trực quan — không cần Google Sheet)</b>\n'
                f'🔗 {esc(PUBLIC_BASE_URL)}/sales\n\n'
                f'• 💰 Bảng giá: <b>{st["prices"]}</b> tin\n'
                f'• 🎯 Khách tiềm năng: <b>{st["leads"]}</b> người\n'
                f'• ✉️ Tin chào hàng: <b>{st["pitches"]}</b> mẫu\n'
                f'• 📦 Đơn hàng: <b>{st["orders"]}</b> đơn (Lãi: <b>{esc(sales_board._fmt_vnd(st["profit"]))}</b>)\n'
                f'<i>(Đăng nhập bằng mã Quản trị /admin của bạn, có nút xuất Excel .CSV)</i>'
            )
            self.tg.send(chat_id, msg)
            return

        if cmd == '/tim':
            if not is_admin:
                self.tg.send(chat_id, '⛔ Chỉ Admin mới dùng lệnh tìm hàng.')
                return
            if not arg:
                self.tg.send(chat_id, '🛒 Ví dụ: <code>/tim ram ddr4 16gb</code> hoặc <code>/tim ssd nvme 1tb</code> hoặc <code>/tim may in 3d</code>')
                return
            self.tg.send(chat_id, f'🔍 Đang quét giá Chợ Tốt cho <b>{esc(arg)}</b>...')
            try:
                res = sales_board.chotot_search_prices(arg, limit=25)
            except Exception as e:
                self.tg.send(chat_id, f'❌ Lỗi tìm giá Chợ Tốt: {esc(e)}')
                return
            items = res['items']
            if not items:
                self.tg.send(chat_id, f'📭 Không thấy tin giá hợp lệ trên Chợ Tốt cho <b>{esc(arg)}</b>.')
                return
            lines = [
                f"💰 <b>Giá Chợ Tốt: {esc(arg)}</b> (tổng {res['total_found']} tin)",
                f"• Thấp nhất: <b>{esc(sales_board._fmt_vnd(res['min_price']))}</b> | Trung bình: <b>{esc(sales_board._fmt_vnd(res['avg_price']))}</b>",
                f"• Đã lưu thêm <b>{res['saved_new']}</b> tin mới vào bảng /sales",
                '',
            ]
            for i, it in enumerate(items, 1):
                lines.append(
                    f"{i}. <b>{esc(sales_board._fmt_vnd(it['price_vnd']))}</b> — {esc(trunc(it['product'], 65))}\n"
                    f"   📍 {esc(it['area'])} ({esc(it['condition'])}) | <a href=\"{esc(it['url'])}\">Mở tin ↗</a>"
                )
            lines.append(f'\n📊 Xem full bảng & xuất Excel: {esc(PUBLIC_BASE_URL)}/sales?q=' + urllib.parse.quote(arg))
            self.tg.send(chat_id, '\n'.join(lines))
            return

        if cmd == '/khach':
            if not is_admin:
                self.tg.send(chat_id, '⛔ Chỉ Admin mới giao lệnh tìm khách.')
                return
            if not arg:
                self.tg.send(chat_id, '🎯 Ví dụ: <code>/khach may in 3d</code> hoặc <code>/khach dich vu in 3d</code>')
                return
            self._create_sales_task(
                chat_id,
                role='sales',
                kind='sales_lead_scout',
                keyword=arg,
                objective=f'Tìm bài đăng công khai của người ĐANG HỎI MUA "{arg}" trên nhóm Facebook công khai, Chợ Tốt, Voz, Tinhte. Trả về tóm tắt + JSON tab KHACH_TIEM_NANG theo /roles/sales.md.',
                criteria='Chỉ lấy bài công khai mới, có nhu cầu mua thật, kèm link bài và mức độ nóng. Không tự comment/nhắn tin.',
            )
            return

        if cmd == '/chaohang':
            if not is_admin:
                self.tg.send(chat_id, '⛔ Chỉ Admin mới giao lệnh soạn chào hàng.')
                return
            if not arg:
                self.tg.send(chat_id, '✉️ Ví dụ: <code>/chaohang Khách cần máy in 3D cũ tầm 5 triệu in mô hình</code>')
                return
            self._create_sales_task(
                chat_id,
                role='sales',
                kind='sales_pitch_draft',
                keyword=arg[:80],
                objective=f'Soạn 1 tin nhắn chào hàng lịch sự, ngắn gọn, đúng nhu cầu cho khách sau (chỉ soạn nháp để chủ duyệt, KHÔNG tự gửi): {arg}. Trả về JSON tab CHAO_HANG theo /roles/sales.md.',
                criteria='Không văn mẫu spam, đề xuất rõ phương án/giá tham khảo và lời mời trao đổi.',
            )
            return

        if cmd == '/status':
            fleet = self.queue.get(self.admin_actor, '/fleet')
            totals: dict[str, int] = {}
            by_role_q: dict[str, int] = {}
            for row in fleet.get('task_counts', []):
                st = row['status']
                totals[st] = totals.get(st, 0) + row['count']
                if st == 'QUEUED':
                    by_role_q[row['assigned_to']] = by_role_q.get(row['assigned_to'], 0) + row['count']
            q_detail = ', '.join(f'{k}: {v}' for k, v in sorted(by_role_q.items())) or '0'
            sheet_st = '✅ Đã nối' if self.sheets.enabled() else '⏳ Chờ cấp quyền'
            msg = (
                '📊 <b>Trạng thái Sảnh Nhiệm Vụ (/portal)</b>\n'
                f"• ⏳ Chờ nhận (QUEUED): <b>{totals.get('QUEUED', 0)}</b> ({esc(q_detail)})\n"
                f"• ⚙️ Đang làm (RUNNING): <b>{totals.get('RUNNING', 0)}</b>\n"
                f"• 📥 Chờ duyệt (SUBMITTED): <b>{totals.get('SUBMITTED', 0)}</b>\n"
                f"• ✅ Đã duyệt (APPROVED): <b>{totals.get('APPROVED', 0)}</b>\n"
                f"• 👥 Worker hoạt động: <b>{fleet.get('active_workers_5m', 0)}</b> (5p) / <b>{fleet.get('active_workers_15m', 0)}</b> (15p)\n"
                f"• 🛒 Sheet Bán Hàng: <b>{sheet_st}</b>\n"
                f"• 📦 Kho video N100: <code>{esc(N100_VIDEO_TARGET)}</code>"
            )
            self.tg.send(chat_id, msg)
            return

        if cmd == '/queue':
            q = '/tasks?status=QUEUED&limit=10'
            if arg:
                q += '&assigned_to=' + urllib.parse.quote(arg.split()[0])
            tasks = self.queue.get(self.admin_actor, q)
            if not tasks:
                self.tg.send(chat_id, '📭 Hiện có <b>0 việc đang chờ</b>. Dùng <code>/newtask</code>, <code>/tim</code> hoặc <code>/khach</code> để đẩy việc lên Sảnh.')
                return
            lines = [f'⏳ <b>Danh sách việc đang chờ ({len(tasks)} mới nhất):</b>']
            for t in tasks:
                lines.append(self._format_task_brief(t))
            kb = {'inline_keyboard': [[
                {'text': '🎯 Nhận việc research', 'callback_data': 'claim:research'},
                {'text': '🛒 Nhận việc sales', 'callback_data': 'claim:sales'},
            ]]}
            self.tg.send(chat_id, '\n\n'.join(lines), reply_markup=kb)
            return

        if cmd == '/submitted':
            if not is_admin:
                self.tg.send(chat_id, '⛔ Chỉ Admin mới xem hàng đợi duyệt.')
                return
            tasks = self.queue.get(self.admin_actor, '/tasks?status=SUBMITTED&limit=6')
            if not tasks:
                self.tg.send(chat_id, '✅ Không có bài nộp nào đang chờ duyệt.')
                return
            for t in tasks[:5]:
                res = t.get('result') or {}
                msg = (
                    f"📥 <code>{esc(t['id'][:8])}</code> | <b>{esc(t['assigned_to'])}</b> | <i>{esc(res.get('outcome', 'ok'))}</i>\n"
                    f"Worker: <code>{esc(t.get('owner_node', '?'))}</code>\n"
                    f"{esc(trunc(res.get('summary', '(trống)'), 450))}"
                )
                self.tg.send(chat_id, msg, reply_markup=self._review_buttons(t['id']))
            return

        if cmd == '/task':
            t = self._find_task_by_prefix(arg)
            if not t:
                self.tg.send(chat_id, '❌ Không tìm thấy task. Ví dụ: <code>/task 1a2b3c4d</code>')
                return
            kb = self._review_buttons(t['id']) if is_admin else None
            self.tg.send(chat_id, self._format_task_detail(t), reply_markup=kb)
            return

        if cmd == '/newtask':
            if not is_admin:
                self.tg.send(chat_id, '⛔ Chỉ Admin mới được đẩy nhiệm vụ mới.')
                return
            if not arg:
                self.tg.send(
                    chat_id,
                    '📝 Cú pháp:\n<code>/newtask Nghiên cứu chủ đề ABC cho video Muse</code>\n'
                    'hoặc chọn vai trò:\n<code>/newtask sales | Tìm nguồn nhựa in 3D giá sỉ</code>',
                )
                return
            role = 'research'
            objective = arg
            if '|' in arg:
                left, right = arg.split('|', 1)
                cand_role = left.strip().lower()
                if cand_role in ('research', 'verify', 'engineer', 'sales', 'lead_sales', 'artist', 'animator', 'qa_critic', 'director'):
                    role = cand_role
                    objective = right.strip()
            stamp = int(time.time())
            dedup = f"tele-{stamp}-{hashlib.sha256(objective.encode()).hexdigest()[:10]}"
            try:
                created = self.queue.post(
                    self.admin_actor,
                    '/tasks',
                    {
                        'project': 'research',
                        'assigned_to': role,
                        'kind': 'research_item',
                        'dedup': dedup,
                        'payload': {
                            'objective': objective,
                            'acceptance_criteria': 'Chỉ nghiên cứu thông tin công khai, ghi rõ nguồn kiểm chứng và giới hạn.',
                        },
                    },
                )
                tid = created['id']
                self.tg.send(
                    chat_id,
                    f"✅ <b>Đã đẩy việc mới lên Sảnh /portal</b>\n"
                    f"• ID: <code>{esc(tid[:8])}</code> | Vai: <b>{esc(role)}</b>\n"
                    f"• Đề bài: {esc(trunc(objective, 500))}",
                )
            except QueueError as e:
                self.tg.send(chat_id, f'❌ Lỗi tạo task: {esc(e.message)}')
            return

        if cmd in ('/approve', '/requeue', '/cancel'):
            if not is_admin:
                self.tg.send(chat_id, '⛔ Chỉ Admin mới thao tác duyệt/hủy.')
                return
            t = self._find_task_by_prefix(arg)
            if not t:
                self.tg.send(chat_id, f'❌ Không tìm thấy task <code>{esc(arg)}</code>.')
                return
            self._apply_admin_action(chat_id, cmd.lstrip('/'), t)
            return

        if cmd == '/invite':
            if not is_admin:
                self.tg.send(chat_id, '⛔ Chỉ Admin mới tạo được link mời.')
                return
            ttl = 180
            if arg.isdigit():
                ttl = max(10, min(1440, int(arg)))
            inv = self.hub.create_invite(ttl_minutes=ttl, max_uses=20)
            link = f"{PUBLIC_BASE_URL}/j/{inv['code']}"
            self.tg.send(
                chat_id,
                f"🔑 <b>Đã tạo Link Triệu Tập mới ({ttl} phút):</b>\n<code>{esc(link)}</code>",
            )
            return

        if cmd == '/claim':
            role = arg.split()[0].lower() if arg else 'research'
            self._do_claim(chat_id, role)
            return

        if cmd == '/my':
            t = self._get_running_for_worker(chat_id)
            if not t:
                self.tg.send(chat_id, '📭 Bạn chưa giữ nhiệm vụ nào. Gõ <code>/claim</code> hoặc <code>/claim sales</code> để nhận việc.')
                return
            rem = max(0, int((t.get('lease_until') or 0) - time.time()))
            self.tg.send(
                chat_id,
                self._format_task_detail(t) + f'\n\n⏱ Lease còn: <b>{rem // 60}p {rem % 60}s</b>\nGõ <code>/submit &lt;tóm tắt&gt;</code> để nộp hoặc <code>/release</code> để trả lại.',
            )
            return

        if cmd == '/submit':
            t = self._get_running_for_worker(chat_id)
            if not t:
                self.tg.send(chat_id, '❌ Bạn chưa giữ nhiệm vụ nào để nộp. Gõ <code>/claim</code> trước.')
                return
            if not arg:
                self.tg.send(chat_id, '📝 Cú pháp: <code>/submit Tóm tắt kết quả + nguồn kiểm chứng...</code>')
                return
            actor = self._worker_actor(chat_id, t['assigned_to'])
            res_obj = {
                'outcome': 'ok',
                'summary': arg,
                'sources': [],
                'evidence_links': [],
                'lessons': [],
                'limitations': [],
            }
            try:
                self.queue.post(
                    actor,
                    f"/tasks/{t['id']}/result",
                    {'lease': t['lease'], 'result': res_obj},
                    delegated=False,
                )
                self.tg.send(
                    chat_id,
                    f"📤 <b>Đã nộp kết quả thành công!</b>\n• ID: <code>{esc(t['id'][:8])}</code>\n• Trạng thái: <b>SUBMITTED</b> (đã chuyển vào hàng chờ duyệt).",
                )
            except QueueError as e:
                self.tg.send(chat_id, f'❌ Lỗi nộp bài: {esc(e.message)}')
            return

        if cmd == '/release':
            t = self._get_running_for_worker(chat_id)
            if not t:
                self.tg.send(chat_id, '📭 Bạn không giữ nhiệm vụ nào.')
                return
            self._requeue_task(t['id'])
            self.tg.send(chat_id, f"🔄 Đã trả task <code>{esc(t['id'][:8])}</code> về lại hàng đợi <b>QUEUED</b>.")
            return

    def _do_claim(self, chat_id: int, role: str) -> None:
        actor = self._worker_actor(chat_id, role)
        caps = [role, 'web_search', 'browser', 'research', 'summarize', 'verify', 'sales']
        try:
            claimed = self.queue.post(actor, '/claim', {'capabilities': caps}, delegated=False)
        except QueueError as e:
            self.tg.send(chat_id, f'❌ Không thể nhận việc: {esc(e.message)}')
            return
        if not claimed.get('id'):
            self.tg.send(chat_id, f'📭 Hiện có <b>0 việc đang chờ</b> cho vai <code>{esc(role)}</code>. Hãy đẩy việc lên bằng <code>/newtask</code> hoặc <code>/tim</code>.')
            return
        kb = {
            'inline_keyboard': [[
                {'text': '🔄 Trả lại hàng đợi', 'callback_data': f"release:{claimed['id'][:8]}"},
            ]]
        }
        self.tg.send(
            chat_id,
            '🎯 <b>Đã nhận nhiệm vụ từ Sảnh /portal:</b>\n\n'
            + self._format_task_detail(claimed)
            + '\n\n👉 Khi làm xong, gõ: <code>/submit &lt;tóm tắt kết quả &amp; nguồn&gt;</code>',
            reply_markup=kb,
        )

    def _apply_admin_action(self, chat_id: int, action: str, t: dict) -> str:
        tid = t['id']
        if action == 'approve':
            try:
                self.queue.post(self.admin_actor, f'/tasks/{tid}/approve', {})
                extra = self._sync_approved_sales_to_sheet(t)
                txt = f"✅ Đã duyệt (APPROVED) task <code>{esc(tid[:8])}</code>{esc(extra)}."
            except QueueError as e:
                txt = f"❌ Không duyệt được <code>{esc(tid[:8])}</code>: {esc(e.message)}"
        elif action == 'requeue':
            self._requeue_task(tid)
            txt = f"🔄 Đã đưa task <code>{esc(tid[:8])}</code> về lại hàng đợi (QUEUED)."
        elif action == 'cancel':
            self._cancel_task(tid)
            txt = f"❌ Đã hủy (CANCELED) task <code>{esc(tid[:8])}</code>."
        else:
            txt = 'Không rõ thao tác.'
        self.tg.send(chat_id, txt)
        return txt

    def _handle_callback(self, cb: dict) -> None:
        cb_id = cb.get('id', '')
        data = cb.get('data', '')
        msg = cb.get('message') or {}
        chat_id = msg.get('chat', {}).get('id')
        if chat_id not in WORKER_CHAT_IDS:
            self.tg.answer_cb(cb_id, 'Unauthorized', alert=True)
            return
        is_admin = chat_id in ADMIN_CHAT_IDS

        if ':' not in data:
            self.tg.answer_cb(cb_id, 'Invalid action')
            return
        action, val = data.split(':', 1)

        if action == 'claim':
            self.tg.answer_cb(cb_id, 'Đang nhận việc...')
            self._do_claim(chat_id, val or 'research')
            return

        if action == 'release':
            t = self._find_task_by_prefix(val)
            if t and t.get('owner_node') == f'tele-{chat_id}':
                self._requeue_task(t['id'])
                self.tg.answer_cb(cb_id, 'Đã trả về hàng đợi')
                self.tg.send(chat_id, f"🔄 Đã trả task <code>{esc(t['id'][:8])}</code> về QUEUED.")
            else:
                self.tg.answer_cb(cb_id, 'Bạn không giữ task này', alert=True)
            return

        if action == 'detail':
            t = self._find_task_by_prefix(val)
            self.tg.answer_cb(cb_id, 'Đang mở chi tiết...')
            if t:
                self.tg.send(chat_id, self._format_task_detail(t))
            return

        if action in ('approve', 'requeue', 'cancel'):
            if not is_admin:
                self.tg.answer_cb(cb_id, 'Chỉ Admin mới thao tác được', alert=True)
                return
            t = self._find_task_by_prefix(val)
            if not t:
                self.tg.answer_cb(cb_id, 'Không tìm thấy task', alert=True)
                return
            self.tg.answer_cb(cb_id, f'Đang xử lý {action}...')
            self._apply_admin_action(chat_id, action, t)

    # ---------------- MAIN POLLING LOOP ----------------
    def run(self) -> None:
        me = self.tg.call('getMe', timeout=15)
        if not me.get('ok'):
            raise SystemExit(f"Telegram getMe failed: {me.get('description')}")
        bot_user = me['result'].get('username', '?')
        log(f'Connected as @{bot_user} | admins={sorted(ADMIN_CHAT_IDS)} | sheet_enabled={self.sheets.enabled()}')
        self.tg.set_commands()

        watcher = threading.Thread(target=self.poll_db_loop, daemon=True)
        watcher.start()

        offset = int(self.state.get('offset', 0))
        while not STOP_EVENT.is_set():
            res = self.tg.call(
                'getUpdates',
                {'offset': offset, 'timeout': 25, 'allowed_updates': ['message', 'callback_query']},
                timeout=35,
            )
            if not res.get('ok'):
                STOP_EVENT.wait(3)
                continue
            updates = res.get('result') or []
            for upd in updates:
                uid = upd.get('update_id', 0)
                if uid >= offset:
                    offset = uid + 1
                try:
                    self.handle_update(upd)
                except Exception as e:
                    log(f'Error handling update {uid}: {e}')
            if updates:
                with self.state_lock:
                    self.state['offset'] = offset
                self._save_state()


def main() -> None:
    if not BOT_TOKEN or BOT_TOKEN.startswith('PASTE_'):
        log('TELEGRAM_BOT_TOKEN chưa được cấu hình trong /etc/agentnet-tele-bot.env.')
        sys.exit(0)
    if not ADMIN_CHAT_IDS:
        log('ADMIN_CHAT_IDS chưa được cấu hình.')
        sys.exit(1)

    def _stop(_sig, _frame):
        STOP_EVENT.set()

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    tg = TelegramAPI(BOT_TOKEN)
    bridge = PortalBridge(tg)
    bridge.run()


if __name__ == '__main__':
    main()
