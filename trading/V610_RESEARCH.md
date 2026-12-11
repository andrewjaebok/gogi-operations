# V6.10 research register — 2026-12-11
Research only. BTC/SOL, Kraken US fractional futures cost scenarios, $100 virtual primary, no leveraged notional. V7 remains untouched.

## Evidence and data register
- Kraken day trading methods (educational, not proof of edge): https://www.kraken.com/learn/day-trading-strategies
- Momentum and reversals change with liquidity, jumps and events: https://www.sciencedirect.com/science/article/pii/S1062940822000833
- Session seasonality, 1,940 pairs/38 exchanges, activity/volatility/illiquidity peak 16–17 UTC: https://link.springer.com/article/10.1007/s11156-024-01304-1
- Technical rules and costs: https://www.sciencedirect.com/science/article/pii/S1042443122000816 ; https://www.sciencedirect.com/science/article/pii/S1059056024003010
- Binance public archive (proxy, not Kraken fills): https://github.com/binance/binance-public-data
- Kraken spot OHLCVT and trades (spot, not US perps): https://support.kraken.com/articles/360047124832-downloadable-historical-ohlcvt-open-high-low-close-volume-trades-data ; https://support.kraken.com/articles/360047543791-downloadable-historical-market-data-time-and-sales-
- US perps venue, funding and maintenance: https://support.kraken.com/articles/us-perpetual-futures
- Published flat fee $0.0113 per contract per side: https://support.kraken.com/in/articles/us-futures-fees
- Fractional BTC 0.0001 / SOL 0.1 confirmed: https://blog.kraken.com/product/kraken-derivatives/us-fractional-crypto-perps . Actual fee application per minimum increment and account margin still need order-preview verification.
- Bitnomial public product specs: https://bitnomial.com/exchange/docs/api/rest/products/
- Bitnomial funding: https://bitnomial.com/exchange/docs/api/rest/funding-rates/
- Bitnomial chart history is DAILY and draft, not minute history: https://bitnomial.com/exchange/docs/api/rest/charts/
- Live trade/book/status feed documented: https://bitnomial.com/exchange/docs/api/websocket/overview/ . Connection, history and coverage not yet tested. No collector started.
- Daily OI publication lag: product documentation notes next-day release; do not use earlier than publication.

## Predeclared playbooks
All evaluate at 5-minute boundaries using completed minute bars. Enter at next minute open proxy with adverse slippage, one position, symmetric short where applicable. ATR here is 60-minute average one-minute true range, not conventional 14-bar ATR. Relative volume is 5m/240m; VWAP approximate typical-price-weighted UTC day. Exact implementation in strategy_v610_research.py. Structural exits below are V7 hypotheses, not implemented in fixed-exit V6.10.

| ID | Setup | Long entry hypothesis (mirror for short) | Structural invalidation / target hypothesis | Failure regime |
|---|---|---|---|---|
| 01 | Multi-timeframe pullback | 4h return positive and close above minute EMA240, 15m return negative, 5m positive | retracement low / prior high | choppy trend |
| 02 | VWAP pullback | upward context, within 2 ATR of VWAP, above VWAP and positive 5m | VWAP loss / prior high | range |
| 03 | EMA pullback | upward context, within 2 ATR of EMA60, above it, positive 5m | EMA loss / prior high | whipsaw |
| 04 | Break/retest | close 10m ago above pre-break 60m level, recent low within 1 ATR of level, close above and positive 5m | retest low / continuation | failed reclaim |
| 05 | Donchian | close above prior 240m high excluding last 5m, relative volume >1.3 | channel reentry / expansion | range |
| 06 | Acceleration | up context, 5m z>1.5, 15m positive, relative volume>1.5 | impulse low / continuation | exhaustion |
| 07 | Range bounce | absolute 4h return below 2 volatility units, near prior 60m low and positive 5m | range low / center or far edge | trend |
| 08 | Sweep reclaim | recent 5m low below prior 60m low then close back inside, positive 5m | sweep low / center | genuine breakdown |
| 09 | VWAP reversion | ranging, >4 ATR below VWAP, positive 5m | new extreme / VWAP | trend |
| 10 | Bollinger reversal | below 120m mean minus 2 std, positive 5m | new extreme / mean | trend |
| 11 | Failed breakout | prior close below earlier 60m low, now above, positive 5m | failure low / range | continuation |
| 12 | Exhaustion | 60m z<-3, positive 5m, relative volume>1.5 | extreme / reversal | cascading selloff |
| 13 | UTC ORB | first 30m complete after midnight UTC, close above range, positive 5m and volume>1.3, within 3h of start | range reentry / expansion | false break |
| 14 | London ORB | same, 08:00 Europe/London local weekday | same | holiday/false break |
| 15 | NY ORB | same, 09:30 America/New_York local weekday | same | holiday/false break |
| 16 | Compression | prior 60m range <35% of prior 240m range, close above 60m high, volume>1.5 | range reentry / expansion | no follow-through |
| 17 | Previous-day breakout | close above previous UTC day high, positive 5m, volume>1.3 | prior level loss / expansion | false break |
| 18 | Previous-day rejection | recent low below prior UTC day low then close back above, positive 5m | sweep low / range | genuine breakdown |
| 19 | CVD divergence proxy | 60m return negative, signed taker base-volume ratio >0.1, positive 5m | new low / mean | imbalance persists without price response |
| 20 | Volume impulse | taker flow >0.25, relative volume>1.5, positive 5m | impulse low / continuation | exhaustion |
| 21 | Relative strength | SOL 15m return minus BTC return > SOL volatility unit, positive SOL 5m | relative strength reversal / continuation | divergence collapses; BTC self comparison zero |
| 22 | Book imbalance | bid-depth dominance plus aggressive buying, sustained across updates and spread gate | imbalance fades / target | spoofing, adverse selection; DEFERRED |
| 23 | OI/funding divergence | rising price with falling OI and extreme funding; classify squeeze vs reversal before action | regime change | delayed OI, cross-venue basis; DEFERRED |
| 24 | News reaction | timestamped announcement, wait for completed volatility expansion and retest | event extreme / follow-through | gaps and spread blowout; DEFERRED |

## Empirical protocol
21 candle/flow setups + two control types (mean reversion and V63 fixed short); BTC self-relative-strength deliberately emits no entries. Holding limits 15/30/60/120/240/480/720 minutes; rolling caps 1/week, 1/day, 3/day, unrestricted. Initial $100, 50% notional budget, lot rounding; zero costs and flat fee (0.0113/minimum increment per side assumption, 0.1% slippage per side, adverse funding proxy). Select best validation risk-adjusted return per family/duration/cost scenario with >=30 trades, then report development, reused final period, six 180-day windows and percentage fee stress. Final $50/250/500 sensitivities. Controls excluded from initial trade-count requirement as appropriate. Session metrics hourly UTC, actual DST for ORB but no exchange holiday calendar.
Path diagnostics: all overlapping signals, maximum favorable/adverse excursion over full horizon, target-first vs stop-first vs time expiry; (0.5%,0.5%), (1%,0.5%), (1.5%,0.75%), adverse first on ambiguous minute. These are not executable P&L. Fixed exit P&L is separate.
Promotion gate: positive net expectancy across chronological evaluations, meaningful trade count, drawdown <=10% research target, 75% positive folds goal, robustness to costs, no-trade benchmark, and fresh untouched forward observations before any live decision. No claim of statistical independence or proved edge; multiple comparisons and prior data reuse. No real orders, account access or paid hosting.
