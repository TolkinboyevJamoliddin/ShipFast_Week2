"""T5–T6: tracking events and delivery metrics."""
from __future__ import annotations

import json
import pathlib

import pandas as pd
from .parsing import parse_datetime


def read_events(folder) -> tuple[pd.DataFrame, dict]:
    """T5. Read every *.jsonl file in folder -> (events DataFrame, stats dict)."""
    files = sorted(pathlib.Path(folder).glob("*.jsonl"))
    seen, rows, lines, bad, duplicates = set(), [], 0, 0, 0
    for path in files:
        with path.open(encoding="utf-8") as f:
            for line in f:
                if not line.strip(): continue
                lines += 1
                try:
                    obj = json.loads(line)
                    if not isinstance(obj, dict) or any(k not in obj or obj[k] is None or str(obj[k]).strip() == "" for k in ("event_id", "shipment_id", "type", "ts")): raise ValueError()
                    hash(obj["event_id"])
                    ts = parse_datetime(obj["ts"])
                    if ts is None: raise ValueError()
                except (ValueError, TypeError, json.JSONDecodeError):
                    bad += 1; continue
                eid = obj["event_id"]
                if eid in seen:
                    duplicates += 1
                    continue
                seen.add(eid)
                rows.append({"event_id": eid, "shipment_id": obj["shipment_id"], "type": obj["type"], "ts": ts})
    events = pd.DataFrame(rows, columns=["event_id", "shipment_id", "type", "ts"])
    if not events.empty: events = events.sort_values(["ts", "event_id"]).reset_index(drop=True)
    return events, {"files": len(files), "lines": lines, "bad_lines": bad, "duplicates": duplicates, "events": len(events)}


def delivery_metrics(clean: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    """T6. One row per clean shipment: shipment_id, delivered_at, transit_hours, on_time."""
    delivered = {}
    if not events.empty:
        for sid, group in events[events["type"] == "delivered"].groupby("shipment_id"):
            delivered[sid] = list(group["ts"])
    rows = []
    for _, shipment in clean.iterrows():
        sid, created = shipment["shipment_id"], shipment["created_at"]
        at = None
        if str(shipment["status"]).casefold() != "cancelled":
            candidates = [t for t in delivered.get(sid, []) if t >= created]
            if candidates: at = min(candidates)
        hours = round((at - created).total_seconds() / 3600, 2) if at is not None else None
        promised = shipment.get("promised_date")
        on_time = (at.date() <= promised) if at is not None and pd.notna(promised) else None
        rows.append({"shipment_id": sid, "delivered_at": at, "transit_hours": hours, "on_time": on_time})
    result = pd.DataFrame(rows, columns=["shipment_id", "delivered_at", "transit_hours", "on_time"])
    if not result.empty:
        result = result.sort_values("shipment_id").reset_index(drop=True)
    return result
