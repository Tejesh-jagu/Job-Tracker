# JobTrack

A production-quality, multi-user job application tracking platform.

## Tech Stack

- **Frontend:** React 19, Vite, TypeScript, Tailwind CSS v4, shadcn/ui, React Router, Axios, Recharts
- **Backend:** Python 3.12+, FastAPI, SQLAlchemy 2, Pydantic v2, Alembic
- **Database:** PostgreSQL
- **Testing:** Pytest, Vitest, React Testing Library, Playwright

## Project Structure

```text
tracker/
├── .gitignore
├── README.md
├── backend/
│   ├── .env.example
│   ├── alembic.ini
│   ├── pyproject.toml
│   ├── requirements.txt
│   ├── alembic/
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/             # 0001..0005 PostgreSQL migrations
│   ├── app/
│   │   ├── main.py
│   │   ├── api/
│   │   │   ├── deps.py
│   │   │   ├── router.py
│   │   │   └── routes/           # auth, companies, applications, analytics, gmail, reminders, health
│   │   ├── core/                 # config, logging, security, encryption
│   │   ├── db/                   # base, session
│   │   ├── models/               # user, session, company, application, gmail, reminder
│   │   ├── repositories/         # user-scoped SQLAlchemy data access
│   │   ├── schemas/              # Pydantic v2 request/response schemas
│   │   └── services/             # business logic, schedulers, classifier, matcher
│   └── tests/                    # Pytest integration & unit suites
└── frontend/
    ├── .env.example
    ├── components.json
    ├── index.html
    ├── package.json
    ├── playwright.config.ts
    ├── tsconfig.json
    ├── tsconfig.app.json
    ├── tsconfig.node.json
    ├── vite.config.ts
    ├── e2e/
    │   └── smoke.spec.ts
    └── src/
        ├── App.tsx
        ├── index.css
        ├── main.tsx
        ├── api/                  # Axios client + typed API modules
        ├── components/           # layout, auth, applications, ui
        ├── context/              # AuthContext, ThemeContext
        ├── lib/utils.ts
        ├── pages/                # Dashboard, Applications, Companies, Reminders, Gmail, Login, Register, Status
        └── test/
            ├── setup.ts
            └── App.test.tsx
```

## Prerequisites (Windows PowerShell)

- **Python 3.12+** (`python --version`)
- **Node.js 22+ / npm** (`node --version`, `npm --version`)
- **PostgreSQL 16+** running locally on port `5432`

## 1. Database Setup (PostgreSQL)

Ensure the PostgreSQL service is running and create the `jobtrack` database (adjust the `psql.exe` path to match your installed PostgreSQL version):

```powershell
Get-Service -Name "*postgres*"
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -c "CREATE DATABASE jobtrack;"
```

## 2. Backend Setup (FastAPI + SQLAlchemy + Alembic)

Open a PowerShell terminal in `backend/`:

```powershell
cd e:\tracker\backend

# Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install Python dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt

# Configure environment variables
Copy-Item .env.example .env
```

Update `backend\.env` with your PostgreSQL credentials if different from the defaults:

| Variable | Default | Description |
| --- | --- | --- |
| `APP_NAME` | `JobTrack API` | Service display name |
| `APP_VERSION` | `0.1.0` | API semantic version |
| `ENVIRONMENT` | `development` | `development`, `test`, `staging`, or `production` |
| `DEBUG` | `true` | Enable debug logging and FastAPI debug mode |
| `API_V1_PREFIX` | `/api/v1` | Versioned API route prefix |
| `DATABASE_URL` | `postgresql+psycopg://postgres:postgres@localhost:5432/jobtrack` | SQLAlchemy PostgreSQL connection string |
| `DB_POOL_SIZE` | `5` | SQLAlchemy connection pool size |
| `DB_MAX_OVERFLOW` | `10` | Max overflow connections beyond pool size |
| `DB_ECHO` | `false` | Log SQL statements to stdout |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Allowed frontend origins (wildcards rejected) |
| `SESSION_EXPIRE_DAYS` | `7` | Server-side session lifetime in days |
| `SESSION_COOKIE_NAME` | `jobtrack_session` | HTTP-only session cookie name |
| `CSRF_COOKIE_NAME` | `jobtrack_csrf` | Double-submit CSRF cookie name |
| `COOKIE_SAMESITE` | `lax` | Cookie SameSite policy |
| `REMINDER_CHECK_ENABLED` | `true` | Enable scheduled overdue reminder checks |
| `REMINDER_CHECK_INTERVAL_SECONDS` | `300` | Reminder scheduler interval |
| `GMAIL_SYNC_ENABLED` | `true` | Enable scheduled Gmail incremental sync |
| `GMAIL_SYNC_INTERVAL_SECONDS` | `900` | Gmail incremental sync interval |

Run Alembic migrations:

```powershell
alembic upgrade head
```

Start the FastAPI development server (`localhost` matches `VITE_API_BASE_URL` and `GOOGLE_REDIRECT_URI` so cookies share the same host):

```powershell
uvicorn app.main:app --reload --host localhost --port 8000
```

Available health-check endpoints:
- `GET http://127.0.0.1:8000/health` (and `/api/v1/health`) — API liveness check
- `GET http://127.0.0.1:8000/health/db` (and `/api/v1/health/db`) — PostgreSQL readiness check (`SELECT 1`)
- `GET http://127.0.0.1:8000/docs` — Interactive OpenAPI documentation

## 3. Frontend Setup (React 19 + Vite + Tailwind CSS + shadcn/ui)

Open a second PowerShell terminal in `frontend/`:

```powershell
cd e:\tracker\frontend

# Install Node.js dependencies
npm install

# Configure environment variables
Copy-Item .env.example .env
```

Frontend environment variables (`frontend\.env`):

| Variable | Default | Description |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://localhost:8000/api/v1` | Backend API base URL for Axios |
| `VITE_APP_NAME` | `JobTrack` | Frontend application title |

Start the Vite development server:

```powershell
npm run dev
```

The frontend runs at `http://localhost:5173`.

## 4. Running Tests

### Backend (Pytest)

```powershell
cd e:\tracker\backend
.\.venv\Scripts\Activate.ps1
pytest
```

### Frontend Unit & Component Tests (Vitest + React Testing Library)

```powershell
cd e:\tracker\frontend
npm test
```

### Frontend End-to-End Tests (Playwright)

```powershell
cd e:\tracker\frontend
npx playwright install chromium
npm run test:e2e
```

## 5. Optional Gmail Integration Setup (Google Cloud & OAuth 2.0)

Gmail integration is **optional**. Live OAuth authorization and Gmail API synchronization require real Google Cloud OAuth 2.0 credentials—JobTrack does not bypass or simulate Google OAuth in production.

### Step 1: Create a Google Cloud Project & Enable Gmail API
1. Go to the [Google Cloud Console](https://console.cloud.google.com/) and create or select a project.
2. Navigate to **APIs & Services → Library**, search for **Gmail API**, and click **Enable**.

### Step 2: Configure the OAuth Consent Screen
1. Go to **APIs & Services → OAuth consent screen**.
2. Choose **External** (or **Internal** for Google Workspace organizations) and fill in the required app name (`JobTrack`) and support/developer contact email.
3. Under **Scopes**, add only the minimum required read-only scope:
   - `https://www.googleapis.com/auth/gmail.readonly`
4. While the app is in **Testing** publishing status, add your Gmail account(s) under **Test users** (Google restricts unverified apps to listed test users; moving to production for external users requires Google OAuth app verification because `gmail.readonly` is a restricted scope).

### Step 3: Create OAuth 2.0 Client Credentials
1. Navigate to **APIs & Services → Credentials → Create Credentials → OAuth client ID**.
2. Select **Web application**.
3. Under **Authorized JavaScript origins**, add:
   - `http://localhost:5173`
4. Under **Authorized redirect URIs**, add:
   - `http://localhost:8000/api/v1/gmail/callback`
5. Copy the generated **Client ID** and **Client Secret**.

### Step 4: Configure Backend Environment Variables
Generate a Fernet encryption key for encrypting refresh tokens at rest in PostgreSQL:

```powershell
cd e:\tracker\backend
.\.venv\Scripts\python.exe -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Add the values to `backend\.env`:

```env
FRONTEND_APP_URL=http://localhost:5173
GOOGLE_CLIENT_ID=your-google-client-id.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=your-google-client-secret
GOOGLE_REDIRECT_URI=http://localhost:8000/api/v1/gmail/callback
GMAIL_TOKEN_ENCRYPTION_KEY=your-generated-fernet-key
GMAIL_SYNC_ENABLED=true
GMAIL_SYNC_INTERVAL_SECONDS=900
```

> **Note:** Make sure both the frontend (`http://localhost:5173`) and `GOOGLE_REDIRECT_URI` (`http://localhost:8000/api/v1/gmail/callback`) use `localhost` consistently so the browser sends your `jobtrack_session` and `jobtrack_gmail_oauth_state` cookies on the OAuth callback. Gmail passwords are never requested or stored, and detected emails only create review suggestions—manual application statuses are never overwritten automatically.

