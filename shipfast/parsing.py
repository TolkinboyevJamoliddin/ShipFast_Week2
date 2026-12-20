from __future__ import annotations

import datetime as dt
import re
from decimal import Decimal, InvalidOperation

EMPTY = {"", "-", "n/a", "na", "null", "none"}

def parse_amount(value) -> Decimal | None:
    if value is None:
        return None
    if isinstance(value, (int, Decimal)):
        try:
            amount = Decimal(value)
            rounded = amount.quantize(Decimal("0.01"))
            if not amount.is_finite() or amount != rounded:
                raise ValueError(value)
            return rounded
        except (InvalidOperation, ValueError):
            raise ValueError(value)
    if not isinstance(value, str):
        raise ValueError(value)
    s = value.strip()
    if s.casefold() in EMPTY:
        return None
    s = re.sub(r"(?i)so'm|som|UZS|USD|KZT", "", s).replace("$", "")
    s = re.sub(r"[\s\u00a0\u202f\u2009]", "", s)
    sign = ""
    if s.startswith("-"):
        sign, s = "-", s[1:]
    if not s or re.search(r"[^0-9.,]", s):
        raise ValueError(value)
    if "." in s and "," in s:
        dec = "." if s.rfind(".") > s.rfind(",") else ","
        thou = "," if dec == "." else "."
        whole, frac = s.rsplit(dec, 1)
        if len(frac) not in (1, 2) or not re.fullmatch(r"\d+", frac): raise ValueError(value)
        groups = whole.split(thou)
        if not re.fullmatch(r"\d{1,3}", groups[0]) or any(not re.fullmatch(r"\d{3}", g) for g in groups[1:]): raise ValueError(value)
        s = "".join(groups) + "." + frac
    elif "." in s or "," in s:
        sep = "." if "." in s else ","
        parts = s.split(sep)
        if len(parts) == 2 and len(parts[1]) in (1, 2):
            if not parts[0].isdigit() or not parts[1].isdigit(): raise ValueError(value)
            s = parts[0] + "." + parts[1]
        else:
            if any(not p.isdigit() for p in parts) or not re.fullmatch(r"\d{1,3}", parts[0]) or any(len(p) != 3 for p in parts[1:]): raise ValueError(value)
            s = "".join(parts)
    try:
        return Decimal(sign + s).quantize(Decimal("0.01"))
    except InvalidOperation:
        raise ValueError(value)

def parse_datetime(value) -> dt.datetime | None:
    if value is None or (isinstance(value, str) and not value.strip()): return None
    if isinstance(value, (int, float)) or (isinstance(value, str) and re.fullmatch(r"\d{9,11}", value.strip())):
        try: return (dt.datetime.fromtimestamp(float(value), dt.timezone.utc) + dt.timedelta(hours=5)).replace(tzinfo=None)
        except (ValueError, OSError, OverflowError): raise ValueError(value)
    s = str(value).strip()
    try:
        if not re.search(r"[T ]\d{2}:\d{2}", s): raise ValueError(value)
        if s.endswith("Z"): parsed = dt.datetime.fromisoformat(s[:-1] + "+00:00")
        else: parsed = dt.datetime.fromisoformat(s)
        if parsed.tzinfo is not None:
            return parsed.astimezone(dt.timezone(dt.timedelta(hours=5))).replace(tzinfo=None)
        return parsed
    except ValueError: pass
    for fmt in ("%d.%m.%Y %H:%M:%S", "%d.%m.%Y %H:%M", "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try: return dt.datetime.strptime(s, fmt)
        except ValueError: continue
    raise ValueError(value)

def parse_date(value) -> dt.date | None:
    if value is None or (isinstance(value, str) and not value.strip()): return None
    s = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%m/%d/%Y"):
        try: return dt.datetime.strptime(s, fmt).date()
        except ValueError: continue
    raise ValueError(value)

def parse_weight(value) -> float | None:
    if value is None or (isinstance(value, str) and not value.strip()): return None
    s = str(value).strip()
    m = re.fullmatch(r"([+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+))\s*(kg|g)?", s, re.I)
    if not m: raise ValueError(value)
    try: n = float(m.group(1).replace(",", "."))
    except ValueError: raise ValueError(value)
    if m.group(2) and m.group(2).casefold() == "g": n /= 1000
    return round(n, 3)

def normalize_phone(value) -> str | None:
    if value is None: return None
    digits = re.sub(r"\D", "", str(value))
    if len(digits) == 12 and digits.startswith("998"): return "+" + digits
    if len(digits) == 9: return "+998" + digits
    if len(digits) == 10 and digits.startswith("8"): return "+998" + digits[-9:]
    return None
