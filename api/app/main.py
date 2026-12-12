import hmac
from datetime import date
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response
from sqlalchemy import func, select
from app import analytics
from app.config import settings
from app.connectors.csv_connector import parse_csv
from app.connectors.google_ads import GoogleAdsConnector
from app.docstore import DocStore
from app.models import CampaignDaily, make_session_factory
from app.schemas import DailyRow, ReportDef

def create_app(database_url: str | None = None, docstore: DocStore | None = None, api_key: str | None = None,
               ads_connector=None) -> FastAPI:
    cfg = settings()
    SessionLocal = make_session_factory(database_url or cfg["database_url"])
    store = docstore or DocStore(cfg["mongo_uri"])
    key = cfg["api_key"] if api_key is None else api_key
    app = FastAPI(title="AdsInsight API", version="1.0.0")

    def auth(x_api_key: str | None = Header(default=None)):
        if key and not (x_api_key and hmac.compare_digest(x_api_key, key)):
            raise HTTPException(status_code=401, detail="invalid or missing API key")

    def upsert(rows: list[DailyRow]) -> dict:
        inserted = updated = 0
        with SessionLocal() as s:
            for r in rows:
                ex = s.execute(select(CampaignDaily).where(CampaignDaily.customer_id == r.customer_id,
                      CampaignDaily.campaign_id == r.campaign_id, CampaignDaily.date == r.date)).scalar_one_or_none()
                if ex:
                    for k, v in r.model_dump().items():
                        setattr(ex, k, v)
                    updated += 1
                else:
                    s.add(CampaignDaily(**r.model_dump()))
                    inserted += 1
            s.commit()
        return {"inserted": inserted, "updated": updated}

    def query_rows(s, campaign_id, start, end):
        q = select(CampaignDaily)
        if campaign_id: q = q.where(CampaignDaily.campaign_id == campaign_id)
        if start: q = q.where(CampaignDaily.date >= start)
        if end: q = q.where(CampaignDaily.date <= end)
        return s.execute(q.order_by(CampaignDaily.date)).scalars().all()

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/v1/ingest/csv", dependencies=[Depends(auth)])
    async def ingest_csv(request: Request):
        try:
            rows, errors = parse_csv((await request.body()).decode("utf-8-sig"))
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e))
        res = upsert(rows)
        store.log("ingest_csv", **res, rejected=len(errors))
        return {**res, "rejected": len(errors), "errors": errors[:20]}   # idempotent: re-ingesting updates, never duplicates

    @app.post("/v1/ingest/google-ads", dependencies=[Depends(auth)])
    def ingest_google_ads(customer_id: str, start: date, end: date):
        conn = ads_connector
        if conn is None:
            if not cfg["google_ads_config"]:
                raise HTTPException(status_code=503, detail="Google Ads credentials not configured (GOOGLE_ADS_CONFIG)")
            conn = GoogleAdsConnector(cfg["google_ads_config"])
        try:
            rows = conn.fetch(customer_id, start, end)
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e))
        res = upsert(rows)
        store.log("ingest_google_ads", customer_id=customer_id, **res)
        return res

    @app.get("/v1/campaigns", dependencies=[Depends(auth)])
    def campaigns():
        with SessionLocal() as s:
            q = select(CampaignDaily.campaign_id, func.max(CampaignDaily.campaign_name)).group_by(CampaignDaily.campaign_id)
            return [{"campaign_id": c, "campaign_name": n} for c, n in s.execute(q).all()]

    @app.get("/v1/metrics", dependencies=[Depends(auth)])
    def metrics(group_by: str = Query("day", pattern="^(day|campaign)$"), campaign_id: str | None = None,
                start: date | None = None, end: date | None = None):
        with SessionLocal() as s:
            rows = query_rows(s, campaign_id, start, end)
        agg: dict = {}
        for r in rows:
            k = str(r.date) if group_by == "day" else r.campaign_id
            a = agg.setdefault(k, dict(impressions=0, clicks=0, cost=0.0, conversions=0.0, conversion_value=0.0))
            a["impressions"] += r.impressions; a["clicks"] += r.clicks; a["cost"] += r.cost
            a["conversions"] += r.conversions; a["conversion_value"] += r.conversion_value or 0.0
        return [{"key": k, **{m: round(v, 4) if isinstance(v, float) else v for m, v in a.items()},
                 **analytics.derived(a["impressions"], a["clicks"], a["cost"], a["conversions"], a["conversion_value"])}
                for k, a in sorted(agg.items())]

    @app.get("/v1/anomalies", dependencies=[Depends(auth)])
    def anomalies(campaign_id: str | None = None, window: int = Query(14, ge=7, le=90), threshold: float = Query(3.5, gt=0)):
        with SessionLocal() as s:
            rows = [{"campaign_id": r.campaign_id, "date": r.date, "cost": r.cost, "clicks": r.clicks,
                     "conversions": r.conversions} for r in query_rows(s, campaign_id, None, None)]
        return analytics.detect(rows, window=window, threshold=threshold)

    @app.post("/v1/reports", dependencies=[Depends(auth)], status_code=201)
    def save_report(rep: ReportDef):
        store.save_report(rep.model_dump()); return rep

    @app.get("/v1/reports", dependencies=[Depends(auth)])
    def list_reports():
        return store.list_reports()

    @app.get("/v1/audit", dependencies=[Depends(auth)])
    def audit():
        return store.recent_audit()

    @app.get("/metrics", dependencies=[Depends(auth)], deprecated=True)
    def metrics_legacy(response: Response):
        """Unversioned alias kept for existing clients; announces deprecation per RFC 9745 / RFC 8594 headers."""
        response.headers["Deprecation"] = "true"
        response.headers["Sunset"] = "Wed, 30 Jun 2027 00:00:00 GMT"
        response.headers["Link"] = '</v1/metrics>; rel="successor-version"'
        return metrics()

    return app

def get_app() -> FastAPI:
    return create_app()
