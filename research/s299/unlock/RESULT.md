# Token-unlock journals 🔑 / 🔑⁺ / 🔓 — independent re-computation (01.12.2026)

All numbers below are mine: schedules downloaded 01.12.2026 ~07:00 UTC (DefiLlama emissions: 375 project files; CoinMarketCap
data-api: unlock listing 1333 coins, 107 165 past events back to 12.2022, daily supply/price history, upcoming events), my own
event selection and token↔perp mapping, trades on the audit engine `aud` (fee 0.1 %, stop slippage 0.2 %, funding).
No old research code was imported or run. "t" = weekly-clustered t (`aud.tstat`) unless stated.
Periods by unlock time T: P1 10.2020–09.2022, P2 10.2022–09.2024, P3 01.10.2024–18.10.2026 (24.6 months).

| Journal | Verdict | Reported (2024–2026) | Mine (2024–2026) |
|---|---|---|---|
| 🔑 virtual_IU (U2) | **REPRODUCED**; reported t is day-clustered | 602 trades, 24.5/mo, +2.44 %, t 3.4, halves +2.25 / +2.61 % | 595, 24.2/mo, +2.42 %, t 2.5 (3.4 with the old day clustering), halves +2.27 / +2.55 % |
| 🔑⁺ virtual_IUA (U6) | **REPRODUCED** | 836, 34/mo, +2.51 %, t 3.9 → 2.9 weekly, halves +2.51 / +2.51 % | 855, 34.7/mo, +2.55 %, t 2.9 (4.0 day-clustered), halves +2.82 / +2.28 % |
| 🔓 virtual_UL | **REPRODUCED** (main and out-of-sample) | 239, +6.1 %, t 4.7, halves +8.6 / +4.4 %; OOS 47, +2.6 %, t 0.7 | 246, 10.0/mo, +6.04 %, t 4.3 (4.8 by day of event), halves +8.64 / +4.32 %; OOS 46, +2.22 %, t 0.7 |

No count differs by > 10 %, no mean by > 0.5 pp, no sign flips. What does not hold is the significance (t) and part of the
"tradeable live" claim — sections 4 and 5.

## 1. 🔑 virtual_IU — "разлок инсайдерам" (U2)

Rule as implemented (`ll_events.py`, `final_ll.py`):
- `metadata.events` with `unlockType == "cliff"` and category `insiders` or `privateSale`; tokens = sum of `noOfTokens`;
- events of one UTC day of a project are summed, T = earliest timestamp of that day;
- circulating "by schedule" = sum over `documentedData.data` sections (except labels in `categories.noncirculating`) of the last
  `unlocked` value with timestamp ≤ T − 1 day; event kept if tokens / circulating ≥ 1 %;
- perp: price-verified mapping (section "Mapping"); perp must trade ≥ 1 day before entry;
- short at the close of the last 15-min candle closed by T − 7 d, 768 bars (to T + 1 d), stop +50 %, no take-profit;
- one trade per coin per 7 days (from the previous executed entry), as in the old backtest.

| Period | n | per month | mean net | t (weekly) | index-hedged* | reported |
|---|---|---|---|---|---|---|
| P1 2020–2022 | 51 | 2.1 | +0.63 % | 0.2 | +1.42 % | 47, +0.24 %; hedged +0.91 % |
| P2 2022–2024 | 236 | 9.8 | +1.40 % | 0.9 | +1.40 % | 234, +1.45 % (t 1.3); hedged +1.31 % |
| P3 2024–2026 | 595 | 24.2 | +2.42 % | 2.5 | +1.23 % (t 2.2) | 602, +2.44 % (t 3.4); hedged +1.47 % (t 2.9) |
| six years | 882 | | +2.04 % | 2.6 | +1.29 % (t 2.8) | +2.06 % (t 3.5); hedged +1.40 % (t 3.4) |

P3 halves (entry before / after 01.12.2025): **+2.27 / +2.55 %** (reported +2.25 / +2.61 %). Excess over same-coin placebo
(−45/−90/−135 d) in P3: +1.57 % (t 1.2; reported +1.78 %, t 2.0). Entering at the first candle after T − 7 d instead: identical
(+2.42 %). Restricting to trades feasible inside the old per-period archives: 50 / 232 / 590 trades, +0.67 / +1.44 / +2.40 %.
\* index as defined in the old research (15-min equal-weight, all perps with 24 h turnover ≥ $5M, no BTC); a buy-and-hold
basket of crypto perps over each trade window gives +1.38 % (t 2.5) in P3, i.e. the hedge result does not depend on the index.

Verdict: **REPRODUCED**. The only material difference is statistical: reported t 3.4 clusters by entry day while trades last
8 days and overlap; with weekly clusters t = 2.5, below the owner's own t ≥ 3 threshold.

## 2. 🔑⁺ virtual_IUA — "разлок всем получателям" (U6)

Rule: identical to §1 except the category filter — every `cliff` event whose category is not `noncirculating` / `burned`.

| Period | n | per month | mean net | t (weekly) | index-hedged | reported |
|---|---|---|---|---|---|---|
| P1 2020–2022 | 71 | 3.0 | +0.68 % | 0.3 | +2.03 % | 70, +0.67 %; hedged +1.96 % |
| P2 2022–2024 | 323 | 13.4 | +0.67 % | 0.5 | +1.06 % | 312, +0.75 %; hedged +1.12 % |
| P3 2024–2026 | 855 | 34.7 | +2.55 % | 2.9 | +1.13 % (t 2.4) | 836, +2.51 % (t 3.9 → 2.9); hedged +1.23 % (t 2.6) |
| six years | 1249 | | +1.96 % | 2.7 | +1.17 % (t 3.0) | +1.95 % (t 3.7); hedged +1.25 % (t 3.3) |

P3 halves **+2.82 / +2.28 %** (reported +2.51 / +2.51 %; s214 re-run +2.61 / +2.51 %). Excess over placebo in P3 +2.07 %
(t 1.9; reported +2.13 %, t 2.6). Old-archive-feasible subset: 70 / 317 / 848 trades, +0.72 / +0.80 / +2.51 %.
Events outside 🔑 (insiders < 1 %): 263 trades in P3, +2.95 % (t 2.4).

Verdict: **REPRODUCED** (count +2 %, mean within 0.1 pp; weekly t 2.9 confirms the later correction).

## 3. 🔓 virtual_UL — "перед разлоком" (CoinMarketCap)

Rule as implemented (`cmc_events.py`, `cmc_trades.py`):
- coins of `token-unlock/listing` whose ticker (with 1000… prefixes) is a perp; past events `token-unlock/event?type=past`;
- events of a coin within 2 days of the first one form one unlock (T = first event);
- size = amount / CMC circulating supply (daily record closed before T − 6 h) × 100; no record → % of total supply;
- cliff = any allocation of the group has `vestingType == "cliff"`; rule: cliff and size ≥ 5 %, or size ≥ 25 %;
- price check: perp close at T − 1 d / CMC price of that record within 0.8–1.25 (skipped when CMC has no price);
- short at the close of the 15-min candle containing T − 7 d, 768 bars, stop +50 %; no per-coin dedupe (as the old backtest).

| Sample | n | mean net | t (weekly) | halves | reported |
|---|---|---|---|---|---|
| 10.2024–10.2026, rule | 246 (10.0/mo) | +6.04 % | 4.3 | +8.64 / +4.32 % | 239, +6.1 % (t 4.7), +8.6 / +4.4 % |
| same, ≥ 25 % / ≥ 10 % / ≥ 5 % | 89 / 382 / 991 | +9.55 / +4.10 / +2.43 % | 4.7 / 3.5 / 3.2 | | 88 / 377 / 980; +9.4 / +4.1 / +2.5 % |
| same, rule, no stop | 246 | +7.20 % | 5.4 | | +7.0 % |
| OOS 01.2023–09.2024, rule | 46 | +2.22 % | 0.7 | 2023 −5.68 / 2024 +8.30 % | 47, +2.6 % (t 0.7), −5.7 / +8.7 % |

Median +7.9 %, 69 % winners, half-years 2025H1…2026H2 +8.3 / +7.0 / +5.7 / +3.3 % (reported +8.2 / +7.7 / +5.3 / +3.4 %);
placebo trades −2.22 % (reported −2.0 %); index-hedged +3.77 % (t 3.0). 2020–2022 was not tested (neither was it in the
old research; CMC events were fetched back to 12.2022). OOS paired difference to placebo: mine +0.5 % (t 0.1) vs reported
+4.2 % (t 1.0) — not reproduced, both insignificant on ~40 trades.

Verdict: **REPRODUCED**.

## Mapping (token ↔ perp)

- DefiLlama: ticker and price by `coins.llama.fi/prices/current` (token address, fallback CoinGecko id — the bot's method):
  317 of 375 projects resolve, 199 tickers exist as perps. Each candidate was then checked against the perp with weekly
  DefiLlama prices 2020–2026 (≥ 8 common points, ≥ 50 % within ±2.5 %). Of 212 projects with ≥ 1 % cliff events, 134 are used:
  133 by ticker + price, plus price-only matches for renamed perps (DODO→DODOX, FXS→FRAX, POL→MATIC, RBN→AEVO, GRAM→TON).
  **No ticker match was contradicted by price.** Ambiguous / unverifiable: 2 projects share ticker AERO (no events); 4 ticker
  matches have < 8 price points in the 2020–2024 store (all consistent); 6 projects with events have no DefiLlama price at
  all (only Lombard/BARD has a perp — not traded); 2 tokenized-stock projects (cbrs, spcx) price-match the stock perps
  CBRS/SPCX — excluded (11 trades in P3). At trade level 853 of 855 🔑⁺ P3 entries have a DefiLlama price within 0.8–1.25 of
  the perp (median gap 0.16 %), 2 have no price, 0 fail.
- CMC: 467 listing coins match 452 perps; **14 perps are claimed by 2–3 CMC coins** (ONE, AI, ASTER, SLX, CAT, STAR, G, POWER,
  PUMP, PLAY, KAT, ZKP, ALT, FRAX). The price check rejects 25 of 490 rule events (ARC 13, G 5, FUN 2, TST 2, MYX, PUMP, XPL);
  15 rule trades had no CMC price, so the check was skipped — at least 4 of them are wrong tokens (§5.3).

## 4. Look-ahead: what the evidence says

DefiLlama (🔑, 🔑⁺)
- No edit history in the data: the JSON has no per-event timestamps; HTTP `Last-Modified` is only the regeneration time
  (188 of 375 files regenerated on 01.12, the oldest on 16.10.2026).
- In favour of "known in advance": (a) event density does not break at the download moment — projects with a perp have 91
  insider event-days in the 90 d before download and 86 in the 90 d after (🔑⁺: 117 vs 104); (b) the only live record in the
  write-ups (18.11: 9 insider unlocks in the next 10 d, 7 with a perp — KAITO, ZRO, H, MON, XPL, ALT, RESOLV) is reproduced
  exactly by today's files (plus one event, B2 28.11 07:11 UTC, on the edge of that window).
- Against: **events recorded after the fact.** The `kind` field marks sections computed from on-chain flows ("continuous").
  30 such sections in 16 projects are still running yet have no future event; qualifying event-days driven by "continuous"
  sections: 98 in the last 720 d, none in the next 390 d (all projects). Chainlink "Node Operators & Company" is the clear
  case — the file says it is "tracked as LINK transfers from non-circulating wallets", last event 09.10.2026, nothing
  scheduled. The backtests contain them, the bot can never see them 7 days ahead: 🔑 P3 — 8 LINK trades averaging
  **+12.2 %**; 🔑⁺ P3 — 15 trades (LINK 8, FLUID 3, CAKE, MON, BERA, XVS) averaging +7.3 %. Without them: 🔑 +2.28 %
  (t 2.3), 🔑⁺ +2.47 % (t 2.8).
- Unverifiable: when each project was added. 🔑⁺ has 39 P3 trades within 90 days of the project's first scheduled event
  (mean +9.6 %); 🔑 has 5. Today's list holds 1 project whose first event is in the future and 2 whose first event is
  0–90 days old, versus 13 for 90–180 d and 27 for 180–365 d — consistent with schedules usually appearing weeks or months
  after launch, but also with fewer launches. Without those trades 🔑⁺ is +2.21 % (t 2.4), index-hedged +0.80 %.
- Dates are approximate. On coins that both sources track (737 🔑⁺ P3 events) CMC shows a comparable one-off unlock within
  ±15 d for 86 %; of those the day matches within ±1 d in 65 %, differs by 2–3 d in 27 %, by 4–15 d in 8 %. 9 % are a daily
  linear stream in CMC, 5 % are absent. Date-confirmed events are not stronger (+1.2 % vs +3.4 % for shifted ones, t of
  the difference 1.4).

CoinMarketCap (🔓)
- No update timestamps in the unlock endpoints. The general listing has `dateAdded` per coin, which gives hard bounds:
  - **10 of 246 rule trades are on coins added to CMC at or after the entry time** (INIT, ONEchain, Giants Protocol, TaleX, XPL,
    Play Solana, SENT, ZAMA, OPN, KAT; mean +3.1 %) — these events were certainly back-filled.
  - 18 trades are the first event of the schedule (token launch, mean **+15.9 %**). Today's listing contains no pre-launch
    coin (the 4 coins with nothing unlocked yet are old, already priced ones), so launch-day unlocks are not visible
    7 days ahead and these trades are not tradeable live.
  - Of 80 non-synthetic coins added to CMC in the last 49 days none has an unlock schedule (6–27 % of older cohorts do);
    the youngest coin with one was added 49 days ago. 36 of 246 trades (15 % of the profit) were entered when the coin had
    been on CMC < 49 days.
- In favour: density of ≥ 5 % unlocks is continuous across "now" (25.4 per 10 d over the past year, 24.2 in the next 40 d).
  Rule-size events: 6.2 per 10 d over the past year, 3.9 in the last 120 d, 2.8 in the next 40 d (11 events). The gap is
  explained by the two items above: of 492 rule-size events in 10.2024–10.2026, 235 are launch events or fall in the coin's
  first 49 days on CMC (most had no perp at entry and never became trades); the rest occur at 3.4 per 10 d, which matches
  what is visible ahead today. Groups ≥ 1 % for 10.2024–10.2026: 4522 today vs 4491 implied by the 13.11 write-up — the
  past was not visibly rewritten in 18 days.
- CMC's own daily circulating supply did not move around the unlock in 57 % of rule events (returns are the same either
  way: +5.1 % where it rose, +5.7 % where it did not).

## 5. Logic problems

1. **t-statistics (all three).** Old t clusters by day; trades last 8 days. Weekly clusters: 🔑 2.5 (not 3.4),
   🔑⁺ 2.9 (not 3.9), 🔓 4.3 (not 4.7); six-year 🔑 2.6 (not 3.5), 🔑⁺ 2.7 (not 3.7). 🔑 does not meet t ≥ 3.
2. **After-the-fact events in the 🔑 / 🔑⁺ backtests** (§4): `_iu_candidates` and the old `events()` treat on-chain-tracked
   "cliffs" as scheduled. Backtest-only; the live bot simply never gets these trades.
3. **🔓 price check is bypassed when CMC has no price** — in the backtest (`px_ok` returns True) and in the bot
   (`scanner.py:2774`, `ratio = … if c["px"] > 0 else 1.0`). In my re-run of the same rule this lets through 4 namesakes
   (ONE→ONEchain, G→Giants Protocol, 1000X→TaleX, PLAY→Play Solana). Live exposure today: 11 listing coins without a CMC
   price carry the ticker of a perp that was still trading on 18.10.2026 (ASTERION→ASTER, Powerloom→POWER, Arcade→ARC,
   Karat→KAT, TEMMARKET→TEM, Hibiki Run→HUT, GoldPro→GPRO, Teleport System Token→TST, VaultRAM→V, AptosLaunch→ALT,
   BASEDChad→BASED). One has rule-size events ahead — **Arcade (ARC, inactive on CMC since 11.2025, "unlocks" of 34 % of
   circulating on 15.12.2026 and 15.01.2027): the bot will open a 🔓 short on the unrelated Binance ARC perp around 08.12**
   if that perp is still listed. The backtest rejected the same 13 ARC events because it compared against the stale CMC
   price; the bot uses the listing price (none).
4. **🔓 selection uses data from T − 1 d** (circulating supply and price) for a trade entered at T − 7 d. With both taken at
   entry: 244 trades, +5.46 % (t 3.7), halves +8.05 / +3.69 % (the old bot-fidelity run said +5.4 %).
5. **🔓 as the bot could have seen it** (size and price at entry, no entry while a trade is open, no first-event trades,
   coin on CMC ≥ 49 d at entry): 205 trades, 8.3/mo, **+5.00 % (t 3.4), halves +8.76 / +2.97 %**, hedged +2.97 % (t 2.4);
   OOS 39 trades, +2.54 % (t 0.8).
6. **🔑 / 🔑⁺ as the bot could have seen them** (current DefiLlama ticker only, no after-the-fact sections, no entry while a
   trade is open): 🔑 P3 587 trades, +2.29 % (t 2.4), halves +2.07 / +2.49 %, hedged +1.22 %; 🔑⁺ P3 833 trades, +2.43 %
   (t 2.7), halves +2.62 / +2.24 %, hedged +1.13 % (t 2.3). The bot's "skip while open" rule changes 1 trade.
7. **🔓 concentration.** First rule trade of a coin: 127 trades, +9.3 %; all later ones: 119 trades, +2.6 % (t 1.6).
   Without the 10 most profitable coins +3.8 % (t 2.9).
8. Not problems: old hedge index (reproduced, and confirmed by a buy-and-hold basket); 7-day dedupe; entry candle choice.

## 6. Not done / limits

- No "as known then" snapshot exists (no archive of either source within the allowed hosts); section 4 is the available
  evidence, not proof of absence of edits.
- 🔓 for 2020–2022: not computed. Bot-fidelity simulation of `unlock_rule` (233 of 239): not re-run.
- Funding for 10.2026 is missing in the store for 11–13 🔑/🔑⁺ trades and 4 🔓 trades (taken as 0; effect < 0.01 pp).
- P3 ends 18.10.2026; trades that would exit later are absent (same as the old backtest).

## Files (`/home/user/mc_audit/r_unlock/`)

`net.py`, `ll_fetch.py`, `ll_chart.py`, `ll_pxhist.py`, `cmc_fetch.py`, `cmc_up_fetch.py` — downloads (cache in `cache/`);
`ll_events.py`, `ll_vis.py`, `ll_map.py`, `ll_verify.py`, `final_ll.py`, `final_extra.py` — 🔑 / 🔑⁺;
`cmc_events.py`, `cmc_trades.py`, `final_cmc.py`, `cmc_density.py` — 🔓; `cross.py`, `cross2.py` — source cross-check;
`placebo.py`, `altidx15.py` — placebo and hedge index; trade tables in `out/final_ll_A.pkl`, `out/final_ll_B.pkl`,
`out/cmc_trades_P3.pkl`, `out/cmc_trades_OOS_p3.pkl`, `out/final_cmc_B.pkl`.
