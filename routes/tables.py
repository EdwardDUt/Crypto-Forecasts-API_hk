# routes/tables.py
from datetime import date, timedelta
from typing import Dict, List, Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from calendar import monthrange

from services.auth import verify_bearer
from services.coingecko import get_coin_market_chart, get_simple_price

router = APIRouter(prefix="/v1/crypto", tags=["tables"])

# ---------- 数据模型 ----------
class Row(BaseModel):
    period: str
    price: float
    delta: float
    deltaRate: float

class Tables(BaseModel):
    table1_daily_30d: List[Row]
    table2_monthly_12m: List[Row]
    table3_yearly_10y: List[Row]
    table4_monthly_2040: List[Row]
    table5_monthly_2050: List[Row]
    table6_monthly_2060: List[Row]
    table7_monthly_rolling_120m: List[Row]

class CoinTablesResponse(BaseModel):
    coinId: str
    symbol: str
    name: str
    lastPrice: float
    predicted: float = Field(..., description="最近5个时间点的均值")
    generatedAt: str
    tables: Tables

# ---------- 小工具 ----------
def ymd(dt: date) -> str:
    return dt.isoformat()

def ym(dt: date) -> str:
    return f"{dt.year:04d}-{dt.month:02d}"

def add_months(dt: date, k: int) -> date:
    # 向前/向后偏移 k 个月
    y = dt.year + (dt.month - 1 + k) // 12
    m = (dt.month - 1 + k) % 12 + 1
    d = min(dt.day, monthrange(y, m)[1])
    return date(y, m, d)

def table_with_baseline(periods: List[str], predicted: float, baseline_price: float) -> List[Row]:
    rows: List[Row] = []
    prev_price = baseline_price
    for i, per in enumerate(periods):
        price = predicted
        delta = round(price - prev_price, 6)
        delta_rate = round((delta / prev_price), 6) if prev_price > 0 else 0.0
        rows.append(Row(period=per, price=round(price, 6), delta=delta, deltaRate=delta_rate))
        prev_price = price  # 之后的对比都与上一行比较
    return rows

def table_without_baseline(periods: List[str], predicted: float) -> List[Row]:
    rows: List[Row] = []
    prev_price = None
    for i, per in enumerate(periods):
        price = predicted
        if prev_price is None:
            delta, delta_rate = 0.0, 0.0
        else:
            delta = round(price - prev_price, 6)
            delta_rate = round((delta / prev_price), 6) if prev_price > 0 else 0.0
        rows.append(Row(period=per, price=round(price, 6), delta=delta, deltaRate=delta_rate))
        prev_price = price
    return rows

def compute_predicted_from_last5(closes: List[float], fallback: float) -> float:
    if closes:
        n = min(5, len(closes))
        return sum(closes[-n:]) / n
    return fallback

# ---------- 主路由 ----------
@router.get("/tables", response_model=CoinTablesResponse)
def build_tables(
    id: str = Query(..., description="CoinGecko coin id（单个）例如 bitcoin"),
    _auth=Depends(verify_bearer),
):
    today = date.today()

    # 近 30 天日线（用于拿 5 个时间点和 lastPrice 兜底）
    try:
        chart = get_coin_market_chart(id, vs_currency="usd", days=30, interval="daily")
        closes = [float(p[1]) for p in chart.get("prices", []) if isinstance(p, (list, tuple)) and len(p) >= 2]
    except Exception:
        closes = []

    # 今日价（基准）
    try:
        simple = get_simple_price([id], vs_currency="usd")
        last_price = float(simple.get(id, {}).get("usd", 0.0))
    except Exception:
        last_price = closes[-1] if closes else 0.0

    if last_price <= 0:
        raise HTTPException(502, "上游不可用或 id 不合法，无法获取价格")

    predicted = compute_predicted_from_last5(closes, last_price)

    # -------- 表1：当日往后 30 天（不含当日） --------
    periods_1 = [ymd(today + timedelta(days=i)) for i in range(1, 31)]
    table1 = table_with_baseline(periods_1, predicted, baseline_price=last_price)

    # -------- 表2：当前“月”起往后 12 个月（含当月） --------
    # 每天调用会根据当天所在月份变化（例如 2025-08-24 -> 2025-08 ~ 2026-07）
    start_m = date(today.year, today.month, 1)
    periods_2 = [ym(add_months(start_m, i)) for i in range(0, 12)]
    table2 = table_with_baseline(periods_2, predicted, baseline_price=last_price)

    # -------- 表3：当前“年”起往后 10 年（含当年） --------
    start_y = date(today.year, 1, 1)
    periods_3 = [f"{today.year + i:04d}" for i in range(0, 10)]
    table3 = table_with_baseline(periods_3, predicted, baseline_price=last_price)

    # -------- 表4/5/6：固定年份 12 个月（不随当前日期变化） --------
    def fixed_year_months(year: int) -> List[str]:
        return [f"{year:04d}-{m:02d}" for m in range(1, 13)]
    table4 = table_without_baseline(fixed_year_months(2040), predicted)
    table5 = table_without_baseline(fixed_year_months(2050), predicted)
    table6 = table_without_baseline(fixed_year_months(2060), predicted)

    # -------- 表7：从当月起滚动 120 个月（含当月） --------
    periods_7 = [ym(add_months(start_m, i)) for i in range(0, 120)]
    table7 = table_with_baseline(periods_7, predicted, baseline_price=last_price)

    from datetime import datetime, timezone
    return CoinTablesResponse(
        coinId=id,
        symbol=id.upper(),
        name=id,
        lastPrice=round(last_price, 6),
        predicted=round(predicted, 6),
        generatedAt=datetime.now(timezone.utc).isoformat(),
        tables=Tables(
            table1_daily_30d=table1,
            table2_monthly_12m=table2,
            table3_yearly_10y=table3,
            table4_monthly_2040=table4,
            table5_monthly_2050=table5,
            table6_monthly_2060=table6,
            table7_monthly_rolling_120m=table7,
        )
    )
