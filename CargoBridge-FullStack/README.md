# CargoBridge Full Stack

A responsive freight-forwarding marketplace starter with FastAPI backend and a browser frontend.

## Run on Windows / VS Code PowerShell
1. Extract this ZIP and open the `CargoBridge-FullStack` folder in VS Code.
2. In the terminal:
   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   Copy-Item .env.example .env
   python -m uvicorn app.main:app --reload --env-file .env
   ```
3. Open http://127.0.0.1:8000 for the website.
4. Open http://127.0.0.1:8000/docs for API testing.

SQLite is used by default, so Docker is not required for local development.

## Included
- Shipper and forwarder registration/login (JWT)
- Searchable forwarder directory and editable forwarder profiles
- Shipper shipment creation with public tracking references
- Forwarder quote submission and shipper quote acceptance
- Assigned-forwarder shipment status and ETA updates
- Partner messaging and dashboard counts
- Authenticated private document upload, listing, and download (10 MB maximum)
- Responsive frontend

## Important before production
This is a runnable MVP/starter, not a production-certified logistics platform. Configure a strong SECRET_KEY, use PostgreSQL, add email verification/password reset, malware scanning and private document storage, rate limiting, audit logs, admin moderation, tests, backups, and deployment secrets. Public tracking currently returns basic shipment status by reference. No real carrier integrations, payment processing, customs filing, or live GPS feeds are included.
