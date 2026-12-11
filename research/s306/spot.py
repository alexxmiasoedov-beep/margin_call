"""s306 — спотовые 15-мин свечи Binance BTC, ETH, XRP, SOL, TRX к USDT за 09.2020–11.2026 (архив data.binance.vision).
Выход: /home/user/mc_data/s306/<ПАРА>.npz (t — начало свечи, c, qv). Запуск: python3 -I spot.py"""
import sys

sys.path.insert(0, "/home/user/mc_research/research/s305")
import fetch  # noqa: E402

fetch.OUT = "/home/user/mc_data/s306"
for p in ("BTCUSDT", "ETHUSDT", "XRPUSDT", "SOLUSDT", "TRXUSDT"):
    import os
    os.makedirs("/home/user/mc_data/s306/try", exist_ok=True)
    print(fetch.try_pair(p), flush=True)
