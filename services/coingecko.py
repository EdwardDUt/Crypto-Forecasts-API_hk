# services/coingecko.py
from __future__ import annotations
import os, requests, pandas as pd

BASE = os.getenv("COINGECKO_BASE", "https://api.coingecko.com/api/v3")

def _headers():
    """
    CoinGecko 从 2024 起要求带 API Key。
    不同账户可能要求不同 header 名，这里两种都试一下（demo/pro），保持兼容。
    """
    key = os.getenv("COINGECKO_API_KEY", "")
    h = {"accept": "application/json"}
    if key:
        # 这两个 header 名其一会生效；多放一个不影响
        h["x-cg-demo-api-key"] = key
        h["x-cg-pro-api-key"] = key
    return h

def daily_history(coin_id: str, days: int = 1200) -> pd.DataFrame:
    url = f"{BASE}/coins/{coin_id}/market_chart"
    params = {"vs_currency": "usd", "days": days, "interval": "daily"}
    r = requests.get(url, params=params, headers=_headers(), timeout=30)
    try:
        r.raise_for_status()
    except requests.HTTPError as e:
        # 打印更友好的错误，便于你排查
        raise RuntimeError(f"CoinGecko HTTP {r.status_code}: {r.text[:200]}") from e

    js = r.json()
    prices = js.get("prices", [])
    if not prices:
        return pd.DataFrame(columns=["date", "close"])
    df = pd.DataFrame(prices, columns=["ts", "price"])
    df["date"] = pd.to_datetime(df["ts"], unit="ms", utc=True).dt.date
    df = df.groupby("date", as_index=False)["price"].last()
    df = df.rename(columns={"price": "close"}).sort_values("date")
    return df
