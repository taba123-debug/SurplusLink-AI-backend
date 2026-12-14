# Backend API, AI and database audit

Verified on 6 December 2026. This report describes the current code and actual
checks, including the remaining requirements for a production deployment.

## Verification results

- Full PostgreSQL-backed regression suite: **103 passed**, no failures/skips,
  one upstream TestClient/HTTPX deprecation warning.
- OpenAPI parity: **38 operations per API version**, all v2 success DTOs typed
  and failure DTOs declared.
- Both real hosted extraction smoke cases passed with the configured model.
- Complete live-AI v2 HTTP marketplace demonstration: **COMPLETED**.
- Direct PostgreSQL verification: 150 sold, 0 reserved, 50 available,
  payment SUCCEEDED, four deal events.
- Test cleanup verified: generated per-run databases were removed; the existing
  `surpluslink_test` database remained.
- Alembic current: `4191df3243ce (head)`; no new upgrade operations detected.

## Response contract and architecture

All 38 application operations are available in both `/api/v1` and `/api/v2`.
V1 retains its resource payloads. V2 validates each resource DTO inside
`BaseResponse[T]`, with `message`, `code`, `data`, and `error`. Creation uses
HTTP 201 / `CREATED`; other successful operations use `OK`. Failures use the
same outer shape, `data: null`, and typed error details. Infrastructure probes
`/health` and `/ready` retain their small existing DTOs.

The router adapter reuses the original endpoints, request signatures,
dependencies, authorization and service calls. No second business implementation
or database is introduced for v2. Every operation has a declared output DTO,
including the previously untyped demo metadata endpoint. OpenAPI describes all
success envelopes and failure DTOs; tests compare every v1/v2 operation.

```mermaid
flowchart TD
    HTTP[HTTP request and input DTO] --> Identity[Membership and role dependencies]
    Identity --> Routes[Shared endpoint functions]
    Routes --> Services[Catalog and marketplace services]
    Services --> DB[Request session, row locks and PostgreSQL constraints]
    Routes --> AI[AI extraction adapter]
    AI --> Groq[Groq hosted inference]
    Groq --> Grounding[Schema validation and source evidence]
    Grounding --> Review[Review-required draft, no persistence]
    DB --> Output[Public or private resource DTO]
    Review --> Output
    Output --> Envelope[Typed v2 base response]
```

## Operation inventory

Paths below are relative to either API version. Lists use the existing limit
and offset query parameters where supported. Demo marketplace access remains
disabled outside development/demo mode; public organization summaries remain
available. Private operations also require active membership and the existing
OWNER/MANAGER or read-only STAFF permissions.

| Area | Operations | Main checks and database effects |
|---|---|---|
| Probes | `GET /ping`, plus unversioned `/health`, `/ready` | Health independent of DB; readiness executes SELECT 1; safe unavailable errors |
| Demo context | `GET /demo/identities`, `/demo/organizations`, `/demo/metadata` | Fictional identities; typed metadata; no credentials exposed |
| Organizations | `GET /organizations`, `/organizations/me`, `/organizations/{id}` | Active organizations, membership, private contacts filtered from public DTOs |
| Lot creation and lists | `POST /lots`; `GET /lots`, `/lots/mine`, `/lots/{id}` | Whole quantities, money/date validation, owner context, public eligibility/privacy; creation inserts a lot |
| Lot editing and state | `PATCH /lots/{id}`; `POST /lots/{id}/publish`, `/lots/{id}/pause` | Ownership, locked fresh state, confirmation flags, date eligibility; reserved/sold stock cannot be edited |
| Requirements | `POST /requirements`; `GET /requirements`, `/requirements/{id}`; `PATCH /requirements/{id}`; `POST /requirements/{id}/pause` | Ownership, positive quantity/budget, linked active deals block edits; explicit state changes |
| AI | `POST /ai/parse-lot`, `/ai/parse-requirement` | Hosted response validation, evidence, missing fields, review required; no inventory/requirement writes |
| Matching | `GET /requirements/{id}/matches`, `/lots/{id}/matching-buyers` | Owner-scoped; deterministic category/unit/city, quantity, expiry and budget rules; no writes |
| Offers | `POST /lots/{id}/offers`; `GET /offers`, `/offers/{id}`; `POST /offers/{id}/respond`, `/offers/{id}/withdraw` | Parties, expiry, confidential reserve policy; acceptance atomically creates one deal, reserves stock and records an event |
| Deals | `GET /deals`, `/deals/{id}`, `/deals/{id}/pickup-details`; `POST /deals/{id}/cancel`, `/deals/{id}/complete` | Parties, payment gate, seller-only collection; cancellation releases unpaid reservations; completion moves reserved to sold |
| Payments | `POST /deals/{id}/checkout`; `GET /deals/{id}/payment`; `POST /payments/mock/{id}/succeed`, `/payments/mock/{id}/fail` | Buyer permissions, amount/currency/state, idempotent checkout/callbacks; simulated payment only |
| Dashboard | `GET /dashboard/summary` | Organization scope; designated demo administrator for platform totals; completed simulated revenue only |

## Failures found and fixed

1. Existing persistent test fixtures had expired dates. The first full run had
   11 failures / 79 passes. Each pytest session now creates and migrates a fresh
   `surpluslink_test_<12 hexadecimal characters>` database, seeds it, and drops
   only that generated database at teardown. Existing development and legacy
   test databases are preserved. Name guards are tested before engine creation.
2. Different lots could both reserve deals for one buyer requirement. Acceptance
   now locks and refreshes the requirement, then rejects an existing awaiting,
   paid or completed linked deal. The concurrent regression proves one accepted
   deal and one conflict, with only one stock reservation.
3. Relative expiry parsing could use a pickup duration. Only an explicitly
   expiry-related duration now derives shelf life/date; pickup-only durations
   leave expiry unknown.
4. The configured Llama model returned provider 404 / client 503. Explicit live
   checks found a working Groq `openai/gpt-oss-120b` configuration. The local
   environment and setup example now use it, with 2400 output tokens and low
   reasoning effort. Model selection is configuration, never automatic fallback.
5. The provider sometimes omitted location evidence. Literal location recovery
   now copies an exact source quote only when the returned location appears as a
   whole phrase in the source. It does not infer absent locations, match partial
   names, or replace a supplied invalid quote. Unknown values remain null.
6. Database connectivity/constraint failures previously reached generic errors.
   They now return sanitized `DATABASE_UNAVAILABLE` (503) or `DATABASE_CONFLICT`
   (409). Validation errors omit input values and SQL/provider secrets.
7. Live smoke checks previously stopped at the first failure. They now evaluate
   both extraction cases and list failed cases; city/area/packaging checks were
   strengthened. Demo failures identify omitted fields before any write.

## AI involvement and actual live results

AI extracts draft fields from user descriptions. Pydantic validates its JSON;
normalization and source-evidence checks discard unsupported values; Python
converts rupees to integer paisa and derives explicitly supported relative
dates. The response always requires review and reports `persisted: false`.
Publishing, matching, stock, prices/fees, offers, payment transitions and
collection are deterministic services, not LLM decisions.

The configured old Llama model returned 404. Explicit alternatives exposed a
20B model's invalid/incomplete output and a Qwen quota error (429). These were
reported as failures, never relabelled as successful extraction. The configured
120B model passed real lot and requirement smoke checks. A later full HTTP
check exposed omitted city evidence, which led to the literal-source repair
above and its boundary tests. Human review remains necessary; these fixtures
do not establish accuracy for arbitrary descriptions or production traffic.

The complete **v2 HTTP demo with live Groq AI passed**. It verified draft,
publication, both matching directions, offer acceptance, stock reservation,
pending checkout, payment success, pickup access, duplicate checkout reuse,
collection and dashboard changes. Final inventory: **150 sold, 0 reserved,
50 available**. Buyer total: **Rs. 18,360**; seller net: **Rs. 17,640**;
simulated platform fees: **Rs. 720**. These are simulated transactions.

Successful demo deal: `e6b0a247-9f06-4481-b99f-dc4706724667`.
Lot: `7496f5f1-e900-4b0e-afb7-e90971ddc634`.
Requirement: `0d078dd6-a493-415b-86d6-ec1b8a5e64d6`.
Offer: `8afca00f-4467-4de3-88c2-0ebfc1bd7cf0`.

## Database changes and cleanup

No model/table/column migration was needed. Alembic remains at
`4191df3243ce (head)`; `alembic check` reported no new upgrade operations.
No development database reset, volume deletion, or broad record cleanup was
performed. The successful HTTP demo intentionally added fresh fictional lot,
requirement, offer, deal, payment and event records. Earlier incomplete AI demos
stopped before writes. The known seed command preserves existing inventory.

Services own transaction commits; session teardown rolls back unfinished work.
Existing lot-first row locking, financial constraints, unique successful-payment
protection and idempotent callbacks remain in place. New requirement locking
also prevents duplicate fulfillment across separate lots. The passing suite
checks stock races, cancel/payment races and collection moving stock once.

## Production requirements still open

This remains a development marketplace with real hosted extraction and simulated
payments. A production launch still requires real authentication/session or JWT
verification, verified organization enrollment, payment-provider callbacks and
refunds, food/resale policies, scheduled unpaid-deal cleanup, deployment/backup
procedures and representative load/AI-quality evaluation. Demo header identities
must not become production credentials. V2 preserves the existing production
gate rather than enabling demo mutations for real users.

## Reproduce

```powershell
docker compose exec -T api pytest -q
docker compose exec -T api alembic current
docker compose exec -T api alembic check
docker compose exec -T api python -m app.ai_smoke
docker compose exec -T api python -m app.demo --api-version v2 --live-ai --confirm-demo-data
```

The last command creates fresh explicitly fictional records. Test databases are
isolated and disposable. TestClient currently emits one upstream HTTPX
deprecation warning; it is not hidden or treated as a functional failure.
