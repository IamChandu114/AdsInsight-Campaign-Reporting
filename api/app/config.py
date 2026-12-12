import os

def settings() -> dict:
    return {
        "database_url": os.getenv("DATABASE_URL", "sqlite:///./adsinsight.db"),  # postgresql+psycopg://... in production
        "mongo_uri": os.getenv("MONGO_URI", ""),  # empty -> in-memory document store (dev/tests only)
        "api_key": os.getenv("ADSINSIGHT_API_KEY", ""),  # empty -> auth disabled (dev only)
        "google_ads_config": os.getenv("GOOGLE_ADS_CONFIG", ""),  # path to google-ads.yaml
    }
