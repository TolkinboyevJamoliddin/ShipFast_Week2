"""T10: the pipeline.

    python -m shipfast.main --data data --out out --api-url http://localhost:8000 --api-key dev-key [--dsn ...]
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

import pandas as pd
from .cleaning import clean_shipments, load_reference, read_shipments
from .events import delivery_metrics, read_events
from .api import ApiClient
from .report import carrier_report
from .load import load_shipments


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--api-url", required=True)
    ap.add_argument("--api-key", required=True)
    ap.add_argument("--dsn", help="optional: also load the clean shipments into PostgreSQL")
    a = ap.parse_args(argv)
    data = pathlib.Path(a.data)
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    carriers, cities = load_reference(data)
    raw = read_shipments(data / "shipments.csv")
    clean, rejects = clean_shipments(raw, carriers, cities)
    events, stats = read_events(data / "events")
    metrics = delivery_metrics(clean, events)
    client = ApiClient(a.api_url, a.api_key)
    report = carrier_report(clean, metrics, carriers, client.get_rate)
    customers = client.get_all_customers()
    if a.dsn: load_shipments(clean, a.dsn)
    c = clean.copy()
    for col in ("created_at", "updated_at"):
        c[col] = c[col].map(lambda x: x.strftime("%Y-%m-%d %H:%M:%S") if pd.notna(x) else "")
    c["promised_date"] = c["promised_date"].map(lambda x: x.strftime("%Y-%m-%d") if pd.notna(x) else "")
    c["weight_kg"] = c["weight_kg"].map(lambda x: f"{x:.3f}")
    c["cost"] = c["cost"].map(lambda x: f"{x:.2f}")
    c.to_csv(out / "clean_shipments.csv", index=False)
    rejects.to_csv(out / "rejects.csv", index=False)
    m = metrics.copy()
    m["delivered_at"] = m["delivered_at"].map(lambda x: x.strftime("%Y-%m-%d %H:%M:%S") if pd.notna(x) else "")
    m["transit_hours"] = m["transit_hours"].map(lambda x: f"{x:.2f}" if pd.notna(x) else "")
    m["on_time"] = m["on_time"].map(lambda x: str(bool(x)).lower() if pd.notna(x) else "")
    m.to_csv(out / "delivery_metrics.csv", index=False)
    rp = report.copy()
    rp["on_time_rate"] = rp["on_time_rate"].map(lambda x: f"{x:.4f}" if pd.notna(x) else "")
    for col in ("avg_transit_hours", "revenue_usd"):
        rp[col] = rp[col].map(lambda x: f"{x:.2f}" if pd.notna(x) else "")
    rp.to_csv(out / "carrier_report.csv", index=False)
    summary = {"rows_read": len(raw), "clean": len(clean), "rejected": len(rejects), "rejects_by_reason": rejects["reason"].value_counts().sort_index().to_dict(), "events": stats, "customers": len(customers)}
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
