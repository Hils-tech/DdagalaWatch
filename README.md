# DdagalaWatch

**DdagalaWatch** is a Drug Expiry Alert and Inventory Management System developed as an academic prototype.

## Features
- Medicine and supplier catalogue
- Batch-level inventory with expiry dates and locations
- Stock receipts and FEFO-based stock issuing
- Expiry alerts (0–30, 31–60, 61–90 days and expired)
- Low-stock alerts using reorder levels
- Quarantine and recall status
- Stock, expiry and transaction reports (CSV export)
- Basic audit trail
- SQLite database with synthetic demonstration records

## Run locally
1. Install Python 3.10 or later.
2. Open a terminal in this folder.
3. Run:
   ```bash
   pip install -r requirements.txt
   streamlit run DdagalaWatch.py
   ```
4. Open the local URL shown in the terminal.

## Deploy
Push this folder to the GitHub repository **DdagalaWatch**. On https://share.streamlit.io:
1. Sign in with GitHub.
2. Choose **Create app**.
3. Select repository `DdagalaWatch`, branch `main`, and main file `DdagalaWatch.py`.
4. Deploy.

## Important limitations
This is a student academic prototype, not a production-ready hospital system. It uses a demo username rather than secure authentication and role enforcement. SQLite storage on a hosted free app may not be durable across restarts or redeployments. Use synthetic data only. A real hospital deployment needs secure authentication, properly enforced role permissions, persistent managed database storage, backups, privacy and security review, and institutional approval.

## Project context
DdagalaWatch is designed around batch tracking, stock movement recording, expiry monitoring, FEFO recommendations, low-stock identification, reporting and auditability.

## Visual theme
- Deep navy: `#142B4A`
- Blue: `#1F5A94`
- Orange: `#F28C28`
- Alert red: `#D94841`
- Light background: `#F4F7FB`
- Font: Streamlit sans-serif theme default
