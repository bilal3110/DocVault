# DocVault — Secure Academic Document Storage & Sharing Platform

DocVault is a full-stack secure document storage, encryption, and permission-management platform built with **React.js**, **FastAPI**, and **PostgreSQL**. It enables students, faculty, and administrators to upload, encrypt, verify, organize, and selectively share academic files while enforcing server-side authorization and maintaining an immutable security audit trail.

---

## Problems It Solves

Standard file-sharing tools and basic web prototypes often suffer from critical security and access-control gaps when handling sensitive academic records (transcripts, certificates, assignments, and internal documents):

1. **Plaintext Storage & Exposure:** Files stored directly on disk or in browser storage can be read if storage is accessed directly.
2. **Client-Side-Only Access Control:** Relying on frontend UI checks allows attackers to bypass visibility or permission rules via API calls or developer tools (Broken Access Control / IDOR).
3. **Silent File Tampering or Corruption:** Without cryptographic authentication and hashing, modified or corrupted files can be served without detection.
4. **Unvalidated File Uploads:** Accepting files solely by filename extension exposes systems to spoofed file types, oversized payloads, path traversal, and executable/script uploads.
5. **Lack of Accountability:** Without centralized audit logs, failed logins, denied access attempts, integrity failures, and administrative changes cannot be traced.
6. **Over-Privileged Administration:** Administrators often receive unrestricted access to every private document instead of being scoped to account, role, and public-sharing governance.

---

## How DocVault Solves Them

DocVault follows a **defense-in-depth** modular monolith architecture where React handles presentation and FastAPI enforces all security, cryptography, and authorization decisions:

| Security Area | Implementation in DocVault |
|---|---|
| **Authentication & Sessions** | Passwords and optional document passwords are hashed with **Argon2id** (`pwdlib[argon2]`). Sessions use signed **HS256 JWTs** with unique `jti` identifiers that are revoked on logout in the `revoked_tokens` table. |
| **Role-Based Access Control (RBAC)** | Supports `student`, `faculty`, and `admin` roles resolved from the database on every request (forged JWT role claims are ignored). Only administrators can manage accounts, assign roles, toggle `can_upload` / `is_active`, and view audit logs. |
| **Fine-Grained Sharing & IDOR Protection** | Documents support `private` and `public` visibility. Owners can share private documents directly with specific users (`document_permissions`), protect public documents with an optional password, grant password-free direct access, and revoke access immediately. Administrators cannot download another user's private document unless explicitly granted access. |
| **Strict Upload Validation** | Validates allowed extensions (`.pdf`, `.png`, `.jpg`, `.jpeg`, `.docx`, `.xlsx`, `.pptx`, `.doc`, `.xls`, `.ppt`, `.txt`, `.csv`, `.md`), MIME types, file signatures (magic bytes) / UTF-8 text checks, dangerous prefixes (`MZ`, `\x7fELF`, `#!`, `<script`, `<svg`, `<html`), and the `2 MB` size limit (`MAX_UPLOAD_SIZE_BYTES`). Filenames are sanitized and stored under random UUID `.enc` names outside the web root. |
| **AES-256-GCM Envelope Encryption** | Every uploaded file is encrypted before touching disk using a fresh per-document 256-bit Data Encryption Key (DEK) wrapped by the server's `MASTER_ENCRYPTION_KEY` (KEK), with `document_id` bound as Additional Authenticated Data (AAD). |
| **SHA-256 Integrity Verification** | Computes the SHA-256 digest during upload, stores it in the database, and verifies both the AES-GCM authentication tag and SHA-256 digest before every download and on manual verification (`/api/documents/{id}/verify`). |
| **Immutable Audit Logging** | Records registration, login success/failure, logout, uploads, downloads, denied access, tampering/integrity failures, sharing updates, and admin actions in `audit_logs`. Ordinary users and administrators cannot modify or delete audit records. |

---

## Tech Stack

### Frontend
- **React** & **React DOM** — Component-based user interface
- **React Router DOM** — Protected and role-restricted routing (`/login`, `/dashboard`, `/admin/users`, `/admin/audit-logs`)
- **Vite** (`@vitejs/plugin-react`) — Development server (with `/api` & `/health` proxy) and production bundler
- **Tailwind CSS** (`@tailwindcss/vite`) & Custom CSS — Responsive layout and design system
- **Lucide React** — Interface iconography

### Backend
- **Python 3.14+** & **FastAPI** (`fastapi[standard]`) — REST API, dependency injection, OpenAPI/Swagger documentation
- **SQLAlchemy 2** & **Alembic** — ORM models, relational constraints, cascading deletes, and schema migrations
- **Pydantic Settings** — Environment configuration validation
- **Cryptography** (`AESGCM`) — AES-256-GCM envelope encryption
- **pwdlib[argon2]** — Argon2id password hashing
- **PyJWT** — JWT creation and validation
- **python-multipart** — Multipart file upload handling
- **Pytest** & **HTTPX** — Automated security, database, encryption, and API tests

### Database & Storage
- **PostgreSQL 16** (via `docker-compose.yml` with `psycopg` / `asyncpg`) — Primary relational database for users, roles, document metadata, sharing permissions, revoked tokens, and audit logs
- **SQLite** (`sqlite` / `aiosqlite`) — Supported for offline local development and automated test isolation
- **Private Filesystem Storage** (`backend/private_storage/`) — Encrypted `.enc` document payloads stored outside any public web directory

---

## Required Tools & Skills

### Tools Needed
- **Python 3.14+** and **[uv](https://docs.astral.sh/uv/)** (Python dependency and virtual environment manager)
- **Node.js** (v20+ / v24+ verified) and **npm**
- **Git** (version control)
- **Docker & Docker Compose** *(optional, recommended to run PostgreSQL 16 locally)*

### Technical Skills
- **Backend & Database:** Python, FastAPI, SQLAlchemy ORM, Alembic migrations, PostgreSQL / relational schema design
- **Frontend:** React.js (hooks, context API, protected routes), Fetch API (`FormData` uploads & Blob downloads), Vite
- **Application Security:** JWT authentication, Argon2id hashing, AES-256-GCM envelope encryption, SHA-256 integrity checks, RBAC, IDOR prevention, and secure file-upload validation
- **Testing:** `pytest` API/security testing and browser end-to-end verification

---

## Local Installation & Setup

### 1. Clone the Repository

```bash
git clone https://github.com/bilal3110/DocVault.git
cd DocVault
```

### 2. Start PostgreSQL *(Optional — Recommended)*

If Docker Desktop is running, start the PostgreSQL 16 container from the project root:

```bash
docker compose up -d
```

> **Offline / No-Docker Alternative:** You can point `DATABASE_URL` in `backend/.env` to `sqlite:///./docvault_dev.db` for local development without Docker.

### 3. Configure & Run the Backend

```bash
cd backend
```

1. Create your environment file from the example template:

   **PowerShell (Windows):**
   ```powershell
   Copy-Item .env.example .env
   ```
   **Bash (macOS/Linux):**
   ```bash
   cp .env.example .env
   ```

2. Edit `backend/.env` and generate strong secrets:
   - Generate `JWT_SECRET_KEY` (at least 32 characters):
     ```bash
     uv run python -c "import secrets; print(secrets.token_urlsafe(48))"
     ```
   - Generate `MASTER_ENCRYPTION_KEY` (32-byte base64 key):
     ```bash
     uv run python -c "import base64, os; print(base64.b64encode(os.urandom(32)).decode())"
     ```
   - Set `DATABASE_URL` to PostgreSQL (`postgresql+psycopg://docvault:docvault_dev_password@localhost:5432/docvault`) or SQLite (`sqlite:///./docvault_dev.db`).
   - Set `INITIAL_ADMIN_USERNAME`, `INITIAL_ADMIN_EMAIL`, `INITIAL_ADMIN_NAME`, and `INITIAL_ADMIN_PASSWORD` (used on first startup to seed the initial administrator account).

3. Install dependencies, run migrations, and start the FastAPI server:

   ```bash
   uv sync
   uv run alembic upgrade head
   uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```

   - API Base URL: `http://127.0.0.1:8000`
   - Interactive Swagger Docs: `http://127.0.0.1:8000/docs`

### 4. Configure & Run the Frontend

Open a new terminal in the project root:

```bash
cd frontend
npm install
npm run dev
```

- Frontend URL: `http://localhost:5173`
- Vite automatically proxies `/api` and `/health` requests to `http://127.0.0.1:8000` (configurable via `VITE_API_PROXY_TARGET`).
- Sign in using the initial administrator credentials configured in `backend/.env` (default in dev `.env`: `admin` / `admin`), then create `student`, `faculty`, or `admin` user accounts from **Registered users**.

---

## Verification Commands

### Backend Automated Test Suite

```bash
cd backend
uv run pytest -v
```

### Frontend Production Build

```bash
cd frontend
npm run build
```

---

## Project Structure

```text
DocVault/
├── docker-compose.yml          # PostgreSQL 16 service definition
├── backend/
│   ├── alembic/                # Database migration scripts
│   ├── app/
│   │   ├── api/                # FastAPI route handlers (auth, users, documents, sharing, admin)
│   │   ├── core/               # Config, DB engine/session, AES-256-GCM encryption, Argon2id & JWT
│   │   ├── middleware/         # Security headers & standardized error handlers
│   │   ├── models/             # SQLAlchemy ORM models
│   │   ├── schemas/            # Pydantic request/response schemas
│   │   └── services/           # Business logic, RBAC checks, and audit logging
│   ├── private_storage/        # Encrypted .enc files (gitignored)
│   ├── tests/                  # Pytest unit, security, migration, and integration tests
│   ├── .env.example            # Environment variable template
│   └── pyproject.toml          # Python dependencies & pytest configuration
└── frontend/
    ├── src/
    │   ├── api/                # Fetch API client, JWT handling, and admin endpoints
    │   ├── components/         # Auth layout, route guards, AppShell, and UI fields
    │   ├── context/            # AuthContext & DocumentContext
    │   ├── pages/              # Login, user document dashboard, admin users & audit logs
    │   └── styles/             # Global CSS design system
    ├── package.json
    └── vite.config.js          # Vite & API proxy configuration
```
