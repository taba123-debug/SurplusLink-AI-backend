# SurplusLink V1: login and go-live plan

Written 14 December 2026. This is a plan, not a record of finished work. Tick a box only after you have seen it work.

## Goal

A visitor opens one public link and can either sign up with their own business or click **Try the demo**. They can then complete the whole flow: listing → AI extraction → match → offer → accept → simulated payment → collection.

**In V1:** sign-up, login, logout, access and refresh tokens, the complete buyer and seller flow, AI limits, free hosting.

**Not in V1:** real payments, email verification, password reset, live updates (SSE), counter-offers, staff invitations, an admin panel. Don't start these until V1 is live.

## Where things stand

| Area | State |
|---|---|
| Marketplace flow | Passed through the API with live AI on 6 December 2026 |
| Same flow in a browser | Passed on 19 October 2026 with manual entry; the AI was failing then |
| Login | Doesn't exist. Visitors pick a demo business, and the app sends `X-Demo-*` headers |
| Hosting | Nothing deployed |
| Tests for the current commit | Not run yet (Docker was not starting) |

## Frozen V1 scope (14 December 2026)

Don't add features to V1 after this date. New ideas go to "After V1".

**Keep:** list stock (AI or manual), publish or pause; post a requirement and see matches; make, accept or reject an offer; simulated payment, pickup details, confirm collection; dashboard totals.

**Build:** sign-up, login, logout and "Try the demo"; release of stock from unpaid deals; daily AI limits; demo listings that renew themselves; a landing page that opens without the backend.

**Hide or fix in the UI:** admin page, empty analytics charts, "Verified suppliers only" filter, listing photos, counter-offer (already hidden).

**After launch:** real payments, counter-offers, editing listings or requirements, withdrawing offers, a cancel button, email verification, password reset.

## Decisions

Login, tokens, access control and database changes are in [AUTH_DESIGN.md](AUTH_DESIGN.md). V1 uses no Redis.

| Topic | Choice |
|---|---|
| API address in the browser | `/api/...` on the frontend's own domain |
| Payments | Simulated everywhere and labelled |
| Hosting | Vercel (frontend), Render (API), Neon (Postgres) |

---

## Phase 0: Working baseline (1 hour)

- [ ] Quit Docker Desktop. **Never click "Reset to factory defaults"**: it deletes your local databases.
- [ ] Clear the leftover Docker files, then open Docker again:

```powershell
Rename-Item "$env:LOCALAPPDATA\Docker\run" "run-old"
```

- [ ] Run the backend checks from `C:\SurplusLink-AI-backend`:

```powershell
docker compose up -d --build
docker compose exec api alembic upgrade head
docker compose exec api python -m app.seed
docker compose exec api pytest -q
docker compose exec api python -m app.ai_smoke
```

- [ ] Get the latest frontend. Your local copy is one commit behind:

```powershell
git -C C:\SurplusLink-AI-frontend pull --ff-only
```

- [ ] Create a branch named `feat/auth-redis` in both repos.

**Done when:** the tests pass and the AI check prints `LIVE_SMOKE_PASSED`. Write down the real test count.

---

## Phase 1: Backend (login and go-live items)

Follow the build order in [AUTH_DESIGN.md](AUTH_DESIGN.md), section 9.

---

## Phase 2: Frontend login (Day 2)

### 2.1 One address for the API

- [ ] In `vite.config.ts`, proxy `/api` to `http://localhost:8000` for local work.
- [ ] Set `VITE_API_BASE_URL=/api/v2` and read `data` from each response. See [FRONTEND_INTEGRATION.md](FRONTEND_INTEGRATION.md).
- [ ] Stop tracking `.env` and add it to `.gitignore`. It holds no secrets today, but it could later.

### 2.2 Session

- [ ] Create `src/store/useSessionStore.ts` with the AT, user, business and role. Keep the AT in memory and save only the refresh token to `localStorage`.
- [ ] Keep the names `currentOrg` and `currentRole`, so the 15 other files using `useDemoStore` need only small changes.
- [ ] In `httpMarketplaceApi.ts`, send the AT instead of the demo headers.
- [ ] On a 401, refresh once and repeat the request. If several requests fail together, they must share one refresh. Use `navigator.locks` so two tabs don't refresh at the same moment.
- [ ] When the page loads, try a refresh to restore the login.
- [ ] On logout, clear the saved query data.

### 2.3 Pages

- [ ] Replace the business picker in `LoginPage.tsx` with email and password, plus **Try as buyer** and **Try as seller** buttons.
- [ ] Add `/register`.
- [ ] Make `WorkspaceLayout.tsx` send logged-out visitors to login, then back to the page they wanted.
- [ ] Replace `RoleSwitcher` with an account menu containing logout.
- [ ] **Fix `providers.tsx`.** Today the whole site, including the landing page, waits for the backend. The landing page must open immediately, even while the API is asleep.
- [ ] Show "The demo is waking up, this can take a minute" on slow requests. Raise the 60-second timeout to 90 seconds.
- [ ] Hide the admin page and its links, the empty analytics charts, the "Verified suppliers only" filter and listing photos. Keep counter-offer hidden.
- [ ] Show a small "Payments are simulated" label in the workspace and at checkout.
- [ ] Add `vercel.json`. The API line must come first:

```json
{
  "rewrites": [
    { "source": "/api/:path*", "destination": "https://YOUR-API.onrender.com/api/:path*" },
    { "source": "/(.*)", "destination": "/index.html" }
  ]
}
```

### 2.4 Full test in a browser

Use two new accounts in two browsers, not the demo accounts.

- [ ] Seller signs up, describes stock, the AI fills the form, seller reviews and publishes.
- [ ] Buyer signs up, describes a need, sees the match, sends an offer.
- [ ] Seller accepts. Buyer pays (simulated). Pickup details unlock. Seller confirms collection.
- [ ] Both dashboards show the right numbers.
- [ ] Refreshing any page keeps you logged in. Logout works.
- [ ] The buyer can't open the seller's private pages.
- [ ] Everything works at phone width.
- [ ] `npm run build`, `npm run lint` and `npm test` pass.

**Done when:** every step works with live AI and no errors in the console.

---

## Phase 3: Deploy (Day 3)

### 3.1 Prepare the backend

- [ ] Add a `production` stage as the **last** stage in the `Dockerfile`: no test packages, no reload, not running as root, listening on `0.0.0.0:$PORT`.
- [ ] Set `target: development` in `compose.yml`, so local work still uses the old stage.
- [ ] On startup, run the migrations, then the demo data, then the API.
- [ ] Raise the 3-second database timeout to 10 seconds in `app/db/session.py` and `alembic/env.py`, because a sleeping Neon database needs time to wake.
- [ ] Test the production image locally before deploying.
- [ ] Merge `feat/auth-redis` in both repos and push.

### 3.2 Create the services

Enter secrets only on the hosting sites. Never put them in chat, in code or in this file.

1. [ ] **Neon:** create a database. Copy its URL and change the start to `postgresql+psycopg://`.
2. [ ] **Render:** create a Docker web service from the backend repo, near the Neon region, with health check path `/health`.

```env
APP_ENV=production
DOCS_USERNAME=<choose one>
DOCS_PASSWORD=<long random password>
DEMO_MODE=true
DEBUG=false
DATABASE_URL=<Neon URL>
POSTGRES_PASSWORD=<any random text; required, but not used with DATABASE_URL>
JWT_SECRET=<new random value, different from local>
GROQ_API_KEY=<key>
AI_MODEL=openai/gpt-oss-120b
AI_REASONING_EFFORT=low
CORS_ORIGINS=<your Vercel URL, with no / at the end>
```

> `APP_ENV=production` works only after step 1.5. The current code blocks the marketplace in production mode.

3. [ ] Put the real Render URL in `vercel.json` and push.
4. [ ] **Vercel:** import the frontend repo. Set `VITE_API_BASE_URL=/api/v2` and `VITE_DATA_PROVIDER=http`.

### 3.3 Check the live site

- [ ] `/ready` on the Render URL responds without an error.
- [ ] Repeat the full browser test from 2.4 on the live link, then again on your phone.
- [ ] Refreshing an inner page doesn't give a 404.
- [ ] Wait 20 minutes, then open the link. The landing page must load immediately, and the demo must wake up with a clear message.

### Free plan limits

| Service | Limit |
|---|---|
| Render | Sleeps after 15 minutes idle; 750 hours a month shared by all your free services |
| Neon | 1 GB per project; sleeps after 5 minutes idle and wakes itself |
| Vercel | Personal, non-commercial use only |


---

## Phase 4: Show it (2 hours)

- [ ] Rewrite both READMEs: what it does, live link, screenshots, how to run it, what is simulated. Remove the old "AI is blocked" note from the frontend README.
- [ ] Make the frontend repo public. First check the author email on each commit, because those become visible too.
- [ ] In the portfolio, add the live URL to `demo` for `surplus-ai` in `app/data/projects.ts`, add screenshots, and update the limitations text.
- [ ] Add a **Live demo** button to the portfolio. The `demo` value is stored today but never shown.
- [ ] Add the project to your resume with the live and GitHub links.

## V1 is finished when

- [ ] A stranger can open the link and finish the demo without your help.
- [ ] A new user can sign up, log out and log back in.
- [ ] One business can't see another's private data, and a test proves it.
- [ ] Live AI works, has limits, and manual entry works when it fails.
- [ ] All tests pass on the deployed commit.

## Be ready to explain

1. Why are there two tokens, and what is the risk of keeping the RT in `localStorage`?
2. What happens if someone steals an RT?
3. Why does logout work immediately, and what does that cost on each request?
4. What happens when two accepted offers compete for the same stock?
5. Why is AI output checked against the source text and never saved automatically?
6. What happens if Groq or the database is down?

## After V1

In this order: email verification and password reset → live updates with SSE → payments in test mode.

---

## Prompts to start each phase

Open `C:\SurplusLink-AI-backend` in Claude Code and paste one at a time.

**Phase 0**
> Read docs/V1_LIVE_PLAN.md. Do Phase 0 only. Report the real test and AI results. Don't change application code.

**Phase 1**
> Read docs/V1_LIVE_PLAN.md. Build Phase 1 one section at a time, in order. Run the tests after each section and explain each change simply, so I can explain it in an interview. Don't commit or push without asking.

**Phase 2** (open `C:\SurplusLink-AI-frontend`)
> Read C:\SurplusLink-AI-backend\docs\V1_LIVE_PLAN.md. Build Phase 2 in order. Check every page in a browser. Don't commit or push without asking.

**Phase 3**
> Read docs/V1_LIVE_PLAN.md. Do section 3.1 and test the production image locally. Then guide me through 3.2 one step at a time. I will enter all secrets myself.
