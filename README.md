# DdagalaWatch

**Drug Expiry Alert and Inventory Management System** — an academic prototype for batch-level medicine inventory monitoring.

## Features

- Medicine catalogue and supplier directory
- Batch-level stock records with expiry dates and storage locations
- Stock receipt recording and transaction history
- FEFO (First Expiry, First Out) issue preview and confirmation
- Expiry alerts for expired, 0–30 day, 31–60 day and 61–90 day windows
- Low-stock monitoring against reorder levels
- Quarantine and recall status tracking
- Stock, expiry and transaction reports with CSV downloads
- Basic audit trail

## Run locally

1. Install Python 3.10 or later.
2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Run the application:

   ```bash
   streamlit run DdagalaWatch.py
   ```

The application creates `ddagalawatch.db` in the project folder and inserts synthetic demonstration records when the database is first created.

## Deploy on Streamlit Community Cloud

- Repository: `Hils-tech/DdagalaWatch`
- Branch: `main`
- Main file path: `DdagalaWatch.py`

The `.streamlit/config.toml` file defines the light theme and chart palette. Keep the `.streamlit` folder at the repository root when uploading it.

## Important prototype limitations

- Use synthetic demonstration data only. Do not enter patient data or confidential facility records.
- The operator field is a demo username, not secure authentication or role-based access control.
- SQLite storage on Streamlit Community Cloud is not a durable production database and may not persist across app restarts or redeployments.
- This prototype demonstrates inventory and expiry workflows; it is not validated for clinical or production deployment.
- A production implementation would need persistent managed database storage, authentication, role permissions, backup and recovery, secure audit storage, and facility approval.
