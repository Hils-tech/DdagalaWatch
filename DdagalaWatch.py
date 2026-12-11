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

st.markdown("""
<style>
:root {
    --navy: #142B4A;
    --navy-deep: #0D1F36;
    --blue: #1F5A94;
    --blue-bright: #2878B8;
    --orange: #F28C28;
    --orange-dark: #D97706;
    --red: #D94841;
    --green: #198754;
    --page: #F4F7FB;
    --surface: #FFFFFF;
    --line: #DCE5EF;
    --muted: #64748B;
}

/* Overall application */
.stApp {
    background: var(--page);
    color: var(--navy);
}
[data-testid="stHeader"] {
    background: rgba(244,247,251,0.96);
}
.block-container {
    padding-top: 1.5rem;
    padding-bottom: 2.5rem;
    max-width: 1500px;
}
h1, h2, h3, h4 {
    color: var(--navy) !important;
    font-weight: 750 !important;
}
p, label, .stMarkdown, [data-testid="stCaptionContainer"] {
    color: inherit;
}
[data-testid="stCaptionContainer"] {
    color: var(--muted) !important;
}

/* Sidebar and navigation */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, var(--navy) 0%, var(--navy-deep) 100%);
    border-right: 3px solid var(--orange);
}
[data-testid="stSidebar"] * {
    color: #FFFFFF;
}
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] span {
    color: #FFFFFF !important;
}
[data-testid="stSidebar"] [data-testid="stRadio"] > label {
    color: #F8FAFC !important;
    font-weight: 700;
}
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] label {
    background: rgba(255,255,255,0.055);
    border: 1px solid rgba(255,255,255,0.12);
    border-radius: 8px;
    padding: 7px 10px;
    margin: 3px 0;
}
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] label:hover {
    background: rgba(242,140,40,0.22);
    border-color: var(--orange);
}
[data-testid="stSidebar"] [data-testid="stTextInput"] input {
    background: #FFFFFF;
    color: var(--navy) !important;
}

/* Metric cards */
div[data-testid="stMetric"] {
    background: var(--surface);
    padding: 18px 18px 16px;
    border: 1px solid var(--line);
    border-top: 4px solid var(--orange);
    border-radius: 13px;
    box-shadow: 0 3px 12px rgba(20,43,74,0.06);
}
div[data-testid="stMetric"] label {
    color: var(--muted) !important;
    font-weight: 650;
}
div[data-testid="stMetric"] [data-testid="stMetricValue"] {
    color: var(--navy) !important;
    font-weight: 800;
}

/* Buttons */
div.stButton > button,
div.stFormSubmitButton > button,
div[data-testid="stDownloadButton"] > button {
    background: var(--orange);
    color: #FFFFFF !important;
    border: 1px solid var(--orange);
    border-radius: 9px;
    font-weight: 700;
    min-height: 2.55rem;
    transition: all 0.15s ease-in-out;
}
div.stButton > button:hover,
div.stFormSubmitButton > button:hover,
div[data-testid="stDownloadButton"] > button:hover {
    background: var(--orange-dark);
    border-color: var(--orange-dark);
    color: #FFFFFF !important;
}
div.stButton > button:focus,
div.stFormSubmitButton > button:focus {
    box-shadow: 0 0 0 3px rgba(242,140,40,0.22);
}

/* Form controls */
[data-testid="stTextInput"] input,
[data-testid="stNumberInput"] input,
[data-testid="stDateInput"] input,
[data-testid="stTextArea"] textarea,
[data-testid="stSelectbox"] div[data-baseweb="select"] > div,
[data-testid="stMultiSelect"] div[data-baseweb="select"] > div {
    background: #FFFFFF;
    color: var(--navy);
    border-color: #C7D4E2;
    border-radius: 8px;
}
[data-testid="stTextInput"] input:focus,
[data-testid="stNumberInput"] input:focus,
[data-testid="stTextArea"] textarea:focus {
    border-color: var(--orange);
    box-shadow: 0 0 0 1px var(--orange);
}
[data-testid="stCheckbox"] label,
[data-testid="stRadio"] label {
    color: var(--navy);
}

/* Expanders, tabs and containers */
[data-testid="stExpander"] {
    background: #FFFFFF;
    border: 1px solid var(--line);
    border-radius: 11px;
}
[data-testid="stExpander"] summary {
    color: var(--navy);
    font-weight: 700;
}
button[data-baseweb="tab"] {
    color: var(--navy);
    font-weight: 700;
}
button[data-baseweb="tab"][aria-selected="true"] {
    color: var(--orange-dark);
}
div[data-baseweb="tab-highlight"] {
    background: var(--orange);
}

/* Tables and charts */
[data-testid="stDataFrame"],
[data-testid="stTable"] {
    border: 1px solid var(--line);
    border-radius: 10px;
    overflow: hidden;
    background: #FFFFFF;
}
[data-testid="stDataFrame"] [role="columnheader"] {
    background: var(--navy);
    color: #FFFFFF;
}
[data-testid="stPlotlyChart"],
[data-testid="stVegaLiteChart"] {
    background: #FFFFFF;
    border: 1px solid var(--line);
    border-radius: 12px;
    padding: 8px;
}

/* Alerts */
[data-testid="stAlert"] {
    border-radius: 10px;
    border-left-width: 5px;
}
[data-testid="stAlert"][kind="error"] {
    border-left-color: var(--red);
}
[data-testid="stAlert"][kind="warning"] {
    border-left-color: var(--orange);
}
[data-testid="stAlert"][kind="success"] {
    border-left-color: var(--green);
}
[data-testid="stAlert"][kind="info"] {
    border-left-color: var(--blue);
}

/* Dividers and links */
hr {
    border-color: var(--line);
}
a {
    color: var(--blue-bright) !important;
    font-weight: 600;
}
a:hover {
    color: var(--orange-dark) !important;
}

/* Sidebar informational panel */
[data-testid="stSidebar"] [data-testid="stAlert"] {
    background: rgba(255,255,255,0.10);
    border: 1px solid rgba(255,255,255,0.20);
}
</style>
""", unsafe_allow_html=True)

st.sidebar.title("💊 DdagalaWatch")
st.sidebar.caption("Drug Expiry Alert & Inventory Management")
page = st.sidebar.radio("NAVIGATION", [
    "Dashboard", "Medicines", "Suppliers", "Batch Inventory",
    "Receive Stock", "Issue Stock (FEFO)", "Alerts", "Reports", "Audit Trail"
])
username = st.sidebar.text_input("Demo user", "Administrator")
st.sidebar.info("Academic demonstration prototype • Synthetic sample data")

st.title("DdagalaWatch")
st.caption("Drug Expiry Alert and Inventory Management System")

inv = inventory_df()
meds = medicines_df()
total_units = int(inv["quantity"].sum()) if not inv.empty else 0
expired_units = int(inv.loc[inv.apply(lambda r: days_left(r["expiry_date"]) < 0, axis=1), "quantity"].sum()) if not inv.empty else 0
near_units = int(inv.loc[inv.apply(lambda r: 0 <= days_left(r["expiry_date"]) <= 90, axis=1), "quantity"].sum()) if not inv.empty else 0

if page == "Dashboard":
    st.subheader("Inventory overview")
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("Registered medicines", len(meds))
    c2.metric("Total stock units", f"{total_units:,}")
    c3.metric("Near expiry (≤90 days)", f"{near_units:,}")
    c4.metric("Expired stock units", f"{expired_units:,}")
    st.divider()
    left,right = st.columns([1.35,1])
    with left:
        st.subheader("Expiry monitoring")
        if not inv.empty:
            view = inv.copy()
            view["Days to expiry"] = view["expiry_date"].apply(days_left)
            view["Expiry status"] = view["Days to expiry"].apply(expiry_label)
            st.dataframe(view[["name","batch_no","expiry_date","Days to expiry","quantity","location","Expiry status"]],
                         use_container_width=True, hide_index=True)
    with right:
        st.subheader("Stock by medicine")
        if not inv.empty:
            summary = inv.groupby("name",as_index=False)["quantity"].sum()
            st.bar_chart(summary.set_index("name"))
    st.subheader("Quick system notes")
    st.write("• Stock is tracked by medicine, batch, expiry date and storage location.")
    st.write("• Stock issuing uses First Expiry, First Out (FEFO) allocation.")
    st.write("• Expired, quarantined and recalled batches are excluded from issuing.")
    st.write("• Use the navigation menu to register medicines, suppliers and stock movements.")

elif page == "Medicines":
    st.subheader("Medicine catalogue")
    with st.expander("＋ Register a medicine", expanded=True):
        with st.form("medicine_form"):
            a,b = st.columns(2)
            code = a.text_input("Medicine code *")
            name = b.text_input("Medicine name *")
            strength = a.text_input("Strength")
            form = b.selectbox("Dosage form",["Tablet","Capsule","Syrup","Injection","Sachet","Cream","Other"])
            unit = a.text_input("Stock unit *", "units")
            reorder = b.number_input("Reorder level", min_value=0, value=20, step=1)
            submitted = st.form_submit_button("Save medicine", type="primary")
            if submitted:
                if not code.strip() or not name.strip() or not unit.strip():
                    st.error("Medicine code, name and stock unit are required.")
                else:
                    try:
                        with db() as con:
                            con.execute("""INSERT INTO medicines(code,name,strength,form,unit,reorder_level)
                                           VALUES(?,?,?,?,?,?)""",
                                        (code.strip().upper(),name.strip(),strength.strip(),form,unit.strip(),int(reorder)))
                            con.commit()
                        audit("Medicine registered", f"{code.upper()} - {name}", username)
                        st.success("Medicine registered successfully.")
                        st.rerun()
                    except sqlite3.IntegrityError:
                        st.error("That medicine code already exists.")
    st.dataframe(meds, use_container_width=True, hide_index=True)

elif page == "Suppliers":
    st.subheader("Supplier management")
    with st.form("supplier_form"):
        name = st.text_input("Supplier name *")
        contact = st.text_input("Contact person")
        phone = st.text_input("Telephone")
        email = st.text_input("Email")
        if st.form_submit_button("Save supplier", type="primary"):
            if not name.strip():
                st.error("Supplier name is required.")
            else:
                with db() as con:
                    con.execute("INSERT INTO suppliers(name,contact,phone,email) VALUES(?,?,?,?)",
                                (name,contact,phone,email))
                    con.commit()
                audit("Supplier registered", name, username)
                st.success("Supplier saved.")
                st.rerun()
    suppliers = pd.read_sql_query("SELECT * FROM suppliers ORDER BY name", db())
    st.dataframe(suppliers, use_container_width=True, hide_index=True)

elif page == "Batch Inventory":
    st.subheader("Batch-level inventory")
    view = inv.copy()
    if not view.empty:
        view["Days to expiry"] = view["expiry_date"].apply(days_left)
        view["Expiry status"] = view["Days to expiry"].apply(expiry_label)
        st.dataframe(view, use_container_width=True, hide_index=True)
    with st.expander("Update batch status / quarantine"):
        if not inv.empty:
            bid = st.selectbox("Select batch", inv["batch_id"].tolist(),
                               format_func=lambda x: f'{inv.loc[inv.batch_id==x,"batch_no"].iloc[0]} — {inv.loc[inv.batch_id==x,"name"].iloc[0]}')
            status = st.selectbox("New status",["Usable","Quarantined","Recalled","Expired"])
            reason = st.text_input("Reason for status change")
            if st.button("Update batch status"):
                with db() as con:
                    con.execute("UPDATE batches SET status=? WHERE id=?",(status,bid))
                    con.commit()
                audit("Batch status changed", f"Batch ID {bid}: {status}. {reason}", username)
                st.success("Batch status updated.")
                st.rerun()

elif page == "Receive Stock":
    st.subheader("Record a stock receipt")
    suppliers = pd.read_sql_query("SELECT * FROM suppliers ORDER BY name", db())
    if meds.empty or suppliers.empty:
        st.warning("Register at least one medicine and one supplier first.")
    else:
        with st.form("receipt_form"):
            medmap = {f'{r["code"]} — {r["name"]}':int(r["id"]) for _,r in meds.iterrows()}
            medlabel = st.selectbox("Medicine",list(medmap))
            batchno = st.text_input("Batch number *")
            expiry = st.date_input("Expiry date", min_value=date.today())
            qty = st.number_input("Quantity received",min_value=1,value=100,step=1)
            location = st.text_input("Storage location","Main Store")
            smap = {r["name"]:int(r["id"]) for _,r in suppliers.iterrows()}
            supplier = st.selectbox("Supplier",list(smap))
            ref = st.text_input("Delivery note / reference")
            if st.form_submit_button("Post receipt",type="primary"):
                if not batchno.strip() or not location.strip():
                    st.error("Batch number and location are required.")
                else:
                    mid = medmap[medlabel]
                    with db() as con:
                        existing = con.execute("""SELECT id FROM batches WHERE medicine_id=? AND batch_no=? AND location=?""",
                                               (mid,batchno.strip(),location.strip())).fetchone()
                        if existing:
                            con.execute("UPDATE batches SET quantity=quantity+?, expiry_date=?, supplier_id=? WHERE id=?",
                                        (int(qty),expiry.isoformat(),smap[supplier],existing["id"]))
                            bid = existing["id"]
                        else:
                            cur = con.execute("""INSERT INTO batches(medicine_id,batch_no,expiry_date,location,supplier_id,quantity,status)
                                                 VALUES(?,?,?,?,?,?,'Usable')""",
                                              (mid,batchno.strip(),expiry.isoformat(),location.strip(),smap[supplier],int(qty)))
                            bid = cur.lastrowid
                        con.execute("""INSERT INTO transactions(created_at,kind,medicine_id,batch_id,quantity,location,reference,performed_by,notes)
                                       VALUES(?,?,?,?,?,?,?,?,?)""",
                                    (datetime.now().isoformat(timespec="seconds"),"RECEIPT",mid,bid,int(qty),location,ref,username,"Stock received"))
                        con.commit()
                    audit("Stock received", f"{batchno}: +{qty} units. Ref: {ref}", username)
                    st.success("Receipt posted and stock balance updated.")
                    st.rerun()

elif page == "Issue Stock (FEFO)":
    st.subheader("Issue stock using FEFO")
    st.info("The system selects usable, non-expired batches with the earliest expiry date first.")
    if meds.empty:
        st.warning("Register medicines first.")
    else:
        medmap = {f'{r["code"]} — {r["name"]}':int(r["id"]) for _,r in meds.iterrows()}
        selected = st.selectbox("Medicine",list(medmap))
        mid = medmap[selected]
        qty = st.number_input("Quantity to issue",min_value=1,value=10,step=1)
        location_filter = st.text_input("Location (leave blank for all locations)")
        if st.button("Preview FEFO allocation"):
            today = date.today().isoformat()
            with db() as con:
                sql = """SELECT * FROM batches WHERE medicine_id=? AND status='Usable'
                         AND expiry_date>=? AND quantity>0"""
                args = [mid,today]
                if location_filter.strip():
                    sql += " AND location=?"; args.append(location_filter.strip())
                sql += " ORDER BY expiry_date ASC, id ASC"
                rows = con.execute(sql,args).fetchall()
            remaining = int(qty)
            allocations = []
            for r in rows:
                take = min(remaining,int(r["quantity"]))
                if take:
                    allocations.append((r["id"],r["batch_no"],r["expiry_date"],r["location"],take))
                    remaining -= take
                if remaining == 0: break
            if remaining:
                st.error(f"Insufficient eligible stock. Short by {remaining} units. No stock was changed.")
            else:
                st.session_state["fefo_allocations"] = allocations
                st.session_state["fefo_mid"] = mid
                st.session_state["fefo_qty"] = int(qty)
                st.success("FEFO allocation calculated. Review and confirm below.")
        allocations = st.session_state.get("fefo_allocations")
        if allocations and st.session_state.get("fefo_mid")==mid and st.session_state.get("fefo_qty")==int(qty):
            st.dataframe(pd.DataFrame(allocations,columns=["Batch ID","Batch number","Expiry","Location","Quantity to issue"]),
                         use_container_width=True,hide_index=True)
            reference = st.text_input("Issue reference / requisition number")
            if st.button("Confirm and post issue",type="primary"):
                with db() as con:
                    for bid,bno,exp,loc,take in allocations:
                        current = con.execute("SELECT quantity,status,expiry_date FROM batches WHERE id=?",(bid,)).fetchone()
                        if not current or current["status"]!="Usable" or current["expiry_date"]<date.today().isoformat() or current["quantity"]<take:
                            st.error("Stock changed during confirmation. Please preview the allocation again.")
                            st.stop()
                    for bid,bno,exp,loc,take in allocations:
                        con.execute("UPDATE batches SET quantity=quantity-? WHERE id=?",(take,bid))
                        con.execute("""INSERT INTO transactions(created_at,kind,medicine_id,batch_id,quantity,location,reference,performed_by,notes)
                                       VALUES(?,?,?,?,?,?,?,?,?)""",
                                    (datetime.now().isoformat(timespec="seconds"),"ISSUE",mid,bid,-take,loc,reference,username,"FEFO issue"))
                    con.commit()
                audit("Stock issued", f"Medicine ID {mid}; total {qty}; FEFO allocations {allocations}", username)
                st.session_state.pop("fefo_allocations",None)
                st.success("Stock issue posted successfully.")
                st.rerun()

elif page == "Alerts":
    st.subheader("Expiry and low-stock alerts")
    if inv.empty:
        st.info("No batches registered.")
    else:
        a = inv.copy()
        a["Days to expiry"] = a["expiry_date"].apply(days_left)
        a["Alert"] = a["Days to expiry"].apply(expiry_label)
        a["Alert"] = a.apply(lambda r: r["status"] if r["status"] in ["Quarantined","Recalled"] else r["Alert"],axis=1)
        st.markdown("#### Expiry alerts")
        flagged = a[(a["Days to expiry"]<=90) | (a["status"].isin(["Quarantined","Recalled"]))]
        if flagged.empty: st.success("No batches currently require expiry attention.")
        else: st.dataframe(flagged[["name","batch_no","expiry_date","Days to expiry","quantity","location","Alert"]],
                           use_container_width=True,hide_index=True)
        st.markdown("#### Low-stock alerts")
        totals = a.groupby(["code","name","unit"],as_index=False)["quantity"].sum()
        totals = totals.merge(meds[["code","reorder_level"]],on="code",how="left")
        low = totals[totals["quantity"]<=totals["reorder_level"]]
        if low.empty: st.success("No medicines are at or below their reorder levels.")
        else: st.dataframe(low,use_container_width=True,hide_index=True)

elif page == "Reports":
    st.subheader("Inventory reports")
    tabs = st.tabs(["Stock balance","Expiry report","Transactions"])
    with tabs[0]:
        if not inv.empty:
            report = inv.groupby(["code","name","unit"],as_index=False)["quantity"].sum()
            st.dataframe(report,use_container_width=True,hide_index=True)
            st.download_button("Download stock balance CSV",report.to_csv(index=False).encode("utf-8"),
                               "StockBalanceReport.csv","text/csv")
    with tabs[1]:
        report = inv.copy()
        if not report.empty:
            report["days_to_expiry"] = report["expiry_date"].apply(days_left)
            report["expiry_status"] = report["days_to_expiry"].apply(expiry_label)
            st.dataframe(report,use_container_width=True,hide_index=True)
            st.download_button("Download expiry report CSV",report.to_csv(index=False).encode("utf-8"),
                               "ExpiryReport.csv","text/csv")
    with tabs[2]:
        tx = pd.read_sql_query("""SELECT t.id,t.created_at,t.kind,m.code,m.name,b.batch_no,t.quantity,
                                  t.location,t.reference,t.performed_by,t.notes
                                  FROM transactions t JOIN medicines m ON m.id=t.medicine_id
                                  LEFT JOIN batches b ON b.id=t.batch_id ORDER BY t.id DESC""",db())
        st.dataframe(tx,use_container_width=True,hide_index=True)
        st.download_button("Download transactions CSV",tx.to_csv(index=False).encode("utf-8"),
                           "TransactionsReport.csv","text/csv")

elif page == "Audit Trail":
    st.subheader("Audit trail")
    log = pd.read_sql_query("SELECT * FROM audit ORDER BY id DESC",db())
    st.caption("Records key actions performed in this prototype.")
    st.dataframe(log,use_container_width=True,hide_index=True)
    st.warning("This academic prototype uses a simple demo-user field. A production deployment requires proper authenticated accounts, server-enforced role permissions and protected audit storage.")

st.sidebar.divider()
st.sidebar.caption(f"Today: {date.today().strftime('%d %b %Y')}")
st.sidebar.caption("DdagalaWatch • Academic prototype")
