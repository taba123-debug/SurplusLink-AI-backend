# SurplusLink AI: backend

**The API for a B2B marketplace that helps bakeries sell surplus packaged stock to retailers before it expires.**

Bakeries list sealed biscuits, bread, cakes, pastries, rusks and buns they have left over. Retailers post what they need, see matching stock and make offers. An accepted offer reserves the stock, the buyer pays, and the seller confirms collection. It is built around the Pakistani market, with prices in rupees.

The web app is in [SurplusLink-AI-frontend](https://github.com/taba123-debug/SurplusLink-AI-frontend).

> This is a demonstration project. Payments are simulated, no money moves, and businesses are not verified.

## What it does

- **Accounts:** sign-up, login, logout and demo logins. A business is either a seller or a buyer.
- **AI extraction:** turns a plain-English description into listing or requirement fields. It never saves anything; the user reviews first.
- **Matching:** fixed rules on category, unit, city, quantity, shelf life and budget, so results are explainable.
- **Trading:** offers, stock reservation, simulated payment, pickup details and collection.
- **Reporting:** dashboard totals for each business.

## Business rules

- A seller's minimum price and pickup address are private. The address unlocks after payment.
- An offer reserves nothing. Accepting it reserves the stock, and two offers cannot take the same units.
- An unpaid deal expires after one hour and its stock is released.
- The buyer and the seller each pay a 2% fee.
- Money is stored as whole paisa (`14000` = Rs. 140).

## Tech stack

Python 3.12, FastAPI, PostgreSQL 17, SQLAlchemy, Alembic, Groq and Docker.

## Run it locally

You need Docker Desktop. No local Python or PostgreSQL is required.

```powershell
# New checkout only. Keep an existing .env.
Copy-Item .env.example .env
```

In `.env`, set `POSTGRES_PASSWORD`, a `JWT_SECRET` of at least 32 characters and, for AI, `GROQ_API_KEY`.

```powershell
docker compose up -d --build
docker compose exec api alembic upgrade head
docker compose exec api python -m app.seed
```

The API runs at `http://localhost:8000`, with interactive docs at `http://localhost:8000/docs`. `/health` checks the app and `/ready` checks the database.

```powershell
docker compose down
```

This keeps your data. **`docker compose down -v` deletes the database.**

## Using the API

Base path: `/api/v2`. Every response has the same shape: `{message, code, data, error}`. The older `/api/v1` returns the data without that wrapper.

Sign up with `POST /auth/register`, or use `POST /auth/demo` with `{"account_type": "SELLER"}` or `"BUYER"`. Send `Authorization: Bearer <access_token>` on private routes. Access tokens last 15 minutes and `POST /auth/refresh` renews them.

The full list of routes is in [docs/openapi.json](docs/openapi.json).

## Tests

```powershell
docker compose exec api pytest -q
```

Each run creates a temporary database and drops it afterwards. To check the live AI connection:

```powershell
docker compose exec api python -m app.ai_smoke
```

## Deploy

[render.yaml](render.yaml) describes the Render service; use it with a Neon database. Render asks for `DATABASE_URL` (starting `postgresql+psycopg://`), `GROQ_API_KEY`, `CORS_ORIGINS`, `DOCS_USERNAME` and `DOCS_PASSWORD`. Migrations and demo data run at startup.

## More documentation

- [Login and access control](docs/AUTH_DESIGN.md)
- [Database and ER diagram](docs/DATABASE.md)
- [Frontend integration](docs/FRONTEND_INTEGRATION.md)
