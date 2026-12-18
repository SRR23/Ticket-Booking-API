# Event Ticketing API

Backend for an event ticketing platform that prevents overbooking, auto-expires
unpaid reservations, supports VIP/Regular tickets with promo codes, handles
refunds, and reports organizer revenue after a 10% platform fee.

> Work in progress — this README grows with each feature.

## Tech stack

| Layer            | Technology                         |
| ---------------- | ---------------------------------- |
| API              | FastAPI (Swagger at `/docs`)       |
| Database         | PostgreSQL 16 + SQLAlchemy 2 async |
| Migrations       | Alembic                            |
| Background jobs  | Celery + Redis (broker)            |
| Auth             | JWT (PyJWT) + bcrypt               |
| Tests            | pytest + httpx                     |

## Project structure

```
app/
  main.py            FastAPI app, middleware, router registration
  core/              settings (config.py), Celery app
  db/                declarative Base, async engine/session
  models/            SQLAlchemy ORM models
  schemas/           Pydantic request/response models
  api/v1/            HTTP routers (thin: validate -> call service -> respond)
  services/          business logic (booking, payment, refund, revenue)
  tasks/             Celery tasks (reservation expiry)
alembic/             database migrations
tests/               pytest suite
scripts/             utility scripts (e.g. concurrent booking load test)
```

Rule of thumb: routers never contain business logic; services own transactions.

## Setup

Prerequisites: Python 3.10+, Docker + Docker Compose.

All commands below are run from the `backend/` directory.

```bash
cd backend

# 1. Start PostgreSQL (host port 5433) and Redis (host port 6380)
docker compose up -d

# 2. Create a virtual environment and install dependencies
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env

# 4. Apply database migrations
alembic upgrade head

# 5. Run the API
uvicorn app.main:app --reload
```

- Swagger UI: http://localhost:8000/docs
- Health check: http://localhost:8000/api/v1/health

Background worker (needed for reservation expiry):

```bash
celery -A app.core.celery_app worker --loglevel=info
celery -A app.core.celery_app beat --loglevel=info
```

> Ports 5433/6380 are used instead of the defaults so the containers don't
> clash with a locally installed PostgreSQL/Redis.
