from __future__ import annotations
import math
from typing import List, Dict, Any
from datetime import date
import pandas as pd

def estimate_cagr(df: pd.DataFrame) -> float:
    # CAGR based on last 365 days if available, else fallback to shorter
    if df.empty: return 0.0
    if len(df) < 30: return 0.0
    last = float(df["close"].iloc[-1])
    # pick a point ~365 days ago; if not, use first
    ref_idx = max(0, len(df)-365)
    ref = float(df["close"].iloc[ref_idx])
    if ref <= 0: return 0.0
    years = max(1/12, (len(df)-ref_idx)/365.0)
    cagr = (last / ref) ** (1/years) - 1.0
    # clamp extremes
    return max(-0.9, min(1.5, cagr))

def daily_forecast(last_price: float, mu_annual: float, days: int = 30) -> List[float]:
    # geometric compounding by day
    g = (1.0 + mu_annual) ** (1/365.0) - 1.0
    out = []
    p = last_price
    for k in range(1, days+1):
        p = p * (1.0 + g)
        out.append(float(p))
    return out

def monthly_forecast(last_price: float, mu_annual: float, months: int = 12) -> List[float]:
    g = (1.0 + mu_annual) ** (1/12.0) - 1.0
    out = []
    p = last_price
    for k in range(1, months+1):
        p = p * (1.0 + g)
        out.append(float(p))
    return out

def yearly_forecast(last_price: float, mu_annual: float, years: int = 10) -> List[float]:
    g = mu_annual
    out = []
    p = last_price
    for k in range(1, years+1):
        p = p * (1.0 + g)
        out.append(float(p))
    return out
