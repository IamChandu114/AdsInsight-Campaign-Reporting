"""Google Ads API connector (GAQL over the official `google-ads` client).

Verified by unit tests against a fake service. Running it against a live (test) account requires a developer
token and OAuth credentials in google-ads.yaml (see README); it is NOT exercised in CI.
"""
from datetime import date
from app.schemas import DailyRow

def build_query(start: date, end: date) -> str:
    if start > end:
        raise ValueError("start must be <= end")
    return (
        "SELECT campaign.id, campaign.name, segments.date, metrics.impressions, metrics.clicks, "
        "metrics.cost_micros, metrics.conversions, metrics.conversions_value "
        f"FROM campaign WHERE segments.date BETWEEN '{start.isoformat()}' AND '{end.isoformat()}' "
        "AND campaign.status != 'REMOVED'"
    )

def row_from_google(customer_id: str, r) -> DailyRow:
    return DailyRow(
        customer_id=customer_id, campaign_id=str(r.campaign.id), campaign_name=r.campaign.name,
        date=date.fromisoformat(r.segments.date), impressions=int(r.metrics.impressions), clicks=int(r.metrics.clicks),
        cost=r.metrics.cost_micros / 1_000_000, conversions=float(r.metrics.conversions),
        conversion_value=float(r.metrics.conversions_value),
    )

class GoogleAdsConnector:
    def __init__(self, config_path: str, client=None):
        if client is None:
            from google.ads.googleads.client import GoogleAdsClient  # lazy: heavy import, needs credentials
            client = GoogleAdsClient.load_from_storage(config_path)
        self.client = client

    def fetch(self, customer_id: str, start: date, end: date) -> list[DailyRow]:
        service = self.client.get_service("GoogleAdsService")
        out = []
        for batch in service.search_stream(customer_id=customer_id, query=build_query(start, end)):
            out.extend(row_from_google(customer_id, r) for r in batch.results)
        return out
