import os, requests
CMC_BASE = "pro-api.coinmarketcap.com"

def top_100_coins_cmc():
    cmc_key = os.getenv("CMC_API_KEY", "")   # ← 放函数里
    if not cmc_key:
        raise RuntimeError("CMC_API_KEY missing in .env")

    url = f"{CMC_BASE}/v1/cryptocurrency/listings/latest"
    params = {"start": 1, "limit": 100, "convert": "USD"}
    headers = {"X-CMC_PRO_API_KEY": cmc_key}
    r = requests.get(url, params=params, headers=headers, timeout=30)
    r.raise_for_status()
    data = r.json().get("data", [])
    return [{
        "coinId": str(row.get("slug") or row.get("id")),
        "symbol": (row.get("symbol") or "").lower(),
        "name": row.get("name"),
    } for row in data]
