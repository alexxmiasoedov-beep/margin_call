"""F8: одна и та же монета попадает и в список Ethereum (🐋), и в список «родных токенов Solana» (🐋⁺), если адрес в Solana
пришёл из сетей ввода Binance (или с основной платформы CMC), а CoinGecko этого адреса не знает."""
import os, sys, tempfile
sys.dont_write_bytecode = True
os.environ["STATE_FILE"] = os.path.join(tempfile.mkdtemp(), "state.json")
sys.path.insert(0, "/home/user/margin_call/bot")
import scanner
ETH = "0x" + "ab" * 20
MINT = "Mint" + "m" * 40
cmc = [{"id": 1, "symbol": "XXX", "name": "Xxx", "slug": "xxx", "circulatingSupply": 1e9, "quotes": [{"price": 1.0, "marketCap": 1e9}],
        "platform": {"slug": "ethereum", "token_address": ETH}}]
# CoinGecko знает монету только в Ethereum (адрес в Solana ещё не внесён или внесён другой)
cg = [{"id": "xxx", "name": "Xxx", "platforms": {"ethereum": ETH}}]
bnet = {"XXX": MINT}                                   # Binance принимает XXX и в сети SOL (мост)
px = {"XXX": 1.0}
print("_wd_map :", scanner._wd_map(cmc, cg, px))
print("_wds_map:", scanner._wds_map(cmc, cg, px, bnet))
# то же без сетей Binance: основная платформа CMC — Solana, у CoinGecko монета с тем же id имеет адрес в Ethereum, но другой адрес в Solana
cmc2 = [{"id": 2, "symbol": "YYY", "name": "Yyy", "slug": "yyy", "circulatingSupply": 1e9, "quotes": [{"price": 1.0, "marketCap": 1e9}],
         "platform": {"slug": "solana", "token_address": MINT}}]
cg2 = [{"id": "yyy", "name": "Yyy", "platforms": {"ethereum": ETH, "solana": "Old" + "o" * 41}}]
print("_wd_map  (CMC: Solana; CoinGecko: Ethereum + другой адрес Solana):", scanner._wd_map(cmc2, cg2, {"YYY": 1.0}))
print("_wds_map (то же):", scanner._wds_map(cmc2, cg2, {"YYY": 1.0}))
