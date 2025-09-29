# Crypto Forecasts API (FastAPI)

Implements the API you specified:

- **URL**: `/v1/crypto/forecasts` (GET)
- **Auth**: `Authorization: Bearer <API_TOKEN>`
- **Response**: Top-100 coins with daily(30), monthly(12), yearly(10), 2040/2050/2060-monthly(12 each), rolling_120m(120)

Data is derived at request time using CoinGecko (public) and a simple drift model based on the last 365 days CAGR per coin.
Changes (`change`, `changePercent`) are computed according to your spec.

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -U pip
pip install -r requirements.txt

cp .env.example .env
# edit .env to set API_TOKEN (a sample token is already provided)

uvicorn main:app --host 0.0.0.0 --port 8000
```

Test:
```bash
curl -H "Authorization: Bearer taodu3" http://localhost:8000/v1/crypto/forecasts | head
```

## Notes
- This is a lightweight baseline. For production, add caching (Redis), rate-limit handling, retries/backoff, and monitoring.
- CoinGecko has fair-use limits. For 100 coins this endpoint may take several seconds. Consider background caching or pre-compute.
