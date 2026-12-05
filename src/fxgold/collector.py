"""Thu thap du lieu tu API cong khai.

Nguon:
  * Frankfurter (https://frankfurter.dev) - ty gia tham chieu ECB (khong co VND), mien phi, khong can key.
  * Yahoo Finance chart API - endpoint khong chinh thuc: GC=F (vang COMEX, USD/oz) va VND=X (USD/VND).
Ca hai tra ve JSON; ham parse_* tach rieng de kiem thu offline.
"""
from __future__ import annotations

from datetime import date

import pandas as pd
import requests

FRANKFURTER_URL = "https://api.frankfurter.dev/v1/{start}..{end}"
YAHOO_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
CURRENCIES = ["VND", "EUR", "JPY", "GBP", "CNY", "KRW", "AUD", "SGD", "THB"]
HEADERS = {"User-Agent": "Mozilla/5.0 (fxgold-tracker; student project)"}


class CollectorError(RuntimeError):
    pass


def _get_json(url: str, params: dict | None = None, timeout: int = 30) -> dict:
    try:
        r = requests.get(url, params=params, headers=HEADERS, timeout=timeout)
        r.raise_for_status()
        return r.json()
    except (requests.RequestException, ValueError) as e:
        raise CollectorError(f"Loi goi API {url}: {e}") from e


# ---------- Frankfurter ----------
def parse_frankfurter(payload: dict) -> pd.DataFrame:
    """payload['rates'] = {'2024-01-02': {'VND': 24300.0, 'EUR': 0.91}, ...} (1 USD = x)."""
    rates = payload.get("rates")
    if not isinstance(rates, dict) or not rates:
        raise CollectorError("Phan hoi Frankfurter khong co 'rates'")
    rows = [(d, cur, v) for d, day in rates.items() for cur, v in day.items()]
    return pd.DataFrame(rows, columns=["date", "currency", "usd_to"])


def fetch_fx(start: date, end: date, currencies: list[str] | None = None) -> pd.DataFrame:
    """Tra ve DataFrame tho: date, currency, usd_to (1 USD = usd_to don vi currency).

    ECB (Frankfurter) KHONG co VND, nen: ty gia cheo lay tu Frankfurter, USD/VND lay tu Yahoo (VND=X).
    """
    symbols = [c for c in (currencies or CURRENCIES) if c not in ("USD", "VND")]
    payload = _get_json(
        FRANKFURTER_URL.format(start=start.isoformat(), end=end.isoformat()),
        {"base": "USD", "symbols": ",".join(symbols)},
    )
    cross = parse_frankfurter(payload)
    return pd.concat([cross, fetch_usd_vnd(start, end)], ignore_index=True)


def fetch_usd_vnd(start: date, end: date) -> pd.DataFrame:
    """USD/VND tu Yahoo Finance (ma VND=X) -> cot date, currency='VND', usd_to."""
    y = fetch_gold(start, end, symbol="VND=X").dropna()
    out = y.rename(columns={"xau_usd": "usd_to"})
    out["currency"] = "VND"
    out["date"] = out["date"].dt.strftime("%Y-%m-%d")
    return out[["date", "currency", "usd_to"]]


# ---------- Yahoo Finance (vang) ----------
def parse_yahoo(payload: dict) -> pd.DataFrame:
    try:
        res = payload["chart"]["result"][0]
        ts = res["timestamp"]
        close = res["indicators"]["quote"][0]["close"]
    except (KeyError, IndexError, TypeError) as e:
        raise CollectorError("Phan hoi Yahoo khong dung dinh dang") from e
    df = pd.DataFrame({"date": pd.to_datetime(ts, unit="s").normalize(), "xau_usd": close})
    return df


def fetch_gold(start: date, end: date, symbol: str = "GC=F") -> pd.DataFrame:
    p1 = int(pd.Timestamp(start).timestamp())
    p2 = int(pd.Timestamp(end).timestamp()) + 86400
    payload = _get_json(YAHOO_URL.format(symbol=symbol),
                        {"period1": p1, "period2": p2, "interval": "1d"})
    return parse_yahoo(payload)
