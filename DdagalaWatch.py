from __future__ import annotations

import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

# -----------------------------------------------------------------------------
# DdagalaWatch | Drug Expiry & Inventory Management
# Academic prototype. Uses synthetic demonstration records and local SQLite.
# -----------------------------------------------------------------------------
APP_DIR = Path(__file__).resolve().parent
DB_PATH = APP_DIR / "ddagalawatch.db"

st.set_page_config(
    page_title="DdagalaWatch | Medicine Inventory",
    page_icon="💊",
    layout="wide",
    initial_sidebar_state="collapsed",
)

TODAY = date.today()
BRAND = "#078B83"
BRAND_DARK = "#075B57"
INK = "#142F3D"
MUTED = "#637987"
LINE = "#DCE8E8"
PALE = "#F5FAFA"


def db() -> sqlite3.Connection:
    con = sqlite3.connect(DB_PATH, timeout=20, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def has_column(con: sqlite3.Connection, table: str, column: str) -> bool:
    return any(r["name"] == column for r in con.execute(f"PRAGMA table_info({table})"))


def add_column(con: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    if not has_column(con, table, column):
        con.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def init_db() -> None:
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS medicines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            strength TEXT,
            form TEXT,
            unit TEXT NOT NULL DEFAULT 'units',
            reorder_level INTEGER NOT NULL DEFAULT 0,
            category TEXT NOT NULL DEFAULT 'Other',
            description TEXT,
            is_active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS suppliers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            contact TEXT,
            phone TEXT,
            email TEXT,
            status TEXT NOT NULL DEFAULT 'Approved'
        );
        CREATE TABLE IF NOT EXISTS locations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            description TEXT,
            is_active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS batches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            medicine_id INTEGER NOT NULL,
            batch_no TEXT NOT NULL,
            expiry_date TEXT NOT NULL,
            location TEXT NOT NULL,
            supplier_id INTEGER,
            quantity INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'Usable',
            unit_cost REAL NOT NULL DEFAULT 0,
            received_date TEXT,
            FOREIGN KEY(medicine_id) REFERENCES medicines(id),
            FOREIGN KEY(supplier_id) REFERENCES suppliers(id)
        );
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            kind TEXT NOT NULL,
            medicine_id INTEGER NOT NULL,
            batch_id INTEGER,
            quantity INTEGER NOT NULL,
            location TEXT,
            reference TEXT,
            performed_by TEXT,
            notes TEXT,
            from_location TEXT,
            to_location TEXT,
            unit_cost REAL DEFAULT 0,
            FOREIGN KEY(medicine_id) REFERENCES medicines(id),
            FOREIGN KEY(batch_id) REFERENCES batches(id)
        );
        CREATE TABLE IF NOT EXISTS audit (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            username TEXT,
            action TEXT NOT NULL,
            details TEXT
        );
        CREATE TABLE IF NOT EXISTS disposal_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            reason TEXT NOT NULL,
            requested_at TEXT NOT NULL,
            requested_by TEXT,
            status TEXT NOT NULL DEFAULT 'Pending',
            approved_by TEXT,
            approved_at TEXT,
            notes TEXT,
            FOREIGN KEY(batch_id) REFERENCES batches(id)
        );
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        """)
        # Safe migrations for repositories created from earlier prototype versions.
        add_column(con, "medicines", "category", "TEXT NOT NULL DEFAULT 'Other'")
        add_column(con, "medicines", "description", "TEXT")
        add_column(con, "medicines", "is_active", "INTEGER NOT NULL DEFAULT 1")
        add_column(con, "suppliers", "status", "TEXT NOT NULL DEFAULT 'Approved'")
        add_column(con, "batches", "unit_cost", "REAL NOT NULL DEFAULT 0")
        add_column(con, "batches", "received_date", "TEXT")
        add_column(con, "transactions", "from_location", "TEXT")
        add_column(con, "transactions", "to_location", "TEXT")
        add_column(con, "transactions", "unit_cost", "REAL DEFAULT 0")

        if con.execute("SELECT COUNT(*) FROM suppliers").fetchone()[0] == 0:
            con.execute(
                "INSERT INTO suppliers(name,contact,phone,email,status) VALUES(?,?,?,?,?)",
                ("Demonstration Supplier", "Sales Desk", "+256 700 000000", "demo@example.org", "Approved"),
            )
        for loc, desc in [
            ("Main Store", "Central medicine store"),
            ("Main Pharmacy", "Main dispensing pharmacy"),
            ("OPD", "Outpatient department"),
            ("Maternity", "Maternity unit"),
        ]:
            con.execute("INSERT OR IGNORE INTO locations(name,description) VALUES(?,?)", (loc, desc))

        if con.execute("SELECT COUNT(*) FROM medicines").fetchone()[0] == 0:
            samples = [
                ("MED001", "Paracetamol", "500 mg", "Tablet", "tablets", 100, "Analgesics", "Pain and fever relief"),
                ("MED002", "Amoxicillin", "250 mg", "Capsule", "capsules", 50, "Antibiotics", "Antibiotic medicine"),
                ("MED003", "Oral Rehydration Salts", "Standard", "Sachet", "sachets", 40, "Electrolytes", "Oral rehydration salts"),
                ("MED004", "Cetirizine", "10 mg", "Tablet", "tablets", 30, "Antihistamines", "Allergy relief"),
            ]
            con.executemany(
                "INSERT INTO medicines(code,name,strength,form,unit,reorder_level,category,description) VALUES(?,?,?,?,?,?,?,?)",
                samples,
            )

        if con.execute("SELECT COUNT(*) FROM batches").fetchone()[0] == 0:
            meds = {r["code"]: r["id"] for r in con.execute("SELECT id,code FROM medicines")}
            supplier_id = con.execute("SELECT id FROM suppliers ORDER BY id LIMIT 1").fetchone()[0]
            sample_batches = [
                ("MED001", "PCM-A01", "2027-01-31", "Main Store", 120, 550.0),
                ("MED001", "PCM-A02", "2027-09-30", "Main Store", 180, 550.0),
                ("MED002", "AMX-B01", "2026-12-20", "Main Store", 35, 1600.0),
                ("MED003", "ORS-C01", "2028-04-30", "Main Pharmacy", 25, 900.0),
                ("MED004", "CET-D01", "2026-11-30", "Main Store", 18, 700.0),
            ]
            for code, bno, expiry, location, qty, cost in sample_batches:
                if code in meds:
                    con.execute(
                        """INSERT INTO batches(medicine_id,batch_no,expiry_date,location,supplier_id,quantity,status,unit_cost,received_date)
                           VALUES(?,?,?,?,?,?,'Usable',?,?)""",
                        (meds[code], bno, expiry, location, supplier_id, qty, cost, TODAY.isoformat()),
                    )
            con.execute(
                "INSERT INTO audit(created_at,username,action,details) VALUES(?,?,?,?)",
                (datetime.now().isoformat(timespec="seconds"), "System", "Initialise", "Synthetic demonstration records created"),
            )

        defaults = {
            "facility_name": "Ddagala Health Centre",
            "expiry_window_days": "90",
            "default_low_stock": "20",
            "expiry_alerts_enabled": "1",
            "low_stock_alerts_enabled": "1",
            "currency": "UGX",
        }
        for key, value in defaults.items():
            con.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (key, value))
        # Give earlier demo batches illustrative unit costs where none were captured.
        cost_map = {"MED001": 550.0, "MED002": 1600.0, "MED003": 900.0, "MED004": 700.0}
        for code, cost in cost_map.items():
            con.execute(
                "UPDATE batches SET unit_cost=? WHERE unit_cost=0 AND medicine_id=(SELECT id FROM medicines WHERE code=?)",
                (cost, code),
            )
        con.commit()


def audit(action: str, details: str, username: str) -> None:
    with db() as con:
        con.execute(
            "INSERT INTO audit(created_at,username,action,details) VALUES(?,?,?,?)",
            (datetime.now().isoformat(timespec="seconds"), username, action, details),
        )
        con.commit()


def setting(key: str, default: str = "") -> str:
    with db() as con:
        row = con.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return str(row["value"]) if row else default


def save_setting(key: str, value: Any) -> None:
    with db() as con:
        con.execute(
            "INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, str(value)),
        )
        con.commit()


def medicines_df() -> pd.DataFrame:
    with db() as con:
        return pd.read_sql_query("SELECT * FROM medicines ORDER BY name", con)


def suppliers_df() -> pd.DataFrame:
    with db() as con:
        return pd.read_sql_query("SELECT * FROM suppliers ORDER BY name", con)


def locations_list() -> list[str]:
    with db() as con:
        rows = con.execute("SELECT name FROM locations WHERE is_active=1 ORDER BY name").fetchall()
    names = [r["name"] for r in rows]
    if not names:
        return ["Main Store"]
    return names


def inventory_df() -> pd.DataFrame:
    with db() as con:
        frame = pd.read_sql_query("""
            SELECT b.id AS batch_id, m.id AS medicine_id, m.code, m.name, m.strength, m.form,
                   m.unit, m.reorder_level, m.category, b.batch_no, b.expiry_date, b.location,
                   b.supplier_id, b.quantity, b.status, b.unit_cost, b.received_date,
                   COALESCE(s.name,'Not recorded') AS supplier
            FROM batches b JOIN medicines m ON m.id=b.medicine_id
            LEFT JOIN suppliers s ON s.id=b.supplier_id
            ORDER BY b.expiry_date, m.name
        """, con)
    if not frame.empty:
        frame["days_left"] = frame["expiry_date"].apply(days_left)
        frame["expiry_status"] = frame["days_left"].apply(expiry_label)
        frame["expiry_display"] = pd.to_datetime(frame["expiry_date"]).dt.strftime("%d %b %Y")
        frame["stock_value"] = frame["quantity"] * frame["unit_cost"]
    else:
        for col in ["days_left", "expiry_status", "expiry_display", "stock_value"]:
            frame[col] = pd.Series(dtype="object")
    return frame


def days_left(expiry: str) -> int:
    try:
        return (date.fromisoformat(str(expiry)[:10]) - TODAY).days
    except (ValueError, TypeError):
        return 999999


def expiry_label(days: int) -> str:
    if days < 0:
        return "Expired"
    if days <= 30:
        return "Critical"
    if days <= 60:
        return "Action required"
    if days <= 90:
        return "Early warning"
    return "Healthy"


def available_units(inv: pd.DataFrame, medicine_id: int | None = None, location: str | None = None) -> int:
    if inv.empty:
        return 0
    data = inv[(inv["status"] == "Usable") & (inv["days_left"] >= 0)]
    if medicine_id is not None:
        data = data[data["medicine_id"] == medicine_id]
    if location and location != "All locations":
        data = data[data["location"] == location]
    return int(data["quantity"].sum())


def low_stock_df(inv: pd.DataFrame, meds: pd.DataFrame) -> pd.DataFrame:
    if meds.empty:
        return pd.DataFrame(columns=["Code", "Medicine", "Usable units", "Reorder level", "Unit"])
    eligible = inv[(inv["status"] == "Usable") & (inv["days_left"] >= 0)] if not inv.empty else inv
    balances = eligible.groupby("medicine_id", as_index=False)["quantity"].sum() if not eligible.empty else pd.DataFrame(columns=["medicine_id", "quantity"])
    base = meds[meds["is_active"] == 1].merge(balances, left_on="id", right_on="medicine_id", how="left")
    base["quantity"] = base["quantity"].fillna(0).astype(int)
    base = base[base["quantity"] <= base["reorder_level"]].copy()
    base = base[["code", "name", "quantity", "reorder_level", "unit"]]
    base.columns = ["Code", "Medicine", "Usable units", "Reorder level", "Unit"]
    return base


def money(value: float) -> str:
    return f"UGX {value:,.0f}"


def page_title(title: str, subtitle: str, eyebrow: str = "DDAGALAWATCH WORKSPACE") -> None:
    st.markdown(
        f'<div class="page-intro"><div class="eyebrow">{eyebrow}</div>'
        f'<h1>{title}</h1><p>{subtitle}</p></div>',
        unsafe_allow_html=True,
    )


def section_title(title: str, subtitle: str | None = None) -> None:
    st.markdown(f'<div class="section-heading">{title}</div>', unsafe_allow_html=True)
    if subtitle:
        st.markdown(f'<div class="section-subtitle">{subtitle}</div>', unsafe_allow_html=True)


def kpi(label: str, value: str, icon: str, color: str, tint: str, note: str = "") -> None:
    st.markdown(
        f'<div class="metric-card" style="--accent:{color};--tint:{tint}">'
        f'<div class="metric-top"><span class="metric-icon">{icon}</span><span class="metric-label">{label}</span></div>'
        f'<div class="metric-value">{value}</div><div class="metric-note">{note}</div></div>',
        unsafe_allow_html=True,
    )


def card_open(title: str, subtitle: str = "") -> None:
    st.markdown('<div class="panel">', unsafe_allow_html=True)
    section_title(title, subtitle)


def card_close() -> None:
    st.markdown('</div>', unsafe_allow_html=True)


def show_table(frame: pd.DataFrame, empty: str = "No records found.", height: int | None = None) -> None:
    if frame is None or frame.empty:
        st.info(empty)
    else:
        args: dict[str, Any] = {"use_container_width": True, "hide_index": True}
        if height:
            args["height"] = height
        st.dataframe(frame, **args)


def tx_df(kind: str | None = None, limit: int | None = None) -> pd.DataFrame:
    sql = """SELECT t.id,t.created_at,t.kind,m.code,m.name,b.batch_no,t.quantity,t.location,
                     t.from_location,t.to_location,t.reference,t.performed_by,t.notes
              FROM transactions t JOIN medicines m ON m.id=t.medicine_id
              LEFT JOIN batches b ON b.id=t.batch_id"""
    params: list[Any] = []
    if kind:
        sql += " WHERE t.kind=?"
        params.append(kind)
    sql += " ORDER BY t.id DESC"
    if limit:
        sql += " LIMIT ?"
        params.append(limit)
    with db() as con:
        return pd.read_sql_query(sql, con, params=params)


def _more_page_changed() -> None:
    chosen = st.session_state.get("more_pages", "More")
    if chosen != "More":
        st.session_state.page = chosen
        st.session_state.more_pages = "More"


def render_header() -> tuple[str, str]:
    if "page" not in st.session_state:
        st.session_state.page = "Dashboard"
    if "operator" not in st.session_state:
        st.session_state.operator = "Administrator"

    top = st.columns([2.15, 3.1, 0.55, 1.05], vertical_alignment="center")
    with top[0]:
        st.markdown(
            '<div class="brand-lockup"><div class="brand-icon">✚</div><div>'
            '<div class="brand-name">DdagalaWatch</div><div class="brand-sub">Drug Expiry & Inventory Management</div></div></div>',
            unsafe_allow_html=True,
        )
    with top[1]:
        search = st.text_input("Global search", placeholder="⌕  Search medicine, batch or supplier...", label_visibility="collapsed", key="global_search")
    with top[2]:
        st.button("🔔", key="notification_button", help="Open expiry and stock alerts", on_click=lambda: st.session_state.update(page="Expiry & Alerts"), use_container_width=True)
    with top[3]:
        operator = st.selectbox("Demo operator", ["Administrator", "Storekeeper", "Pharmacist"], key="operator", label_visibility="collapsed")

    nav_items = [
        ("Dashboard", "⌂  Dashboard"), ("Medicines", "▣  Medicines"),
        ("Receive Stock", "↓  Receive"), ("Issue Stock", "↑  Issue"),
        ("Transfer Stock", "⇄  Transfer"), ("Expiry & Alerts", "♧  Expiry & Alerts"),
        ("Reports", "▥  Reports"),
    ]
    nav_cols = st.columns([1.0, 0.95, 0.92, 0.85, 0.95, 1.23, 0.83, 0.75], vertical_alignment="center")
    for i, (page, label) in enumerate(nav_items):
        with nav_cols[i]:
            st.button(label, key=f"nav_{page.lower().replace(' ','_').replace('&','and')}",
                      type="primary" if st.session_state.page == page else "secondary",
                      use_container_width=True,
                      on_click=lambda p=page: st.session_state.update(page=p))
    with nav_cols[-1]:
        more_items = ["More", "Batch Inventory", "Suppliers", "Disposal", "Transactions", "System Settings", "Audit Trail"]
        st.selectbox("More pages", more_items, key="more_pages", label_visibility="collapsed", on_change=_more_page_changed)

    st.markdown('<div class="header-divider"></div>', unsafe_allow_html=True)
    return str(search or ""), str(operator)


# A compact, light teal visual system matching the approved reference screens.
st.markdown(r"""
<style>
:root{--teal:#078B83;--teal-dark:#075B57;--teal-soft:#E8F7F5;--ink:#142F3D;--muted:#637987;--line:#DCE8E8;--canvas:#F7FAFA;--white:#FFFFFF;--red:#D92D32;--amber:#C78310;--blue:#2878C8;--purple:#7856C9;}
html,body,.stApp,[data-testid="stAppViewContainer"]{background:var(--canvas)!important;color:var(--ink)!important;font-family:Inter,"Segoe UI",Arial,sans-serif!important;}
[data-testid="stHeader"]{background:rgba(247,250,250,.97)!important;}
.block-container{max-width:1600px!important;padding-top:1.05rem!important;padding-bottom:2.2rem!important;padding-left:2.1rem!important;padding-right:2.1rem!important;}
[data-testid="stSidebar"]{display:none!important;}
.brand-lockup{display:flex;align-items:center;gap:12px;min-height:53px;}
.brand-icon{width:43px;height:43px;border-radius:13px;background:linear-gradient(145deg,#0AA69D,#06665F);color:white;display:flex;align-items:center;justify-content:center;font-size:24px;font-weight:800;box-shadow:0 4px 10px rgba(7,139,131,.16);}
.brand-name{font-weight:800;font-size:21px;letter-spacing:-.6px;color:#102D3C;line-height:1.1;}
.brand-sub{font-size:11px;color:#71838D;margin-top:3px;}
.header-divider{height:1px;background:#DDE8E8;margin:10px 0 22px;}
.page-intro{background:linear-gradient(100deg,#F0FAF9 0%,#FFFFFF 65%,#E8F7F5 100%);border:1px solid #D5EAE8;border-left:4px solid var(--teal);border-radius:15px;padding:21px 26px;margin:0 0 20px;}
.page-intro .eyebrow{font-size:10px;font-weight:800;letter-spacing:1.6px;color:#078B83;text-transform:uppercase;margin-bottom:6px;}
.page-intro h1{font-size:27px!important;line-height:1.2;margin:0!important;color:#132F3D!important;font-weight:780!important;letter-spacing:-.7px!important;}
.page-intro p{font-size:13px;color:#607581;margin:6px 0 0!important;}
.section-heading{font-size:17px;font-weight:760;color:#183846;margin:0 0 4px;letter-spacing:-.25px;}
.section-subtitle{font-size:11px;color:#70838C;margin:0 0 13px;}
.metric-card{height:112px;background:#fff;border:1px solid var(--line);border-radius:15px;padding:15px 16px 12px;box-shadow:0 3px 12px rgba(18,52,65,.035);position:relative;overflow:hidden;}
.metric-card:before{content:"";position:absolute;top:0;left:0;width:100%;height:3px;background:var(--accent);}
.metric-top{display:flex;align-items:center;gap:9px;}
.metric-icon{height:34px;width:34px;border-radius:11px;background:var(--tint);color:var(--accent);display:flex;align-items:center;justify-content:center;font-size:19px;font-weight:800;}
.metric-label{font-size:11px;font-weight:650;color:#5D717C;}
.metric-value{font-size:27px;font-weight:820;color:#132F3D;line-height:1;margin:10px 0 0 43px;letter-spacing:-.8px;}
.metric-note{font-size:10px;color:#82919A;margin:4px 0 0 43px;}
.panel{background:#fff;border:1px solid var(--line);border-radius:15px;padding:16px 17px 14px;box-shadow:0 3px 12px rgba(18,52,65,.035);margin-bottom:14px;}
.panel .section-heading{font-size:16px;}
.hero-actions{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:12px;}
.badge{display:inline-block;border-radius:100px;padding:4px 9px;font-size:10px;font-weight:750;white-space:nowrap;}
.status-critical{background:#FDE8E8;color:#B42318;}.status-warning{background:#FFF3D9;color:#955B00;}.status-good{background:#E4F6EB;color:#167044;}.status-info{background:#E8F2FF;color:#245B9E;}
.notice{border-radius:11px;padding:12px 15px;font-size:12px;font-weight:650;margin:0 0 14px;}
.notice-danger{background:#FDECEC;border:1px solid #F7CACA;color:#A51F24;}.notice-warn{background:#FFF6E6;border:1px solid #F2D9AA;color:#80520A;}.notice-info{background:#EAF5FF;border:1px solid #CEE3F7;color:#245B9E;}
.quick-action{background:#F1FAF9;border:1px solid #D8EFED;border-radius:12px;padding:12px;text-align:center;min-height:86px;}
.quick-action .symbol{font-size:23px;color:var(--teal);font-weight:800;}.quick-action .label{font-size:11px;font-weight:700;color:#24434F;margin-top:5px;}
[data-testid="stWidgetLabel"],[data-testid="stWidgetLabel"] *,[data-testid="stForm"] label,[data-testid="stForm"] label *,label{color:#294450!important;-webkit-text-fill-color:#294450!important;opacity:1!important;font-weight:650!important;}
[data-baseweb="input"],[data-baseweb="textarea"],[data-baseweb="select"]>div{background:#fff!important;border:1px solid #C9DADB!important;border-radius:9px!important;box-shadow:none!important;}
[data-baseweb="input"] input,[data-baseweb="textarea"] textarea,[data-baseweb="select"] *,[role="combobox"]{color:#183846!important;-webkit-text-fill-color:#183846!important;opacity:1!important;background-color:transparent!important;}
input::placeholder,textarea::placeholder{color:#82929A!important;-webkit-text-fill-color:#82929A!important;opacity:1!important;}
[data-baseweb="popover"],[data-baseweb="menu"],[role="listbox"],[role="option"]{background:#fff!important;color:#183846!important;}
div.stButton>button,div.stFormSubmitButton>button,div[data-testid="stDownloadButton"]>button{background:#078B83!important;color:#fff!important;-webkit-text-fill-color:#fff!important;border:1px solid #078B83!important;border-radius:9px!important;font-weight:720!important;min-height:38px!important;padding:0 13px!important;}
div.stButton>button:hover,div.stFormSubmitButton>button:hover{background:#066C66!important;border-color:#066C66!important;}
div.stButton>button[kind="secondary"]{background:#fff!important;color:#23424E!important;-webkit-text-fill-color:#23424E!important;border:1px solid #D8E5E5!important;}
div.stButton>button[kind="secondary"] *{color:#23424E!important;-webkit-text-fill-color:#23424E!important;}
div.stButton>button:focus,div.stFormSubmitButton>button:focus{box-shadow:0 0 0 3px rgba(7,139,131,.15)!important;}
[data-testid="stDataFrame"],[data-testid="stTable"]{border:1px solid #E0EAEA!important;border-radius:10px!important;overflow:hidden!important;background:#fff!important;}
[data-testid="stDataFrame"] *{color:#233F4A;}
[data-testid="stPlotlyChart"],[data-testid="stVegaLiteChart"],[data-testid="stArrowVegaLiteChart"]{background:#fff!important;border:1px solid #E2ECEC!important;border-radius:12px!important;padding:7px!important;}
[data-testid="stAlert"]{border-radius:10px!important;}
[data-testid="stAlert"] *{opacity:1!important;}
button[data-baseweb="tab"]{color:#607783!important;font-weight:700!important;}
button[data-baseweb="tab"][aria-selected="true"]{color:#078B83!important;}
div[data-baseweb="tab-highlight"]{background:#078B83!important;}
hr{border-color:#E0EAEA!important;}
@media(max-width:1050px){.block-container{padding-left:1rem!important;padding-right:1rem!important;} .brand-name{font-size:18px;} .page-intro{padding:17px;}}
</style>
""", unsafe_allow_html=True)


# -----------------------------------------------------------------------------
# Initialise application and render shared header/navigation.
# -----------------------------------------------------------------------------
init_db()
search_text, username = render_header()
page = st.session_state.page
inv = inventory_df()
meds = medicines_df()
sups = suppliers_df()
locations = locations_list()

# Global search is available from every page.
if search_text.strip():
    term = search_text.strip().lower()
    matches = inv[inv.apply(lambda r: term in str(r["name"]).lower() or term in str(r["code"]).lower() or term in str(r["batch_no"]).lower() or term in str(r["supplier"]).lower(), axis=1)] if not inv.empty else inv
    st.markdown(f'<div class="panel"><div class="section-heading">Search results for “{search_text.strip()}”</div>', unsafe_allow_html=True)
    if matches.empty:
        st.info("No matching medicine, batch or supplier was found.")
    else:
        out = matches[["code", "name", "batch_no", "location", "quantity", "expiry_display", "supplier"]].copy()
        out.columns = ["Code", "Medicine", "Batch", "Location", "Units", "Expiry date", "Supplier"]
        show_table(out)
    st.markdown('</div>', unsafe_allow_html=True)
    st.stop()

# Shared calculated values.
total_units = int(inv["quantity"].sum()) if not inv.empty else 0
expired = inv[inv["days_left"] < 0].copy() if not inv.empty else inv
near90 = inv[inv["days_left"].between(0, 90)].copy() if not inv.empty else inv
low = low_stock_df(inv, meds)
restricted = inv[inv["status"].isin(["Quarantined", "Recalled"])].copy() if not inv.empty else inv
usable = inv[(inv["status"] == "Usable") & (inv["days_left"] >= 0)].copy() if not inv.empty else inv
usable_value = float(usable["stock_value"].sum()) if not usable.empty else 0.0
risk_value = float(inv.loc[inv["days_left"] <= 90, "stock_value"].sum()) if not inv.empty else 0.0

# -------------------------------- DASHBOARD ----------------------------------
if page == "Dashboard":
    page_title("Welcome back, Administrator", "Monitor medicine batches, track stock movements and identify expiry risks from one dashboard.", "LOCAL INVENTORY WORKSPACE")
    action_cols = st.columns([1, 1, 1, 1, 2.2], gap="small")
    with action_cols[0]:
        if st.button("＋  Add medicine", use_container_width=True, key="dash_add_med"):
            st.session_state.page = "Medicines"; st.rerun()
    with action_cols[1]:
        if st.button("↓  Receive stock", use_container_width=True, key="dash_receive"):
            st.session_state.page = "Receive Stock"; st.rerun()
    with action_cols[2]:
        if st.button("↑  Issue stock", use_container_width=True, key="dash_issue"):
            st.session_state.page = "Issue Stock"; st.rerun()
    with action_cols[3]:
        if st.button("▥  View reports", use_container_width=True, key="dash_reports"):
            st.session_state.page = "Reports"; st.rerun()
    if len(expired):
        st.markdown(f'<div class="notice notice-danger">⚠ {len(expired)} expired batch(es) still have stock recorded. Keep them out of dispensing and review the disposal queue.</div>', unsafe_allow_html=True)
    kcols = st.columns(5, gap="small")
    metrics = [
        ("Batches tracked", f"{len(inv):,}", "▦", "#078B83", "#E4F7F4", f"{total_units:,} total units"),
        ("Expired batches", f"{len(expired):,}", "!", "#D92D32", "#FDECEC", f"{int(expired.quantity.sum()) if not expired.empty else 0:,} units on record"),
        ("Expiring within 90 days", f"{len(near90):,}", "◷", "#C78310", "#FFF4DE", f"{int(near90.quantity.sum()) if not near90.empty else 0:,} units"),
        ("Low-stock medicines", f"{len(low):,}", "▤", "#2878C8", "#EAF3FF", "At or below reorder level"),
        ("Usable stock value", money(usable_value), "◈", "#7856C9", "#F1ECFF", "Illustrative value · UGX"),
    ]
    for col, item in zip(kcols, metrics):
        with col: kpi(*item)

    left, right = st.columns([1.45, 1], gap="medium")
    with left:
        with st.container(border=True):
            section_title("Inventory overview", "Latest batch-level stock records across registered locations.")
            if not inv.empty:
                view = inv[["name", "batch_no", "location", "quantity", "reorder_level", "expiry_display", "expiry_status"]].head(6).copy()
                view.columns = ["Medicine", "Batch", "Location", "Stock", "Reorder level", "Expiry date", "Status"]
                show_table(view, height=280)
            else:
                st.info("No stock has been recorded. Use Receive Stock to add the first batch.")
            if st.button("Open full inventory →", key="dash_inventory_link"):
                st.session_state.page = "Batch Inventory"; st.rerun()
    with right:
        with st.container(border=True):
            section_title("Expiry timeline", "Units expiring by month over the next 12 months.")
            if not inv.empty:
                valid = inv[inv["days_left"] >= 0].copy()
                if not valid.empty:
                    valid["month"] = pd.to_datetime(valid["expiry_date"]).dt.to_period("M").astype(str)
                    trend = valid.groupby("month", as_index=False)["quantity"].sum().sort_values("month").tail(12)
                    trend.columns = ["Expiry month", "Units"]
                    st.bar_chart(trend.set_index("Expiry month"), height=260, color="#078B83")
                else:
                    st.info("No future expiry dates are recorded.")
            else:
                st.info("Expiry trends appear after batches are received.")

    c1, c2, c3 = st.columns([1, 1.25, 1], gap="medium")
    with c1:
        with st.container(border=True):
            section_title("Low-stock medicines", "Usable stock at or below its reorder level.")
            show_table(low, "No low-stock medicines currently meet their configured threshold.", height=185)
            if st.button("Review stock levels →", key="dash_low_link"):
                st.session_state.page = "Expiry & Alerts"; st.rerun()
    with c2:
        with st.container(border=True):
            section_title("Expiry alerts", "Batches that need review.")
            alert_rows = inv[inv["days_left"] <= int(setting("expiry_window_days", "90"))].sort_values("days_left") if not inv.empty else inv
            if not alert_rows.empty:
                alert_view = alert_rows[["name", "batch_no", "days_left", "quantity"]].head(5).copy()
                alert_view.columns = ["Medicine", "Batch", "Days left", "Units"]
                show_table(alert_view, height=185)
            else:
                st.success("No batches currently fall within the expiry warning window.")
            if st.button("View expiry alerts →", key="dash_alert_link"):
                st.session_state.page = "Expiry & Alerts"; st.rerun()
    with c3:
        with st.container(border=True):
            section_title("Registered suppliers", f"{len(sups)} supplier record(s) in the directory.")
            if not sups.empty:
                st.markdown(f"**{len(sups)}** suppliers registered")
                st.caption("Latest supplier: " + str(sups.iloc[-1]["name"]))
            else:
                st.info("No suppliers registered yet.")
            if st.button("Manage suppliers →", key="dash_supplier_link"):
                st.session_state.page = "Suppliers"; st.rerun()
    st.markdown('<div class="notice notice-info">ⓘ Prototype notice&nbsp;&nbsp; Use synthetic demonstration records only. Confirm facility rules, expiry-date interpretation, permissions and approval procedures before operational use.</div>', unsafe_allow_html=True)

# -------------------------------- MEDICINES ---------------------------------
elif page == "Medicines":
    page_title("Medicine catalogue", "Register medicines, maintain catalogue details and review their batches.", "MASTER DATA")
    tab_list, tab_add, tab_detail = st.tabs(["Medicine list", "Add medicine", "Medicine details"])
    with tab_list:
        c1, c2, c3 = st.columns([1.5, 1, 1])
        query = c1.text_input("Search catalogue", placeholder="Medicine name or code")
        category = c2.selectbox("Category", ["All categories"] + sorted(meds["category"].dropna().unique().tolist()) if not meds.empty else ["All categories"])
        active_filter = c3.selectbox("Status", ["Active", "Inactive", "All"])
        view = meds.copy()
        if query.strip():
            q = query.lower().strip(); view = view[view.apply(lambda r: q in r["name"].lower() or q in r["code"].lower(), axis=1)]
        if category != "All categories": view = view[view["category"] == category]
        if active_filter == "Active": view = view[view["is_active"] == 1]
        elif active_filter == "Inactive": view = view[view["is_active"] == 0]
        table = view[["code", "name", "category", "form", "strength", "reorder_level", "is_active"]].copy()
        table["is_active"] = table["is_active"].map({1: "Active", 0: "Inactive"})
        table.columns = ["Code", "Medicine", "Category", "Dosage form", "Strength", "Reorder level", "Status"]
        show_table(table, "No medicines match these filters.")
    with tab_add:
        with st.form("add_medicine_form", clear_on_submit=True):
            a, b, c = st.columns(3)
            code = a.text_input("Medicine code *", placeholder="e.g. MED005")
            name = b.text_input("Medicine name *", placeholder="e.g. Ibuprofen")
            category_new = c.selectbox("Category", ["Analgesics", "Antibiotics", "Antihistamines", "Antimalarials", "Electrolytes", "Antiseptics", "Other"])
            d, e, f = st.columns(3)
            strength = d.text_input("Strength", placeholder="e.g. 200 mg")
            form = e.selectbox("Dosage form", ["Tablet", "Capsule", "Sachet", "Syrup", "Injection", "Cream", "Drops", "Other"])
            unit = f.text_input("Stock unit *", value="units")
            reorder = st.number_input("Reorder level", min_value=0, value=20, step=1)
            description = st.text_area("Description", placeholder="Optional medicine notes", height=70)
            if st.form_submit_button("Save medicine", type="primary"):
                if not code.strip() or not name.strip() or not unit.strip():
                    st.error("Medicine code, name and stock unit are required.")
                else:
                    try:
                        with db() as con:
                            con.execute("INSERT INTO medicines(code,name,strength,form,unit,reorder_level,category,description) VALUES(?,?,?,?,?,?,?,?)",
                                        (code.strip().upper(), name.strip(), strength.strip(), form, unit.strip(), int(reorder), category_new, description.strip()))
                            con.commit()
                        audit("Medicine registered", f"{code.strip().upper()} – {name.strip()}", username)
                        st.success("Medicine registered."); st.rerun()
                    except sqlite3.IntegrityError:
                        st.error("That medicine code already exists.")
    with tab_detail:
        if meds.empty:
            st.info("Register a medicine first.")
        else:
            choices = {f"{r.code} — {r.name}": int(r.id) for r in meds.itertuples()}
            selected_label = st.selectbox("Select a medicine", list(choices))
            med_id = choices[selected_label]
            med = meds[meds["id"] == med_id].iloc[0]
            batches = inv[inv["medicine_id"] == med_id] if not inv.empty else inv
            x, y = st.columns([1.3, 1])
            with x:
                with st.container(border=True):
                    section_title(str(med["name"]), f"{med['code']} · {med['category']}")
                    st.write(f"**Strength:** {med['strength'] or 'Not specified'}")
                    st.write(f"**Dosage form:** {med['form'] or 'Not specified'}")
                    st.write(f"**Stock unit:** {med['unit']}")
                    st.write(f"**Reorder level:** {int(med['reorder_level'])} {med['unit']}")
                    st.write(f"**Description:** {med['description'] or '—'}")
            with y:
                with st.container(border=True):
                    section_title("Stock position")
                    st.metric("Total units", f"{int(batches['quantity'].sum()) if not batches.empty else 0:,}")
                    st.metric("Usable units", f"{available_units(inv, med_id):,}")
                    st.metric("Recorded batches", f"{len(batches)}")
            dtab1, dtab2 = st.tabs(["Batches", "Movement history"])
            with dtab1:
                show_table(batches[["batch_no", "location", "quantity", "expiry_display", "expiry_status", "status"]].rename(columns={"batch_no":"Batch", "location":"Location", "quantity":"Units", "expiry_display":"Expiry date", "expiry_status":"Expiry alert", "status":"Batch status"}), "No batches are recorded for this medicine.")
            with dtab2:
                history = tx_df()
                if not history.empty:
                    history = history[history["code"] == med["code"]]
                    show_table(history[["created_at", "kind", "batch_no", "quantity", "location", "reference", "performed_by"]], "No movements recorded for this medicine.")
                else: st.info("No movements recorded yet.")
            with st.expander("Edit catalogue details / change active status"):
                with st.form("edit_medicine_form"):
                    nm = st.text_input("Medicine name", str(med["name"]))
                    cat = st.selectbox("Category", ["Analgesics", "Antibiotics", "Antihistamines", "Antimalarials", "Electrolytes", "Antiseptics", "Other"], index=["Analgesics", "Antibiotics", "Antihistamines", "Antimalarials", "Electrolytes", "Antiseptics", "Other"].index(med["category"]) if med["category"] in ["Analgesics", "Antibiotics", "Antihistamines", "Antimalarials", "Electrolytes", "Antiseptics", "Other"] else 6)
                    rl = st.number_input("Reorder level", min_value=0, value=int(med["reorder_level"]))
                    active = st.checkbox("Medicine is active", value=bool(med["is_active"]))
                    if st.form_submit_button("Save changes", type="primary"):
                        with db() as con:
                            con.execute("UPDATE medicines SET name=?,category=?,reorder_level=?,is_active=? WHERE id=?", (nm.strip(), cat, int(rl), 1 if active else 0, med_id)); con.commit()
                        audit("Medicine updated", f"{med['code']} updated", username); st.success("Medicine details updated."); st.rerun()

# ------------------------------- BATCH INVENTORY -----------------------------
elif page == "Batch Inventory":
    page_title("Batch inventory", "Inspect medicine stock by batch, expiry date, location and usability status.", "INVENTORY CONTROL")
    if not inv.empty:
        a, b, c = st.columns([1, 1, 1.5])
        status_filter = a.selectbox("Batch status", ["All statuses", "Usable", "Quarantined", "Recalled"])
        loc_filter = b.selectbox("Location", ["All locations"] + locations)
        term = c.text_input("Search batches", placeholder="Medicine name, code or batch number")
        filtered = inv.copy()
        if status_filter != "All statuses": filtered = filtered[filtered["status"] == status_filter]
        if loc_filter != "All locations": filtered = filtered[filtered["location"] == loc_filter]
        if term.strip():
            q = term.lower().strip()
            filtered = filtered[filtered.apply(lambda r: q in str(r["name"]).lower() or q in str(r["code"]).lower() or q in str(r["batch_no"]).lower(), axis=1)]
        view = filtered[["code", "name", "batch_no", "location", "quantity", "expiry_display", "days_left", "status", "supplier"]].copy()
        view.columns = ["Code", "Medicine", "Batch", "Location", "Units", "Expiry date", "Days left", "Batch status", "Supplier"]
        show_table(view, "No batches match the selected filters.")
        st.caption(f"Showing {len(filtered)} of {len(inv)} batch record(s).")
        with st.expander("Change batch status / quarantine", expanded=False):
            batch_options = {f"{r.batch_no} · {r.name} · {r.location}": int(r.batch_id) for r in inv.itertuples()}
            chosen = st.selectbox("Select batch", list(batch_options))
            new_status = st.selectbox("New status", ["Usable", "Quarantined", "Recalled"])
            reason = st.text_input("Reason for status change")
            if st.button("Update batch status", type="primary"):
                with db() as con:
                    con.execute("UPDATE batches SET status=? WHERE id=?", (new_status, batch_options[chosen])); con.commit()
                audit("Batch status changed", f"{chosen}: {new_status}. {reason}", username)
                st.success("Batch status updated."); st.rerun()
    else:
        st.info("No batch records yet. Use Receive Stock to record incoming medicine.")

# -------------------------------- SUPPLIERS ---------------------------------
elif page == "Suppliers":
    page_title("Suppliers", "Manage supplier contacts used when receiving medicine stock.", "MASTER DATA")
    add_col, list_col = st.columns([.9, 1.3], gap="large")
    with add_col:
        with st.container(border=True):
            section_title("Add supplier", "Record a supplier for stock receipts.")
            with st.form("supplier_form", clear_on_submit=True):
                name = st.text_input("Supplier name *")
                contact = st.text_input("Contact person")
                phone = st.text_input("Telephone", placeholder="+256 ...")
                email = st.text_input("Email")
                if st.form_submit_button("Save supplier", type="primary"):
                    if not name.strip(): st.error("Supplier name is required.")
                    else:
                        with db() as con:
                            con.execute("INSERT INTO suppliers(name,contact,phone,email,status) VALUES(?,?,?,?,?)", (name.strip(), contact.strip(), phone.strip(), email.strip(), "Approved")); con.commit()
                        audit("Supplier registered", name.strip(), username); st.success("Supplier saved."); st.rerun()
    with list_col:
        with st.container(border=True):
            section_title("Supplier directory", f"{len(sups)} supplier record(s).")
            if not sups.empty:
                show_table(sups[["name", "contact", "phone", "email", "status"]].rename(columns={"name":"Supplier", "contact":"Contact person", "phone":"Telephone", "email":"Email", "status":"Status"}), height=420)
            else: st.info("No suppliers registered.")

# ------------------------------- RECEIVE STOCK ------------------------------
elif page == "Receive Stock":
    page_title("Receive stock", "Record incoming medicine deliveries and update batch-level quantities.", "STOCK MOVEMENT")
    if meds.empty or sups.empty:
        st.warning("Register at least one medicine and one supplier before recording a receipt.")
    else:
        form_col, side_col = st.columns([1.45, .8], gap="large")
        with form_col:
            with st.container(border=True):
                section_title("New stock receipt", "Use the batch number and expiry date printed on the medicine pack.")
                with st.form("receipt_form", clear_on_submit=True):
                    medmap = {f"{r.code} — {r.name}": int(r.id) for r in meds[meds["is_active"] == 1].itertuples()}
                    supplier_map = {r.name: int(r.id) for r in sups.itertuples()}
                    a, b = st.columns(2)
                    med_label = a.selectbox("Medicine *", list(medmap))
                    batch_no = b.text_input("Batch number *", placeholder="e.g. AMX-2026-04")
                    c, d = st.columns(2)
                    quantity = c.number_input("Quantity received *", min_value=1, value=100, step=1)
                    expiry = d.date_input("Expiry date *", min_value=TODAY)
                    e, f = st.columns(2)
                    supplier_name = e.selectbox("Supplier *", list(supplier_map))
                    location = f.selectbox("Storage location *", locations)
                    g, h = st.columns(2)
                    unit_cost = g.number_input("Unit cost (UGX)", min_value=0.0, value=0.0, step=100.0)
                    reference = h.text_input("Delivery note / reference")
                    received_date = st.date_input("Received date", value=TODAY)
                    if st.form_submit_button("Save receipt", type="primary"):
                        if not batch_no.strip(): st.error("Batch number is required.")
                        elif expiry < received_date: st.error("Expiry date cannot be earlier than the received date.")
                        else:
                            mid = medmap[med_label]; sid = supplier_map[supplier_name]
                            with db() as con:
                                existing = con.execute("SELECT * FROM batches WHERE medicine_id=? AND batch_no=? AND location=?", (mid, batch_no.strip(), location)).fetchone()
                                if existing and existing["expiry_date"] != expiry.isoformat():
                                    st.error("This batch number already exists at this location with a different expiry date. Check the batch label.")
                                else:
                                    if existing:
                                        bid = int(existing["id"])
                                        con.execute("UPDATE batches SET quantity=quantity+?,supplier_id=?,unit_cost=?,received_date=? WHERE id=?", (int(quantity), sid, float(unit_cost or existing["unit_cost"]), received_date.isoformat(), bid))
                                    else:
                                        cur = con.execute("INSERT INTO batches(medicine_id,batch_no,expiry_date,location,supplier_id,quantity,status,unit_cost,received_date) VALUES(?,?,?,?,?,?,'Usable',?,?)", (mid, batch_no.strip(), expiry.isoformat(), location, sid, int(quantity), float(unit_cost), received_date.isoformat()))
                                        bid = int(cur.lastrowid)
                                    con.execute("INSERT INTO transactions(created_at,kind,medicine_id,batch_id,quantity,location,reference,performed_by,notes,unit_cost) VALUES(?,?,?,?,?,?,?,?,?,?)", (datetime.now().isoformat(timespec="seconds"), "RECEIPT", mid, bid, int(quantity), location, reference.strip(), username, "Stock received", float(unit_cost)))
                                    con.commit()
                                    audit("Stock received", f"{batch_no.strip()}: +{quantity} units at {location}", username)
                                    st.success("Stock receipt saved."); st.rerun()
        with side_col:
            with st.container(border=True):
                section_title("Receipt guidance")
                st.markdown("- Check the medicine name and strength.\n- Copy the batch number exactly.\n- Enter the printed expiry date.\n- Confirm quantity and storage location.")
                st.info("The receipt adds stock to the selected batch or creates a new batch record.")
            with st.container(border=True):
                section_title("Recent receipts")
                recent = tx_df("RECEIPT", 6)
                show_table(recent[["created_at", "name", "batch_no", "quantity", "location"]].rename(columns={"created_at":"Date", "name":"Medicine", "batch_no":"Batch", "quantity":"Units", "location":"Location"}) if not recent.empty else recent, "No receipts have been recorded.")

# -------------------------------- ISSUE STOCK -------------------------------
elif page == "Issue Stock":
    page_title("Issue stock", "Record medicine issues using FEFO: First Expiry, First Out.", "STOCK MOVEMENT")
    if meds.empty:
        st.info("Register medicines and receive stock before issuing.")
    else:
        left, right = st.columns([1.2, .8], gap="large")
        with left:
            with st.container(border=True):
                section_title("Issue details", "The system proposes eligible batches in earliest-expiry order.")
                medmap = {f"{r.code} — {r.name}": int(r.id) for r in meds[meds["is_active"] == 1].itertuples()}
                selected = st.selectbox("Medicine *", list(medmap), key="issue_medicine")
                med_id = medmap[selected]
                a, b = st.columns(2)
                qty = a.number_input("Quantity to issue *", min_value=1, value=10, step=1, key="issue_qty")
                destination = b.selectbox("Issued to / department *", locations, key="issue_to")
                c, d = st.columns(2)
                source_loc = c.selectbox("Source location", ["All locations"] + locations, key="issue_location")
                reference = d.text_input("Requisition / reference", key="issue_ref")
                notes = st.text_input("Purpose / notes", placeholder="e.g. Outpatient dispensing", key="issue_notes")
                if st.button("Preview FEFO allocation", type="primary", key="preview_fefo"):
                    with db() as con:
                        sql = """SELECT id,batch_no,expiry_date,location,quantity FROM batches
                                 WHERE medicine_id=? AND status='Usable' AND expiry_date>=? AND quantity>0"""
                        args: list[Any] = [med_id, TODAY.isoformat()]
                        if source_loc != "All locations": sql += " AND location=?"; args.append(source_loc)
                        sql += " ORDER BY expiry_date ASC,id ASC"
                        rows = con.execute(sql, args).fetchall()
                    remaining = int(qty); allocations = []
                    for row in rows:
                        take = min(remaining, int(row["quantity"]))
                        if take:
                            allocations.append({"batch_id":int(row["id"]), "batch_no":row["batch_no"], "expiry_date":row["expiry_date"], "location":row["location"], "quantity":take})
                            remaining -= take
                        if remaining == 0: break
                    st.session_state.issue_preview = allocations if remaining == 0 else []
                    st.session_state.issue_preview_meta = {"medicine_id":med_id,"qty":int(qty),"destination":destination,"source_location":source_loc}
                    st.session_state.issue_short = remaining
                preview = st.session_state.get("issue_preview", [])
                meta = st.session_state.get("issue_preview_meta", {})
                if st.session_state.get("issue_short", 0):
                    st.error(f"Insufficient eligible stock. The request is short by {st.session_state.issue_short} unit(s). No stock has been changed.")
                elif preview and meta.get("medicine_id") == med_id and meta.get("qty") == int(qty) and meta.get("destination") == destination and meta.get("source_location") == source_loc:
                    st.success("Review the proposed batch allocation before posting the issue.")
                    pv = pd.DataFrame(preview).rename(columns={"batch_no":"Batch", "expiry_date":"Expiry date", "location":"Location", "quantity":"Units to issue"})
                    show_table(pv[["Batch", "Expiry date", "Location", "Units to issue"]])
                    if st.button("Confirm and post issue", key="confirm_issue", type="primary"):
                        success = True
                        with db() as con:
                            con.execute("BEGIN IMMEDIATE")
                            for item in preview:
                                current = con.execute("SELECT quantity,status,expiry_date FROM batches WHERE id=?", (item["batch_id"],)).fetchone()
                                if not current or current["status"] != "Usable" or current["expiry_date"] < TODAY.isoformat() or int(current["quantity"]) < item["quantity"]:
                                    success = False; break
                            if success:
                                for item in preview:
                                    con.execute("UPDATE batches SET quantity=quantity-? WHERE id=?", (item["quantity"], item["batch_id"]))
                                    con.execute("INSERT INTO transactions(created_at,kind,medicine_id,batch_id,quantity,location,reference,performed_by,notes,from_location,to_location) VALUES(?,?,?,?,?,?,?,?,?,?,?)", (datetime.now().isoformat(timespec="seconds"), "ISSUE", med_id, item["batch_id"], -item["quantity"], item["location"], reference, username, notes or "FEFO issue", item["location"], destination))
                                con.commit()
                        if not success:
                            st.error("Stock changed after preview. Prepare a fresh allocation.")
                        else:
                            audit("Stock issued", f"{selected}: {qty} unit(s) issued using FEFO to {destination}", username)
                            st.session_state.issue_preview = []; st.session_state.issue_short = 0
                            st.success("Issue posted successfully."); st.rerun()
                elif not preview:
                    st.caption("Preview the FEFO allocation to see which batches will be used.")
        with right:
            with st.container(border=True):
                section_title("FEFO control")
                st.markdown("The system selects the earliest-expiring eligible batches first. Expired, quarantined, recalled and empty batches are excluded.")
                st.info("Always confirm that the requested medicine and destination are correct before posting an issue.")
            with st.container(border=True):
                section_title("Recent issues")
                recent = tx_df("ISSUE", 5)
                show_table(recent[["created_at", "name", "batch_no", "quantity", "to_location"]].rename(columns={"created_at":"Date", "name":"Medicine", "batch_no":"Batch", "quantity":"Units", "to_location":"Issued to"}) if not recent.empty else recent, "No issues recorded yet.")

# ------------------------------- TRANSFER STOCK -----------------------------
elif page == "Transfer Stock":
    page_title("Transfer stock", "Move eligible medicine batches between registered storage locations.", "STOCK MOVEMENT")
    with st.container(border=True):
        section_title("New stock transfer", "A transfer reduces the source batch and adds the same batch to the destination.")
        if inv.empty or meds.empty:
            st.info("Receive stock before recording a transfer.")
        else:
            medmap = {f"{r.code} — {r.name}": int(r.id) for r in meds[meds["is_active"] == 1].itertuples()}
            selected = st.selectbox("Medicine *", list(medmap), key="transfer_med")
            mid = medmap[selected]
            candidates = inv[(inv["medicine_id"] == mid) & (inv["status"] == "Usable") & (inv["days_left"] >= 0) & (inv["quantity"] > 0)]
            if candidates.empty:
                st.warning("There are no eligible batches available to transfer for this medicine.")
            else:
                bmap = {f"{r.batch_no} · {r.location} · {int(r.quantity)} units · expires {r.expiry_display}": int(r.batch_id) for r in candidates.itertuples()}
                with st.form("transfer_form"):
                    batch_label = st.selectbox("Batch *", list(bmap))
                    batch_id = bmap[batch_label]
                    batch = candidates[candidates["batch_id"] == batch_id].iloc[0]
                    a, b, c = st.columns(3)
                    qty = a.number_input("Quantity to transfer *", min_value=1, max_value=int(batch["quantity"]), value=min(10, int(batch["quantity"])))
                    from_loc = b.text_input("From location", str(batch["location"]), disabled=True)
                    to_loc = c.selectbox("To location *", [x for x in locations if x != batch["location"]])
                    reason = st.text_input("Reason / reference", placeholder="e.g. Replenishment of OPD")
                    if st.form_submit_button("Record transfer", type="primary"):
                        with db() as con:
                            current = con.execute("SELECT quantity,status,expiry_date FROM batches WHERE id=?", (batch_id,)).fetchone()
                            if not current or current["status"] != "Usable" or current["expiry_date"] < TODAY.isoformat() or current["quantity"] < int(qty):
                                st.error("The selected batch no longer has enough eligible stock. Refresh and try again.")
                            else:
                                con.execute("UPDATE batches SET quantity=quantity-? WHERE id=?", (int(qty), batch_id))
                                existing = con.execute("SELECT id FROM batches WHERE medicine_id=? AND batch_no=? AND location=? AND expiry_date=? AND status='Usable'", (mid, batch["batch_no"], to_loc, batch["expiry_date"])).fetchone()
                                if existing:
                                    con.execute("UPDATE batches SET quantity=quantity+? WHERE id=?", (int(qty), existing["id"]))
                                    dest_batch_id = int(existing["id"])
                                else:
                                    cur = con.execute("INSERT INTO batches(medicine_id,batch_no,expiry_date,location,supplier_id,quantity,status,unit_cost,received_date) VALUES(?,?,?,?,?,?, 'Usable',?,?)", (mid, batch["batch_no"], batch["expiry_date"], to_loc, batch["supplier_id"], int(qty), float(batch["unit_cost"]), batch["received_date"]))
                                    dest_batch_id = int(cur.lastrowid)
                                con.execute("INSERT INTO transactions(created_at,kind,medicine_id,batch_id,quantity,location,reference,performed_by,notes,from_location,to_location,unit_cost) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", (datetime.now().isoformat(timespec="seconds"), "TRANSFER", mid, dest_batch_id, int(qty), to_loc, reason, username, "Stock transfer", str(batch["location"]), to_loc, float(batch["unit_cost"])))
                                con.commit()
                                audit("Stock transferred", f"{batch['batch_no']}: {qty} units from {batch['location']} to {to_loc}", username)
                                st.success("Transfer recorded successfully."); st.rerun()
    with st.container(border=True):
        section_title("Recent transfers")
        trans = tx_df("TRANSFER", 10)
        show_table(trans[["created_at", "name", "batch_no", "quantity", "from_location", "to_location", "reference"]].rename(columns={"created_at":"Date", "name":"Medicine", "batch_no":"Batch", "quantity":"Units", "from_location":"From", "to_location":"To", "reference":"Reason"}) if not trans.empty else trans, "No transfers recorded yet.")

# ------------------------------ EXPIRY & ALERTS -----------------------------
elif page == "Expiry & Alerts":
    page_title("Expiry & stock alerts", "Prioritise expired batches, upcoming expiries and medicines below reorder level.", "INVENTORY CONTROL")
    expiry_days = int(setting("expiry_window_days", "90"))
    c1, c2, c3, c4 = st.columns(4, gap="small")
    c1.metric("Expired batches", f"{len(expired)}", f"{int(expired.quantity.sum()) if not expired.empty else 0} units")
    c2.metric("Critical · 0–30 days", f"{len(inv[inv.days_left.between(0,30)]) if not inv.empty else 0}")
    c3.metric(f"Near expiry · 31–{expiry_days} days", f"{len(inv[inv.days_left.between(31,expiry_days)]) if not inv.empty else 0}")
    c4.metric("Low-stock medicines", f"{len(low)}")
    tab_all, tab_expired, tab_near, tab_low, tab_restricted = st.tabs(["All alerts", "Expired", "Near expiry", "Low stock", "Restricted"])
    with tab_all:
        flagged = inv[(inv["days_left"] <= expiry_days) | inv["status"].isin(["Quarantined", "Recalled"])] if not inv.empty else inv
        view = flagged[["name", "batch_no", "expiry_display", "days_left", "quantity", "location", "expiry_status", "status"]].copy() if not flagged.empty else flagged
        if not view.empty: view.columns = ["Medicine", "Batch", "Expiry date", "Days left", "Units", "Location", "Expiry alert", "Batch status"]
        show_table(view, "No active expiry or restricted-stock alerts.")
    with tab_expired:
        view = expired[["name", "batch_no", "expiry_display", "days_left", "quantity", "location"]].copy() if not expired.empty else expired
        if not view.empty: view.columns = ["Medicine", "Batch", "Expiry date", "Days past expiry", "Units", "Location"]
        show_table(view, "No expired batches.")
    with tab_near:
        view = near90[near90["days_left"] <= expiry_days][["name", "batch_no", "expiry_display", "days_left", "quantity", "location", "expiry_status"]].copy() if not near90.empty else near90
        if not view.empty: view.columns = ["Medicine", "Batch", "Expiry date", "Days left", "Units", "Location", "Alert level"]
        show_table(view, "No upcoming expiry alerts in the configured window.")
    with tab_low:
        show_table(low, "No medicines are currently at or below their reorder levels.")
    with tab_restricted:
        view = restricted[["name", "batch_no", "expiry_display", "quantity", "location", "status"]].copy() if not restricted.empty else restricted
        if not view.empty: view.columns = ["Medicine", "Batch", "Expiry date", "Units", "Location", "Status"]
        show_table(view, "No quarantined or recalled batches.")
    st.caption("Expired, quarantined and recalled stock is excluded from FEFO issue allocation.")

# -------------------------------- DISPOSAL ----------------------------------
elif page == "Disposal":
    page_title("Disposal", "Request, review and record the disposal of expired or damaged medicine stock.", "STOCK CONTROL")
    batches = inv.copy()
    if batches.empty:
        st.info("No batches are available for disposal recording.")
    else:
        a, b = st.columns([1, 1.2], gap="large")
        with a:
            with st.container(border=True):
                section_title("New disposal request", "Record the batch and reason; approval is recorded separately in this prototype.")
                options = {f"{r.batch_no} · {r.name} · {r.location} · {int(r.quantity)} units": int(r.batch_id) for r in batches[batches["quantity"] > 0].itertuples()}
                if options:
                    with st.form("disposal_form", clear_on_submit=True):
                        batch_label = st.selectbox("Batch *", list(options))
                        batch_id = options[batch_label]
                        qty = st.number_input("Quantity to dispose *", min_value=1, max_value=int(batches.loc[batches.batch_id == batch_id, "quantity"].iloc[0]), value=1)
                        reason = st.selectbox("Reason *", ["Expired", "Damaged", "Recalled", "Contaminated", "Other"])
                        notes = st.text_area("Notes / supporting reference", height=70)
                        if st.form_submit_button("Submit disposal request", type="primary"):
                            with db() as con:
                                con.execute("INSERT INTO disposal_requests(batch_id,quantity,reason,requested_at,requested_by,status,notes) VALUES(?,?,?,?,?,'Pending',?)", (batch_id, int(qty), reason, datetime.now().isoformat(timespec="seconds"), username, notes.strip())); con.commit()
                            audit("Disposal requested", f"Batch ID {batch_id}; {qty} units; {reason}", username)
                            st.success("Disposal request submitted for review."); st.rerun()
                else: st.info("There is no remaining stock to dispose.")
        with b:
            with st.container(border=True):
                section_title("Disposal approval queue")
                with db() as con:
                    req = pd.read_sql_query("""SELECT d.id,d.requested_at,m.name,b.batch_no,b.location,d.quantity,d.reason,d.requested_by,d.status
                                           FROM disposal_requests d JOIN batches b ON b.id=d.batch_id JOIN medicines m ON m.id=b.medicine_id ORDER BY d.id DESC""", con)
                show_table(req, "No disposal requests have been recorded.", height=300)
                pending = req[req["status"] == "Pending"] if not req.empty else req
                if not pending.empty:
                    selected_req = st.selectbox("Select pending request", pending["id"].tolist(), format_func=lambda x: f"Request #{x} · {pending[pending.id==x].iloc[0]['name']} · {pending[pending.id==x].iloc[0]['quantity']} units")
                    if st.button("Approve & record disposal", type="primary"):
                        with db() as con:
                            con.execute("BEGIN IMMEDIATE")
                            drow = con.execute("SELECT * FROM disposal_requests WHERE id=? AND status='Pending'", (selected_req,)).fetchone()
                            if not drow:
                                st.error("This request is no longer pending.")
                            else:
                                batch = con.execute("SELECT * FROM batches WHERE id=?", (drow["batch_id"],)).fetchone()
                                if not batch or int(batch["quantity"]) < int(drow["quantity"]):
                                    st.error("The batch no longer has enough quantity. Review the request.")
                                else:
                                    con.execute("UPDATE batches SET quantity=quantity-? WHERE id=?", (int(drow["quantity"]), drow["batch_id"]))
                                    con.execute("UPDATE disposal_requests SET status='Approved',approved_by=?,approved_at=? WHERE id=?", (username, datetime.now().isoformat(timespec="seconds"), selected_req))
                                    con.execute("INSERT INTO transactions(created_at,kind,medicine_id,batch_id,quantity,location,reference,performed_by,notes,unit_cost) VALUES(?,?,?,?,?,?,?,?,?,?)", (datetime.now().isoformat(timespec="seconds"), "DISPOSAL", batch["medicine_id"], batch["id"], -int(drow["quantity"]), batch["location"], f"Request #{selected_req}", username, str(drow["reason"]), float(batch["unit_cost"])))
                                    con.commit()
                                    audit("Disposal approved", f"Request #{selected_req}; {drow['quantity']} units; {drow['reason']}", username)
                                    st.success("Disposal approved and stock quantity reduced."); st.rerun()

# -------------------------------- TRANSACTIONS -------------------------------
elif page == "Transactions":
    page_title("Transactions", "Review recorded receipts, issues, transfers and disposals.", "STOCK MOVEMENT HISTORY")
    tx = tx_df()
    if not tx.empty:
        a, b = st.columns([1, 2])
        kinds = ["All types"] + sorted(tx["kind"].dropna().unique().tolist())
        kind_filter = a.selectbox("Movement type", kinds)
        query = b.text_input("Search transactions", placeholder="Medicine, batch, reference or operator")
        filtered = tx.copy()
        if kind_filter != "All types": filtered = filtered[filtered["kind"] == kind_filter]
        if query.strip():
            q = query.lower(); filtered = filtered[filtered.apply(lambda r: q in " ".join(str(x) for x in r.values).lower(), axis=1)]
        view = filtered.copy(); view.columns = ["ID", "Date/time", "Type", "Code", "Medicine", "Batch", "Units (+ receipt / - issue)", "Location", "From", "To", "Reference", "Operator", "Notes"]
        show_table(view)
        st.download_button("Download transactions CSV", filtered.to_csv(index=False).encode("utf-8"), "DdagalaWatchTransactions.csv", "text/csv")
    else: st.info("No stock movements have been recorded yet.")

# -------------------------------- REPORTS -----------------------------------
elif page == "Reports":
    page_title("Reports", "Generate stock, expiry, supplier and movement reports for review and export.", "REPORTING & ANALYTICS")
    t1, t2, t3, t4 = st.tabs(["Stock summary", "Expiry report", "Stock movements", "Stock value"])
    with t1:
        section_title("Stock by medicine and location")
        if not inv.empty:
            report = inv.groupby(["code", "name", "location", "unit"], as_index=False)["quantity"].sum()
            report.columns = ["Code", "Medicine", "Location", "Unit", "Total units"]
            show_table(report)
            st.download_button("Export stock summary CSV", report.to_csv(index=False).encode("utf-8"), "DdagalaWatchStockSummary.csv", "text/csv")
        else: st.info("No stock data to report.")
    with t2:
        section_title("Batch expiry report")
        report = inv[["code", "name", "batch_no", "expiry_display", "days_left", "quantity", "location", "status", "expiry_status"]].copy() if not inv.empty else inv
        if not report.empty: report.columns = ["Code", "Medicine", "Batch", "Expiry date", "Days left", "Units", "Location", "Batch status", "Expiry alert"]
        show_table(report, "No batch records available.")
        if not report.empty: st.download_button("Export expiry report CSV", report.to_csv(index=False).encode("utf-8"), "DdagalaWatchExpiryReport.csv", "text/csv")
    with t3:
        section_title("Stock movements")
        tx = tx_df()
        show_table(tx, "No stock movements recorded.")
        if not tx.empty: st.download_button("Export movement report CSV", tx.to_csv(index=False).encode("utf-8"), "DdagalaWatchMovements.csv", "text/csv")
    with t4:
        section_title("Recorded stock value", "Calculated from the unit costs recorded on stock batches.")
        if not inv.empty:
            val = inv.groupby(["code", "name", "location"], as_index=False).apply(lambda g: pd.Series({"Units": int(g.quantity.sum()), "Recorded value (UGX)": float(g.stock_value.sum())}), include_groups=False).reset_index(drop=True)
            show_table(val)
            st.metric("Total usable stock value", money(usable_value))
            st.metric("Value recorded in batches expiring within 90 days", money(risk_value))
            st.download_button("Export stock value CSV", val.to_csv(index=False).encode("utf-8"), "DdagalaWatchStockValue.csv", "text/csv")
        else: st.info("No stock records available.")

# -------------------------------- ADMINISTRATION ----------------------------
elif page == "System Settings":
    page_title("System settings", "Manage facility settings, stock thresholds, locations and data safeguards.", "ADMINISTRATION")
    tab_general, tab_locations, tab_data = st.tabs(["General settings", "Locations", "Data & backup"])
    with tab_general:
        with st.form("settings_form"):
            facility = st.text_input("Facility name", setting("facility_name", "Ddagala Health Centre"))
            a, b = st.columns(2)
            low_default = a.number_input("Default low-stock threshold", min_value=0, value=int(setting("default_low_stock", "20")))
            expiry_default = b.number_input("Expiry warning window (days)", min_value=1, max_value=365, value=int(setting("expiry_window_days", "90")))
            expiry_enabled = st.checkbox("Enable expiry alerts", value=setting("expiry_alerts_enabled", "1") == "1")
            low_enabled = st.checkbox("Enable low-stock alerts", value=setting("low_stock_alerts_enabled", "1") == "1")
            if st.form_submit_button("Save settings", type="primary"):
                save_setting("facility_name", facility.strip()); save_setting("default_low_stock", low_default); save_setting("expiry_window_days", expiry_default)
                save_setting("expiry_alerts_enabled", 1 if expiry_enabled else 0); save_setting("low_stock_alerts_enabled", 1 if low_enabled else 0)
                audit("Settings updated", "Facility and alert settings changed", username); st.success("Settings saved.")
        st.info("The operator selector is for demonstration only. This prototype does not enforce secure sign-in or role-based permissions.")
    with tab_locations:
        with st.form("location_form", clear_on_submit=True):
            new_loc = st.text_input("New storage location")
            description = st.text_input("Description")
            if st.form_submit_button("Add location", type="primary"):
                if new_loc.strip():
                    try:
                        with db() as con: con.execute("INSERT INTO locations(name,description) VALUES(?,?)", (new_loc.strip(), description.strip())); con.commit()
                        audit("Location added", new_loc.strip(), username); st.success("Location added."); st.rerun()
                    except sqlite3.IntegrityError: st.error("That location already exists.")
                else: st.error("Enter a location name.")
        with db() as con: loc_df = pd.read_sql_query("SELECT name,description,is_active FROM locations ORDER BY name", con)
        if not loc_df.empty:
            loc_df["is_active"] = loc_df["is_active"].map({1:"Active",0:"Inactive"})
            show_table(loc_df.rename(columns={"name":"Location", "description":"Description", "is_active":"Status"}))
    with tab_data:
        st.markdown("**Download a local SQLite copy**")
        if DB_PATH.exists():
            st.download_button("Download database backup", DB_PATH.read_bytes(), "DdagalaWatchBackup.db", "application/octet-stream")
        st.warning("Streamlit Community Cloud's local filesystem is not a durable production database. Use a managed database and backups before operational deployment.")
        st.caption("Only synthetic academic demonstration records should be used in this prototype.")

# -------------------------------- AUDIT TRAIL -------------------------------
elif page == "Audit Trail":
    page_title("Audit trail", "Review key actions captured by this academic prototype.", "SYSTEM ACTIVITY")
    with db() as con: log = pd.read_sql_query("SELECT id,created_at,username,action,details FROM audit ORDER BY id DESC", con)
    show_table(log, "No audit events recorded yet.")
    st.warning("The operator name is a demo field, not secure authentication. A production version needs authenticated accounts, server-enforced roles and protected audit storage.")

# -------------------------------- FOOTER ------------------------------------
st.markdown(
    '<div class="footer-note">DdagalaWatch · Academic prototype · Synthetic demonstration data only · '
    'Confirm facility rules, approval procedures and expiry-date interpretation before operational use.</div>',
    unsafe_allow_html=True,
)
