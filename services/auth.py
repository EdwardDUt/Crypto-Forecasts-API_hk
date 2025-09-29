# services/auth.py
from typing import Optional
import os
from fastapi import HTTPException, status

def _server_token() -> str:
    # 每次动态读取，避免导入顺序/热重载导致拿到空值
    return os.getenv("API_TOKEN", "")

def verify_token(authorization: Optional[str]) -> None:
    server_token = _server_token()
    if not server_token:
        # 服务端缺少 API_TOKEN，属于配置问题
        raise HTTPException(status_code=500, detail="Server missing API token.")
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    token = authorization.split(" ", 1)[1].strip()
    if token != server_token:
        raise HTTPException(status_code=401, detail="Invalid token")
