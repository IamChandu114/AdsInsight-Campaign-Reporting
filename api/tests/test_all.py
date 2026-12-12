import sys, os, types
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from datetime import date
import mongomock, pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.docstore import DocStore
from app.analytics import detect, derived, robust_z
from app.connectors.csv_connector import parse_csv
from app.connectors.google_ads import build_query, GoogleAdsConnector
from scripts.generate_sample_data import generate
import csv, io

def to_csv(rows):
    b = io.StringIO(); w = csv.DictWriter(b, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows); return b.getvalue()

def client(api_key="k", **kw):
    app = create_app("sqlite://", DocStore(client=mongomock.MongoClient()), api_key, **kw)
    return TestClient(app), {"X-API-Key": api_key}

# ---- connectors
def test_csv_valid_and_invalid_rows_are_separated():
    text = ("customer_id,campaign_id,date,impressions,clicks,cost,conversions\n"
            "1,A,2026-01-01,100,5,2.5,1\n"
            "1,A,2026-01-02,100,500,2.5,1\n"      # clicks > impressions
            "1,A,not-a-date,100,5,2.5,1\n"
            "1,A,2026-01-04,100,5,-1,1\n")        # negative cost
    rows, errors = parse_csv(text)
    assert len(rows) == 1 and [e["line"] for e in errors] == [3, 4, 5]

def test_csv_missing_columns_raises():
    with pytest.raises(ValueError):
        parse_csv("customer_id,campaign_id\n1,A\n")

def test_gaql_query_and_validation():
    q = build_query(date(2026, 1, 1), date(2026, 1, 31))
    assert "FROM campaign" in q and "BETWEEN '2026-01-01' AND '2026-01-31'" in q and "metrics.cost_micros" in q
    with pytest.raises(ValueError):
        build_query(date(2026, 2, 1), date(2026, 1, 1))

def fake_google_client():
    ns = types.SimpleNamespace
    row = ns(campaign=ns(id=42, name="Brand"), segments=ns(date="2026-01-05"),
             metrics=ns(impressions=1000, clicks=50, cost_micros=12_340_000, conversions=3.0, conversions_value=90.0))
    svc = ns(search_stream=lambda customer_id, query: iter([ns(results=[row])]))
    return ns(get_service=lambda name: svc)

def test_google_ads_connector_converts_micros_with_fake_client():
    rows = GoogleAdsConnector("unused", client=fake_google_client()).fetch("123", date(2026, 1, 1), date(2026, 1, 31))
    assert len(rows) == 1 and rows[0].cost == pytest.approx(12.34) and rows[0].campaign_id == "42"

# ---- analytics
def test_derived_metrics_handle_zero_division():
    d = derived(1000, 50, 25.0, 5, 100.0)
    assert d["ctr"] == 0.05 and d["cpc"] == 0.5 and d["cpa"] == 5.0 and d["roas"] == 4.0
    assert derived(0, 0, 0, 0)["ctr"] is None

def test_anomaly_detection_recovers_injected_cost_spikes():
    rows, truth = generate(seed=11, days=60, campaigns=3)
    for r in rows: r["date"] = date.fromisoformat(r["date"])
    flags = {(f["campaign_id"], f["date"]) for f in detect(rows, metrics=("cost",)) if f["direction"] == "spike"}
    truth = {(c, d) for c, d, _ in truth}
    recall = len(flags & truth) / len(truth)
    precision = len(flags & truth) / max(1, len(flags))
    assert recall >= 0.8 and precision >= 0.8, (recall, precision)

def test_detection_has_no_lookahead():
    base = [{"campaign_id": "A", "date": date(2026, 1, d), "cost": 10.0 + (d % 3)} for d in range(1, 25)]
    a = detect(base, metrics=("cost",))
    changed = base + [{"campaign_id": "A", "date": date(2026, 2, 1), "cost": 9999.0}]
    b = [f for f in detect(changed, metrics=("cost",)) if f["date"] != "2026-02-01"]
    assert a == b

def test_robust_z_needs_history():
    assert robust_z([1, 2, 3], 5) is None

# ---- API
def test_auth_required_and_health_open():
    c, h = client()
    assert c.get("/health").status_code == 200
    assert c.get("/v1/campaigns").status_code == 401
    assert c.get("/v1/campaigns", headers={"X-API-Key": "wrong"}).status_code == 401
    assert c.get("/v1/campaigns", headers=h).status_code == 200

def test_ingest_is_idempotent_and_metrics_match_manual_totals():
    rows, _ = generate(seed=3, days=20, campaigns=2)
    text = to_csv(rows); c, h = client()
    r1 = c.post("/v1/ingest/csv", content=text, headers=h).json()
    r2 = c.post("/v1/ingest/csv", content=text, headers=h).json()
    assert r1["inserted"] == 40 and r2["inserted"] == 0 and r2["updated"] == 40
    m = c.get("/v1/metrics?group_by=campaign", headers=h).json()
    assert len(m) == 2
    for row in m:
        mine = [r for r in rows if r["campaign_id"] == row["key"]]
        assert row["clicks"] == sum(r["clicks"] for r in mine)
        assert row["cost"] == pytest.approx(sum(r["cost"] for r in mine), abs=1e-2)
        assert row["ctr"] == pytest.approx(row["clicks"] / row["impressions"], rel=1e-4)

def test_api_reports_bad_rows_without_failing_the_batch():
    c, h = client()
    text = "customer_id,campaign_id,date,impressions,clicks,cost,conversions\n1,A,2026-01-01,10,1,1,0\n1,A,2026-01-02,10,99,1,0\n"
    r = c.post("/v1/ingest/csv", content=text, headers=h).json()
    assert r["inserted"] == 1 and r["rejected"] == 1
    assert c.post("/v1/ingest/csv", content="a,b\n1,2\n", headers=h).status_code == 422

def test_anomalies_endpoint_and_audit_trail_in_document_store():
    rows, truth = generate(seed=5, days=45, campaigns=1)
    c, h = client(); c.post("/v1/ingest/csv", content=to_csv(rows), headers=h)
    found = c.get("/v1/anomalies?threshold=3.5", headers=h).json()
    assert any(f["metric"] == "cost" and f["direction"] == "spike" for f in found)
    assert c.get("/v1/audit", headers=h).json()[0]["event"] == "ingest_csv"

def test_saved_reports_round_trip_and_validate():
    c, h = client()
    ok = {"name": "weekly", "group_by": "campaign", "metrics": ["clicks", "cost"]}
    assert c.post("/v1/reports", json=ok, headers=h).status_code == 201
    assert c.get("/v1/reports", headers=h).json() == [{**ok, "campaign_ids": []}]
    assert c.post("/v1/reports", json={**ok, "group_by": "year"}, headers=h).status_code == 422

def test_google_ads_ingest_uses_injected_connector_and_503_without_credentials():
    c, h = client(ads_connector=GoogleAdsConnector("x", client=fake_google_client()))
    r = c.post("/v1/ingest/google-ads?customer_id=123&start=2026-01-01&end=2026-01-31", headers=h)
    assert r.status_code == 200 and r.json()["inserted"] == 1
    c2, h2 = client()
    assert c2.post("/v1/ingest/google-ads?customer_id=1&start=2026-01-01&end=2026-01-31", headers=h2).status_code == 503

def test_legacy_endpoint_announces_deprecation():
    c, h = client(); r = c.get("/metrics", headers=h)
    assert r.headers["Deprecation"] == "true" and "Sunset" in r.headers and "successor-version" in r.headers["Link"]
