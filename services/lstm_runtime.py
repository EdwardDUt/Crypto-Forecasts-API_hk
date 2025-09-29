# services/lstm_runtime.py
from __future__ import annotations
import os, json, pickle
from pathlib import Path
from typing import List, Dict, Any

import numpy as np
import pandas as pd
from sklearn.preprocessing import MinMaxScaler
from tensorflow.keras.models import Sequential, load_model
from tensorflow.keras.layers import LSTM, Dense, Dropout

from services.coingecko import daily_history  # 用 CG 拉历史日线（CMC 免费档历史不全）

MODELS_ROOT = Path(os.getenv("LSTM_MODELS_DIR", "models"))

def _model_dir(symbol: str) -> Path:
    return MODELS_ROOT / symbol.upper()

def _paths(symbol: str):
    d = _model_dir(symbol)
    return d / "model.keras", d / "scaler.pkl", d / "meta.json"

def _build_model(input_shape=(60,1)):
    m = Sequential([
        LSTM(64, return_sequences=True, input_shape=input_shape),
        Dropout(0.2),
        LSTM(32),
        Dropout(0.2),
        Dense(1)
    ])
    m.compile(loss="mse", optimizer="adam")
    return m

def _make_sequences(close: np.ndarray, window: int):
    close = close.reshape(-1, 1)
    scaler = MinMaxScaler()
    scaled = scaler.fit_transform(close)
    X, y = [], []
    for i in range(window, len(scaled)):
        X.append(scaled[i-window:i, 0])
        y.append(scaled[i, 0])
    X = np.array(X).reshape(-1, window, 1)
    y = np.array(y).reshape(-1, 1)
    return X, y, scaler

def train_symbol(coin_id: str, symbol: str, start_days: int = 1200, window: int = 60,
                 epochs: int = 20, batch_size: int = 32) -> Dict[str, Any]:
    df = daily_history(coin_id, days=start_days)
    if df.empty or len(df) < window + 30:
        raise RuntimeError(f"not enough history for {symbol}")
    close = df["close"].values.astype("float32")
    X, y, scaler = _make_sequences(close, window)
    split = int(len(X) * 0.9)
    Xtr, ytr = X[:split], y[:split]
    Xva, yva = X[split:], y[split:] if split < len(X) else (X, y)

    model = _build_model(input_shape=(window,1))
    model.fit(Xtr, ytr, validation_data=(Xva, yva), epochs=epochs, batch_size=batch_size, verbose=1)

    d = _model_dir(symbol)
    d.mkdir(parents=True, exist_ok=True)
    model_path, scaler_path, meta_path = _paths(symbol)
    model.save(model_path)
    with open(scaler_path, "wb") as f:
        pickle.dump(scaler, f)
    meta = {"coin_id": coin_id, "symbol": symbol.upper(), "window": window, "epochs": epochs}
    with open(meta_path, "w") as f:
        json.dump(meta, f)
    return {"status": "ok", "symbol": symbol.upper(), "samples": int(len(y)), "window": window}

def _load_artifacts(symbol: str):
    model_path, scaler_path, meta_path = _paths(symbol)
    if not model_path.exists() or not scaler_path.exists():
        return None, None, {}
    model = load_model(model_path)
    with open(scaler_path, "rb") as f:
        scaler = pickle.load(f)
    meta = {}
    if meta_path.exists():
        meta = json.loads(meta_path.read_text())
    return model, scaler, meta

def predict_symbol(coin_id: str, symbol: str, n_days: int = 30) -> List[Dict[str, Any]]:
    model, scaler, meta = _load_artifacts(symbol)
    if model is None:
        raise RuntimeError(f"model not found for {symbol}. Train first.")
    df = daily_history(coin_id, days=400)
    if df.empty:
        raise RuntimeError(f"no history for {coin_id}")
    window = int((meta or {}).get("window", 60))
    close = df["close"].values.reshape(-1,1)
    if len(close) < window:
        raise RuntimeError(f"history too short for {symbol}")
    seq = scaler.transform(close[-window:]).reshape(1, window, 1)
    preds_scaled = []
    cur = seq.copy()
    for _ in range(n_days):
        yhat = model.predict(cur, verbose=0)[0,0]
        preds_scaled.append(yhat)
        cur = np.concatenate([cur[:,1:,:], np.array([[[yhat]]])], axis=1)
    preds = scaler.inverse_transform(np.array(preds_scaled).reshape(-1,1)).ravel().tolist()
    start = pd.to_datetime(df["date"].iloc[-1]) + pd.Timedelta(days=1)
    return [{"date": (start + pd.Timedelta(days=i)).date().isoformat(),
             "price": round(float(p), 6)} for i, p in enumerate(preds)]
