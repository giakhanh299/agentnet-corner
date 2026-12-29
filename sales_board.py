"""Self-hosted Sales Board (SQLite + responsive HTML + UTF-8 BOM CSV) for AgentNet Corner."""
import csv
import html
import io
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

ROOT = Path('/opt/agentnet-corner')
DB_PATH = ROOT / 'state' / 'sales.sqlite3'


def _esc(val: object) -> str:
    return html.escape(str(val if val is not None else ''), quote=True)


def _fmt_vnd(val: object) -> str:
    try:
        n = int(float(str(val).replace(',', '').replace('.', '').strip()))
        return f'{n:,}'.replace(',', '.') + ' đ'
    except Exception:
        return str(val or '')


def _to_int(val: object) -> int:
    try:
        s = ''.join(ch for ch in str(val or '') if ch.isdigit() or ch == '-')
        return int(s) if s and s != '-' else 0
    except Exception:
        return 0


@contextmanager
def get_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(DB_PATH), timeout=10)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA journal_mode=WAL')
    con.execute('PRAGMA busy_timeout=5000')
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def init_db() -> None:
    with get_db() as c:
        c.executescript("""
            CREATE TABLE IF NOT EXISTS prices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                keyword TEXT DEFAULT '',
                product TEXT NOT NULL,
                price_vnd INTEGER DEFAULT 0,
                condition TEXT DEFAULT '',
                seller TEXT DEFAULT '',
                area TEXT DEFAULT '',
                url TEXT DEFAULT '',
                task_id TEXT DEFAULT '',
                note TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                category TEXT DEFAULT '',
                need TEXT NOT NULL,
                source TEXT DEFAULT '',
                url TEXT DEFAULT '',
                area TEXT DEFAULT '',
                budget TEXT DEFAULT '',
                hot_level TEXT DEFAULT 'Trung bình',
                status TEXT DEFAULT 'Mới',
                task_id TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS pitches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                lead_url TEXT DEFAULT '',
                category TEXT DEFAULT '',
                draft_message TEXT NOT NULL,
                status TEXT DEFAULT 'Chưa gửi',
                task_id TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                customer TEXT NOT NULL,
                contact TEXT DEFAULT '',
                item TEXT NOT NULL,
                qty INTEGER DEFAULT 1,
                sell_price INTEGER DEFAULT 0,
                cost_price INTEGER DEFAULT 0,
                profit INTEGER DEFAULT 0,
                status TEXT DEFAULT 'Mới',
                note TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS catalog (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                updated_at TEXT NOT NULL,
                category TEXT DEFAULT 'Linh kiện PC',
                name TEXT NOT NULL,
                buy_ref_vnd INTEGER DEFAULT 0,
                sell_ref_vnd INTEGER DEFAULT 0,
                margin_vnd INTEGER DEFAULT 0,
                stock TEXT DEFAULT '',
                supplier TEXT DEFAULT '',
                note TEXT DEFAULT ''
            );
        """)


def ingest_sales_json(data: dict, task_id: str, fallback_keyword: str = '') -> tuple[str, int]:
    """Ingest structured JSON block from an approved sales task into sales.sqlite3."""
    init_db()
    if not isinstance(data, dict) or not isinstance(data.get('items'), list):
        return '', 0
    tab = str(data.get('sheet_tab', '')).strip().upper()
    now_str = time.strftime('%Y-%m-%d %H:%M')
    short_id = (task_id or '')[:8]
    items = data['items'][:50]
    count = 0

    with get_db() as c:
        if tab == 'BANG_GIA':
            kw = str(data.get('keyword') or fallback_keyword or '').strip()
            for it in items:
                if not isinstance(it, dict):
                    continue
                prod = str(it.get('product') or '').strip()
                if not prod:
                    continue
                c.execute(
                    'INSERT INTO prices(created_at,keyword,product,price_vnd,condition,seller,area,url,task_id,note) VALUES(?,?,?,?,?,?,?,?,?,?)',
                    (
                        now_str, kw, prod, _to_int(it.get('price_vnd', 0)),
                        str(it.get('condition', '')), str(it.get('seller', '')),
                        str(it.get('area', '')), str(it.get('url', '')),
                        short_id, str(it.get('note', '')),
                    ),
                )
                count += 1
            return 'Bảng Giá', count

        if tab == 'KHACH_TIEM_NANG':
            for it in items:
                if not isinstance(it, dict):
                    continue
                need = str(it.get('need') or '').strip()
                if not need:
                    continue
                c.execute(
                    'INSERT INTO leads(created_at,category,need,source,url,area,budget,hot_level,status,task_id) VALUES(?,?,?,?,?,?,?,?,?,?)',
                    (
                        now_str, str(it.get('category', '')), need,
                        str(it.get('source', '')), str(it.get('url', '')),
                        str(it.get('area', '')), str(it.get('budget', '')),
                        str(it.get('hot_level', 'Trung bình')), 'Mới', short_id,
                    ),
                )
                count += 1
            return 'Khách Tiềm Năng', count

        if tab == 'CHAO_HANG':
            for it in items:
                if not isinstance(it, dict):
                    continue
                msg = str(it.get('draft_message') or '').strip()
                if not msg:
                    continue
                c.execute(
                    'INSERT INTO pitches(created_at,lead_url,category,draft_message,status,task_id) VALUES(?,?,?,?,?,?)',
                    (
                        now_str, str(it.get('lead_url', '')),
                        str(it.get('category', '')), msg, 'Chưa gửi', short_id,
                    ),
                )
                count += 1
            return 'Tin Chào Hàng', count

    return '', 0


def summary_counts() -> dict:
    init_db()
    with get_db() as c:
        return {
            'prices': c.execute('SELECT COUNT(*) FROM prices').fetchone()[0],
            'leads': c.execute('SELECT COUNT(*) FROM leads').fetchone()[0],
            'pitches': c.execute('SELECT COUNT(*) FROM pitches').fetchone()[0],
            'orders': c.execute('SELECT COUNT(*) FROM orders').fetchone()[0],
            'profit': c.execute('SELECT COALESCE(SUM(profit),0) FROM orders').fetchone()[0],
            'catalog': c.execute('SELECT COUNT(*) FROM catalog').fetchone()[0],
        }


def update_lead_status(row_id: int, status: str) -> None:
    if status not in ('Mới', 'Đã nhắn', 'Đang trao đổi', 'Chốt', 'Bỏ qua'):
        return
    init_db()
    with get_db() as c:
        c.execute('UPDATE leads SET status=? WHERE id=?', (status, row_id))


def update_pitch_status(row_id: int, status: str) -> None:
    if status not in ('Chưa gửi', 'Đã gửi', 'Khách phản hồi'):
        return
    init_db()
    with get_db() as c:
        c.execute('UPDATE pitches SET status=? WHERE id=?', (status, row_id))


def add_order(customer: str, contact: str, item: str, qty: int, sell_price: int, cost_price: int, note: str) -> None:
    init_db()
    qty = max(1, qty)
    profit = (sell_price - cost_price) * qty
    with get_db() as c:
        c.execute(
            'INSERT INTO orders(created_at,customer,contact,item,qty,sell_price,cost_price,profit,status,note) VALUES(?,?,?,?,?,?,?,?,?,?)',
            (time.strftime('%Y-%m-%d %H:%M'), customer.strip(), contact.strip(), item.strip(), qty, sell_price, cost_price, profit, 'Mới', note.strip()),
        )




def add_catalog_item(category: str, name: str, buy_ref_vnd: int, sell_ref_vnd: int, stock: str = '', supplier: str = '', note: str = '') -> None:
    init_db()
    margin = sell_ref_vnd - buy_ref_vnd
    now_str = time.strftime('%Y-%m-%d %H:%M')
    with get_db() as c:
        ex = c.execute('SELECT id FROM catalog WHERE lower(name)=lower(?)', (name.strip(),)).fetchone()
        if ex:
            c.execute(
                'UPDATE catalog SET updated_at=?, category=?, buy_ref_vnd=?, sell_ref_vnd=?, margin_vnd=?, stock=?, supplier=?, note=? WHERE id=?',
                (now_str, category.strip() or 'Chung', buy_ref_vnd, sell_ref_vnd, margin, stock.strip(), supplier.strip(), note.strip(), ex['id']),
            )
        else:
            c.execute(
                'INSERT INTO catalog(updated_at,category,name,buy_ref_vnd,sell_ref_vnd,margin_vnd,stock,supplier,note) VALUES(?,?,?,?,?,?,?,?,?)',
                (now_str, category.strip() or 'Chung', name.strip(), buy_ref_vnd, sell_ref_vnd, margin, stock.strip(), supplier.strip(), note.strip()),
            )
    build_xlsx_file()


def list_catalog(q: str = '', limit: int = 50) -> list[dict]:
    init_db()
    q_clean = (q or '').strip()
    with get_db() as c:
        if q_clean:
            like = f'%{q_clean}%'
            rows = c.execute(
                'SELECT * FROM catalog WHERE name LIKE ? OR category LIKE ? OR note LIKE ? OR supplier LIKE ? ORDER BY id DESC LIMIT ?',
                (like, like, like, like, limit),
            ).fetchall()
        else:
            rows = c.execute('SELECT * FROM catalog ORDER BY id DESC LIMIT ?', (limit,)).fetchall()
    return [dict(r) for r in rows]


def seed_catalog_if_empty() -> None:
    init_db()
    with get_db() as c:
        cnt = c.execute('SELECT COUNT(*) FROM catalog').fetchone()[0]
    if cnt == 0:
        samples = [
            ('Linh kiện PC', 'RAM DDR4 16GB 3200MHz (Cũ)', 550000, 750000, 'Mẫu', 'Chợ Tốt / Sỉ', 'Giá tham khảo mẫu — sửa hoặc xóa tùy ý'),
            ('Linh kiện PC', 'SSD NVMe 1TB Gen3/Gen4', 1100000, 1450000, 'Mẫu', 'Sỉ linh kiện', 'Giá tham khảo mẫu — sửa hoặc xóa tùy ý'),
            ('Máy in 3D', 'Máy in 3D Bambu Lab A1 Mini', 5200000, 6200000, 'Mẫu', 'Kho 3D', 'Giá tham khảo mẫu — sửa hoặc xóa tùy ý'),
            ('Dịch vụ in 3D', 'In 3D nhựa PLA theo yêu cầu (100g)', 40000, 120000, 'Nhận in', 'Xưởng nhà', 'Giá tham khảo mẫu — sửa hoặc xóa tùy ý'),
        ]
        for cat, name, b, s, st, sup, note in samples:
            add_catalog_item(cat, name, b, s, st, sup, note)


def delete_row(tab: str, row_id: int) -> None:
    if tab not in ('prices', 'leads', 'pitches', 'orders', 'catalog'):
        return
    init_db()
    with get_db() as c:
        c.execute(f'DELETE FROM {tab} WHERE id=?', (row_id,))


def export_csv(tab: str) -> bytes:
    init_db()
    if tab not in ('prices', 'leads', 'pitches', 'orders', 'catalog'):
        tab = 'prices'
    buf = io.StringIO()
    writer = csv.writer(buf)
    with get_db() as c:
        rows = c.execute(f'SELECT * FROM {tab} ORDER BY id DESC').fetchall()
        if rows:
            writer.writerow(rows[0].keys())
            for r in rows:
                writer.writerow([r[k] for k in r.keys()])
        else:
            writer.writerow(['empty'])
    return b'\xef\xbb\xbf' + buf.getvalue().encode('utf-8')


def render_sales_html(active_tab: str, q: str, csrf: str, msg: str = '') -> str:
    init_db()
    if active_tab not in ('prices', 'leads', 'pitches', 'orders'):
        active_tab = 'prices'
    q_clean = (q or '').strip()
    like = f'%{q_clean}%'
    stats = summary_counts()

    with get_db() as c:
        if active_tab == 'prices':
            if q_clean:
                rows = c.execute(
                    'SELECT * FROM prices WHERE keyword LIKE ? OR product LIKE ? OR area LIKE ? OR seller LIKE ? ORDER BY CASE WHEN price_vnd > 0 THEN 0 ELSE 1 END, price_vnd ASC, id DESC LIMIT 200',
                    (like, like, like, like),
                ).fetchall()
            else:
                rows = c.execute(
                    'SELECT * FROM prices ORDER BY CASE WHEN price_vnd > 0 THEN 0 ELSE 1 END, price_vnd ASC, id DESC LIMIT 200'
                ).fetchall()
        elif active_tab == 'leads':
            if q_clean:
                rows = c.execute(
                    'SELECT * FROM leads WHERE category LIKE ? OR need LIKE ? OR source LIKE ? OR area LIKE ? ORDER BY id DESC LIMIT 200',
                    (like, like, like, like),
                ).fetchall()
            else:
                rows = c.execute('SELECT * FROM leads ORDER BY id DESC LIMIT 200').fetchall()
        elif active_tab == 'pitches':
            if q_clean:
                rows = c.execute(
                    'SELECT * FROM pitches WHERE category LIKE ? OR draft_message LIKE ? ORDER BY id DESC LIMIT 200',
                    (like, like),
                ).fetchall()
            else:
                rows = c.execute('SELECT * FROM pitches ORDER BY id DESC LIMIT 200').fetchall()
        elif active_tab == 'catalog':
            if q_clean:
                rows = c.execute(
                    'SELECT * FROM catalog WHERE name LIKE ? OR category LIKE ? OR supplier LIKE ? OR note LIKE ? ORDER BY id DESC LIMIT 200',
                    (like, like, like, like),
                ).fetchall()
            else:
                rows = c.execute('SELECT * FROM catalog ORDER BY id DESC LIMIT 200').fetchall()
        else:
            if q_clean:
                rows = c.execute(
                    'SELECT * FROM orders WHERE customer LIKE ? OR item LIKE ? OR contact LIKE ? ORDER BY id DESC LIMIT 200',
                    (like, like, like),
                ).fetchall()
            else:
                rows = c.execute('SELECT * FROM orders ORDER BY id DESC LIMIT 200').fetchall()

    def tab_cls(t: str) -> str:
        return 'tab active' if t == active_tab else 'tab'

    flash_html = f'<div class="flash">{_esc(msg)}</div>' if msg else ''

    body_section = ''
    if active_tab == 'prices':
        valid_prices = [r['price_vnd'] for r in rows if r['price_vnd'] and r['price_vnd'] > 0]
        banner = ''
        if valid_prices:
            lo = min(valid_prices)
            avg = int(sum(valid_prices) / len(valid_prices))
            banner = f'<div class="summary-bar">💡 Giá thấp nhất: <b>{_fmt_vnd(lo)}</b> &nbsp;|&nbsp; Trung bình: <b>{_fmt_vnd(avg)}</b> &nbsp;|&nbsp; Tổng tin khớp: <b>{len(rows)}</b></div>'
        trs = []
        for r in rows:
            link_html = f'<a class="link" href="{_esc(r["url"])}" target="_blank" rel="noopener">Mở tin ↗</a>' if r['url'] else '—'
            trs.append(
                f'<tr><td>{_esc(r["created_at"])}</td><td><span class="badge">{_esc(r["keyword"])}</span></td>'
                f'<td><b>{_esc(r["product"])}</b><div class="sub">{_esc(r["note"])}</div></td>'
                f'<td class="price">{_fmt_vnd(r["price_vnd"])}</td><td>{_esc(r["condition"])}</td>'
                f'<td>{_esc(r["seller"])}<div class="sub">{_esc(r["area"])}</div></td><td>{link_html}</td>'
                f'<td><form method="post" action="/sales/delete" onsubmit="return confirm(\'Xóa dòng này?\')"><input type="hidden" name="csrf" value="{_esc(csrf)}"><input type="hidden" name="tab" value="prices"><input type="hidden" name="id" value="{r["id"]}"><button class="btn-sm danger">Xóa</button></form></td></tr>'
            )
        body_section = banner + (
            '<div class="tbl-wrap"><table><thead><tr><th>Ngày</th><th>Từ khóa</th><th>Sản phẩm</th><th>Giá</th><th>Tình trạng</th><th>Nơi bán / Khu vực</th><th>Link</th><th></th></tr></thead><tbody>'
            + (''.join(trs) if trs else '<tr><td colspan="8" class="empty">Chưa có dữ liệu bảng giá. Gõ <code>/tim ram ddr4 16gb</code> trên Telegram rồi duyệt bài nộp để tự đổ vào đây!</td></tr>')
            + '</tbody></table></div>'
        )
    elif active_tab == 'leads':
        trs = []
        for r in rows:
            link_html = f'<a class="link" href="{_esc(r["url"])}" target="_blank" rel="noopener">Xem bài ↗</a>' if r['url'] else '—'
            opts = ''.join(
                f'<option value="{st}" {"selected" if r["status"] == st else ""}>{st}</option>'
                for st in ('Mới', 'Đã nhắn', 'Đang trao đổi', 'Chốt', 'Bỏ qua')
            )
            trs.append(
                f'<tr><td>{_esc(r["created_at"])}</td><td><span class="badge">{_esc(r["category"])}</span></td>'
                f'<td>{_esc(r["need"])}</td><td>{_esc(r["source"])}<div class="sub">{_esc(r["area"])}</div></td>'
                f'<td>{_esc(r["budget"])}<div class="sub">🔥 {_esc(r["hot_level"])}</div></td><td>{link_html}</td>'
                f'<td><form method="post" action="/sales/lead-status" class="inline-f"><input type="hidden" name="csrf" value="{_esc(csrf)}"><input type="hidden" name="id" value="{r["id"]}"><select name="status" onchange="this.form.submit()">{opts}</select></form></td>'
                f'<td><form method="post" action="/sales/delete" onsubmit="return confirm(\'Xóa dòng này?\')"><input type="hidden" name="csrf" value="{_esc(csrf)}"><input type="hidden" name="tab" value="leads"><input type="hidden" name="id" value="{r["id"]}"><button class="btn-sm danger">Xóa</button></form></td></tr>'
            )
        body_section = (
            '<div class="tbl-wrap"><table><thead><tr><th>Ngày</th><th>Mặt hàng</th><th>Nhu cầu khách</th><th>Nguồn / Khu vực</th><th>Ngân sách / Độ nóng</th><th>Link</th><th>Trạng thái</th><th></th></tr></thead><tbody>'
            + (''.join(trs) if trs else '<tr><td colspan="8" class="empty">Chưa có khách tiềm năng. Gõ <code>/khach may in 3d</code> trên Telegram!</td></tr>')
            + '</tbody></table></div>'
        )
    elif active_tab == 'pitches':
        trs = []
        for r in rows:
            link_html = f'<a class="link" href="{_esc(r["lead_url"])}" target="_blank" rel="noopener">Link khách ↗</a>' if r['lead_url'] else '—'
            opts = ''.join(
                f'<option value="{st}" {"selected" if r["status"] == st else ""}>{st}</option>'
                for st in ('Chưa gửi', 'Đã gửi', 'Khách phản hồi')
            )
            trs.append(
                f'<tr><td>{_esc(r["created_at"])}</td><td><span class="badge">{_esc(r["category"])}</span><div class="sub">{link_html}</div></td>'
                f'<td><div class="pitch-box" id="pitch-{r["id"]}">{_esc(r["draft_message"])}</div>'
                f'<button type="button" class="btn-sm copy-btn" onclick="copyPitch({r["id"]}, this)">📋 Copy tin nhắn</button></td>'
                f'<td><form method="post" action="/sales/pitch-status" class="inline-f"><input type="hidden" name="csrf" value="{_esc(csrf)}"><input type="hidden" name="id" value="{r["id"]}"><select name="status" onchange="this.form.submit()">{opts}</select></form></td>'
                f'<td><form method="post" action="/sales/delete" onsubmit="return confirm(\'Xóa dòng này?\')"><input type="hidden" name="csrf" value="{_esc(csrf)}"><input type="hidden" name="tab" value="pitches"><input type="hidden" name="id" value="{r["id"]}"><button class="btn-sm danger">Xóa</button></form></td></tr>'
            )
        body_section = (
            '<div class="tbl-wrap"><table><thead><tr><th>Ngày</th><th>Mặt hàng / Khách</th><th>Nội dung chào hàng (Copy 1 chạm)</th><th>Trạng thái</th><th></th></tr></thead><tbody>'
            + (''.join(trs) if trs else '<tr><td colspan="5" class="empty">Chưa có tin chào hàng. Gõ <code>/chaohang &lt;mô tả khách&gt;</code> trên Telegram!</td></tr>')
            + '</tbody></table></div>'
        )
    elif active_tab == 'catalog':
        add_cat = f"""
        <form method="post" action="/sales/catalog-add" class="order-form">
          <input type="hidden" name="csrf" value="{_esc(csrf)}">
          <select name="category">
            <option value="Linh kiện PC">Linh kiện PC</option>
            <option value="Máy in 3D">Máy in 3D</option>
            <option value="Dịch vụ in 3D">Dịch vụ in 3D</option>
            <option value="Laptop cũ">Laptop cũ</option>
            <option value="Khác">Khác</option>
          </select>
          <input name="name" placeholder="Tên mặt hàng *" required>
          <input name="buy_ref_vnd" type="number" min="0" placeholder="Giá nhập tham khảo (VNĐ)" required>
          <input name="sell_ref_vnd" type="number" min="0" placeholder="Giá bán tham khảo (VNĐ)" required>
          <input name="stock" placeholder="Tồn kho (vd: 5 cái)">
          <input name="supplier" placeholder="Nguồn hàng">
          <input name="note" placeholder="Ghi chú">
          <button class="btn" type="submit">➕ Lưu vào kho</button>
        </form>"""
        trs = []
        for r in rows:
            trs.append(
                f'<tr><td>{_esc(r["updated_at"])}</td><td><span class="badge">{_esc(r["category"])}</span></td>'
                f'<td><b>{_esc(r["name"])}</b><div class="sub">{_esc(r["note"])}</div></td>'
                f'<td>{_fmt_vnd(r["buy_ref_vnd"])}</td><td class="price">{_fmt_vnd(r["sell_ref_vnd"])}</td>'
                f'<td style="color:#22c55e;font-weight:700">{_fmt_vnd(r["margin_vnd"])}</td>'
                f'<td>{_esc(r["stock"])}<div class="sub">{_esc(r["supplier"])}</div></td>'
                f'<td><form method="post" action="/sales/delete" onsubmit="return confirm(\'Xóa mặt hàng này?\')"><input type="hidden" name="csrf" value="{_esc(csrf)}"><input type="hidden" name="tab" value="catalog"><input type="hidden" name="id" value="{r["id"]}"><button class="btn-sm danger">Xóa</button></form></td></tr>'
            )
        body_section = add_cat + (
            '<div class="tbl-wrap"><table><thead><tr><th>Cập nhật</th><th>Danh mục</th><th>Mặt hàng</th><th>Giá nhập TK</th><th>Giá bán TK</th><th>Biên lãi</th><th>Tồn kho / Nguồn</th><th></th></tr></thead><tbody>'
            + (''.join(trs) if trs else '<tr><td colspan="8" class="empty">Chưa có mặt hàng nào. Thêm ở thanh trên hoặc gõ <code>/themkho</code> trên Telegram!</td></tr>')
            + '</tbody></table></div>'
        )
    else:
        add_form = f"""
        <form method="post" action="/sales/order-add" class="order-form">
          <input type="hidden" name="csrf" value="{_esc(csrf)}">
          <input name="customer" placeholder="Tên khách *" required>
          <input name="contact" placeholder="SĐT / Zalo / FB">
          <input name="item" placeholder="Mặt hàng *" required>
          <input name="qty" type="number" min="1" value="1" placeholder="SL">
          <input name="sell_price" type="number" min="0" placeholder="Giá bán (VNĐ)" required>
          <input name="cost_price" type="number" min="0" placeholder="Giá vốn (VNĐ)" required>
          <input name="note" placeholder="Ghi chú">
          <button class="btn" type="submit">➕ Thêm đơn</button>
        </form>"""
        trs = []
        for r in rows:
            trs.append(
                f'<tr><td>{_esc(r["created_at"])}</td><td><b>{_esc(r["customer"])}</b><div class="sub">{_esc(r["contact"])}</div></td>'
                f'<td>{_esc(r["item"])}<div class="sub">{_esc(r["note"])}</div></td><td>{r["qty"]}</td>'
                f'<td>{_fmt_vnd(r["sell_price"])}</td><td>{_fmt_vnd(r["cost_price"])}</td>'
                f'<td class="price">{_fmt_vnd(r["profit"])}</td><td>{_esc(r["status"])}</td>'
                f'<td><form method="post" action="/sales/delete" onsubmit="return confirm(\'Xóa đơn này?\')"><input type="hidden" name="csrf" value="{_esc(csrf)}"><input type="hidden" name="tab" value="orders"><input type="hidden" name="id" value="{r["id"]}"><button class="btn-sm danger">Xóa</button></form></td></tr>'
            )
        body_section = add_form + (
            '<div class="tbl-wrap"><table><thead><tr><th>Ngày</th><th>Khách / Liên hệ</th><th>Mặt hàng</th><th>SL</th><th>Giá bán</th><th>Giá vốn</th><th>Lãi</th><th>Trạng thái</th><th></th></tr></thead><tbody>'
            + (''.join(trs) if trs else '<tr><td colspan="9" class="empty">Chưa có đơn hàng nào. Nhập nhanh đơn mới ở thanh phía trên!</td></tr>')
            + '</tbody></table></div>'
        )

    return f"""<!doctype html>
<html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kho Bán Hàng Muse — AgentNet</title>
<style>
  :root{{--bg:#0f172a;--card:#1e293b;--line:#334155;--txt:#f8fafc;--sub:#94a3b8;--accent:#facc15;--ok:#22c55e;--danger:#ef4444;}}
  *{{box-sizing:border-box;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif}}
  body{{margin:0;background:var(--bg);color:var(--txt);padding:16px}}
  .wrap{{max-width:1280px;margin:0 auto}}
  .top{{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px;margin-bottom:16px}}
  .top h1{{margin:0;font-size:22px;color:var(--accent)}}
  .nav-links a{{color:#cbd5e1;text-decoration:none;margin-left:12px;font-size:14px}}
  .kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px;margin-bottom:16px}}
  .kpi{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px}}
  .kpi .lbl{{font-size:12px;color:var(--sub)}}
  .kpi .val{{font-size:20px;font-weight:700;margin-top:4px;color:var(--txt)}}
  .kpi .val.ok{{color:var(--ok)}}
  .bar{{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;margin-bottom:12px}}
  .tabs{{display:flex;flex-wrap:wrap;gap:6px}}
  .tab{{padding:8px 14px;border-radius:8px;background:var(--card);color:var(--txt);text-decoration:none;border:1px solid var(--line);font-size:14px}}
  .tab.active{{background:var(--accent);color:#0f172a;font-weight:700;border-color:var(--accent)}}
  .search{{display:flex;gap:6px;flex-wrap:wrap}}
  input,select{{background:#0b1220;color:var(--txt);border:1px solid var(--line);border-radius:8px;padding:8px 10px;font-size:14px}}
  .btn{{background:var(--accent);color:#0f172a;border:none;border-radius:8px;padding:8px 14px;font-weight:700;cursor:pointer;text-decoration:none;font-size:14px}}
  .btn.sec{{background:var(--card);color:var(--txt);border:1px solid var(--line)}}
  .btn-sm{{background:var(--card);color:var(--txt);border:1px solid var(--line);border-radius:6px;padding:4px 8px;cursor:pointer;font-size:12px}}
  .btn-sm.danger{{color:#fca5a5;border-color:#7f1d1d}}
  .copy-btn{{margin-top:6px;background:#1d4ed8;border-color:#2563eb;color:#fff}}
  .summary-bar,.flash{{background:#172554;border:1px solid #1d4ed8;border-radius:8px;padding:10px 14px;margin-bottom:12px;font-size:14px}}
  .flash{{background:#14532d;border-color:#15803d}}
  .tbl-wrap{{overflow-x:auto;background:var(--card);border:1px solid var(--line);border-radius:10px}}
  table{{width:100%;border-collapse:collapse;font-size:14px}}
  th,td{{padding:10px 12px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}}
  th{{background:#0b1220;color:var(--sub);font-weight:600;white-space:nowrap}}
  .price{{font-weight:700;color:var(--accent);white-space:nowrap}}
  .badge{{display:inline-block;background:#334155;padding:2px 8px;border-radius:999px;font-size:12px}}
  .sub{{font-size:12px;color:var(--sub);margin-top:3px}}
  .link{{color:#60a5fa;text-decoration:none;white-space:nowrap}}
  .pitch-box{{white-space:pre-wrap;background:#0b1220;padding:8px 10px;border-radius:8px;border:1px solid var(--line);max-width:520px}}
  .order-form{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px;background:var(--card);padding:12px;border-radius:10px;border:1px solid var(--line);margin-bottom:12px}}
  .empty{{text-align:center;color:var(--sub);padding:28px}}
</style></head>
<body><div class="wrap">
  <div class="top">
    <h1>🛒 Kho Bán Hàng Muse</h1>
    <div class="nav-links">
      <a href="/admin">⚙️ Admin Sảnh</a>
      <a href="/portal">📋 Portal</a>
      <a href="/sales/export.xlsx">📗 Tải Excel (.xlsx)</a>
      <a href="/sales/export.csv?tab={_esc(active_tab)}">⬇️ Xuất CSV</a>
    </div>
  </div>
  {flash_html}
  <div class="kpis">
    <div class="kpi"><div class="lbl">💰 Tin Bảng Giá</div><div class="val">{stats["prices"]}</div></div>
    <div class="kpi"><div class="lbl">🎯 Khách Tiềm Năng</div><div class="val">{stats["leads"]}</div></div>
    <div class="kpi"><div class="lbl">✉️ Tin Chào Hàng</div><div class="val">{stats["pitches"]}</div></div>
    <div class="kpi"><div class="lbl">📚 Kho Giá Tham Khảo</div><div class="val">{stats["catalog"]}</div></div>
    <div class="kpi"><div class="lbl">📦 Đơn Hàng / Tổng Lãi</div><div class="val ok">{stats["orders"]} / {_fmt_vnd(stats["profit"])}</div></div>
  </div>
  <div class="bar">
    <div class="tabs">
      <a class="{tab_cls('prices')}" href="/sales?tab=prices">💰 Bảng Giá</a>
      <a class="{tab_cls('leads')}" href="/sales?tab=leads">🎯 Khách Tiềm Năng</a>
      <a class="{tab_cls('pitches')}" href="/sales?tab=pitches">✉️ Tin Chào Hàng</a>
      <a class="{tab_cls('catalog')}" href="/sales?tab=catalog">📚 Kho Giá Tham Khảo</a>
      <a class="{tab_cls('orders')}" href="/sales?tab=orders">📦 Đơn Hàng</a>
    </div>
    <form method="get" action="/sales" class="search">
      <input type="hidden" name="tab" value="{_esc(active_tab)}">
      <input name="q" value="{_esc(q_clean)}" placeholder="Lọc theo từ khóa, khu vực...">
      <button class="btn sec" type="submit">🔍 Lọc</button>
    </form>
  </div>
  {body_section}
</div>
<script>
function copyPitch(id, btn){{
  const txt = document.getElementById('pitch-'+id).innerText;
  navigator.clipboard.writeText(txt).then(()=>{{btn.innerText='✅ Đã copy!'; setTimeout(()=>btn.innerText='📋 Copy tin nhắn', 1800);}});
}}
</script>
</body></html>"""


def chotot_search_prices(keyword: str, limit: int = 25) -> dict:
    """Instant public Chợ Tốt listing search -> filter junk -> save top items to sales.sqlite3."""
    import json
    import urllib.parse
    import urllib.request

    init_db()
    kw = (keyword or '').strip()
    qs = urllib.parse.urlencode({'q': kw, 'limit': str(limit), 'st': 's,k'})
    url = f'https://gateway.chotot.com/v1/public/ad-listing?{qs}'
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode('utf-8', errors='replace'))

    ads = data.get('ads') or []
    total = int(data.get('total') or len(ads))
    cleaned = []
    for a in ads:
        price = _to_int(a.get('price', 0))
        if price < 20000:
            continue
        lid = a.get('list_id')
        item_url = f'https://www.chotot.com/{lid}.htm' if lid else ''
        area = ', '.join(x for x in [a.get('area_name'), a.get('region_name')] if x)
        cond = a.get('condition_ad_name') or ('Mới' if a.get('condition_ad') == 2 else 'Đã sử dụng')
        cleaned.append({
            'product': str(a.get('subject') or '').strip(),
            'price_vnd': price,
            'condition': str(cond),
            'seller': str(a.get('account_name') or 'Chợ Tốt'),
            'area': area,
            'url': item_url,
            'note': str(a.get('date') or ''),
        })

    cleaned.sort(key=lambda x: x['price_vnd'])
    top_save = cleaned[:15]
    now_str = time.strftime('%Y-%m-%d %H:%M')
    saved = 0
    with get_db() as c:
        for it in top_save:
            if it['url']:
                ex = c.execute('SELECT id FROM prices WHERE url=?', (it['url'],)).fetchone()
                if ex:
                    c.execute(
                        'UPDATE prices SET created_at=?, keyword=?, price_vnd=?, area=?, note=? WHERE id=?',
                        (now_str, kw, it['price_vnd'], it['area'], it['note'], ex['id']),
                    )
                    continue
            c.execute(
                'INSERT INTO prices(created_at,keyword,product,price_vnd,condition,seller,area,url,task_id,note) VALUES(?,?,?,?,?,?,?,?,?,?)',
                (now_str, kw, it['product'], it['price_vnd'], it['condition'], it['seller'], it['area'], it['url'], 'auto-ct', it['note']),
            )
            saved += 1

    build_xlsx_file()
    prices = [x['price_vnd'] for x in cleaned]
    return {
        'keyword': kw,
        'total_found': total,
        'valid_count': len(cleaned),
        'saved_new': saved,
        'min_price': min(prices) if prices else 0,
        'avg_price': int(sum(prices) / len(prices)) if prices else 0,
        'items': cleaned[:8],
    }


XLSX_PATH = ROOT / 'state' / 'KHO_BAN_HANG_MUSE.xlsx'


def _xml_esc(val: object) -> str:
    s = str(val if val is not None else '')
    # Strip illegal XML control chars
    s = ''.join(ch for ch in s if ord(ch) >= 32 or ch in ('\n', '\r', '\t'))
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


def _col_letter(idx: int) -> str:
    res = ''
    n = idx + 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        res = chr(65 + rem) + res
    return res


def _build_sheet_xml(headers: list[str], rows: list[list]) -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>',
    ]
    all_rows = [headers] + rows
    for r_idx, row in enumerate(all_rows, start=1):
        cells = []
        style = ' s="1"' if r_idx == 1 else ''
        for c_idx, val in enumerate(row):
            ref = f'{_col_letter(c_idx)}{r_idx}'
            if r_idx > 1 and isinstance(val, (int, float)) and not isinstance(val, bool):
                cells.append(f'<c r="{ref}"{style}><v>{val}</v></c>')
            else:
                cells.append(f'<c r="{ref}" t="inlineStr"{style}><is><t>{_xml_esc(val)}</t></is></c>')
        lines.append(f'<row r="{r_idx}">' + ''.join(cells) + '</row>')
    lines.append('</sheetData></worksheet>')
    return ''.join(lines)


def build_xlsx_file() -> Path:
    """Generate/update 4-sheet KHO_BAN_HANG_MUSE.xlsx directly on VPS 1 (pure stdlib)."""
    import zipfile

    init_db()
    sheets = []
    with get_db() as c:
        p_rows = [
            [r['created_at'], r['keyword'], r['product'], r['price_vnd'], r['condition'], r['seller'], r['area'], r['url'], r['task_id'], r['note']]
            for r in c.execute('SELECT * FROM prices ORDER BY CASE WHEN price_vnd > 0 THEN 0 ELSE 1 END, price_vnd ASC, id DESC LIMIT 1000').fetchall()
        ]
        sheets.append(('BANG_GIA', ['Ngày', 'Từ khóa', 'Sản phẩm', 'Giá (VNĐ)', 'Tình trạng', 'Nơi bán', 'Khu vực', 'Link', 'Task ID', 'Ghi chú'], p_rows))

        l_rows = [
            [r['created_at'], r['category'], r['need'], r['source'], r['url'], r['area'], r['budget'], r['hot_level'], r['status'], r['task_id']]
            for r in c.execute('SELECT * FROM leads ORDER BY id DESC LIMIT 1000').fetchall()
        ]
        sheets.append(('KHACH_TIEM_NANG', ['Ngày', 'Mặt hàng', 'Nhu cầu khách', 'Nguồn', 'Link bài', 'Khu vực', 'Ngân sách', 'Mức độ nóng', 'Trạng thái', 'Task ID'], l_rows))

        m_rows = [
            [r['created_at'], r['lead_url'], r['category'], r['draft_message'], r['status'], r['task_id']]
            for r in c.execute('SELECT * FROM pitches ORDER BY id DESC LIMIT 1000').fetchall()
        ]
        sheets.append(('CHAO_HANG', ['Ngày', 'Link khách', 'Mặt hàng', 'Nội dung chào hàng', 'Trạng thái', 'Task ID'], m_rows))

        o_rows = [
            [r['created_at'], r['customer'], r['contact'], r['item'], r['qty'], r['sell_price'], r['cost_price'], r['profit'], r['status'], r['note']]
            for r in c.execute('SELECT * FROM orders ORDER BY id DESC LIMIT 1000').fetchall()
        ]
        sheets.append(('DON_HANG', ['Ngày', 'Khách', 'Liên hệ', 'Mặt hàng', 'SL', 'Giá bán', 'Giá vốn', 'Lãi', 'Trạng thái', 'Ghi chú'], o_rows))

        c_rows = [
            [r['updated_at'], r['category'], r['name'], r['buy_ref_vnd'], r['sell_ref_vnd'], r['margin_vnd'], r['stock'], r['supplier'], r['note']]
            for r in c.execute('SELECT * FROM catalog ORDER BY id DESC LIMIT 1000').fetchall()
        ]
        sheets.append(('KHO_GIA_THAM_KHAO', ['Cập nhật', 'Danh mục', 'Mặt hàng', 'Giá nhập TK', 'Giá bán TK', 'Biên lãi', 'Tồn kho', 'Nguồn hàng', 'Ghi chú'], c_rows))

    content_types = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
        '<Default Extension="xml" ContentType="application/xml"/>',
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>',
    ]
    wb_sheets = []
    wb_rels = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">',
        '<Relationship Id="rIdStyle" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>',
    ]
    for i, (name, _, _) in enumerate(sheets, start=1):
        content_types.append(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>')
        wb_sheets.append(f'<sheet name="{_xml_esc(name)}" sheetId="{i}" r:id="rId{i}"/>')
        wb_rels.append(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>')
    content_types.append('</Types>')
    wb_rels.append('</Relationships>')

    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>'
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets>' + ''.join(wb_sheets) + '</sheets></workbook>'
    )
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
        '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFFFD43B"/><bgColor indexed="64"/></patternFill></fill></fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/></cellXfs>'
        '</styleSheet>'
    )

    tmp = XLSX_PATH.with_suffix('.tmp.xlsx')
    with zipfile.ZipFile(tmp, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr('[Content_Types].xml', ''.join(content_types))
        zf.writestr('_rels/.rels', root_rels)
        zf.writestr('xl/workbook.xml', workbook_xml)
        zf.writestr('xl/_rels/workbook.xml.rels', ''.join(wb_rels))
        zf.writestr('xl/styles.xml', styles_xml)
        for i, (_, headers, rows) in enumerate(sheets, start=1):
            zf.writestr(f'xl/worksheets/sheet{i}.xml', _build_sheet_xml(headers, rows))
    tmp.replace(XLSX_PATH)
    return XLSX_PATH
