# test_cmc.py
import os
import requests
from dotenv import load_dotenv

load_dotenv()  # 读取 .env

CMC_KEY = os.getenv("CMC_API_KEY")
if not CMC_KEY:
    raise RuntimeError("❌ 没找到 CMC_API_KEY，请先在 .env 里设置。")

url = "https://pro-api.coinmarketcap.com/v1/cryptocurrency/listings/latest"
params = {"start": 1, "limit": 5, "convert": "USD"}  # 只取前5个币做测试
headers = {"X-CMC_PRO_API_KEY": CMC_KEY}

print("➡️ 正在请求 CoinMarketCap API ...")
r = requests.get(url, params=params, headers=headers, timeout=30)

if r.status_code == 200:
    data = r.json().get("data", [])
    print(f"✅ 成功获取 {len(data)} 个币种。示例：")
    for coin in data:
        print(f"- {coin['name']} ({coin['symbol']}) rank={coin['cmc_rank']}")
else:
    print("❌ 请求失败:", r.status_code, r.text)
