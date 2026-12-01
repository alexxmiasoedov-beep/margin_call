"""T13: 🅱️ — сквозной сценарий: первое объявление серии → ожидание закрытия часа → вход; второе объявление (маржа) в серии —
пропуск; через 31 сут — новая серия; несколько монет; монета без фьючерса; фьючерс моложе суток; XAUt."""
from harness import *
import datetime
T0 = float(int(CLOCK[0] // 3600) * 3600 + 600)                 # hh:10:00
CLOCK[0] = T0
ONB = {"AAA": T0 - 100 * 86400, "BBB": T0 - 3600 * 5, "CCC": T0 - 50 * 86400, "XAUT": T0 - 50 * 86400, "BTC": T0 - 1000 * 86400}
def fake_request(method, path, params=None, signed=True, **kw):
    params = params or {}
    if path == "/fapi/v1/exchangeInfo":
        return {"symbols": [{"symbol": f"{s}USDT", "contractType": "PERPETUAL", "status": "TRADING", "quoteAsset": "USDT",
                             "onboardDate": int(o * 1000), "filters": []} for s, o in ONB.items()]}
    if path == "/fapi/v1/premiumIndex": return {"markPrice": "1.0", "lastFundingRate": "0.0001"}
    if path == "/fapi/v1/fundingInfo": return []
    raise AssertionError(path)
trader._request = fake_request
state = {"bl_seeded": T0 - 86400 * 50, "ann_list": {}}
def ann(title, age_min=2):
    return {"code": title[:20], "title": title, "ts": CLOCK[0] - age_min * 60, "cat": 48}
def step(new, note):
    LOG.clear(); m = scanner.spot_listing_rule(state, new)
    print(f"[{datetime.datetime.utcfromtimestamp(CLOCK[0]):%d.%m %H:%M}] {note}: msgs={[x.splitlines()[0] for x in m]} wait={ {k: datetime.datetime.utcfromtimestamp(v['T']).strftime('%H:%M') for k, v in state['bl_wait'].items()} }")
    for l in LOG: print("      ", l[:170])
step([ann("Binance Will List Acoin (AAA), Beta (BBB) and Gamma (GGG) with Seed Tag Applied")], "листинг трёх монет")
CLOCK[0] = T0 + 3000
step([ann("Binance Will Add Acoin (AAA) on Earn, Buy Crypto, Convert & Margin")], "маржа через 50 мин (та же серия)")
CLOCK[0] = T0 + 3000 + 61                                      # hh+1:01
step([], "после закрытия часа")
CLOCK[0] = T0 + 31 * 86400
step([ann("Introducing Acoin (AAA) on Binance HODLer Airdrops! Earn AAA")], "через 31 сут — новая серия, но сделка 🅱️ ещё открыта (30 сут) / кулдаун 29 сут")
CLOCK[0] += 3600
step([], "час спустя")
CLOCK[0] += 60
step([ann("Binance Will List Tether Gold (XAUt) with Seed Tag Applied")], "XAUt (фьючерс XAUTUSDT есть, BL_SKIP содержит XAUT)")
print("trades:", [(t["sym"], t["hold_h"]) for t in state.get("virtual_BL", {}).get("trades", [])])
