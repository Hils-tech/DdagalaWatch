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

# Visual system: refined clinical dashboard inspired by the supplied reference.
st.markdown(r"""
<style>
:root{--forest:#16483E;--forest2:#103B33;--page:#EAF1EB;--paper:#FCFCF8;--ink:#172E2A;--muted:#71827B;--line:#D5E1D8;--red:#B92820;--amber:#D18A2C;--gold:#B97821;--blue:#6F8EAE}
html,body,.stApp,[data-testid="stAppViewContainer"]{background:var(--page)!important;color:var(--ink)!important;font-family:Inter,Arial,sans-serif!important}
[data-testid="stHeader"]{background:rgba(234,241,235,.96)!important}
.block-container{max-width:1500px!important;padding:1.1rem 2.3rem 2.5rem!important}
h1,h2,h3{color:var(--ink)!important;letter-spacing:-.025em}
h1,h2{font-family:Georgia,'Times New Roman',serif!important;font-weight:600!important}
h1{font-size:2.1rem!important}h2{font-size:1.55rem!important}h3{font-size:1.1rem!important}
p{color:var(--ink)}[data-testid="stCaptionContainer"] p{color:var(--muted)!important}
/* Top navigation */
.topbar{display:flex;align-items:center;gap:12px;background:var(--paper);border-bottom:1px solid var(--line);padding:10px 0 15px;margin-bottom:24px}
.brandmark{width:38px;height:38px;border-radius:11px;background:var(--forest);color:white;display:flex;align-items:center;justify-content:center;font-size:19px}
.brandtitle{font-family:Georgia,serif;font-weight:700;font-size:24px;color:#172E2A;line-height:1.05}
.brandcaption{font-size:11px;color:var(--muted);margin-top:3px}
[data-testid="stSidebar"]{display:none}
/* Dashboard hero and cards */
.hero{background:var(--paper);border:1px solid var(--line);border-radius:16px;padding:24px 26px;margin:0 0 18px}
.eyebrow{font-size:10px;letter-spacing:2px;font-weight:800;color:#267365;text-transform:uppercase;margin-bottom:8px}
.hero-title{font-family:Georgia,serif;font-size:32px;font-weight:700;color:var(--forest);line-height:1.1}
.hero-sub{color:var(--muted);font-size:14px;margin-top:8px}
.kpi-card{background:var(--paper);border:1px solid var(--line);border-radius:15px;padding:18px 18px 17px;min-height:118px;box-shadow:0 3px 12px rgba(20,65,55,.035);position:relative;overflow:hidden}
.kpi-card:before{content:"";position:absolute;top:0;left:0;width:100%;height:4px;background:var(--kpi-color,var(--forest))}
.kpi-label{font-size:12px;color:var(--muted);margin-bottom:11px;font-weight:600}
.kpi-value{font-family:Georgia,serif;font-size:31px;line-height:1;color:var(--kpi-color,var(--ink));font-weight:700}
.kpi-note{font-size:11px;color:var(--muted);margin-top:9px}
.panel{background:var(--paper);border:1px solid var(--line);border-radius:15px;padding:20px 22px;height:100%}
.panel-title{font-family:Georgia,serif;font-size:23px;font-weight:700;color:var(--ink);margin-bottom:3px}
.panel-sub{font-size:13px;color:var(--muted);margin-bottom:15px}
.expiry-row{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:12px 0;border-bottom:1px solid var(--line)}
.expiry-row:last-child{border-bottom:0}.expiry-name{font-weight:700;color:var(--ink);font-size:14px}.expiry-meta{font-size:12px;color:var(--muted);margin-top:4px}
.pill{border-radius:7px;padding:5px 9px;font-size:11px;font-weight:750;white-space:nowrap}.pill-red{background:#B92820;color:white}.pill-amber{background:#F8E5BF;color:#754A0D}.pill-green{background:#DCECE3;color:#205D49}
.alert-banner{background:#B92820;color:white;border-radius:13px;padding:15px 19px;margin-bottom:17px;font-weight:650}
.alert-banner *{color:white!important}
/* Inputs, tables, buttons */
[data-testid="stWidgetLabel"],[data-testid="stWidgetLabel"] *,label{color:#29413B!important;opacity:1!important}
[data-baseweb="input"], [data-baseweb="textarea"], [data-baseweb="select"]>div{background:#fff!important;border:1px solid #C9D8CF!important;border-radius:9px!important}
input,textarea,[role="combobox"],[role="option"]{color:#203B34!important;-webkit-text-fill-color:#203B34!important}
[data-testid="stDataFrame"],[data-testid="stTable"]{border:1px solid var(--line)!important;border-radius:10px!important;overflow:hidden!important;background:#fff!important}
div.stButton>button,div.stFormSubmitButton>button,div[data-testid="stDownloadButton"]>button{background:var(--forest)!important;color:white!important;border:1px solid var(--forest)!important;border-radius:9px!important;font-weight:650!important;min-height:40px!important}
div.stButton>button:hover,div.stFormSubmitButton>button:hover{background:var(--forest2)!important}
.stApp [data-testid="stMain"] [data-testid="stBaseButton-secondary"]{background:#FCFCF8!important;color:#31564D!important;border:1px solid #D5E1D8!important}
.stApp [data-testid="stMain"] [data-testid="stBaseButton-secondary"] *{color:#31564D!important;-webkit-text-fill-color:#31564D!important}
.stApp [data-testid="stMain"] [data-testid="stBaseButton-primary"]{background:#16483E!important;color:#FFFFFF!important}
.stApp [data-testid="stMain"] [data-testid="stBaseButton-primary"] *{color:#FFFFFF!important;-webkit-text-fill-color:#FFFFFF!important}
[data-testid="stAlert"]{border-radius:10px!important}
[data-testid="stVerticalBlockBorderWrapper"]>div,[data-testid="stForm"],[data-testid="stExpander"]{border-color:var(--line)!important;border-radius:12px!important}
hr{border-color:var(--line)!important}
@media(max-width:900px){.block-container{padding:1rem!important}.brandtitle{font-size:20px}.hero-title{font-size:26px}}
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


# Compact top navigation. Core areas stay visible; supporting pages are under More.
NAV_ITEMS = ["Overview", "Medicine catalogue", "Suppliers", "Batch inventory", "Receive stock", "Issue stock (FEFO)", "Expiry & stock alerts", "Reports", "Audit trail"]
if "navigation" not in st.session_state or st.session_state["navigation"] not in NAV_ITEMS:
    st.session_state["navigation"] = "Overview"
def select_navigation(item):
    st.session_state["navigation"] = item
username = "Administrator"  # demo operator; not an authenticated account
navcols = st.columns([2.35, .8, .9, .9, .85, .9, 1.15], vertical_alignment="center")
with navcols[0]:
    st.markdown('<div style="display:flex;align-items:center;gap:11px;padding:3px 0"><div class="brandmark">✚</div><div><div class="brandtitle">DdagalaWatch</div><div class="brandcaption">Drug expiry &amp; inventory</div></div></div>', unsafe_allow_html=True)
nav_map = [(1,"Overview"),(2,"Batch inventory"),(3,"Expiry & stock alerts"),(4,"Audit trail"),(5,"Receive stock")]
for idx, target in nav_map:
    label = {"Overview":"Overview","Batch inventory":"Inventory","Expiry & stock alerts":"Disposal","Audit trail":"Activity","Receive stock":"+ Add stock"}[target]
    with navcols[idx]:
        if st.button(label, key=f"top_{target}", type="primary" if st.session_state["navigation"]==target else "secondary", use_container_width=True):
            select_navigation(target)
with navcols[6]:
    extras = ["More tools"] + [x for x in NAV_ITEMS if x not in ["Overview","Batch inventory","Expiry & stock alerts","Audit trail","Receive stock"]]
    choice = st.selectbox("More tools", extras, label_visibility="collapsed", key="top_more")
    if choice != "More tools":
        st.session_state["navigation"] = choice
page = st.session_state["navigation"]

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
    st.markdown('<div class="hero"><div class="eyebrow">INVENTORY OVERVIEW</div><div class="hero-title">DdagalaWatch</div><div class="hero-sub">A clear view of medicine stock, batch expiry and inventory activity.</div></div>', unsafe_allow_html=True)
    expired_batches = int((inv["days_to_expiry"] < 0).sum()) if not inv.empty else 0
    near_batches = int(inv["days_to_expiry"].between(0, 90).sum()) if not inv.empty else 0
    low_count = 0
    if not meds.empty:
        usable_now = inv[(inv["status"] == "Usable") & (inv["days_to_expiry"] >= 0)] if not inv.empty else inv
        bal_now = usable_now.groupby("code")["quantity"].sum() if not usable_now.empty else pd.Series(dtype="int64")
        low_count = sum(int(bal_now.get(r.code, 0)) <= int(r.reorder_level) for r in meds.itertuples())
    usable_units = int(inv.loc[(inv["status"] == "Usable") & (inv["days_to_expiry"] >= 0), "quantity"].sum()) if not inv.empty else 0
    risk_units = expired_units + near_units + quarantined_units
    if expired_batches:
        st.markdown(f'<div class="alert-banner">{expired_batches} expired batch(es) still recorded. Remove them from usable stock and process them through the disposal procedure.</div>', unsafe_allow_html=True)
    metric_cols = st.columns(6, gap="small")
    metrics = [
        (f"{len(inv):,}","Batches tracked","#173E35","Recorded batches"),
        (f"{expired_batches:,}","Expired batches","#B92820","Past expiry date"),
        (f"{near_batches:,}","Expiring within 90 days","#B97821","Needs attention"),
        (f"{low_count:,}","Low stock","#C78B36","At/below reorder level"),
        (f"{usable_units:,}","Usable stock units","#173E35","Eligible for issue"),
        (f"{risk_units:,}","Units needing action","#B92820","Expired, near expiry or restricted"),
    ]
    for col, (value,label,color,note) in zip(metric_cols, metrics):
        with col: kpi_card(label, value, note, color)

    left, right = st.columns([1.35, .95], gap="medium")
    with left:
        with st.container(border=True):
            section_title("Expiry timeline", "Units expiring per month, over the next 12 months.")
            if not inv.empty:
                today = date.today()
                month_starts = pd.date_range(today.replace(day=1), periods=12, freq="MS")
                future = inv[inv["days_to_expiry"] >= 0].copy()
                future["month"] = pd.to_datetime(future["expiry_date"]).dt.to_period("M").dt.to_timestamp()
                monthly = future.groupby("month")["quantity"].sum().reindex(month_starts, fill_value=0)
                chart = pd.DataFrame({"Month": [d.strftime("%b %y") for d in month_starts], "Units expiring": monthly.values}).set_index("Month")
                st.bar_chart(chart, color="#16483E", height=300)
            else:
                st.info("Expiry timeline will appear after batches are recorded.")
    with right:
        with st.container(border=True):
            section_title("Act first", "Batches with the nearest expiry dates.")
            if not inv.empty:
                soon = inv[inv["status"].isin(["Usable","Quarantined","Recalled"])].sort_values("days_to_expiry").head(7)
                for r in soon.itertuples():
                    d = int(r.days_to_expiry)
                    tag = f"{abs(d)} days ago" if d < 0 else f"in {d} days"
                    cls = "pill-red" if d <= 0 else ("pill-amber" if d <= 30 else "pill-green")
                    st.markdown(f'<div class="expiry-row"><div><div class="expiry-name">{r.name}</div><div class="expiry-meta">{r.batch_no} · {int(r.quantity):,} {r.unit}</div></div><span class="pill {cls}">{tag}</span></div>', unsafe_allow_html=True)
            else:
                st.info("No batches recorded yet.")
    with st.container(border=True):
        alert_days_col, low_col, reload_col = st.columns([1.15, 1.1, .9], vertical_alignment="center")
        with alert_days_col:
            alert_days = st.number_input("Alert me when stock expires within (days)", min_value=1, max_value=365, value=90, key="overview_alert_days")
        with low_col:
            low_threshold = st.number_input("Low stock below (units)", min_value=0, max_value=1000000, value=50, key="overview_low_threshold")
        with reload_col:
            st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
            if st.button("Reload sample data", key="reload_samples"):
                st.rerun()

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
