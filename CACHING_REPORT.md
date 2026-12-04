# Caching and Rendering Optimization Report

## Scope and evidence

The API timing middleware records method, path (without query string), status,
and elapsed milliseconds. A test verifies query values are not logged. Inventory
benchmarking used an isolated, newly created SQLite file, synthetic data, and
FastAPI `TestClient`; it did not use Supabase or production credentials.

| Endpoint | Rows before (assets/entries/exits) | Rows after | Empty DB miss median/p95 | Populated DB miss median/p95 |
|---|---:|---:|---:|---:|
| `GET /inventory/products` | 0/0/0 | 200/1,000/1,000 | 4.13/6.02 ms | 114.08/155.77 ms |
| `GET /inventory/orders` | 0/0/0 | 200/1,000/1,000 | 5.33/15.22 ms | 570.56/756.19 ms |

The benchmark explicitly invalidates the in-process cache before each “miss”
sample and measures warm “hit” samples separately. Populated-database hit
medians/p95 were 3.87/8.31 ms for products and 37.35/58.90 ms for orders.
These figures illustrate local savings against misses only; they are not
production measurements.

These measurements include TestClient and middleware overhead and are not
production latency measurements. They show cost growth at the synthetic volume;
there is no production request-rate telemetry in this repository, so frequency
is estimated from the corresponding UI workflows rather than claimed as
observed traffic.

## Frontend decisions

- **Candidate pipeline table:** `CandidateTable` is loaded with `next/dynamic`
  only when the filtered candidate list has results. The table is a substantial
  repeated list UI and is not needed for initial loading, loading/error states,
  or an empty result. This defers its rendering code from the initial page chunk.
- **Candidate internal notes:** `CandidateNotes` is loaded dynamically and the
  notes request is not made until the user chooses “Cargar notas internas”.
  Notes and their create/delete controls are a secondary detail workflow, not
  necessary to display candidate identity and status. This defers both the
  component chunk and data request.
- **Inventory stock summary:** the low-stock and out-of-stock counts now use a
  single `useMemo` reduction over `assets`, with `[assets]` as the dependency.
  This replaces two complete array filters per render with one O(n) pass when
  inventory changes. The estimated benefit is avoiding repeat work on filter
  UI updates; no React Profiler baseline was available, so no measured render
  improvement is claimed.

## Backend cache decisions

Both cached endpoints are authenticated and currently return shared inventory
data, but keys are nevertheless scoped to both SQLAlchemy engine identity and
authenticated user UUID. This prevents a response from one principal or test/app
database from being served to another. Cache values are deep-copied on read and
write. The cache is process-local, thread-safe, and explicitly expires entries.

| Endpoint | Cost evidence | Frequency | TTL | Invalidation |
|---|---|---|---:|---|
| `GET /inventory/products` | Synthetic 200 assets + 2,000 movements: 114.08 ms median, 155.77 ms p95 on a miss; 3.87/8.31 ms on a hit. Endpoint calculates stock per asset. | Likely called for inventory browsing and by both movement forms; not measured from production telemetry. | 30 seconds | Clear product and order caches after a successful asset create, inbound movement, or outbound movement. |
| `GET /inventory/orders` | Synthetic 2,000 movements: 570.56 ms median, 756.19 ms p95 on a miss; 37.35/58.90 ms on a hit. Existing implementation looks up an asset for each movement. | Likely called when opening movement history; not measured from production telemetry. | 15 seconds | Clear product and order caches after successful inventory writes. |

Run `uv run python scripts/benchmark_inventory_cache.py --db-path
/tmp/a-new-inventory-benchmark.sqlite3`; every run requires a new temporary
SQLite path. Misses invalidate outside the timed interval and hits warm the key
before timing.

The in-process cache is suitable for this single-process application/test setup.
With multiple API workers, each worker has an independent cache; writes handled
by one worker do not immediately invalidate other workers. The short TTL bounds
that staleness but does not provide cross-worker invalidation. A shared cache or
database-backed invalidation would be required before relying on multiple
workers for strict freshness.

## Freshness versus performance

Product stock is operational data and may change whenever an inbound/outbound
movement is recorded, so its TTL is only 30 seconds and successful writes
invalidate immediately within the process. The movement history changes on the
same writes, and receives a shorter 15-second TTL because it is relatively
expensive to rebuild and users expect recent movements to appear. TTL is a
fallback bound for out-of-band changes; normal application writes invalidate
right away. A short period of stale data from external writers is accepted for
read performance, but the outbound API still calculates stock from the
database before accepting a write, so cache data never authorizes stock changes.

## FastAPI endpoint inventory and candidate review

This implementation-based review covers all 30 application-declared HTTP
routes. Cost bands for endpoints other than the inventory reads are code-path
estimates, not measured latency. Frequency is expected UI/workflow behavior,
not production telemetry. FastAPI-generated `/docs`, `/redoc`, and
`/openapi.json` are documentation routes, excluded from business endpoint
optimization.

| Endpoint | Approximate cost | Expected frequency | Data change / cache decision |
|---|---|---|---|
| `POST /auth/login` | Moderate (password hash verification) | Occasional; login only | Credentials/status can change; auth flow, not cached. |
| `GET /auth/me` | Low (user + profile lookup) | Repeated during authenticated app startup | User/profile changes; personalized, not cached. |
| `POST /auth/forgot-password` | High/variable (lookup + external email request) | Rare, user-initiated | Creates a one-time reset token; mutation/external side effect, not cached. |
| `POST /auth/reset-password` | Low–moderate | Rare | Consumes token and changes password; not cached. |
| `POST /auth/change-password` | Moderate (password verification/hash) | Rare | Changes credentials; not cached. |
| `POST /api/incidents` | Low–moderate (validate + TinyDB write) | Occasional, per report | Adds record; not cached. |
| `GET /api/incidents` | Moderate (load collection + in-memory filtering) | Frequent while browsing/filtering | Changes on create/status update; authenticated records, no cache selected this phase. |
| `GET /api/incidents/summary` | Moderate (scan and aggregate all incidents) | Repeated when opening dashboard | Changes on create/status update; possible future candidate, but endpoint-specific latency/frequency are unmeasured. |
| `GET /api/incidents/{incident_id}` | Low (single lookup) | Occasional | Changes on status update; detail read, not cached. |
| `PATCH /api/incidents/{incident_id}/status` | Low–moderate (read + validate + write) | Occasional | Mutation, not cached. |
| `POST /api/incidents/analyze` | High/variable (parse/validate up to 5 MB CSV) | Occasional manual analysis | Replaces process-local latest result; upload-derived data and mutation, not cached. |
| `GET /api/incidents/results/export` | Low (read latest in-memory CSV) | Occasional, after analysis | Depends on latest analysis; process-local and mutable, not cached. |
| `GET /api/suppliers` | Low (load 15 seeded/current rows and filter) | Frequent in directory UI | Changes through supplier writes; small data set/no timing evidence, not cached. |
| `POST /api/suppliers` | Low (validation + TinyDB write) | Rare | Adds supplier; mutation, not cached. |
| `GET /api/suppliers/{supplier_id}` | Low (single lookup) | Occasional | Changes through update; detail read, not cached. |
| `PATCH /api/suppliers/{supplier_id}` | Low (read + update) | Rare | Mutates supplier; not cached. |
| `POST /users` | Moderate (password hash + user/profile writes) | Low; registration | Adds identity/profile; sensitive mutation, not cached. |
| `GET /users` | Low–moderate (list users) | Infrequent admin workflow | User roster changes; sensitive/admin-only, not cached. |
| `GET /users/{user_id}` | Low (single lookup) | Occasional | User data changes; access-controlled/private, not cached. |
| `PUT /users/{user_id}` | Moderate (authorization + update) | Rare | Changes account/possibly role; not cached. |
| `DELETE /users/{user_id}` | Moderate (authorization + delete + last-admin check) | Very rare | Deletes account; not cached. |
| `GET /profiles/me` | Low (single profile lookup) | Repeated in account screens | User-controlled fields change; private, not cached. |
| `PUT /profiles/me` | Low (profile update) | Occasional | Mutates personal data; not cached. |
| `GET /inventory/products` | High at seeded volume (per-product stock aggregation); 114.08 ms miss / 3.87 ms hit median | Likely frequent across inventory and movement forms; telemetry absent | Changes on product/movement writes; 30 s user/engine-scoped cache and invalidation on supported writes. |
| `POST /inventory/products` | Low–moderate (insert asset) | Rare | Adds product; invalidates both inventory caches, not cached. |
| `GET /inventory/products/{asset_id}` | Moderate (single asset plus stock aggregation) | Occasional, e.g. outbound form | Stock changes frequently; deliberately not cached to keep UI validation current. |
| `POST /inventory/orders/inbound` | Low–moderate (validate asset + insert movement) | Occasional | Changes stock/history; invalidates both caches, not cached. |
| `POST /inventory/orders/outbound` | Moderate (stock check + insert movement) | Occasional | Changes stock/history; database check stays authoritative and invalidates both caches. |
| `GET /inventory/orders` | High at seeded volume (movement reads and per-movement asset lookups); 570.56 ms miss / 37.35 ms hit median | Likely on movement-history view; telemetry absent | Changes on inbound/outbound writes; 15 s user/engine-scoped cache and invalidation on supported writes. |
| `GET /` | Negligible (redirect) | Common entry URL | Static behavior; no response cache added. |

Instrumentation currently logs latency by request but does not aggregate call
counts, query-parameter cardinality, or endpoint frequency. Production-like
frequency conclusions therefore require dedicated telemetry.

## What was not cached

- **`GET /inventory/products/{asset_id}` is not cached.** It is used
  by the outbound form to validate the selected asset's current stock. Returning
  stale stock would create a misleading UI; writes invalidate the list caches,
  and the authoritative outbound check remains database-backed. It can be
  reconsidered if measured latency justifies it.
- **Authentication, profiles, candidate records/notes, incident analysis, and
  mutation endpoints are not cached.** They are personalized, sensitive,
  mutation-dependent, or one-off computations with no current evidence that a
  shared cache would be safe or useful. In particular, no shared key is used for
  private/session data.

## Validation and limitations

Tests cover TTL expiration, defensive copies, user-scoped product cache keys,
and invalidation after an inbound movement. The backend suite passes (126
tests); Python compilation succeeds. Frontend typecheck, Jest (2 suites, 6
tests), and the Next.js production build all pass after installing the locked
dependencies with `npm ci`. The install reported 21 dependency audit findings
(19 moderate, 1 high, 1 critical); they were not auto-fixed because doing so
could alter dependency versions. The synthetic benchmark does not compare
cached versus uncached production traffic. Request frequency remains
unmeasured, so the caching choice is justified primarily by measured local cost,
likely UI workflows, short TTLs, and explicit invalidation; production telemetry
should be collected to revisit TTLs and impact.