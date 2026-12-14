# Backend completion plan: authentication and access control

The single source for how login and access control work. The backend part is built and tested; "Changes from today" in section 5 is history.

**Decided:** no Redis in V1 (Postgres does that job). Login returns role, access token and refresh token in the response body. One business is one side, seller or buyer. New AI features come after launch.

## 1. Who is who

| Idea | Meaning | Stored in |
|---|---|---|
| User | A person who logs in | `users` |
| Organization (tenant) | A business that owns data | `organizations` |
| Side | `BAKERY` = seller, `RETAILER` = buyer | `organizations.business_type` |
| Role | `OWNER`, `MANAGER` can change things, `STAFF` only reads | `organization_memberships.role` |

One login for everyone. Sign-up creates an `OWNER`. There are no staff invitations and no admin in V1.

## 2. Tokens

| Token | What it is | Life |
|---|---|---|
| Access token (AT) | Signed JWT: user, organization, session id, expiry | 15 minutes |
| Refresh token (RT) | Long random string. Only its SHA-256 hash is stored | 7 days, replaced on every use |

Response of register, login, demo and refresh:

```json
{
  "access_token": "...",
  "refresh_token": "...",
  "token_type": "bearer",
  "expires_in": 900,
  "account_type": "SELLER",
  "role": "OWNER",
  "user": {"id": "...", "full_name": "...", "email": "..."},
  "organization": {"id": "...", "name": "...", "city": "..."}
}
```

The frontend uses `account_type` to pick the dashboard. It keeps the AT in memory and the RT in `localStorage`. A script injected into the page could read the RT; rotation and reuse detection limit that. An `HttpOnly` cookie can replace it after launch.

## 3. Endpoints under `/auth`

| Endpoint | Body | Does |
|---|---|---|
| `POST /register` | name, email, password, business details, account type | Creates user, organization and membership in one transaction, returns tokens |
| `POST /login` | email, password | Returns tokens |
| `POST /demo` | account type | Logs in a seeded demo account. Only when `DEMO_MODE=true` |
| `POST /refresh` | refresh token | Old RT is marked used, returns a new pair |
| `POST /logout` | refresh token | Revokes the whole session |
| `GET /me` | none (needs AT) | Current user, organization, role |

## 4. Flow

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as API
    participant D as Postgres
    B->>A: login (email, password)
    A->>D: find user, check password hash
    A->>D: save hash of refresh token
    A-->>B: AT + RT + account type + role
    B->>A: request with Bearer AT
    A->>D: session alive? user, business, membership active?
    A-->>B: data
    Note over B,A: AT expires, API answers 401
    B->>A: refresh (RT)
    A->>D: mark old RT used, save new one
    A-->>B: new AT + new RT
    B->>A: logout (RT)
    A->>D: revoke session
```

Because every request checks the session, logout works immediately.

## 5. Access control

Three checks, in order: **logged in** (`401`), **right side and role** (`403`), **owns the record** (`403`).

Dependencies to create in `app/api/dependencies.py`: `get_identity` (from the AT), `require_seller`, `require_buyer`. The last two take `OWNER` or `MANAGER` for changes.

| Access | Routes |
|---|---|
| Public | `/health`, `/ready`, `/ping`, `GET /lots`, `GET /lots/{id}`, the `/auth` routes except `/me` |
| Any logged-in user | `/auth/me`, `GET /organizations`, `/organizations/{id}`, `/organizations/me`, `GET /requirements`, `/requirements/{id}`, `GET /offers`, `/offers/{id}`, `GET /deals`, `/deals/{id}`, `/deals/{id}/payment`, `/deals/{id}/pickup-details`, `/dashboard/summary`, `POST /deals/{id}/cancel` |
| Seller | `POST /lots`, `PATCH /lots/{id}`, publish, pause, `GET /lots/mine`, `/lots/{id}/matching-buyers`, `POST /offers/{id}/respond`, `/deals/{id}/complete`, `/ai/parse-lot` |
| Buyer | `POST /requirements`, `PATCH /requirements/{id}`, pause, `/requirements/{id}/matches`, `POST /lots/{id}/offers`, `/offers/{id}/withdraw`, `/deals/{id}/checkout`, `/payments/mock/{id}/succeed` and `/fail`, `/ai/parse-requirement` |

Ownership rules for offers, deals and payments already exist in the services. Keep them.

Changes from today:

- Nothing checks `business_type`, so a buyer can create a listing.
- Requirements and organizations are public today. They move behind login, and a buyer sees only their own requirements.
- Remove the `X-Demo-*` headers, `require_demo`, `/demo/identities`, `/demo/organizations` and `/demo/metadata`.

## 6. Database changes (one Alembic migration)

| Table | Change |
|---|---|
| `users` | add `password_hash` (nullable), `failed_login_count` (default 0), `locked_until` |
| `refresh_tokens` (new) | `id`, `user_id`, `organization_id`, `session_id`, `token_hash` (unique), `expires_at`, `used_at`, `revoked_at`, `created_at` |
| `ai_usage` (new) | `user_id`, `day`, `count`, unique per user and day |

## 7. What happens without Redis

| Job | Now done by |
|---|---|
| Store sessions | `refresh_tokens` table |
| Two refreshes at once | Row lock (`SELECT ... FOR UPDATE`) |
| Block after 10 wrong passwords, 15 minutes | Columns on `users` |
| Daily AI limit: 20 per user, 50 for demo accounts, 200 total | `ai_usage` table |
| Delete expired tokens | On each login, for that user |

## 8. Error answers

| Case | Answer |
|---|---|
| Wrong email or password | `401`, same message |
| Missing, expired or edited AT | `401` |
| Email already registered | `409` |
| Too many wrong passwords or AI calls | `429` |
| Old RT used again | `401`, and the session is revoked |
| Wrong side or role | `403` |

## 9. Build order

Run the tests after each step.

- [x] 1. Settings (`JWT_SECRET` required, token lifetimes) and packages `pyjwt`, `argon2-cffi`, `email-validator`
- [x] 2. Models and migration
- [x] 3. Password and token functions, with their tests
- [x] 4. `/auth` routes, with tests for register, login, refresh, reuse and logout
- [x] 5. Swap demo headers for the AT on every route; move the existing tests to tokens
- [x] 6. `require_seller` and `require_buyer`, with a test for each refused case
- [x] 7. Let `APP_ENV=production` work
- [x] 8. Release stock from unpaid deals automatically
- [x] 9. AI daily limits
- [x] 10. Demo listings renew themselves

**Done when:** all tests pass, `alembic check` is clean, one business cannot read another's private data, and register → listing → offer → payment → collection works with tokens.

Then: frontend login screens, then deploy (Vercel, Render, Neon).
