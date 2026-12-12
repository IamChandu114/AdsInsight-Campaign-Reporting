"""Derived metrics and robust anomaly detection (median/MAD z-score over a trailing window)."""
from collections import defaultdict
from statistics import median

def derived(impressions: float, clicks: float, cost: float, conversions: float, value: float = 0.0) -> dict:
    div = lambda a, b: round(a / b, 6) if b else None
    return {"ctr": div(clicks, impressions), "cpc": div(cost, clicks), "cpa": div(cost, conversions),
            "roas": div(value, cost)}

def robust_z(history: list[float], x: float) -> float | None:
    if len(history) < 7:
        return None
    m = median(history)
    mad = median(abs(h - m) for h in history)
    if mad == 0:                      # flat history: any change is infinitely surprising -> use a floor
        mad = max(1e-9, 0.05 * abs(m)) if m else 1e-9
    return 0.6745 * (x - m) / mad

def detect(rows: list[dict], metrics=("cost", "clicks", "conversions"), window=14, threshold=3.5) -> list[dict]:
    """rows: dicts with campaign_id, date, <metrics>. Each day is scored only against the PRECEDING window (no look-ahead)."""
    by_c = defaultdict(list)
    for r in rows:
        by_c[r["campaign_id"]].append(r)
    flags = []
    for cid, rs in by_c.items():
        rs.sort(key=lambda r: r["date"])
        for m in metrics:
            vals = [float(r[m]) for r in rs]
            for i, r in enumerate(rs):
                z = robust_z(vals[max(0, i - window):i], vals[i])
                if z is not None and abs(z) >= threshold:
                    flags.append({"campaign_id": cid, "date": str(r["date"]), "metric": m, "value": vals[i],
                                  "z": round(z, 2), "direction": "spike" if z > 0 else "drop"})
    return sorted(flags, key=lambda f: (f["date"], f["campaign_id"], f["metric"]))
