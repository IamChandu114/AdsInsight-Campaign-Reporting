"""Document store for saved report definitions and ingest audit logs (MongoDB; in-memory fallback for dev/tests)."""
from datetime import datetime, timezone

class DocStore:
    def __init__(self, mongo_uri: str = "", client=None):
        if client is None and mongo_uri:
            from pymongo import MongoClient
            client = MongoClient(mongo_uri, serverSelectionTimeoutMS=3000)
        if client is not None:
            db = client["adsinsight"]
            self.reports, self.audit = db["reports"], db["audit"]
            self.reports.create_index("name", unique=True)
        else:
            self.reports = self.audit = None
            self._reports, self._audit = {}, []

    def save_report(self, d: dict) -> None:
        if self.reports is not None:
            self.reports.replace_one({"name": d["name"]}, d, upsert=True)
        else:
            self._reports[d["name"]] = d

    def list_reports(self) -> list[dict]:
        if self.reports is not None:
            return list(self.reports.find({}, {"_id": 0}))
        return list(self._reports.values())

    def log(self, event: str, **fields) -> None:
        doc = {"event": event, "at": datetime.now(timezone.utc).isoformat(), **fields}
        if self.audit is not None:
            self.audit.insert_one(doc)
        else:
            self._audit.append(doc)

    def recent_audit(self, n: int = 50) -> list[dict]:
        if self.audit is not None:
            return list(self.audit.find({}, {"_id": 0}).sort("at", -1).limit(n))
        return list(reversed(self._audit))[:n]
