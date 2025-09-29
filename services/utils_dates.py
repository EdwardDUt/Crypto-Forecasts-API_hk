from __future__ import annotations
from datetime import datetime, timedelta, timezone, date
from dateutil.relativedelta import relativedelta

def today_utc_date() -> date:
    return datetime.now(timezone.utc).date()

def next_days(n: int):
    d0 = today_utc_date()
    for k in range(1, n+1):
        yield d0 + timedelta(days=k)

def months_from_now(n: int, include_current=True):
    d0 = today_utc_date().replace(day=1)
    start = 0 if include_current else 1
    for k in range(start, start+n):
        yield (d0 + relativedelta(months=+k))

def years_from_now(n: int, include_current=True):
    d0 = today_utc_date().replace(month=1, day=1)
    start = 0 if include_current else 1
    for k in range(start, start+n):
        yield d0.year + k

def iter_months_of_year(year: int):
    for m in range(1, 13):
        yield year, m
