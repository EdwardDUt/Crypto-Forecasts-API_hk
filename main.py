from __future__ import annotations
import os
from typing import Optional, List
from fastapi import FastAPI, HTTPException, Header

from pathlib import Path
from dotenv import load_dotenv
load_dotenv(dotenv_path=Path(__file__).resolve().parent / ".env")

from services.auth import verify_token
from services.cmc import top_100_coins_cmc
from services.lstm_runtime import train_symbol, predict_symbol

app = FastAPI(title="Crypto Forecasts API", version="0.2.0")

# --------- Pydantic body ---------
from pydantic import BaseModel
class TrainBody(BaseModel):
    symbols: Optional[List[str]] = None
    window: int = 60
    epochs: int = 20
    batch_size: int = 32
    start_days: int = 1200

# --------- 小工具：Top100 获取 + 兜底 ---------
def _get_top100():
    try:
        return top_100_coins_cmc()
    except Exception as e:
        # 可选兜底：如果 CMC 取数失败，尝试用 CoinGecko 的榜单
        try:
            from services.coingecko import top_100_coins as cg_top
            return cg_top()
        except Exception:
            raise HTTPException(status_code=502, detail=f"Failed to fetch top-100: {e}")

# --------- 路由 ---------
@app.get("/healthz")
def healthz():
    return {"status": "ok"}

@app.post("/v1/crypto/lstm/train")
def lstm_train(body: TrainBody, authorization: Optional[str] = Header(None)):
    verify_token(authorization)
    coins = _get_top100()
    want = set([s.lower() for s in (body.symbols or [c["symbol"] for c in coins])])
    sym2id = {c["symbol"]: c["coinId"] for c in coins if c["symbol"] in want}
    results = []
    for sym, cid in sym2id.items():
        try:
            res = train_symbol(
                coin_id=cid, symbol=sym,
                start_days=body.start_days, window=body.window,
                epochs=body.epochs, batch_size=body.batch_size
            )
            results.append({"symbol": sym.upper(), "status": "ok", **res})
        except Exception as e:
            results.append({"symbol": sym.upper(), "status": "error", "error": str(e)})
    return {"trained": results}

@app.get("/v1/crypto/lstm")
def lstm_predict(symbols: Optional[str] = None, n_days: int = 30,
                 authorization: Optional[str] = Header(None)):
    verify_token(authorization)
    coins = _get_top100()
    if symbols:
        want = [s.strip().lower() for s in symbols.split(",") if s.strip()]
        coins = [c for c in coins if c["symbol"] in want]
    out = []
    for c in coins:
        try:
            preds = predict_symbol(coin_id=c["coinId"], symbol=c["symbol"], n_days=n_days)
            out.append({
                "coinId": c["coinId"], "symbol": c["symbol"], "name": c["name"],
                "predictions": preds  # 只返回日期+价格
            })
        except Exception as e:
            out.append({
                "coinId": c["coinId"], "symbol": c["symbol"], "name": c["name"],
                "predictions": [], "error": str(e)
            })
    return out
