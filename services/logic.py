from __future__ import annotations
from typing import List, Dict, Any
from datetime import date
from dateutil.relativedelta import relativedelta
import pandas as pd

from services.utils_dates import today_utc_date, next_days, months_from_now, years_from_now, iter_months_of_year
from services.forecast import estimate_cagr, daily_forecast, monthly_forecast, yearly_forecast
from services.cmc import top_100_coins_cmc
from services.coingecko import daily_history, month_avg, year_avg


def fmt_pct(x: float | None) -> float | None:
    if x is None: return None
    return float(round(x * 100.0, 2))

def build_coin_payload(coin: Dict[str, Any]) -> Dict[str, Any]:
    # Fetch history
    df = daily_history(coin["coinId"], days=800)  # ~2.2 years
    if df.empty:
        # empty payload with null forecasts
        return {
            "coinId": coin["coinId"],
            "symbol": coin["symbol"],
            "name": coin["name"],
            "forecasts": {
                "daily": [], "monthly": [], "yearly": [],
                "monthly_2040": [], "monthly_2050": [], "monthly_2060": [],
                "rolling_120m": []
            }
        }

    today = today_utc_date()
    # Baselines
    last_actual_close = float(df["close"].iloc[-1])  # treat as T-1 close
    prev_month_date = (today.replace(day=1) - relativedelta(months=1))
    prev_month_avg = month_avg(df, prev_month_date.year, prev_month_date.month)
    prev_year_avg = year_avg(df, today.year - 1)

    mu = estimate_cagr(df)

    # ---- Daily (30 days from tomorrow); change vs T-1 actual close ----
    daily_prices = daily_forecast(last_actual_close, mu, days=30)
    daily_payload = []
    for (d, p) in zip(next_days(30), daily_prices):
        chg = p - last_actual_close
        chgp = (chg / last_actual_close) if last_actual_close else None
        daily_payload.append({
            "date": d.isoformat(),
            "price": round(p, 2),
            "change": round(chg, 2) if chgp is not None else None,
            "changePercent": round(chgp * 100, 2) if chgp is not None else None
        })

    # ---- Monthly (12 months incl current month); change vs previous month avg ----
    monthly_prices = monthly_forecast(last_actual_close, mu, months=12)
    monthly_payload = []
    months = list(months_from_now(12, include_current=True))
    for (mdate, p) in zip(months, monthly_prices):
        if prev_month_avg and prev_month_avg > 0:
            chg = p - prev_month_avg
            chgp = chg / prev_month_avg
        else:
            chg = None; chgp = None
        monthly_payload.append({
            "month": f"{mdate.year:04d}-{mdate.month:02d}",
            "price": round(p, 2),
            "change": round(chg, 2) if chgp is not None else None,
            "changePercent": round(chgp * 100, 2) if chgp is not None else None
        })

    # ---- Yearly (10 years incl current year); change vs previous YEAR avg ----
    yearly_prices = yearly_forecast(last_actual_close, mu, years=10)
    yearly_payload = []
    years = list(years_from_now(10, include_current=True))
    for (yr, p) in zip(years, yearly_prices):
        if prev_year_avg and prev_year_avg > 0:
            chg = p - prev_year_avg
            chgp = chg / prev_year_avg
        else:
            chg = None; chgp = None
        yearly_payload.append({
            "year": str(yr),
            "price": round(p, 2),
            "change": round(chg, 2) if chgp is not None else None,
            "changePercent": round(chgp * 100, 2) if chgp is not None else None
        })

    # ---- monthly_2040/2050/2060: 12 months each; change fields = null ----
    y_targets = [2040, 2050, 2060]
    special_monthlies = {}
    # price at start-of-year offset using monthly compounding from last_actual_close
    # compute months ahead to Jan of target year
    from services.forecast import monthly_forecast as mfc
    for target_year in y_targets:
        # months ahead from current month start to Jan target_year
        start = today.replace(day=1)
        months_ahead = (target_year - start.year) * 12 + (1 - start.month)
        base_to_jan = mfc(last_actual_close, mu, months=max(0, months_ahead))
        price_at_jan = base_to_jan[-1] if base_to_jan else last_actual_close
        year_prices = mfc(price_at_jan, mu, months=12)
        arr = []
        for idx, (yr, m) in enumerate([(target_year, m) for m in range(1,13)]):
            arr.append({
                "month": f"{yr:04d}-{m:02d}",
                "price": round(year_prices[idx], 2) if idx < len(year_prices) else round(price_at_jan, 2),
                "change": None,
                "changePercent": None
            })
        special_monthlies[f"monthly_{target_year}"] = arr

    # ---- rolling_120m: include current month; change vs previous month avg ----
    rolling_m_prices = mfc(last_actual_close, mu, months=120)
    rolling_payload = []
    months120 = list(months_from_now(120, include_current=True))
    for (mdate, p) in zip(months120, rolling_m_prices):
        if prev_month_avg and prev_month_avg > 0:
            chg = p - prev_month_avg
            chgp = chg / prev_month_avg
        else:
            chg = None; chgp = None
        rolling_payload.append({
            "month": f"{mdate.year:04d}-{mdate.month:02d}",
            "price": round(p, 2),
            "change": round(chg, 2) if chgp is not None else None,
            "changePercent": round(chgp * 100, 2) if chgp is not None else None
        })

    return {
        "coinId": coin["coinId"],
        "symbol": coin["symbol"],
        "name": coin["name"],
        "forecasts": {
            "daily": daily_payload,
            "monthly": monthly_payload,
            "yearly": yearly_payload,
            "monthly_2040": special_monthlies["monthly_2040"],
            "monthly_2050": special_monthlies["monthly_2050"],
            "monthly_2060": special_monthlies["monthly_2060"],
            "rolling_120m": rolling_payload
        }
    }

def build_full_response() -> List[Dict[str, Any]]:
    try:
        coins = top_100_coins_cmc()
    except Exception as e:
    # 兜底：CMC 挂了时回退 CoinGecko 的Top100
        from services.coingecko import top_100_coins
        coins = top_100_coins()

    out = []
    for c in coins:
        try:
            out.append(build_coin_payload(c))
        except Exception as e:
            # fail-soft: return minimal record if coin fetch fails
            out.append({
                "coinId": c["coinId"],
                "symbol": c["symbol"],
                "name": c["name"],
                "forecasts": {
                    "daily": [], "monthly": [], "yearly": [],
                    "monthly_2040": [], "monthly_2050": [], "monthly_2060": [],
                    "rolling_120m": []
                },
                "error": str(e)
            })
    return out
