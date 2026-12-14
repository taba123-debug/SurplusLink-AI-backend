# SurplusLink day planner: learn, test, ship

Run every command yourself, from `C:\SurplusLink-AI-backend`. The feature list is frozen in [V1_LIVE_PLAN.md](V1_LIVE_PLAN.md).

## The daily loop (same every day)

1. **Start:** `docker compose up -d`, then `docker compose ps`.
2. **Pick one block** below. Only one.
3. **Predict** what will happen, then run it.
4. **Check:** read `docker compose logs --tail=20 api` and find your request.
5. **Read the code** that handled it.
6. **Write 3 lines** in the log at the bottom: what I did, what surprised me, what is next.
7. **Stop:** `docker compose down` (keeps data). Never add `-v`, which deletes it.

## Today

| Block | Time | Goal |
|---|---|---|
| A | 1 h | Understand the Docker setup |
| B | 3 h | Test the features one by one |
| C | 1.5 h | Run the production image |
| D | Rest of the day | Login and sign-up screens in the frontend |

The backend login is built. The public link still needs the login screens.

## Block A: Docker

| Piece | What it is here |
|---|---|
| `Dockerfile` | Recipe for the API image. Stages: `uv` → `tooling` → `development` or `production` |
| `compose.yml` | Runs two containers together: `db` and `api` |
| `db` | PostgreSQL 17. On your laptop it is port 15432; containers use `db:5432` |
| `api` | FastAPI on port 8000. Your code folders are mounted in, so edits reload |
| `postgres_data` | Volume that holds the database. Survives `down` |
| `.env` | Settings and secrets. Never committed, never copied into the image |

```powershell
docker compose up -d --build
```

```powershell
docker compose ps
```

```powershell
docker compose logs --tail=50 api
```

```powershell
docker compose exec db psql -U surpluslink -d surpluslink -c "\dt"
```

First time only, or after a schema change:

```powershell
docker compose exec api alembic upgrade head
```

```powershell
docker compose exec api python -m app.seed
```

- [ ] I can say why the API connects to `db` and not `localhost`
- [ ] I can say what `down` keeps and what `down -v` deletes
- [ ] I can say why `pyproject.toml` is copied before the code (layer caching)

## Block B: Features, one by one

Open http://localhost:8000/docs. All routes are `/api/v2`; results are inside `data`. Click a route → **Try it out** → paste → **Execute**.

The page first asks for `DOCS_USERNAME` and `DOCS_PASSWORD` from your `.env`.

1. Run `POST /auth/demo` with `{"account_type": "SELLER"}` and copy the `access_token`.
2. Click **Authorize**, paste the token under **HTTPBearer**, and confirm.
3. To act as the buyer, repeat with `"BUYER"` and authorize again with the new token.

Tokens last 15 minutes. If you get `401`, log in again.

Write down each `id` you get back. Later steps need it.

| Done | # | Feature | Who | Route | Expect |
|---|---|---|---|---|---|
| [ ] | 1 | API alive | none | `GET /ping` | 200 |
| [ ] | 2 | My business (after login) | Seller | `GET /organizations/me` | 200 |
| [ ] | 3 | AI reads a listing | Seller | `POST /ai/parse-lot` (body 1) | Filled fields, nothing saved |
| [ ] | 4 | Create a draft | Seller | `POST /lots` (body 2) | 201, `DRAFT` |
| [ ] | 5 | Publish | Seller | `POST /lots/{id}/publish` | `ACTIVE` |
| [ ] | 6 | My listings | Seller | `GET /lots/mine` | Includes the reserve price |
| [ ] | 7 | Marketplace | none | `GET /lots` | No reserve price |
| [ ] | 8 | Post a requirement | Buyer | `POST /requirements` (body 3) | 201 |
| [ ] | 9 | Matches for buyer | Buyer | `GET /requirements/{id}/matches` | Your lot |
| [ ] | 10 | Buyers for seller | Seller | `GET /lots/{id}/matching-buyers` | Your requirement |
| [ ] | 11 | Send an offer | Buyer | `POST /lots/{id}/offers` (body 4) | 201, `PENDING` |
| [ ] | 12 | Accept | Seller | `POST /offers/{id}/respond` (body 5) | A deal appears |
| [ ] | 13 | Address is locked | Buyer | `GET /deals/{id}/pickup-details` | 403 |
| [ ] | 14 | Checkout | Buyer | `POST /deals/{id}/checkout` | `PENDING`, gives `payment_id` |
| [ ] | 15 | Simulated payment | Buyer | `POST /payments/mock/{payment_id}/succeed` | `SUCCEEDED` |
| [ ] | 16 | Address unlocks | Buyer | `GET /deals/{id}/pickup-details` | 200 |
| [ ] | 17 | Confirm collection | Seller | `POST /deals/{id}/complete` | `COMPLETED` |
| [ ] | 18 | Dashboard | Seller | `GET /dashboard/summary` | New totals |

Body 1 (set `reference_date` to today):

```json
{"description": "200 sealed biscuit packs in Gulberg Lahore, asking Rs. 140 per pack, expiry in 45 days", "reference_date": "2026-12-14", "timezone": "Asia/Karachi"}
```

Body 2 (money is in paisa: 14000 = Rs. 140):

```json
{"product_name": "Test biscuit packs", "category": "biscuits", "description": "Sealed biscuits for testing", "quantity_total": 200, "unit": "pack", "asking_unit_price_minor": 14000, "min_unit_price_minor": 11000, "minimum_order_quantity": 10, "packaging_type": "sealed", "storage_type": "ambient", "expiry_date": "2027-01-31", "city": "Lahore", "pickup_area": "Gulberg", "pickup_address": "Test address", "pickup_deadline": "2026-12-28T12:00:00Z", "resale_confirmed": true, "information_confirmed": true, "status": "DRAFT"}
```

Body 3:

```json
{"title": "Need biscuits", "original_description": "150 biscuit packs in Lahore", "category": "biscuits", "required_quantity": 150, "unit": "pack", "max_total_budget_minor": 2000000, "min_shelf_life_days": 30, "city": "Lahore"}
```

Body 4:

```json
{"requirement_id": "PASTE_REQUIREMENT_ID", "quantity": 150, "offered_unit_price_minor": 12000}
```

Body 5:

```json
{"action": "ACCEPT"}
```

Then break it on purpose:

- [ ] Buyer token on `POST /lots/{id}/publish` (403)
- [ ] Register your own seller account, log in, refresh, log out, then call `GET /auth/me` (401)
- [ ] Use an old refresh token twice (session ends)
- [ ] Offer more units than are available
- [ ] Accept the same offer twice (still only one deal)

Finally, run all the automated tests:

```powershell
docker compose exec api pytest -q
```

Code map: routes in `app/api/v1/`, rules in `app/services/`, tables in `app/models/marketplace.py`.

## Block C: Production image

```powershell
docker build --target production -t surpluslink-prod .
```

```powershell
docker run -d --name surpluslink-prodcheck --network surpluslink-ai-backend_default --env-file .env -e APP_ENV=production -p 127.0.0.1:8010:8000 surpluslink-prod
```

```powershell
docker logs surpluslink-prodcheck
```

```powershell
curl.exe http://127.0.0.1:8010/ready
```

```powershell
curl.exe http://127.0.0.1:8010/api/v1/lots
```

The last one lists listings: production mode now serves the marketplace.

```powershell
docker rm -f surpluslink-prodcheck
```

- [ ] I can name three differences from development: no test packages, no reload, not running as root
- [ ] I read `app/start.py` and can say what happens before the server starts

## Log

| Date | Did | Surprised by | Next |
|---|---|---|---|
| | | | |
