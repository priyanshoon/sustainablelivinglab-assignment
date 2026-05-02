# SkillBridge API

Backend API for a prototype attendance management system with role-based access control and dual-token monitoring access.

## Tech stack

- FastAPI
- SQLAlchemy 2.x
- PostgreSQL (default) / SQLite (tests)
- JWT auth with `python-jose`
- Password hashing with `passlib` + bcrypt
- Package management and command execution with `uv`

## Live API base URL and deployment notes

- Live API base URL: `https://sustainablelivinglab-assignment-jloq.onrender.com`
- Live docs: `https://sustainablelivinglab-assignment-jloq.onrender.com/docs`
- Local base URL: `http://127.0.0.1:8000`
- Planned deployment target: Railway/Render/Fly with managed PostgreSQL.
- Deployment notes: app is currently deployed on Render; make sure Render environment variables include `DATABASE_URL`, `JWT_SECRET_KEY`, and `MONITORING_API_KEY`.

## Local setup (from scratch)

Assumption: only Python and pip are installed.

1. Clone the repo and enter it.
2. Create and activate a virtual environment.
3. Install dependencies.
4. Create `.env` from `.env.example`.
5. Run the API.

```bash
python -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -e .
cp .env.example .env
PYTHONPATH=. python -m uvicorn src.main:app --reload
```

Health check:

```bash
curl http://127.0.0.1:8000/health
```

## Environment variables

`.env.example` includes:

```env
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/skillbridge
JWT_SECRET_KEY=replace-with-a-long-random-secret
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=1440
MONITORING_API_KEY=monitoring-local-test-key
MONITORING_TOKEN_EXPIRE_MINUTES=60
```

## Database schema decisions

- `batch_trainers` is a many-to-many bridge so one trainer can teach many batches and one batch can have multiple trainers.
- `batch_invites` models join-by-token flows with expiry and one-time use (`used`) so student enrollment can be controlled and auditable.
- Monitoring Officer uses a dual-token model:
  - standard login JWT for normal identity/authentication
  - short-lived scoped monitoring JWT (`monitoring:read`) for monitoring endpoints only

## Authentication and authorization

- All protected endpoints extract JWT payload from `Authorization: Bearer <token>`.
- Role checks are enforced server-side and return `403` when caller role is not permitted.
- Missing/invalid/expired tokens return `401`.

### Token payload structures

1) Standard login token (`POST /auth/signup`, `POST /auth/login`)

```json
{
  "token_use": "login",
  "user_id": 123,
  "role": "student | trainer | institution | programme_manager | monitoring_officer",
  "iat": 1714620000,
  "exp": 1714706400
}
```

2) Monitoring scoped token (`POST /auth/monitoring-token`)

```json
{
  "token_use": "monitoring_readonly",
  "scope": "monitoring:read",
  "user_id": 456,
  "role": "monitoring_officer",
  "iat": 1714620000,
  "exp": 1714623600
}
```

### Monitoring token behavior

- `POST /auth/monitoring-token` requires:
  - valid Monitoring Officer login JWT in header
  - body `{ "key": "<MONITORING_API_KEY>" }`
  - `MONITORING_API_KEY` must match the value configured in backend environment variables (`.env` for local, platform secrets for deployed environments)
- `GET /monitoring/attendance` accepts only scoped monitoring token.
- It returns `401` if token is missing, expired, wrong role, wrong scope, or wrong token type.

### Where Monitoring Officers get `MONITORING_API_KEY`

- Local development: read it from your local `.env` (`MONITORING_API_KEY=...`).
- Staging/production: request it from admin/DevOps; it is stored in deployment secrets and should be shared only through secure channels.
- The sample value `monitoring-local-test-key` is for local testing only and must not be treated as a production secret.

## Seed data

Run:

```bash
PYTHONPATH=. uv run python -m src.seed
```

Seed script (`src/seed.py`) creates at least:

- 2 institutions
- 4 trainers
- 15 students
- 3 batches
- 8 sessions
- attendance records for seeded sessions
- additional users for institution, programme manager, and monitoring officer roles

The script is idempotent for core entities (safe to run multiple times).

## Test accounts (seeded)

All seeded accounts use password: `password123`

- Student: `student1@seed.local`
- Trainer: `trainer1@seed.local`
- Institution: `institution1@seed.local`
- Programme Manager: `pm@seed.local`
- Monitoring Officer: `mo@seed.local`

## Running tests

Run:

```bash
PYTHONPATH=. uv run pytest -q
```

Implemented required tests in `tests/test_api.py`:

1. Successful student signup and login with valid JWT assertions
2. Trainer creates a session with required fields
3. Student marks own attendance successfully
4. `POST /monitoring/attendance` returns `405`
5. Protected endpoint with no token returns `401`

At least two tests hit a real test database (SQLite).

## API endpoints and sample curl commands

Set base URL:

```bash
BASE_URL="https://sustainablelivinglab-assignment-jloq.onrender.com"
```

For local testing, switch to:

```bash
BASE_URL="http://127.0.0.1:8000"
```

### 0) Health

```bash
curl "$BASE_URL/health"
```

### 1) Auth

Signup:

```bash
curl -X POST "$BASE_URL/auth/signup" \
  -H "Content-Type: application/json" \
  -d '{"name":"Student A","email":"studA@example.com","password":"password123","role":"student"}'
```

Login:

```bash
curl -X POST "$BASE_URL/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email":"studA@example.com","password":"password123"}'
```

Store login token for later calls:

```bash
LOGIN_TOKEN="<paste token from /auth/login response>"
```

Monitoring scoped token:

```bash
MONITORING_API_KEY="monitoring-local-test-key" # replace with env-provisioned value

curl -X POST "$BASE_URL/auth/monitoring-token" \
  -H "Authorization: Bearer <MONITORING_OFFICER_LOGIN_TOKEN>" \
  -H "Content-Type: application/json" \
  -d "{\"key\":\"$MONITORING_API_KEY\"}"
```

Store scoped token for monitoring endpoint:

```bash
MONITORING_SCOPED_TOKEN="<paste token from /auth/monitoring-token response>"
```

### 2) Batches

Create batch (trainer/institution):

```bash
curl -X POST "$BASE_URL/batches" \
  -H "Authorization: Bearer <TRAINER_OR_INSTITUTION_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"name":"Batch X","institution_id":1}'
```

Create invite (trainer):

```bash
curl -X POST "$BASE_URL/batches/1/invite" \
  -H "Authorization: Bearer <TRAINER_TOKEN>"
```

Join batch (student):

```bash
curl -X POST "$BASE_URL/batches/join" \
  -H "Authorization: Bearer <STUDENT_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"token":"<INVITE_TOKEN>"}'
```

Batch summary (institution):

```bash
curl "$BASE_URL/batches/1/summary" \
  -H "Authorization: Bearer <INSTITUTION_TOKEN>"
```

### 3) Sessions

Create session (trainer):

```bash
curl -X POST "$BASE_URL/sessions" \
  -H "Authorization: Bearer <TRAINER_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"batch_id":1,"title":"Python Basics","date":"2026-05-01","start_time":"09:00:00","end_time":"10:30:00"}'
```

Session attendance list (trainer):

```bash
curl "$BASE_URL/sessions/1/attendance" \
  -H "Authorization: Bearer <TRAINER_TOKEN>"
```

### 4) Attendance

Mark attendance (student):

```bash
curl -X POST "$BASE_URL/attendance/mark" \
  -H "Authorization: Bearer <STUDENT_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"session_id":1,"status":"present"}'
```

### 5) Institution and programme summaries

Create institution:

```bash
curl -X POST "$BASE_URL/institutions" \
  -H "Content-Type: application/json" \
  -d '{"name":"New Institution"}'
```

Institution summary (programme manager):

```bash
curl "$BASE_URL/institutions/1/summary" \
  -H "Authorization: Bearer <PROGRAMME_MANAGER_TOKEN>"
```

Programme summary (programme manager):

```bash
curl "$BASE_URL/programme/summary" \
  -H "Authorization: Bearer <PROGRAMME_MANAGER_TOKEN>"
```

### 6) Monitoring

Monitoring attendance (scoped token only):

```bash
curl "$BASE_URL/monitoring/attendance" \
  -H "Authorization: Bearer <MONITORING_SCOPED_TOKEN>"
```

## Validation and error handling notes

- Pydantic request models enforce required fields and types; invalid payloads return `422`.
- Missing foreign references are handled with explicit `404` checks in route logic.
- Unauthorized role access returns `403`.
- Missing/invalid token returns `401`.
- `/monitoring/attendance` is GET-only; non-GET methods return `405`.

## Security notes

Current known issue:

- Monitoring API key is static and stored in `.env`, and token revocation is not implemented.

How to improve in production:

- Use a secrets manager and rotate keys with overlap windows.
- Store hashed API keys.
- Add `jti` plus denylist or token versioning for immediate revocation.

## What I would do differently with more time

- Add refresh tokens, explicit key rotation (`kid`), and revocation storage.
- Add integration tests against Postgres test container in CI.
- Add migration tooling (Alembic) and production-grade observability.

## Delivery status

- Fully working: authentication (signup/login), role-protected endpoints, batch/session/attendance workflows, monitoring dual-token flow, seed data script, and automated tests.
- Partially done: production hardening and CI/CD automation are still pending.
- Skipped for now: `CONTACT.txt`, `requirements.txt`, and production hardening work (key rotation, token revocation, and full observability stack).
