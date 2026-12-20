"""T8: carrier report."""
from __future__ import annotations

import pandas as pd

REPORT_COLUMNS = ["carrier_code", "carrier_name", "shipments", "delivered", "on_time_rate",
                  "avg_transit_hours", "revenue_usd"]


def carrier_report(clean: pd.DataFrame, metrics: pd.DataFrame, carriers: list[dict], get_rate) -> pd.DataFrame:
    """T8. One row per carrier in carriers.json, sorted by carrier_code. get_rate(date, currency) -> float."""
    metric_by_id = metrics.set_index("shipment_id") if not metrics.empty else None
    rows = []
    for carrier in carriers:
        code, name = str(carrier["code"]).strip().upper(), carrier["name"]
        subset = clean[(clean["carrier_code"] == code) & (clean["status"] != "cancelled")]
        vals, delivered, ons, revenues = [], 0, [], 0.0
        for _, shipment in subset.iterrows():
            metric = metric_by_id.loc[shipment["shipment_id"]] if metric_by_id is not None and shipment["shipment_id"] in metric_by_id.index else {}
            at = metric.get("delivered_at") if hasattr(metric, "get") else None
            hours = metric.get("transit_hours") if hasattr(metric, "get") else None
            ontime = metric.get("on_time") if hasattr(metric, "get") else None
            if at is not None and pd.notna(at): delivered += 1
            if hours is not None and pd.notna(hours): vals.append(float(hours))
            if ontime is not None and pd.notna(ontime): ons.append(bool(ontime))
            revenues += float(shipment["cost"]) / float(get_rate(shipment["created_at"].date(), shipment["currency"]))
        rows.append({"carrier_code": code, "carrier_name": name, "shipments": len(subset), "delivered": delivered,
                     "on_time_rate": round(sum(ons) / len(ons), 4) if ons else None,
                     "avg_transit_hours": round(sum(vals) / len(vals), 2) if vals else None,
                     "revenue_usd": round(revenues, 2)})
    return pd.DataFrame(rows, columns=REPORT_COLUMNS).sort_values("carrier_code").reset_index(drop=True)
