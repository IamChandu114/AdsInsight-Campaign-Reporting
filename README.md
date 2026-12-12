# AdsInsight: Campaign Reporting and Anomaly-Alert Solution

A small full-stack solution in the shape of an Ads solutions-engineering deliverable: ingest campaign performance data (Google Ads API or CSV), store it reliably, expose a versioned REST API, flag anomalous spend/clicks/conversions, and show it in a web dashboard.

**Stack:** Python / FastAPI · PostgreSQL (SQLAlchemy) · MongoDB (report definitions, audit log) · Angular (TypeScript) · Google Ads API (GAQL, official client) · pytest · Vitest · GitHub Actions.

## Architecture
```
CSV upload / Google Ads API --> connector (validation) --> PostgreSQL (campaign_daily, upsert)
                                          |--> MongoDB (audit log, saved report definitions)
Angular dashboard <-- /v1 REST API (API-key auth) <-- analytics (derived metrics, anomaly detection)
```

## Design decisions
- **Pluggable connectors, strict validation.** Rows are validated (non-negative metrics, clicks <= impressions). Bad rows are rejected and reported back with line numbers; they never abort the batch or reach the database.
- **Idempotent ingest.** Unique (customer, campaign, date) with upsert: re-running an ingest updates rather than duplicates.
- **Relational + document stores by purpose.** Facts are relational (PostgreSQL); flexible, schema-light records (saved reports, audit events) live in MongoDB.
- **Anomaly detection without look-ahead.** Each day is scored with a robust z-score (median/MAD) against the *preceding* window only (default 14 days, threshold 3.5, both configurable). Tested to never use future data.
- **Solution lifecycle.** Versioned `/v1` API; the legacy unversioned `/metrics` still works but returns `Deprecation`, `Sunset` and `Link: rel="successor-version"` headers.
- **Security basics.** API key checked with constant-time comparison; secrets only from environment variables; `google-ads.yaml` is git-ignored.

## Run
```bash
# API (SQLite + in-memory document store by default)
cd api && pip install -r requirements.txt
python scripts/generate_sample_data.py > sample.csv          # SYNTHETIC demo data
ADSINSIGHT_API_KEY=demo-key uvicorn app.main:get_app --factory --port 8000
curl -X POST localhost:8000/v1/ingest/csv -H "X-API-Key: demo-key" --data-binary @sample.csv
# Dashboard
cd web && npm ci && npm start        # http://localhost:4200 (proxies /v1 to :8000)
# Production-like: docker compose up   (PostgreSQL + MongoDB + API; see Limitations)
```
Google Ads ingest: set `GOOGLE_ADS_CONFIG=/path/google-ads.yaml` (developer token + OAuth, see the Google Ads API docs), then `POST /v1/ingest/google-ads?customer_id=...&start=YYYY-MM-DD&end=YYYY-MM-DD`.

## API (all under `/v1`, header `X-API-Key`)
| Endpoint | Purpose |
|---|---|
| `POST /ingest/csv` | Upsert campaign-day rows from CSV; returns inserted/updated/rejected + row errors |
| `POST /ingest/google-ads` | Pull campaign metrics via GAQL |
| `GET /campaigns`, `GET /metrics?group_by=day\|campaign` | Aggregates with CTR, CPC, CPA, ROAS |
| `GET /anomalies?window=&threshold=` | Flagged spikes/drops per campaign and metric |
| `POST/GET /reports`, `GET /audit` | Saved report definitions and ingest audit trail (MongoDB) |

## Verified results
- **Backend:** 15 pytest tests pass (CSV validation, GAQL builder, micros-to-currency conversion via a fake Google client, derived metrics, no-look-ahead detection, auth, idempotent ingest, aggregates match manual totals, MongoDB-backed reports/audit via mongomock, deprecation headers).
- **Frontend:** `ng build` succeeds; 3 Vitest tests pass.
- **End-to-end smoke test:** real API + `ng serve` + headless browser: 401 without a key, 180 rows ingested, dashboard rendered 60 days, 3 campaigns, anomaly table and chart markers, no console errors.
- **Detector on synthetic data** (3 campaigns x 60 days, 6 injected 6x cost spikes): at threshold 3.5, recall 6/6 and precision 6/8 on cost spikes; at threshold 5.0, 6/6 and 6/6. The data are synthetic, so these numbers show the mechanism works, not real-world accuracy.

## Limitations (read before relying on it)
- **The Google Ads path is verified only against a fake client.** It has not been run against a live or test account (needs a developer token and OAuth credentials).
- **PostgreSQL, MongoDB and `docker compose` were not run in development** (no Docker daemon). Tests use SQLite and mongomock; the SQLAlchemy and pymongo code paths are standard but unverified against the real servers.
- Single shared API key (no per-user auth or roles); no pagination on list endpoints; the dashboard has no auth flow beyond pasting the key.
- Demo/test data are synthetic. Anomaly thresholds need tuning on real account data.
