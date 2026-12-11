import streamlit as st
import sqlite3
import pandas as pd
from datetime import date, datetime
from pathlib import Path

APP_DIR = Path(__file__).parent
DB_PATH = APP_DIR / "ddagalawatch.db"

st.set_page_config(page_title="DdagalaWatch", page_icon="💊", layout="wide")

def db():
    con = sqlite3.connect(DB_PATH, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS medicines(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            strength TEXT,
            form TEXT,
            unit TEXT NOT NULL,
            reorder_level INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS suppliers(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            contact TEXT,
            phone TEXT,
            email TEXT
        );
        CREATE TABLE IF NOT EXISTS batches(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            medicine_id INTEGER NOT NULL,
            batch_no TEXT NOT NULL,
            expiry_date TEXT NOT NULL,
            location TEXT NOT NULL,
            supplier_id INTEGER,
            quantity INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'Usable',
            FOREIGN KEY(medicine_id) REFERENCES medicines(id)
        );
        CREATE TABLE IF NOT EXISTS transactions(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            kind TEXT NOT NULL,
            medicine_id INTEGER NOT NULL,
            batch_id INTEGER,
            quantity INTEGER NOT NULL,
            location TEXT,
            reference TEXT,
            performed_by TEXT,
            notes TEXT
        );
        CREATE TABLE IF NOT EXISTS audit(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            username TEXT,
            action TEXT NOT NULL,
            details TEXT
        );
        """)
        count = con.execute("SELECT COUNT(*) FROM medicines").fetchone()[0]
        if count == 0:
            con.execute("INSERT INTO suppliers(name,contact,phone,email) VALUES(?,?,?,?)",
                        ("National Medical Stores", "Sales Desk", "+256 414 000000", "info@nms.go.ug"))
            sid = con.execute("SELECT id FROM suppliers LIMIT 1").fetchone()[0]
            samples = [
                ("MED001","Paracetamol","500 mg","Tablet","tablets",100),
                ("MED002","Amoxicillin","250 mg","Capsule","capsules",50),
                ("MED003","ORS","Standard","Sachet","sachets",40),
                ("MED004","Cetirizine","10 mg","Tablet","tablets",30),
            ]
            for row in samples:
                con.execute("INSERT INTO medicines(code,name,strength,form,unit,reorder_level) VALUES(?,?,?,?,?,?)", row)
            mids = {r["code"]: r["id"] for r in con.execute("SELECT id,code FROM medicines")}
            batches = [
                (mids["MED001"],"PCM-A01","2027-01-31","Main Store",sid,120,"Usable"),
                (mids["MED001"],"PCM-A02","2027-09-30","Main Store",sid,180,"Usable"),
                (mids["MED002"],"AMX-B01","2026-12-20","Main Store",sid,35,"Usable"),
                (mids["MED003"],"ORS-C01","2028-04-30","Dispensary",sid,25,"Usable"),
                (mids["MED004"],"CET-D01","2026-11-30","Main Store",sid,18,"Usable"),
            ]
            con.executemany("""INSERT INTO batches(medicine_id,batch_no,expiry_date,location,supplier_id,quantity,status)
                               VALUES(?,?,?,?,?,?,?)""", batches)
            con.execute("""INSERT INTO audit(created_at,username,action,details)
                           VALUES(?,?,?,?)""",
                        (datetime.now().isoformat(timespec="seconds"),"System","Initialise","Demo records created"))
        con.commit()

def audit(action, details, username="Administrator"):
    with db() as con:
        con.execute("INSERT INTO audit(created_at,username,action,details) VALUES(?,?,?,?)",
                    (datetime.now().isoformat(timespec="seconds"), username, action, details))
        con.commit()

def medicines_df():
    return pd.read_sql_query("SELECT * FROM medicines ORDER BY name", db())

def inventory_df():
    return pd.read_sql_query("""
        SELECT b.id AS batch_id, m.code, m.name, m.strength, m.form, m.unit,
               b.batch_no, b.expiry_date, b.location, b.quantity, b.status,
               COALESCE(s.name,'Not recorded') AS supplier
        FROM batches b JOIN medicines m ON m.id=b.medicine_id
        LEFT JOIN suppliers s ON s.id=b.supplier_id
        ORDER BY b.expiry_date
    """, db())

def days_left(expiry):
    return (date.fromisoformat(expiry) - date.today()).days

def expiry_label(d):
    if d < 0: return "Expired"
    if d <= 30: return "Critical (0–30 days)"
    if d <= 60: return "Action required (31–60 days)"
    if d <= 90: return "Early warning (61–90 days)"
    return "Good"

init_db()

# Visual system: calm, modern health-tech interface with clear status colours.
st.markdown(r"""
<style>
:root {
    --ink: #183A37;
    --brand: #28766E;
    --brand-dark: #1B5B55;
    --brand-soft: #EAF4F1;
    --gold: #C69A62;
    --page: #F4F7F5;
    --surface: #FFFFFF;
    --line: #E1E9E5;
    --muted: #6A7E78;
    --red: #C85D59;
    --amber: #C78B36;
    --green: #39846D;
}

html, body, .stApp, [data-testid="stAppViewContainer"] {
    background: var(--page) !important;
    color: var(--ink) !important;
    font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif !important;
}
[data-testid="stHeader"] { background: rgba(244,247,245,.94) !important; }
[data-testid="stToolbar"] { right: 1rem; }
.block-container {
    max-width: 1460px !important;
    padding-top: 2rem !important;
    padding-bottom: 3rem !important;
    padding-left: 2.4rem !important;
    padding-right: 2.4rem !important;
}

/* Main type */
h1, h2, h3, h4, p, label { color: var(--ink); }
h1, h2, h3, h4 { letter-spacing: -0.025em; }
h1 { font-size: 2.2rem !important; font-weight: 760 !important; }
h2 { font-size: 1.55rem !important; font-weight: 730 !important; }
h3 { font-size: 1.18rem !important; font-weight: 700 !important; }
p { line-height: 1.55; }
[data-testid="stCaptionContainer"] p { color: var(--muted) !important; }

/* Sidebar brand and navigation */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #173F3B 0%, #123431 100%) !important;
    border-right: 1px solid rgba(255,255,255,.08) !important;
}
[data-testid="stSidebar"] * { color: #F5FAF8; }
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p { color: #B9D0C9 !important; }
.brand-lockup { display:flex; align-items:center; gap:12px; padding: 9px 4px 20px; }
.brand-symbol { width:42px; height:42px; border-radius:14px; display:flex; align-items:center; justify-content:center; background:#DDEFE9; color:#1B5B55; font-weight:850; font-size:17px; letter-spacing:-1px; }
.brand-name { color:#FFFFFF; font-size:19px; font-weight:780; letter-spacing:-.4px; }
.brand-tagline { color:#B9D0C9; font-size:11px; margin-top:2px; }
.sidebar-kicker { color:#A8C9BF; font-size:10px; letter-spacing:1.6px; font-weight:800; margin: 14px 0 8px; }
[data-testid="stSidebar"] [data-testid="stRadio"] > label { display:none; }
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] { gap:5px; }
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] label {
    border-radius:10px !important;
    padding:8px 11px !important;
    border:1px solid transparent !important;
    background:transparent !important;
    transition: all .15s ease;
}
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] label:hover {
    background:rgba(255,255,255,.09) !important;
    border-color:rgba(255,255,255,.08) !important;
}
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] label[data-checked="true"] {
    background:rgba(220,241,233,.16) !important;
    border-color:rgba(220,241,233,.2) !important;
}
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] label p { color:#F5FAF8 !important; font-weight:650 !important; }
[data-testid="stSidebar"] input {
    background:#F7FBF9 !important;
    color:#183A37 !important;
    -webkit-text-fill-color:#183A37 !important;
    border-radius:8px !important;
}
[data-testid="stSidebar"] [data-testid="stAlert"] { background:rgba(255,255,255,.08) !important; border:1px solid rgba(255,255,255,.14) !important; }
.sidebar-foot { border-top:1px solid rgba(255,255,255,.14); margin-top:20px; padding-top:14px; color:#B9D0C9; font-size:11px; line-height:1.7; }

/* Page header */
.page-heading {
    background: linear-gradient(115deg, #FFFFFF 0%, #F0F7F4 100%);
    border:1px solid var(--line);
    border-left:5px solid var(--brand);
    border-radius:16px;
    padding:22px 26px 20px;
    margin: 0 0 24px 0;
    box-shadow:0 5px 18px rgba(24,58,55,.035);
}
.page-eyebrow { color:var(--brand); font-size:10px; font-weight:850; letter-spacing:1.8px; text-transform:uppercase; margin-bottom:7px; }
.page-title { color:var(--ink); font-weight:790; font-size:29px; line-height:1.18; letter-spacing:-1px; margin:0; }
.page-description { color:var(--muted); font-size:14px; margin:7px 0 0 0; }
.section-intro { color:var(--muted); font-size:13px; margin-top:-5px; margin-bottom:14px; }

/* KPI cards */
.kpi-card {
    background:#FFFFFF;
    border:1px solid var(--line);
    border-radius:15px;
    padding:17px 18px 16px;
    min-height:122px;
    box-shadow:0 5px 16px rgba(24,58,55,.045);
    position:relative;
    overflow:hidden;
}
.kpi-card:after { content:""; position:absolute; top:0; left:0; width:100%; height:4px; background:var(--kpi-color, var(--brand)); }
.kpi-label { color:var(--muted); font-size:12px; font-weight:650; margin-bottom:11px; }
.kpi-value { color:var(--ink); font-size:31px; line-height:1; font-weight:820; letter-spacing:-1px; }
.kpi-note { color:#82918C; font-size:11px; margin-top:9px; }

/* Widgets: keep every input readable in the light interface */
[data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] *,
[data-testid="stWidgetLabel"] p, [data-testid="stForm"] label,
[data-testid="stForm"] [data-testid="stWidgetLabel"] *,
.stTextInput label, .stTextArea label, .stNumberInput label,
.stDateInput label, .stSelectbox label, .stMultiSelect label,
.stRadio label, .stCheckbox label, .stSlider label {
    color:#29413D !important;
    -webkit-text-fill-color:#29413D !important;
    opacity:1 !important;
    font-weight:650 !important;
}
[data-testid="stTextInput"] input, [data-testid="stNumberInput"] input,
[data-testid="stDateInput"] input, [data-testid="stTextArea"] textarea,
[data-baseweb="input"] input, [data-baseweb="textarea"] textarea {
    background:#FFFFFF !important;
    color:#213B37 !important;
    -webkit-text-fill-color:#213B37 !important;
    caret-color:#213B37 !important;
    border:1px solid #C8D7D1 !important;
    border-radius:9px !important;
    min-height:42px;
}
[data-testid="stTextInput"] input::placeholder, [data-testid="stTextArea"] textarea::placeholder { color:#82918C !important; opacity:1 !important; }
[data-testid="stTextInput"] input:focus, [data-testid="stNumberInput"] input:focus,
[data-testid="stDateInput"] input:focus, [data-testid="stTextArea"] textarea:focus {
    border-color:var(--brand) !important;
    box-shadow:0 0 0 2px rgba(40,118,110,.12) !important;
}
[data-testid="stSelectbox"] [data-baseweb="select"] > div,
[data-testid="stMultiSelect"] [data-baseweb="select"] > div {
    background:#FFFFFF !important; color:#213B37 !important;
    border:1px solid #C8D7D1 !important; border-radius:9px !important; min-height:42px;
}
[data-testid="stSelectbox"] [role="combobox"], [data-testid="stSelectbox"] [role="combobox"] *,
[data-testid="stMultiSelect"] [role="combobox"], [data-testid="stMultiSelect"] [role="combobox"] * {
    color:#213B37 !important; -webkit-text-fill-color:#213B37 !important;
}
[data-baseweb="popover"], [data-baseweb="menu"], [role="listbox"], [role="option"] { background:#FFFFFF !important; color:#213B37 !important; }
[role="option"]:hover { background:#EAF4F1 !important; }

/* Buttons */
div.stButton > button, div.stFormSubmitButton > button, div[data-testid="stDownloadButton"] > button {
    background:var(--brand) !important;
    color:#FFFFFF !important;
    -webkit-text-fill-color:#FFFFFF !important;
    border:1px solid var(--brand) !important;
    border-radius:9px !important;
    font-weight:720 !important;
    min-height:41px !important;
    padding:0 17px !important;
    transition:all .15s ease;
}
div.stButton > button:hover, div.stFormSubmitButton > button:hover,
div[data-testid="stDownloadButton"] > button:hover { background:var(--brand-dark) !important; border-color:var(--brand-dark) !important; }
div.stButton > button:focus, div.stFormSubmitButton > button:focus { box-shadow:0 0 0 3px rgba(40,118,110,.18) !important; }

/* Containers, forms, tabs, tables and alerts */
[data-testid="stVerticalBlockBorderWrapper"] > div,
[data-testid="stForm"], [data-testid="stExpander"] {
    border-color:var(--line) !important;
    border-radius:13px !important;
}
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary * {
    color:var(--ink) !important; -webkit-text-fill-color:var(--ink) !important; font-weight:720 !important;
}
button[data-baseweb="tab"] { color:#536B65 !important; font-weight:680 !important; }
button[data-baseweb="tab"][aria-selected="true"] { color:var(--brand) !important; }
div[data-baseweb="tab-highlight"] { background:var(--brand) !important; }
[data-testid="stDataFrame"], [data-testid="stTable"] {
    border:1px solid var(--line) !important; border-radius:11px !important; overflow:hidden !important; background:#FFFFFF !important;
}
[data-testid="stPlotlyChart"], [data-testid="stVegaLiteChart"], [data-testid="stArrowVegaLiteChart"] {
    background:#FFFFFF !important; border:1px solid var(--line) !important; border-radius:13px !important; padding:8px !important;
}
[data-testid="stAlert"] { border-radius:10px !important; border-left-width:4px !important; }
hr { border-color:var(--line) !important; }
a { color:var(--brand) !important; }

@media (max-width: 900px) {
    .block-container { padding-left:1rem !important; padding-right:1rem !important; }
    .page-heading { padding:18px; }
    .page-title { font-size:24px; }
}
</style>
""", unsafe_allow_html=True)


def page_header(title, description, eyebrow="DAGALAWATCH WORKSPACE"):
    st.markdown(
        f'<div class="page-heading"><div class="page-eyebrow">{eyebrow}</div>'
        f'<div class="page-title">{title}</div><div class="page-description">{description}</div></div>',
        unsafe_allow_html=True,
    )


def section_title(title, description=None):
    st.markdown(f"### {title}")
    if description:
        st.markdown(f'<div class="section-intro">{description}</div>', unsafe_allow_html=True)


def kpi_card(label, value, note, color="#28766E"):
    st.markdown(
        f'<div class="kpi-card" style="--kpi-color:{color}">'
        f'<div class="kpi-label">{label}</div><div class="kpi-value">{value}</div>'
        f'<div class="kpi-note">{note}</div></div>',
        unsafe_allow_html=True,
    )


def table_or_empty(frame, empty_message="No records to display yet.", height=None):
    if frame is None or frame.empty:
        st.info(empty_message)
    else:
        kwargs = {"use_container_width": True, "hide_index": True}
        if height:
            kwargs["height"] = height
        st.dataframe(frame, **kwargs)


# Navigation is intentionally plain-language so a first-time user can find tasks quickly.
NAV_ITEMS = [
    "Overview", "Medicine catalogue", "Suppliers", "Batch inventory",
    "Receive stock", "Issue stock (FEFO)", "Expiry & stock alerts", "Reports", "Audit trail"
]
NAV_LABELS = {
    "Overview": "⌂   Overview",
    "Medicine catalogue": "✚   Medicine catalogue",
    "Suppliers": "▤   Suppliers",
    "Batch inventory": "▦   Batch inventory",
    "Receive stock": "↓   Receive stock",
    "Issue stock (FEFO)": "↑   Issue stock (FEFO)",
    "Expiry & stock alerts": "⚑   Expiry & stock alerts",
    "Reports": "▥   Reports",
    "Audit trail": "◷   Audit trail",
}

st.sidebar.markdown(
    '<div class="brand-lockup"><div class="brand-symbol">DW</div><div>'
    '<div class="brand-name">DdagalaWatch</div><div class="brand-tagline">MEDICINE INVENTORY, MADE CLEAR</div></div></div>',
    unsafe_allow_html=True,
)
st.sidebar.markdown('<div class="sidebar-kicker">WORKSPACE</div>', unsafe_allow_html=True)
page = st.sidebar.radio("Navigation", NAV_ITEMS, format_func=lambda item: NAV_LABELS[item], label_visibility="collapsed", key="navigation")
st.sidebar.markdown('<div class="sidebar-kicker">SESSION</div>', unsafe_allow_html=True)
username = st.sidebar.text_input("Demo operator", "Administrator", label_visibility="collapsed", placeholder="Operator name")
st.sidebar.markdown(
    '<div class="sidebar-foot">DEMO ENVIRONMENT<br>Sample records are provided for academic demonstration. '
    'Do not enter real patient or confidential facility data.</div>',
    unsafe_allow_html=True,
)

# Load current data once for the selected page.
inv = inventory_df()
meds = medicines_df()

if not inv.empty:
    inv = inv.copy()
    inv["days_to_expiry"] = inv["expiry_date"].apply(days_left)
    inv["expiry_status"] = inv["days_to_expiry"].apply(expiry_label)
    inv["expiry_date_display"] = pd.to_datetime(inv["expiry_date"]).dt.strftime("%d %b %Y")
else:
    inv["days_to_expiry"] = pd.Series(dtype="int64")
    inv["expiry_status"] = pd.Series(dtype="object")
    inv["expiry_date_display"] = pd.Series(dtype="object")

all_units = int(inv["quantity"].sum()) if not inv.empty else 0
expired_units = int(inv.loc[inv["days_to_expiry"] < 0, "quantity"].sum()) if not inv.empty else 0
near_units = int(inv.loc[inv["days_to_expiry"].between(0, 90), "quantity"].sum()) if not inv.empty else 0
quarantined_units = int(inv.loc[inv["status"].isin(["Quarantined", "Recalled"]), "quantity"].sum()) if not inv.empty else 0

# ------------------------------- OVERVIEW ----------------------------------
if page == "Overview":
    page_header("DdagalaWatch", "A clear view of medicine stock, batch expiry and inventory activity.", "INVENTORY OVERVIEW")
    section_title("At a glance", "Key figures from the medicine inventory currently recorded in the system.")
    cols = st.columns(4, gap="medium")
    with cols[0]: kpi_card("REGISTERED MEDICINES", f"{len(meds):,}", "Items in the medicine catalogue", "#28766E")
    with cols[1]: kpi_card("TOTAL RECORDED UNITS", f"{all_units:,}", "Across all recorded batches", "#6F8CBA")
    with cols[2]: kpi_card("UNITS NEAR EXPIRY", f"{near_units:,}", "Expiry within the next 90 days", "#C78B36")
    with cols[3]: kpi_card("EXPIRED UNITS", f"{expired_units:,}", "Must not be issued", "#C85D59")

    if expired_units:
        st.warning(f"Expiry control: {expired_units:,} units are recorded in expired batches. Keep these out of usable stock and follow the facility's approved quarantine and disposal process.")
    if quarantined_units:
        st.info(f"{quarantined_units:,} units are marked quarantined or recalled and are excluded from FEFO issue allocation.")

    left, right = st.columns([1.25, 1], gap="large")
    with left:
        with st.container(border=True):
            section_title("Expiry watch", "Batches requiring attention appear first.")
            if not inv.empty:
                watch = inv[inv["days_to_expiry"] <= 90].copy().sort_values("days_to_expiry")
                watch = watch[["name", "batch_no", "expiry_date_display", "days_to_expiry", "quantity", "location", "expiry_status"]]
                watch.columns = ["Medicine", "Batch", "Expiry date", "Days left", "Units", "Location", "Expiry status"]
                table_or_empty(watch, "No batches are within the 90-day expiry warning window.", height=300)
            else:
                st.info("No batches have been recorded yet.")
    with right:
        with st.container(border=True):
            section_title("Stock by medicine", "Recorded units across all batches.")
            if not inv.empty:
                summary = inv.groupby("name", as_index=False)["quantity"].sum().sort_values("quantity", ascending=False)
                st.bar_chart(summary.set_index("name"), height=300)
            else:
                st.info("Stock levels will appear here after batches are recorded.")

    bottom_left, bottom_right = st.columns([1, 1], gap="large")
    with bottom_left:
        with st.container(border=True):
            section_title("Low-stock watch", "Medicines at or below their reorder level.")
            if not meds.empty:
                usable = inv[(inv["status"] == "Usable") & (inv["days_to_expiry"] >= 0)] if not inv.empty else inv
                balances = usable.groupby("code", as_index=False)["quantity"].sum() if not usable.empty else pd.DataFrame(columns=["code", "quantity"])
                low = meds[["code", "name", "unit", "reorder_level"]].merge(balances, on="code", how="left").fillna({"quantity": 0})
                low = low[low["quantity"] <= low["reorder_level"]].copy()
                low.columns = ["Code", "Medicine", "Unit", "Reorder level", "Usable units"]
                table_or_empty(low, "No medicines are currently at or below their reorder levels.", height=220)
            else:
                st.info("Register medicines to monitor reorder levels.")
    with bottom_right:
        with st.container(border=True):
            section_title("How DdagalaWatch helps", "The core controls built into this prototype.")
            st.markdown("""
            - **Batch-level tracking** — record expiry date, quantity and storage location.
            - **Expiry alerts** — identify expired stock and batches approaching expiry.
            - **FEFO issuing** — allocate the earliest-expiring eligible stock first.
            - **Movement history** — retain receipts, issues and key audit events.
            """)

# ---------------------------- MEDICINES ------------------------------------
elif page == "Medicine catalogue":
    page_header("Medicine catalogue", "Create and maintain the list of medicines that the facility stores.", "MASTER DATA")
    form_col, list_col = st.columns([0.9, 1.2], gap="large")
    with form_col:
        with st.container(border=True):
            section_title("Add a medicine", "Fields marked * are required.")
            with st.form("medicine_form", clear_on_submit=True):
                a, b = st.columns(2)
                code = a.text_input("Medicine code *", placeholder="e.g. MED005")
                name = b.text_input("Medicine name *", placeholder="e.g. Ibuprofen")
                strength = a.text_input("Strength", placeholder="e.g. 200 mg")
                dosage_form = b.selectbox("Dosage form", ["Tablet", "Capsule", "Syrup", "Injection", "Sachet", "Cream", "Other"])
                unit = a.text_input("Stock unit *", "units")
                reorder = b.number_input("Reorder level", min_value=0, value=20, step=1)
                submitted = st.form_submit_button("Save medicine", type="primary", use_container_width=True)
                if submitted:
                    if not code.strip() or not name.strip() or not unit.strip():
                        st.error("Medicine code, medicine name and stock unit are required.")
                    else:
                        try:
                            with db() as con:
                                con.execute("INSERT INTO medicines(code,name,strength,form,unit,reorder_level) VALUES(?,?,?,?,?,?)",
                                            (code.strip().upper(), name.strip(), strength.strip(), dosage_form, unit.strip(), int(reorder)))
                                con.commit()
                            audit("Medicine registered", f"{code.strip().upper()} - {name.strip()}", username)
                            st.success("Medicine registered successfully.")
                            st.rerun()
                        except sqlite3.IntegrityError:
                            st.error("That medicine code already exists. Use a unique code.")
    with list_col:
        with st.container(border=True):
            section_title("Registered medicines", f"{len(meds)} medicine record(s) in the catalogue.")
            if not meds.empty:
                view = meds[["code", "name", "strength", "form", "unit", "reorder_level"]].copy()
                view.columns = ["Code", "Medicine", "Strength", "Form", "Stock unit", "Reorder level"]
                table_or_empty(view, height=510)
            else:
                st.info("No medicines registered yet. Add the first medicine using the form.")

# ------------------------------- SUPPLIERS ---------------------------------
elif page == "Suppliers":
    suppliers = pd.read_sql_query("SELECT * FROM suppliers ORDER BY name", db())
    page_header("Suppliers", "Maintain supplier contacts for stock receipts and procurement records.", "MASTER DATA")
    form_col, list_col = st.columns([0.9, 1.2], gap="large")
    with form_col:
        with st.container(border=True):
            section_title("Add a supplier", "Record the supplier's organisation and contact details.")
            with st.form("supplier_form", clear_on_submit=True):
                supplier_name = st.text_input("Supplier name *", placeholder="e.g. National Medical Stores")
                a, b = st.columns(2)
                contact = a.text_input("Contact person", placeholder="Full name")
                phone = b.text_input("Telephone", placeholder="+256 ...")
                email = st.text_input("Email address", placeholder="name@example.com")
                if st.form_submit_button("Save supplier", type="primary", use_container_width=True):
                    if not supplier_name.strip():
                        st.error("Supplier name is required.")
                    else:
                        with db() as con:
                            con.execute("INSERT INTO suppliers(name,contact,phone,email) VALUES(?,?,?,?)",
                                        (supplier_name.strip(), contact.strip(), phone.strip(), email.strip()))
                            con.commit()
                        audit("Supplier registered", supplier_name.strip(), username)
                        st.success("Supplier saved successfully.")
                        st.rerun()
    with list_col:
        with st.container(border=True):
            section_title("Supplier directory", f"{len(suppliers)} supplier record(s) available.")
            if not suppliers.empty:
                view = suppliers[["name", "contact", "phone", "email"]].copy()
                view.columns = ["Supplier", "Contact person", "Telephone", "Email"]
                table_or_empty(view, height=510)
            else:
                st.info("No suppliers registered yet.")

# ----------------------------- BATCH INVENTORY -----------------------------
elif page == "Batch inventory":
    page_header("Batch inventory", "Inspect stock by batch, expiry date, storage location and usability status.", "STOCK CONTROL")
    if not inv.empty:
        f1, f2, f3 = st.columns([1, 1, 1.4])
        status_filter = f1.selectbox("Batch status", ["All statuses", "Usable", "Quarantined", "Recalled", "Expired"])
        location_filter = f2.selectbox("Location", ["All locations"] + sorted(inv["location"].dropna().unique().tolist()))
        search_filter = f3.text_input("Search medicine or batch", placeholder="Type a medicine or batch number")
        filtered = inv.copy()
        if status_filter != "All statuses": filtered = filtered[filtered["status"] == status_filter]
        if location_filter != "All locations": filtered = filtered[filtered["location"] == location_filter]
        if search_filter.strip():
            term = search_filter.strip().lower()
            filtered = filtered[filtered.apply(lambda r: term in str(r["name"]).lower() or term in str(r["batch_no"]).lower() or term in str(r["code"]).lower(), axis=1)]
        view = filtered[["code", "name", "batch_no", "expiry_date_display", "days_to_expiry", "quantity", "unit", "location", "status", "supplier"]].copy()
        view.columns = ["Code", "Medicine", "Batch", "Expiry date", "Days left", "Units", "Unit", "Location", "Status", "Supplier"]
        table_or_empty(view, "No batches match the selected filters.", height=380)
        st.caption(f"Showing {len(filtered)} of {len(inv)} recorded batch(es).")
    else:
        st.info("No batches have been received yet. Use **Receive stock** to record the first batch.")

    with st.expander("Update a batch status / quarantine", expanded=False):
        if not inv.empty:
            batch_options = inv["batch_id"].tolist()
            bid = st.selectbox("Select batch", batch_options,
                               format_func=lambda x: f'{inv.loc[inv.batch_id == x, "batch_no"].iloc[0]} — {inv.loc[inv.batch_id == x, "name"].iloc[0]}')
            current_status = inv.loc[inv["batch_id"] == bid, "status"].iloc[0]
            statuses = ["Usable", "Quarantined", "Recalled", "Expired"]
            status = st.selectbox("New status", statuses, index=statuses.index(current_status) if current_status in statuses else 0)
            reason = st.text_input("Reason for status change", placeholder="Briefly explain why this status is changing")
            if st.button("Update batch status"):
                with db() as con:
                    con.execute("UPDATE batches SET status=? WHERE id=?", (status, bid))
                    con.commit()
                audit("Batch status changed", f"Batch ID {bid}: {status}. {reason}", username)
                st.success("Batch status updated.")
                st.rerun()
        else:
            st.caption("There are no batches to update yet.")

# ------------------------------- RECEIVE -----------------------------------
elif page == "Receive stock":
    suppliers = pd.read_sql_query("SELECT * FROM suppliers ORDER BY name", db())
    page_header("Receive stock", "Record a delivery and add quantities to the correct medicine batch.", "STOCK MOVEMENTS")
    if meds.empty or suppliers.empty:
        st.warning("Before recording a receipt, register at least one medicine and one supplier.")
    else:
        with st.container(border=True):
            section_title("New stock receipt", "Use the batch number and expiry date printed on the product packaging.")
            with st.form("receipt_form", clear_on_submit=True):
                medmap = {f'{r["code"]} — {r["name"]}': int(r["id"]) for _, r in meds.iterrows()}
                smap = {r["name"]: int(r["id"]) for _, r in suppliers.iterrows()}
                a, b = st.columns(2)
                medlabel = a.selectbox("Medicine *", list(medmap))
                batchno = b.text_input("Batch number *", placeholder="As printed on pack")
                c, d = st.columns(2)
                expiry = c.date_input("Expiry date *", min_value=date.today())
                qty = d.number_input("Quantity received *", min_value=1, value=100, step=1)
                e, f = st.columns(2)
                location = e.text_input("Storage location *", "Main Store")
                supplier = f.selectbox("Supplier *", list(smap))
                ref = st.text_input("Delivery note / reference", placeholder="Optional reference number")
                if st.form_submit_button("Post stock receipt", type="primary", use_container_width=True):
                    if not batchno.strip() or not location.strip():
                        st.error("Batch number and storage location are required.")
                    else:
                        mid = medmap[medlabel]
                        with db() as con:
                            existing = con.execute("SELECT id FROM batches WHERE medicine_id=? AND batch_no=? AND location=?",
                                                   (mid, batchno.strip(), location.strip())).fetchone()
                            if existing:
                                con.execute("UPDATE batches SET quantity=quantity+?, expiry_date=?, supplier_id=? WHERE id=?",
                                            (int(qty), expiry.isoformat(), smap[supplier], existing["id"]))
                                bid = existing["id"]
                            else:
                                cur = con.execute("INSERT INTO batches(medicine_id,batch_no,expiry_date,location,supplier_id,quantity,status) VALUES(?,?,?,?,?,?,'Usable')",
                                                  (mid, batchno.strip(), expiry.isoformat(), location.strip(), smap[supplier], int(qty)))
                                bid = cur.lastrowid
                            con.execute("INSERT INTO transactions(created_at,kind,medicine_id,batch_id,quantity,location,reference,performed_by,notes) VALUES(?,?,?,?,?,?,?,?,?)",
                                        (datetime.now().isoformat(timespec="seconds"), "RECEIPT", mid, bid, int(qty), location.strip(), ref.strip(), username, "Stock received"))
                            con.commit()
                        audit("Stock received", f"{batchno.strip()}: +{qty} units. Ref: {ref}", username)
                        st.success("Receipt posted. The batch balance has been updated.")
                        st.rerun()

# --------------------------------- ISSUE ------------------------------------
elif page == "Issue stock (FEFO)":
    page_header("Issue stock", "Allocate medicine using First Expiry, First Out (FEFO).", "STOCK MOVEMENTS")
    st.info("DdagalaWatch proposes the earliest-expiring eligible batches first. Expired, quarantined and recalled batches are excluded.")
    if meds.empty:
        st.warning("Register medicines before issuing stock.")
    else:
        with st.container(border=True):
            section_title("Issue request", "Preview the allocation before confirming the stock movement.")
            medmap = {f'{r["code"]} — {r["name"]}': int(r["id"]) for _, r in meds.iterrows()}
            a, b = st.columns(2)
            selected = a.selectbox("Medicine", list(medmap))
            qty = b.number_input("Quantity to issue", min_value=1, value=10, step=1)
            location_filter = st.text_input("Limit to a location (optional)", placeholder="Leave blank to use all locations")
            if st.button("Preview FEFO allocation", type="primary"):
                today = date.today().isoformat()
                with db() as con:
                    sql = "SELECT * FROM batches WHERE medicine_id=? AND status='Usable' AND expiry_date>=? AND quantity>0"
                    args = [medmap[selected], today]
                    if location_filter.strip():
                        sql += " AND location=?"
                        args.append(location_filter.strip())
                    sql += " ORDER BY expiry_date ASC, id ASC"
                    rows = con.execute(sql, args).fetchall()
                remaining = int(qty)
                allocations = []
                for row in rows:
                    take = min(remaining, int(row["quantity"]))
                    if take:
                        allocations.append((row["id"], row["batch_no"], row["expiry_date"], row["location"], take))
                        remaining -= take
                    if remaining == 0: break
                if remaining:
                    st.session_state.pop("fefo_allocations", None)
                    st.error(f"Insufficient eligible stock. The request is short by {remaining} unit(s). No stock has been changed.")
                else:
                    st.session_state["fefo_allocations"] = allocations
                    st.session_state["fefo_mid"] = medmap[selected]
                    st.session_state["fefo_qty"] = int(qty)
                    st.success("Allocation prepared. Review the batch breakdown below before confirming.")
        allocations = st.session_state.get("fefo_allocations")
        if allocations and st.session_state.get("fefo_mid") == medmap[selected] and st.session_state.get("fefo_qty") == int(qty):
            with st.container(border=True):
                section_title("Proposed FEFO allocation", "The earliest expiry dates are allocated first.")
                allocation_df = pd.DataFrame(allocations, columns=["Batch ID", "Batch number", "Expiry date", "Location", "Units to issue"])
                table_or_empty(allocation_df)
                reference = st.text_input("Issue reference / requisition number", placeholder="Optional reference")
                if st.button("Confirm and post issue", type="primary"):
                    valid = True
                    with db() as con:
                        for bid, bno, exp, loc, take in allocations:
                            current = con.execute("SELECT quantity,status,expiry_date FROM batches WHERE id=?", (bid,)).fetchone()
                            if not current or current["status"] != "Usable" or current["expiry_date"] < date.today().isoformat() or current["quantity"] < take:
                                valid = False
                                break
                        if valid:
                            for bid, bno, exp, loc, take in allocations:
                                con.execute("UPDATE batches SET quantity=quantity-? WHERE id=?", (take, bid))
                                con.execute("INSERT INTO transactions(created_at,kind,medicine_id,batch_id,quantity,location,reference,performed_by,notes) VALUES(?,?,?,?,?,?,?,?,?)",
                                            (datetime.now().isoformat(timespec="seconds"), "ISSUE", medmap[selected], bid, -take, loc, reference.strip(), username, "FEFO issue"))
                            con.commit()
                    if not valid:
                        st.error("Stock changed after the preview. Please prepare a fresh FEFO allocation.")
                    else:
                        audit("Stock issued", f"Medicine ID {medmap[selected]}; total {qty}; FEFO allocations {allocations}", username)
                        st.session_state.pop("fefo_allocations", None)
                        st.success("Stock issue posted successfully.")
                        st.rerun()

# -------------------------------- ALERTS ------------------------------------
elif page == "Expiry & stock alerts":
    page_header("Expiry & stock alerts", "Prioritise batches that need attention and identify medicines below their reorder levels.", "INVENTORY CONTROL")
    if inv.empty:
        st.info("No batches have been recorded yet. Alerts will appear here when stock is received.")
    else:
        flagged = inv[(inv["days_to_expiry"] <= 90) | (inv["status"].isin(["Quarantined", "Recalled"]))].copy()
        expired_count = int(inv.loc[inv["days_to_expiry"] < 0, "quantity"].sum())
        soon_count = int(inv.loc[inv["days_to_expiry"].between(0, 30), "quantity"].sum())
        warning_count = int(inv.loc[inv["days_to_expiry"].between(31, 90), "quantity"].sum())
        unusable_count = int(inv.loc[inv["status"].isin(["Quarantined", "Recalled"]), "quantity"].sum())
        c1, c2, c3, c4 = st.columns(4, gap="medium")
        with c1: kpi_card("EXPIRED", f"{expired_count:,}", "Units past expiry", "#C85D59")
        with c2: kpi_card("0–30 DAYS", f"{soon_count:,}", "Critical expiry window", "#C78B36")
        with c3: kpi_card("31–90 DAYS", f"{warning_count:,}", "Plan stock use or action", "#6F8CBA")
        with c4: kpi_card("RESTRICTED", f"{unusable_count:,}", "Quarantined or recalled units", "#8A6F9E")
        expiry_tab, low_tab, restricted_tab = st.tabs(["Expiry watch", "Low stock", "Restricted batches"])
        with expiry_tab:
            expiry_view = flagged[flagged["days_to_expiry"] <= 90].copy().sort_values("days_to_expiry")
            expiry_view = expiry_view[["name", "batch_no", "expiry_date_display", "days_to_expiry", "quantity", "location", "expiry_status"]]
            expiry_view.columns = ["Medicine", "Batch", "Expiry date", "Days left", "Units", "Location", "Expiry status"]
            table_or_empty(expiry_view, "No batches are currently within the expiry alert window.")
        with low_tab:
            usable = inv[(inv["status"] == "Usable") & (inv["days_to_expiry"] >= 0)]
            balances = usable.groupby("code", as_index=False)["quantity"].sum() if not usable.empty else pd.DataFrame(columns=["code", "quantity"])
            low = meds[["code", "name", "unit", "reorder_level"]].merge(balances, on="code", how="left").fillna({"quantity": 0})
            low = low[low["quantity"] <= low["reorder_level"]].copy()
            low.columns = ["Code", "Medicine", "Unit", "Reorder level", "Usable units"]
            table_or_empty(low, "No medicines are currently at or below their reorder levels.")
        with restricted_tab:
            restricted = inv[inv["status"].isin(["Quarantined", "Recalled"])].copy()
            restricted = restricted[["name", "batch_no", "expiry_date_display", "quantity", "location", "status"]]
            restricted.columns = ["Medicine", "Batch", "Expiry date", "Units", "Location", "Status"]
            table_or_empty(restricted, "No batches are currently marked quarantined or recalled.")

# -------------------------------- REPORTS -----------------------------------
elif page == "Reports":
    page_header("Reports", "Review stock balances, expiry exposure and recorded stock movements.", "INSIGHTS & EXPORTS")
    stock_tab, expiry_tab, tx_tab = st.tabs(["Stock balance", "Expiry report", "Transactions"])
    with stock_tab:
        section_title("Stock balance", "Total units currently recorded for each medicine.")
        if not inv.empty:
            report = inv.groupby(["code", "name", "unit"], as_index=False)["quantity"].sum()
            report.columns = ["Code", "Medicine", "Unit", "Total units"]
            table_or_empty(report)
            st.download_button("Download stock balance CSV", report.to_csv(index=False).encode("utf-8"), "DdagalaWatchStockBalance.csv", "text/csv")
        else:
            st.info("No stock data is available for reporting yet.")
    with expiry_tab:
        section_title("Expiry report", "Batch-level expiry dates and current expiry classifications.")
        if not inv.empty:
            report = inv[["code", "name", "batch_no", "expiry_date_display", "days_to_expiry", "quantity", "location", "status", "expiry_status"]].copy()
            report.columns = ["Code", "Medicine", "Batch", "Expiry date", "Days left", "Units", "Location", "Batch status", "Expiry status"]
            table_or_empty(report)
            st.download_button("Download expiry report CSV", report.to_csv(index=False).encode("utf-8"), "DdagalaWatchExpiryReport.csv", "text/csv")
        else:
            st.info("No expiry records are available yet.")
    with tx_tab:
        section_title("Stock transactions", "Receipts and issues posted through the system.")
        tx = pd.read_sql_query("""SELECT t.id, t.created_at, t.kind, m.code, m.name, b.batch_no, t.quantity,
                                  t.location, t.reference, t.performed_by, t.notes
                                  FROM transactions t JOIN medicines m ON m.id=t.medicine_id
                                  LEFT JOIN batches b ON b.id=t.batch_id ORDER BY t.id DESC""", db())
        table_or_empty(tx)
        st.download_button("Download transactions CSV", tx.to_csv(index=False).encode("utf-8"), "DdagalaWatchTransactions.csv", "text/csv")

# ------------------------------- AUDIT -------------------------------------
elif page == "Audit trail":
    page_header("Audit trail", "A chronological record of key actions performed in this prototype.", "SYSTEM ACTIVITY")
    log = pd.read_sql_query("SELECT * FROM audit ORDER BY id DESC", db())
    with st.container(border=True):
        section_title("Recent activity", f"{len(log)} audit event(s) recorded.")
        table_or_empty(log)
    st.warning("Prototype limitation: the operator name is a demo field, not secure authentication. A production deployment requires authenticated accounts, server-enforced role permissions and protected audit storage.")

st.markdown(
    f'<div style="text-align:center;color:#93A29C;font-size:11px;padding:22px 0 0;">'
    f'DdagalaWatch · Academic prototype · {date.today().strftime("%d %b %Y")} · Use synthetic demonstration data</div>',
    unsafe_allow_html=True,
)
