# DdagalaWatch

**Drug Expiry & Inventory Management System** — an academic prototype for batch-level medicine inventory monitoring.

## Features

- Medicine catalogue and supplier directory
- Batch-level stock records with expiry dates, locations and unit costs
- Stock receiving and FEFO issue allocation
- Stock transfers between storage locations
- Expiry, low-stock, quarantined and recalled stock alerts
- Disposal request and approval workflow
- Stock movement history, audit trail and downloadable CSV reports
- Administration settings and SQLite database backup

## Run locally

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run DdagalaWatch.py
```

## Deploy on Streamlit Community Cloud

- Repository: `Hils-tech/DdagalaWatch`
- Branch: `main`
- Main file path: `DdagalaWatch.py`

## Important prototype limitations

This project uses SQLite and a demo operator selector. It does not implement secure authentication, server-enforced role permissions, independent approval identities, or durable cloud database storage. Streamlit Community Cloud's local filesystem should not be treated as a durable production database. Use synthetic demonstration data only; do not enter patient-identifiable or confidential facility information. Validate local facility procedures, expiry-date interpretation, access control, backups and disposal approvals before any operational use.
