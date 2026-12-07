# BloodConnect — Blood Donor Information & Management Platform

A premium responsive web redesign of the supplied terminal-based Blood Donor Information System. The website keeps the original donor-registration fields, age/mobile/email/date validation, blood-group reference table, duplicate-mobile protection, availability tracking, donor search, update/delete management and donor statistics.

## Features

### Public website
- Premium responsive landing page with live database statistics.
- Donor registration with the original validation rules.
- Donor search by blood group, city and availability.
- Simplified RBC compatibility reference and matching opted-in donors.
- Privacy-first public directory: donors must explicitly opt in; public cards show first name, blood group, city and availability only. They do not expose phone, email, address, age or full name.

### Administrator area
- Password-protected admin login.
- Dashboard statistics and recent registrations.
- Search donor records and view private information.
- Edit donor records, change availability and manage public-listing consent.
- Delete records with a confirmation prompt.
- CSRF protection for form submissions.

## Project structure

```text
BloodConnect/
├── app.py                    # Flask routes and web application
├── database.py               # SQLAlchemy database layer
├── validators.py             # Original input validation logic
├── blood_compatibility.py    # Original simplified RBC compatibility table
├── requirements.txt
├── vercel.json
├── .python-version
├── .env.example
├── templates/                 # Jinja HTML pages
├── public/
│   ├── css/styles.css
│   ├── js/app.js
│   └── images/mark.svg
├── legacy_terminal/           # Original CLI source, kept for reference
└── tests/
```

## Run locally on Windows PowerShell

1. Open this folder in VS Code.
2. Create and activate a virtual environment:

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   If PowerShell blocks activation, use Command Prompt and run `.venv\Scripts\activate.bat`, or run the interpreter directly as `.venv\Scripts\python.exe -m pip install -r requirements.txt`.

3. Install dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

4. Set local environment variables (PowerShell):

   ```powershell
   $env:SECRET_KEY = "replace-this-with-a-long-random-value"
   $env:ADMIN_USERNAME = "admin"
   $env:ADMIN_PASSWORD = "Choose-A-Strong-Local-Password"
   ```

   For a local academic demo, `ADMIN_PASSWORD` is supported. For a deployed site, use `ADMIN_PASSWORD_HASH` instead.

5. Start the website:

   ```powershell
   python app.py
   ```

6. Open `http://127.0.0.1:5000`.

The app creates a fresh local SQLite database at `instance/bloodconnect.db` the first time it runs. The donor database uploaded with the original terminal project is deliberately not included in this redesigned package.

## Configure a persistent PostgreSQL database

SQLite is useful for local development. A Vercel Function's local filesystem is not a persistent database, so configure managed PostgreSQL (for example, a Supabase PostgreSQL database) before accepting real registrations in production.

1. Create a PostgreSQL database with your chosen managed provider.
2. Copy its connection URI. Prefer an SSL-enabled connection string.
3. Set `DATABASE_URL` to that URI in your local environment or Vercel Project → Settings → Environment Variables.
4. Add `SECRET_KEY`, `ADMIN_USERNAME` and `ADMIN_PASSWORD_HASH` as environment variables.
5. Redeploy after changing environment variables.

The SQLAlchemy model creates the `donors` table and adds the `public_listing` consent column when needed. Existing older SQLite donor databases are not copied automatically; see the migration note below.

### Create the admin password hash

Run this in your activated environment and copy the printed hash into `ADMIN_PASSWORD_HASH`:

```powershell
python -c "from werkzeug.security import generate_password_hash; print(generate_password_hash('Replace-With-A-Strong-Password'))"
```

Do not commit `.env`, database files, credentials, or real donor data to GitHub.

## Deploy to Vercel

Vercel currently recognises Flask applications through the root `app.py` entry point and can deploy Flask with automatic framework detection. The included `vercel.json` intentionally avoids obsolete manual build/output settings.

1. Push the `BloodConnect` project folder to a new GitHub repository. Do not upload `instance/`, `.env`, or any `.db` file.
2. In Vercel, choose **Add New → Project**, import the repository and keep the root directory as `./`.
3. Before accepting real user data, add these environment variables in Vercel:
   - `DATABASE_URL` — managed PostgreSQL connection string.
   - `SECRET_KEY` — long random secret.
   - `ADMIN_USERNAME` — administrator username.
   - `ADMIN_PASSWORD_HASH` — Werkzeug password hash.
4. Deploy. No Node/npm build command is required for this Flask project.
5. Open the deployment URL and test registration, public listing consent, donor search and admin login.

Vercel may start in a temporary `/tmp` SQLite fallback if `DATABASE_URL` is not configured, so the site can render for a preview. That fallback is **ephemeral**: registrations can disappear across function instances or redeployments. Do not use it for real donor records. Configure PostgreSQL first.

## Existing donor database / data migration

The uploaded `blood_donor.db` was not bundled or read for personal records. The new package intentionally starts with a clean database. If you need to migrate donor data, do so only when you have authority and appropriate consent to process those records. Export the original table securely, review who has opted in to public directory display, and import into the PostgreSQL `donors` table with `public_listing` set to `FALSE` by default. Never set public consent automatically for existing records.

The original terminal implementation is retained under `legacy_terminal/` for reference. The web app does not call the CLI's `input()` or `print()` workflow.

If you need to transfer the original local donor data, an opt-in migration utility is included. Use it only when you are authorised to process those records:

```powershell
$env:BLOOD_DONOR_SQLITE_PATH = "C:\path\to\your\blood_donor.db"
$env:DATABASE_URL = "your-postgresql-connection-string"
python scripts/import_sqlite_to_postgres.py
```

The migration skips duplicate mobile numbers and imports every legacy record as **private** (`public_listing = false`). Re-enable public display only after obtaining explicit consent.

## Blood compatibility disclaimer

The compatibility table is the simplified red blood cell donor-to-recipient reference supplied in the original project. It is educational only. It is not medical advice and does not replace blood-bank testing, cross-matching, clinician assessment or local transfusion protocols.

## Academic project limitations

- Donor availability is self-reported and may become outdated.
- A public listing is not confirmation that a donor is eligible, contactable or clinically suitable.
- The platform does not arrange transfusions, verify identity, perform medical screening or act as a licensed blood bank.
- The age range (18–65) is retained from the original software validator and is not a medical eligibility determination.
- A production deployment needs operational policies, consent withdrawal workflow, backups, monitoring, a privacy notice and appropriate legal review before handling real personal information.

## Troubleshooting

- `npm.ps1 cannot be loaded`: this project does not need npm. Install Python requirements and run `python app.py`.
- `ModuleNotFoundError: flask`: activate the venv and run `python -m pip install -r requirements.txt`.
- `No module named psycopg`: install requirements again; the PostgreSQL driver is included.
- `500` on deployment: check Vercel Function logs and verify `DATABASE_URL` is a valid PostgreSQL URI and all required environment variables are configured.
- Admin login rejects a password: verify `ADMIN_USERNAME` and `ADMIN_PASSWORD_HASH` are set in the Production environment and redeploy.
