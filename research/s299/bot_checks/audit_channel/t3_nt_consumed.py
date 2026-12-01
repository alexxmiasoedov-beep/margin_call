"""T3: 🆕 — решение по монете принимается один раз: сбой Binance в этот проход (нет списка контрактов или цены) = сделка
потеряна навсегда, хотя окно входа 24–72 ч."""
from harness import *
T0 = CLOCK[0]
scanner._known = {"OLD"}
scanner._bf_log = {1: [int(T0 - 25 * 3600), "NEWC OLD"]}          # NEWC впервые в канале 25 ч назад
MODE = ["nolist"]
def fake_request(method, path, params=None, signed=True, **kw):
    if path == "/fapi/v1/exchangeInfo":
        return {"code": -1, "msg": "timeout"} if MODE[0] == "nolist" else exchange_info(["NEWC", "BTC"], T0 - 5 * 86400)
    if path == "/fapi/v1/premiumIndex":
        return {"code": -1, "msg": "timeout"} if MODE[0] != "ok" else {"markPrice": "1.0", "lastFundingRate": "0.0001"}
    if path == "/fapi/v1/fundingInfo":
        return []
    raise AssertionError(path)
trader._request = fake_request
for mode in ("nolist", "noprice"):
    MODE[0] = mode; trader._contracts.clear(); LOG.clear()
    state = {"ann_list": {"NEWC": T0 - 2 * 86400}}                # листинг спота объявлен 2 сут назад
    m = scanner.newtoken_rule(state)
    print(f"mode={mode}: msgs={m}; nt_done={list(state['nt_done'])}; log={[l for l in LOG if 'НОВЫЙ ТОКЕН' in l]}")
    MODE[0] = "ok"; trader._contracts.clear(); CLOCK[0] += 60
    m2 = scanner.newtoken_rule(state)
    print(f"   next pass (Binance ok): msgs={m2}; trades={[t['sym'] for t in state.get('virtual_NT', {}).get('trades', [])]}")
    assert not m2 and not state.get("virtual_NT", {}).get("trades")
print("CONFIRMED: one transient Binance failure at the decision pass = 🆕 trade lost (logged as «нет фьючерса» / «уже открыта»)")
