"""Generates a SYNTHETIC campaign CSV (clearly not real ad data) with known injected anomalies for demos/tests."""
import csv, random, sys
from datetime import date, timedelta

def generate(seed=7, days=60, campaigns=3, start=date(2026, 1, 1)):
    r = random.Random(seed); rows, truth = [], []
    for c in range(campaigns):
        base_imp, ctr, cvr, cpc = r.randint(8000, 20000), r.uniform(.02, .05), r.uniform(.03, .08), r.uniform(.4, 1.2)
        spikes = set(r.sample(range(days // 3, days), 2))
        for d in range(days):
            imp = int(base_imp * r.uniform(.9, 1.1)); clk = int(imp * ctr * r.uniform(.9, 1.1))
            cost = clk * cpc * r.uniform(.95, 1.05); conv = clk * cvr * r.uniform(.8, 1.2)
            if d in spikes:
                cost *= 6; truth.append((f"C{c+1}", str(start + timedelta(d)), "cost"))
            rows.append({"customer_id": "123-456-7890", "campaign_id": f"C{c+1}", "campaign_name": f"Campaign {c+1}",
                         "date": str(start + timedelta(d)), "impressions": imp, "clicks": clk, "cost": round(cost, 2),
                         "conversions": round(conv, 1), "conversion_value": round(conv * 25, 2)})
    return rows, truth

if __name__ == "__main__":
    rows, _ = generate()
    w = csv.DictWriter(sys.stdout, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
