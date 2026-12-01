import json, time, urllib.request, urllib.error
UA = {"User-Agent": "research-script/1.0"}
def get(url, n=400):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:n]
    except Exception as e:
        return None, repr(e)[:n]
# CMC: форма ответа (limit=3 вместо 5000)
s, j = get("https://api.coinmarketcap.com/data-api/v3/cryptocurrency/listing?start=1&limit=3&sortBy=market_cap&sortType=desc&convert=USD&cryptoType=all&tagType=all&audited=false")
try:
    c = j["data"]["cryptoCurrencyList"][0]
    print("CMC", s, c["symbol"], [(q.get("name"), q.get("price"), q.get("marketCap")) for q in c["quotes"]], "| totalCount", j["data"].get("totalCount"))
except Exception as e:
    print("CMC", s, str(j)[:300], e)
# OKX C2C
s, j = get("https://www.okx.com/v3/c2c/tradingOrders/books?quoteCurrency=cny&baseCurrency=usdt&side=sell&paymentMethod=all&userType=all&showTrade=false&showFollow=false&showAlreadyTraded=false&isAbleFilter=false")
try:
    d = j["data"]
    print("OKX", s, "ключи data:", list(d.keys()), "| sell:", len(d.get("sell") or []), "buy:", len(d.get("buy") or []),
          "| цены sell (первые 12 как пришли):", [x["price"] for x in (d.get("sell") or [])[:12]])
    p = sorted(float(x["price"]) for x in d["sell"])[:10]
    print("   бот: best", p[0], "med10", p[len(p) // 2], "| side у первой записи:", (d.get("sell") or [{}])[0].get("side"))
except Exception as e:
    print("OKX", s, str(j)[:300], e)
s, j = get("https://api.frankfurter.app/latest?from=USD&to=CNY,TRY,KRW")
print("frankfurter", s, str(j)[:200])
# futures/data: startTime старше 30 сут
now = int(time.time())
s, j = get(f"https://www.binance.com/futures/data/openInterestHist?symbol=BTCUSDT&period=1h&startTime={(now - 31 * 86400) * 1000}&endTime={(now - 3600) * 1000}&limit=3")
print("OI startTime 31 сут назад:", s, str(j)[:160])
s, j = get(f"https://www.binance.com/futures/data/openInterestHist?symbol=BTCUSDT&period=1h&startTime={(now - 30 * 86400 + 300) * 1000}&endTime={(now - 3600) * 1000}&limit=3")
print("OI startTime 30 сут − 5 мин:", s, str(j)[:120])
