# Event Ticketing System

An event ticketing platform with VIP/Regular tickets, promo codes, unpaid-reservation expiry,
a refund policy and organizer revenue reports. The booking path is built so that **seats are never
oversold**, even under 50+ concurrent requests.

| Part                     | Stack                                                    | Docs                                     |
| ------------------------ | -------------------------------------------------------- | ---------------------------------------- |
| [`backend/`](backend/)   | FastAPI, PostgreSQL, Redis, Celery, async SQLAlchemy     | [backend/README.md](backend/README.md)   |
| [`frontend/`](frontend/) | React, Vite, Tailwind CSS                                | [frontend/README.md](frontend/README.md) |

## Quick start

```bash
# Backend: databases, API, worker (full steps in backend/README.md)
cd backend
docker compose up -d
python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt
cp .env.example .env
alembic upgrade head && python -m scripts.seed
uvicorn app.main:app --reload                            # http://localhost:8000/docs
celery -A app.core.celery_app worker -B --loglevel=info  # second terminal

# Frontend (third terminal)
cd frontend
npm install && cp .env.example .env
npm run dev                                              # http://localhost:5173
```

Demo login: `customer@ticketing.dev` / `organizer@ticketing.dev`, password `password123`.

## Where to look

- **Concurrency proof** (no overbooking): [backend/README.md#proof-no-overbooking](backend/README.md#proof-no-overbooking)
- **Refund policy:** [backend/README.md#refund-policy](backend/README.md#refund-policy)
- **Design decisions and trade-offs:** [backend/README.md#decisions](backend/README.md#decisions)
