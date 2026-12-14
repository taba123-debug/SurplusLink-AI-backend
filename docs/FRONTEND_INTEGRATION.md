# Frontend integration (API v2)

Base URL: `/api/v2` (proxied to `http://localhost:8000` locally). The full contract is [openapi.json](openapi.json).

## Every response

```json
{"message": "Request completed.", "code": "OK", "data": {}, "error": null}
```

Success: read `data`. Failure: `data` is `null`; read `error.message`, and `error.details` for field errors (`location`, `type`).

| Status | What the screen does |
|---|---|
| `401` | Refresh once and retry. If refresh fails, go to login |
| `403` | Show `error.message` |
| `404` / `409` | Show `error.message` and reload the data |
| `422` | Mark the fields from `error.details` |
| `429` | Show `error.message` (login locked or AI limit) |
| `502` / `503` / `504` | AI or database unavailable: offer retry or manual entry |

## Login

| Call | Body |
|---|---|
| `POST /auth/register` | `full_name`, `email`, `password` (10+), `account_type`, `organization_name`, `city`, `area`, `address`, `phone` |
| `POST /auth/login` | `email`, `password` |
| `POST /auth/demo` | `account_type`: `SELLER` or `BUYER` |
| `POST /auth/refresh` | `refresh_token` |
| `POST /auth/logout` | `refresh_token` |
| `GET /auth/me` | none |

The first four return `access_token`, `refresh_token`, `expires_in`, `account_type`, `role`, `user`, `organization`.

- Send `Authorization: Bearer <access_token>`.
- Keep the access token in memory and the refresh token in `localStorage`.
- A refresh token works **once**. Share one refresh between parallel requests and browser tabs, or the session ends.
- Pick the dashboard from `account_type`.

## Screen to API

| Screen | Calls |
|---|---|
| Marketplace | `GET /lots`, `GET /lots/{id}` |
| Seller inventory | `GET /lots/mine`, `POST /lots`, `/lots/{id}/publish`, `/pause` |
| AI entry | `POST /ai/parse-lot`, `/ai/parse-requirement` |
| Buyer requirements | `GET/POST /requirements`, `/requirements/{id}/pause`, `/matches` |
| Offers | `GET /offers`, `POST /lots/{id}/offers`, `/offers/{id}/respond` |
| Deals | `GET /deals`, `/deals/{id}`, `/checkout`, `/payment`, `/pickup-details`, `/complete` |
| Payment | `POST /payments/mock/{id}/succeed` or `/fail` |
| Dashboard | `GET /dashboard/summary` |

Lists accept `limit` (1 to 100) and `offset` and return an array. Money is in paisa (`14000` = Rs. 140).
