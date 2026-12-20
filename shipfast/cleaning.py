"""T4: shipment cleaning."""
from __future__ import annotations

import json
import pathlib
import re

import pandas as pd

from .parsing import normalize_phone, parse_amount, parse_date, parse_datetime, parse_weight  # noqa: F401

CLEAN_COLUMNS = ["shipment_id", "customer_phone", "carrier_code", "origin_city", "dest_city", "created_at",
                 "promised_date", "weight_kg", "cost", "currency", "status", "updated_at"]


def load_reference(data_dir) -> tuple[list[dict], dict]:
    """Given: returns (carriers, cities) from carriers.json and cities.json."""
    d = pathlib.Path(data_dir)
    carriers = json.loads((d / "carriers.json").read_text(encoding="utf-8"))["carriers"]
    cities = json.loads((d / "cities.json").read_text(encoding="utf-8"))
    return carriers, cities


def read_shipments(path) -> pd.DataFrame:
    """Given: every column as a string, empty cells as "" (not NaN)."""
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")


def clean_shipments(raw: pd.DataFrame, carriers: list[dict], cities: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """T4. Returns (clean, rejects). See TASKS.md for the exact rules, columns and order."""
    carrier_codes = {str(c["code"]).strip().upper() for c in carriers}
    city_lookup = {}
    for canonical, aliases in cities.items():
        city_lookup[str(canonical).strip().casefold()] = canonical
        for alias in aliases:
            city_lookup[str(alias).strip().casefold()] = canonical
    rejects = []
    for pos, (_, row) in enumerate(raw.iterrows(), 1):
        sid = str(row.get("shipment_id", "")).strip()
        if not sid:
            rejects.append({"row": pos, "shipment_id": "", "reason": "MISSING_ID"})
            continue
    latest = {}
    for pos, (_, row) in enumerate(raw.iterrows(), 1):
        sid = str(row.get("shipment_id", "")).strip()
        if not sid: continue
        updated = parse_datetime(row.get("updated_at", ""))
        if sid not in latest or (updated, pos) >= (latest[sid][0], latest[sid][1]): latest[sid] = (updated, pos, row)
    out = []
    valid_status = {"created", "in_transit", "delivered", "cancelled", "lost"}
    for sid, (_, pos, row) in latest.items():
        try: created = parse_datetime(row.get("created_at", "")); promised = parse_date(row.get("promised_date", ""))
        except ValueError: created = None; promised = None; baddate = True
        else: baddate = created is None
        weight = cost = None
        if baddate: reason = "BAD_DATE"
        else:
            try: weight = parse_weight(row.get("weight_kg", ""))
            except ValueError: weight = None
            if weight is None or weight <= 0: reason = "BAD_WEIGHT"
            else:
                try: cost = parse_amount(row.get("cost", ""))
                except ValueError: cost = None
                if cost is None or cost <= 0: reason = "BAD_COST"
                else:
                    carrier = str(row.get("carrier_code", "")).strip().upper()
                    origin = city_lookup.get(str(row.get("origin_city", "")).strip().casefold())
                    dest = city_lookup.get(str(row.get("dest_city", "")).strip().casefold())
                    if carrier not in carrier_codes: reason = "UNKNOWN_CARRIER"
                    elif origin is None or dest is None: reason = "UNKNOWN_CITY"
                    else:
                        status = re.sub(r"[-\s]+", "_", str(row.get("status", "")).strip().lower())
                        if status == "canceled": status = "cancelled"
                        if status not in valid_status: reason = "BAD_STATUS"
                        else:
                            updated = parse_datetime(row.get("updated_at", ""))
                            out.append({"shipment_id": sid, "customer_phone": normalize_phone(row.get("customer_phone", "")), "carrier_code": carrier, "origin_city": origin, "dest_city": dest, "created_at": created, "promised_date": promised, "weight_kg": weight, "cost": cost, "currency": str(row.get("currency", "")).strip().upper(), "status": status, "updated_at": updated})
                            continue
        rejects.append({"row": int(pos), "shipment_id": sid, "reason": reason})
    clean = pd.DataFrame(out, columns=CLEAN_COLUMNS).sort_values("shipment_id").reset_index(drop=True)
    return clean, pd.DataFrame(sorted(rejects, key=lambda x: x["row"]), columns=["row", "shipment_id", "reason"])
