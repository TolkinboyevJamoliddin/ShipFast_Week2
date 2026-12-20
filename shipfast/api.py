"""T7: client for the ShipFast partner API (mock_api/server.py)."""
from __future__ import annotations

import datetime as dt
import time
from datetime import timedelta

import requests  # noqa: F401


class ApiError(Exception):
    """Raised for API failures. `status` is the HTTP status code, or None for a timeout/connection error."""

    def __init__(self, status, message=""):
        super().__init__(f"API error {status}: {message}")
        self.status = status


class ApiClient:
    def __init__(self, base_url, api_key, timeout=2.0, max_retries=4, backoff=0.5, sleep=time.sleep):
        """Keep every argument. Always wait with self.sleep (never time.sleep directly): tests replace it."""
        self.base_url = base_url.rstrip("/")
        self.api_key, self.timeout, self.max_retries, self.backoff, self.sleep = api_key, timeout, max_retries, backoff, sleep
        self.session = requests.Session()
        self._rates = {}

    def get_json(self, path, params=None):
        """GET base_url + path with retries. Returns the parsed JSON body."""
        url = self.base_url + (path if path.startswith("/") else "/" + path)
        last_status = None
        for attempt in range(self.max_retries + 1):
            if attempt:
                self.sleep(wait)
            try:
                response = self.session.get(url, params=params, headers={"X-API-Key": self.api_key}, timeout=self.timeout)
            except (requests.Timeout, requests.ConnectionError) as exc:
                last_status = None
                wait = self.backoff * (2 ** (attempt))
                if attempt >= self.max_retries: raise ApiError(None, str(exc)) from exc
                continue
            last_status = response.status_code
            if response.status_code == 200: return response.json()
            if response.status_code not in (429, 500, 502, 503, 504): raise ApiError(last_status, getattr(response, "text", ""))
            wait = self.backoff * (2 ** attempt)
            retry_after = response.headers.get("Retry-After")
            if retry_after is not None:
                try: wait = float(retry_after)
                except ValueError: pass
        raise ApiError(last_status, "retries exhausted")

    def get_rates(self, day: dt.date) -> dict:
        """Rates for `day` (or the closest earlier day that has rates, at most 7 days back). Cached."""
        if day in self._rates: return self._rates[day]
        for offset in range(8):
            candidate = day - timedelta(days=offset)
            try: data = self.get_json("/rates", {"date": candidate.isoformat()})
            except ApiError as exc:
                if exc.status == 404: continue
                raise
            rates = data["rates"]
            self._rates[day] = rates
            self._rates[candidate] = rates
            return rates
        raise ApiError(404, "no rates in fallback window")

    def get_rate(self, day: dt.date, currency: str) -> float:
        """Units of `currency` per 1 USD on `day`. USD is always 1.0 (no request)."""
        currency = str(currency).strip().upper()
        if currency == "USD": return 1.0
        rates = self.get_rates(day)
        if currency not in rates: raise ApiError(None, f"missing rate for {currency}")
        return float(rates[currency])

    def get_all_customers(self) -> list:
        """Every customer, following next_page until it is null."""
        result, page = [], 1
        while page is not None:
            data = self.get_json("/customers", {"page": page})
            result.extend(data.get("items", []))
            page = data.get("next_page")
        return result
