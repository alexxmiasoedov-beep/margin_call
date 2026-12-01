# Independent re-computation: channel and announcement journals (💸 ↩️ ↩️⁷ 🏦 🏦³ 🅱️ 📢 🆕)

All numbers below come from my own code in `/home/user/mc_audit/r_channel/` on the audit engine `aud.py`
(entry at 15-min close, fee 0.1%, stop slippage 0.2%, actual funding). No old research script was imported or run.
"t wk" = weekly-clustered t (`aud.tstat`), "t iid" = plain per-trade t (what the old write-ups report).
Halves use the old split dates (01.12.2025 for s9/s10/s13/s21/s22, 01.10.2025 for s12).

| Journal | My n (per month) | My mean net | t wk / t iid | 1st / 2nd half | Reported | Verdict |
|---|---|---|---|---|---|---|
| 💸 RW, stop 50%, 7 d | 763 (38.9) | +3.27% | 2.96 / 4.10 | +3.90% (515) / +1.97% (248) | 763, +3.27%, t 4.1, +3.90 / +1.97 | REPRODUCED exactly |
| ↩️ RP, 10/25/48 h | 114 (6.1) | +3.09% | 4.06 / 3.19 | +2.83% (68) / +3.48% (46) | 114, +3.09%, t 3.2, +2.83 / +3.48 | REPRODUCED exactly |
| ↩️⁷ RP7, 10/25/168 h | 114 (6.1) | +3.99% | 4.40 / 3.86 | +3.47% / +4.76% | 114, +3.99%, t 3.9, +3.47 / +4.76 | REPRODUCED exactly |
| 🏦 BF, no stop (s10/s13 base) | 888 (47) | short +2.94%, hedged +3.16% | hedged 4.05 / 4.79 | hedged sum +12.1 / +16.0 | 884, +3.03% / +3.26%, sum +28.8 (+12.8 / +16.0) | REPRODUCED (my sum +28.1) |
| 🏦 BF, stop +100% | 897 (48), 22 stops | short +1.86%, hedged +2.07% | short 1.74, hedged 2.37 | hedged sum +11.2 / +7.4 | 893, 21 stops, hedged +2.21%, sum +19.7 (+12.1 / +7.6) | REPRODUCED (my sum +18.6) |
| 🏦³ BF3, stop +300% | 888, 1 stop | short +2.78%, hedged +3.01% | hedged 3.56 | hedged sum +12.1 / +14.6 | 1 stop, +3.10%, sum +27.4 (+12.8 / +14.6) | REPRODUCED (my sum +26.7) |
| 🅱️ BL, 30 d, stop 50% | 63 events, 62 trades (3.0) | +12.72% | 1.85 / 2.24 (by day 2.05) | +10.79% (44) / +17.43% (18) | 63 events, +12.72%, t 2.0, +10.79 / +17.43, stops 27% | REPRODUCED exactly |
| 📢 AN, 7 d, stop 25% | 151 (6.2) | +10.19% | 3.73 / 4.80 | +13.31% (55) / +8.41% (96) | 156, +9.6%, +12.4 / +8.0 | DIFFERS slightly, cause found |
| 🆕 NT, 21 d, stop 60% | 42 (2.3) | +23.30% | 4.75 / 5.03 | +24.30% (22) / +22.21% (20) | 40, +22.9%, +23.6 / +22.2 | REPRODUCED, 2 extra trades explained |

## 1. 💸 virtual_RW — REPRODUCED

Rule as implemented (`rw_bt.py`):
- At each hour close T, for every channel coin outside the stablecoin list, the latest post with the coin is ≤ 30 min old
  at T and another is ≤ 30 min old at T − 4 h.
- REP(T) ≥ 1.5 × REP(T − 4 h) and REP(T) ≥ 20k $; not (BOR ≥ 1.5 × BOR(T − 4 h) and BOR ≥ 50k $).
- Perp by `_fut_sym` prefixes, at least 97 closed candles, |close(T) / close(T − 4 h) − 1| ≥ 5%.
- Short at the close of candle T, 7 d, no take, stop +50%. Per perp: previous trade closed and ≥ 24 h since its entry.

Secondary figures also match: after rise +4.48% (260), after fall +2.65% (503), stop 25% 782 / +2.65%, 48 h +0.86%,
240 h +3.52%, "from 100k $" +4.32%.

Findings:
- No look-ahead found. Entry 15 / 30 / 60 min later gives +3.31 / +3.47 / +3.40%, so latency is harmless.
- The reported t 4.1 is an iid t. Up to 28 positions are open at once; weekly-clustered t is 2.96, just under 3.
  The second half (after 01.12.2025) is +1.97% with t wk 1.2; 2026Q2 is −2.0%.
- The 01.12.2025 split is unequal (515 / 248 trades). Split by equal count it is +2.96% / +3.58%.
- Frequency has collapsed. "38 a month" is a 20-month average; from 05.2026 to 09.2026 there are 14, 10, 11, 11, 7
  trades a month. Channel posts shrank from about 27 coins per post (2025Q4–2026Q1) to about 9 (2026Q3), and median REP
  fell from 94k $ (2025Q4) to 4k $ (2026Q3), so the 20k $ threshold rarely fires.
- Survivorship is negligible: one signal lost to a delisting (LRC, +2.5% to settlement), five to the end of data.

## 2. ↩️ virtual_RP and ↩️⁷ virtual_RP7 — REPRODUCED

Rule as implemented (`rp_bt.py`):
- A post of the coin falls in candle [T − 15 min, T), and its series in the channel (gaps ≤ 30 min) is ≥ 6 h long.
- REP ≥ 2 × max(REP of the post about an hour earlier, 1) and at least +20k $; the hour-ago post is the last one
  ≤ ts − 60 min and no older than 75 min.
- The post is the first "jump" in an hour (×1.5 and +10k $ with series ≥ 2 h; the hour counts from the previous such post).
- Perp with ≥ 97 candles, |close(T) / close(T − 24 h) − 1| ≥ 10%.
- Short at the close of T, take 10 / stop 25, 48 h (↩️) or 168 h (↩️⁷); same 24 h cooldown rule as 💸.

I ran two variants: jump chain over the whole series (the s9 description) and an emulation of the bot's 10-hour post
window. Both give the same 114 entries.

Findings:
- No look-ahead found. Secondary figures match: 72 h +3.37%, 240 h +4.26%, no take 111 / +5.44%.
- 168 h against 48 h on the same entries is +0.90% with t 1.9 (25 better, 12 worse), as reported. That is weak support
  for the twin.
- Delay-sensitive: +15 min +3.12%, +30 min +3.01%, +60 min +1.90% (t wk 1.6).
- Frequency: 2026Q2 has 14 trades, 2026Q3 has 4, and there are none after 20.09.2026 (same cause as 💸).

## 3. 🏦 virtual_BF and 🏦³ virtual_BF3 — REPRODUCED within tolerance

Rule as implemented (`bf_panel.py`, `bf_bt.py`):
- Daily at T = 01:00 UTC, count posts containing each coin over the 7 days before 00:00.
- Walk coins by (−count, name): perp by `_fut_sym`, first candle ≥ 30 d before T, ≥ 673 closed candles,
  turnover of the last 672 candles / 7 ≥ 10M $, last settled funding (per 8 h, at or before 00:00) not below −0.1%.
- Take the first 10; of those, the 5 with the highest σ of 672 15-min log returns × √96.
- Short at the 01:00 close, 7 d, no take; stop none / +100% / +300%; one open trade per perp.
- Hedge is long BTC, same notional and time, with fee and funding.

Convention behind "+28.8 / +19.7 / +27.4 USDT" (s13): the sum over all trades of the **hedged** result (short + long BTC),
1 USDT margin × 1 per trade, 573 daily sets 10.03.2025–03.10.2026. The short-only sums, which are what the journal's first
balance tracks, are lower in my run: +26.1 / +16.7 / +24.7.

Other s10 figures also match: top-10 journal 1496 trades / +2.25% / +33.6 (reported 1495 / +2.24% / +33.5), top-5 by
count 859 / +2.40% (reported 859 / +2.39%), no funding filter and no stop +1.37% (s12 says +1.45%).

Residual: I have 4 more trades and about 0.7 USDT less, all in the first half. It is not explained by the age threshold
(30 vs 30.2 d), tie-breaking, a one-candle shift of the volatility window, or stub candles after delisting. It is about
0.1 pp per trade.

Findings:
- No look-ahead found (count window ends 00:00, candles end 01:00, funding is the 00:00 settlement). The old panel's
  `j >= 2900` acts as a 30.2-day age filter; I infer this from the archive size and from the picks matching, since I did
  not open `k2y.pkl`.
- The journal the bot actually runs (stop +100%) is much weaker than the no-stop headline: short-only +1.86% per trade
  with t wk 1.7; hedged +2.07% with t wk 2.4; second half short-only +1.42% (t 1.0).
- **Funding filter mismatch between bot and backtest.** The backtest filters on the last settled rate (≤ 00:00); the bot
  filters on `premiumIndex.lastFundingRate`, the predicted rate at 01:00. The filter is decisive:
  - it changes the 5 picks on 509 of 573 days;
  - without it the stop +100% journal is −0.01% per trade (8th-day re-entry, see below);
  - using the next settled rate as a proxy for the predicted one, the picks match the backtest on only 186 of 573 days
    and the result is +1.38% short (t wk 1.2), +1.57% hedged, second-half hedged sum +2.6. The same journal on the
    backtest's filter gives +1.86% / +2.03% and +5.9.

  The next-settled proxy is adversely selected, so live expectation is probably between +1.4% and +1.9% per trade, and
  the live picks will often differ from the backtest's. `bf_parity.py` (64 / 64) fed settled funding to both sides, so it
  does not test this.
- **Re-entry timing.** In the bot `borrow_factor_rule` runs before `virt_manage` in the same pass, so a trade opened at
  01:00 on day D is still open at 01:00 on D + 7. A coin that stays in the top 5 is re-shorted on D + 8, not D + 7 as in
  the backtest. Emulated: 871 trades instead of 897, short +1.86%, hedged +2.03%, sum +17.7. Small effect.
- My stops use 15-min last-price highs; mark-price data is not local. I get 22 stops against 21.

## 4. 🅱️ virtual_BL — REPRODUCED

Rule as implemented (`bl_bt.py`):
- Announcements from `s10/ann.pkl` since 02.10.2024, title without "Alpha" or "Futures", in one of three families:
  "Will List", HODLer Airdrops / Launchpool / Megadrop, "Will Add … Margin" / "Binance Adds … Margin".
- Coins are the tokens in parentheses. Take the first announcement per coin in 30 days, counted from the series start.
- Perp must have traded ≥ 1 d before publication; otherwise the series still starts but there is no trade.
- Short at the close of the hour containing the publication, 30 d, no take, stop +50%.

Everything matches: 63 events (2024: 1, 2025: 43, 2026: 19), first announcement list 33 / airdrop 29 / margin 1,
median perp age 17 d, 53 dates, stops 27%, perp ≤ 30 d +16.39% (40), > 30 d +6.03% (22), 7 d +8.02%,
stop +100% +7.45%, entry after 24 h +10.49%.

Findings:
- No look-ahead found.
- 63 events give 62 trades: HYPE on 24.09.2026 has no 30-day window in the data.
- The reported t 2.0 is clustered by day; weekly-clustered it is 1.85, and the first half has t wk 1.2. The mean is
  price +16.5% minus funding 3.7%, with 27% of trades stopped. Three trades a month.
- Entering 15 min or 1 h later is better (+15.76% / +16.14%, t wk 2.3). That is not a bias; the hour-close entry is
  simply early.

## 5. 📢 virtual_AN — DIFFERS slightly (reported side is the less accurate one; conclusion unchanged)

Rule as implemented (`an_bt.py`):
- Events since 01.10.2024: "Monitoring Tag … Include …", "Binance Will Delist … on <date>", "Futures Will Delist … XXXUSDT".
- Coins from the title, mapped to a perp, non-TradFi.
- Short at the first 15-min boundary at least 15 min after publication (the s12 convention), if the last settled funding
  is not below −0.1% per 8 h.
- 7 d, stop +25%, one open trade per perp. If the perp is delisted earlier, exit at its last candle.

By type I get MT +7.5% (85), spot delist +16.4% (43), perp delist +8.4% (23); reported +6.8% (88), +15.7% (45), +8.2% (23).

Cause of the difference. Re-running with the old conventions (`an_old.py`) gives 152 real trades and a sum of +14.9,
equal to the reported sum:
- The old code charges funding for the full 7 days even after a stop, books stops at −25.5%, and keeps a coin busy for
  7 days after a stop.
- The remaining 4 of the reported 156 are pseudo-trades on perps that were no longer trading: Monitoring Tag for STPT,
  IDEX and GLMR, and the spot delisting of IDEX. The old archive holds zero-volume stub candles for these symbols, so each
  "trade" is a flat −0.1%. This part is inferred, not run: the four events exist, their perps are stub-only in the old
  archive, and with them the per-type counts (88 / 45 / 23) and the mean (+9.57%) match the report exactly.

The clean figure is 151 real trades at +10.2%.

Findings:
- No look-ahead found.
- The bot enters 1–2 min after publication, not 15–30 min. First boundary after publication: +11.71% (t wk 4.3);
  60–75 min later: +7.67%.
- 44 of 151 trades end at perp settlement (+15.4% on average).
- "Multiple contracts" delistings could not be checked: the announcement bodies are not local.

## 6. 🆕 virtual_NT — REPRODUCED

Rule as implemented (`nt_bt.py`):
- First-ever channel post of the coin t1 ≥ 15.03.2025; perp exists and is non-TradFi.
- A spot-listing announcement ("Binance Will List …" or "Introducing … on Binance HODLer / Launchpool / Megadrop")
  within ±10 d of t1.
- Short 24 h after t1 if the last settled funding is ≥ −0.1% per 8 h.
- 21 d, stop +60%, early exit after two consecutive fundings ≤ −0.5% per 8 h.

By year I get 2025 +24.1% (33), 2026 +20.4% (9); reported +23.6% (31), +20.7% (9).

Findings:
- The 2 extra trades are KMNO (07.05.25, +7%) and MET (14.11.25, +29%). They are second coins in two-coin listing titles;
  the old regex took only the first coin, while the bot's `_listing_coins` takes all. The bot matches my count.
- The ±10 d window causes no look-ahead in practice: in all 42 cases the announcement precedes the entry.
- The old entry price is the open of the candle containing the entry moment (up to 15 min stale). With that convention
  I get +22.65%; no material effect.
- The funding filter removes 40 of 82 fresh tokens; without it the result is +14.1%. As with 🏦, the bot filters on the
  predicted rate rather than the settled one, so live picks can differ.

## Cross-cutting notes

- Old write-ups quote iid t (🅱️: by day). Weekly-clustered t: 💸 2.96, ↩️ 4.06, ↩️⁷ 4.40, 🏦 with stop +100% 1.74
  short / 2.37 hedged, 🅱️ 1.85, 📢 3.73, 🆕 4.75.
- The s15 statement that every symbol in `k2y.pkl` has a full grid from 01.10.2024 is inaccurate: by file-size
  arithmetic the stubs exist only after delisting (plus 15 symbols that are stubs throughout). Only 📢 was affected.
- Local funding for October 2026 is missing for some perps. It touches 5 💸 trades, 10 🏦 trades, 1 📢 and 1 🆕 trade;
  💸, ↩️ and 🅱️ still match the reported figures to 0.01 pp.

Files are in `/home/user/mc_audit/r_channel/`:
- `ch.py`
- `rw_bt.py`, `rw_checks.py`, `rw_drop.py`
- `rp_bt.py`, `rp_checks.py`
- `bf_panel.py`, `bf_bt.py`, `bf_sens.py`, `bf_sens2.py`, `bf_top10.py`, `bf_old*.py`, `bf_volshift.py`
- `bl_bt.py`
- `an_bt.py`, `an_old.py`
- `nt_bt.py`, `nt_diag.py`
- trade lists `*_trades.pkl`, `bf_*.pkl`
