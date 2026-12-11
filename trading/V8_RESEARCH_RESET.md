# V8 research reset — strategy search, not a profitability claim

## Historical audit (prior reported evidence, not independently reproduced)
V1–3 overtrading and false signals; V4–5 regime and staged entries; V5.6 bearish +9.75% validation/+8.97% final; V6.2 BTC swing +27.87%, payoff 4.09; V6.5 +24.57%, 7/8 rolling; V6.14 SOL reversal +5.33%/26 trades; V6.22 +5.02%, payoff 2.61; V7.1–7.4 movement prediction versus economic failure. Prior reports need a common execution and chronology audit; do not treat selected winners as qualified. No prior code changed.

## Research evidence
- https://www.nber.org/papers/w24877 — time-series momentum and attention.
- https://www.nber.org/papers/w25882 — market, size, momentum factors.
- https://www.bis.org/publications/working-paper-1087-crypto-carry — basis/carry risks and leverage demand.
- https://onlinelibrary.wiley.com/doi/10.1002/fut.22425 — futures basis factors.
- https://link.springer.com/article/10.1007/s10690-026-09589-z — BTC/altcoin price transmission.
- https://www.frontiersin.org/journals/blockchain/articles/10.3389/fbloc.2026.1811716/full — microstructure forecasts may not survive costs.
- https://dspace.mit.edu/entities/publication/7f91bfb5-ba77-4d0e-9c79-ec75e104e6cc — arbitrage frictions.
- https://support.kraken.com/in/articles/us-futures-fees — $0.0113 per contract per side.
- https://bitnomial.com/exchange/rulebook/product/crypto/pbtcuc/ — 0.01 BTC.
- https://bitnomial.com/exchange/rulebook/product/crypto/pethui/ — 0.5 ETH.
- https://bitnomial.com/exchange/rulebook/product/crypto/psolus/ — 5 SOL.
Fees and sizes verified as published current terms only; no historical execution quotes or account access. Binance historical funding differs from Bitnomial settlement; use proxy sensitivity, not venue equivalence.

## V8.1 first screen
BTC, ETH, SOL hourly futures, spot and funding archives Jan 2024–Nov 2026. 315 archive requests, audited by hashes; missing required perpetual files stop, incomplete spot/funding disable dependent hypotheses. Eleven signal families where available: weekly trend, 7d breakout, market-confirmed trend, peer lead-lag, residual reversal, relative momentum, compression breakout, bear regime short, trend pullback, basis dislocation and crowded funding reversal. No ML model. 3 longer brackets (4/1% 24h, 8/2% 72h, 12/3% 168h). Up to 99 family/asset/bracket candidates. Historical carry diagnostic equal units long spot/short perp, fixed 7-day horizon, no leverage, illustrative 0.8% spot round trip; not a directional strategy qualification or executable portfolio. Hedging margin/venue economics need separate work.
Chronological purged periods train 2024, calibration H1 2025, validation H2 2025, reused 2026 Jan1-Nov14, late Nov unverified. One calibration-frozen leader per family, no test selection. $1000 simulation, 0.5% planned risk, no leverage, one position, lot rounding, next-hour open, conservative stop-first ambiguous bar, adverse stop gaps; modeled spread/impact/carry assumptions and published current commission. Hourly OHLC resolution is coarse; one-minute replay required for any promising candidate. Funding proxy uses observed historical funding, with timing simplifications. Random direction controls same calendar-month signal anchors, five seeds. Fractional lot sensitivity at identical per-unit commission. Gate positive calibration >=30 trades/no unresolved, then positive net >=30 trades, realized payoff >=2 and no unresolved in all three later periods for base, stress and historical funding proxy, beat median random-direction control main test. Planned net R:R>=2. Preserve strict late-Nov sample rule (hard for longer swing strategies); insufficient sample is not evidence of loss. Historical pass is not qualification. No genuinely prospective data yet; freeze any candidate and require forward evidence and venue feasibility before promotion.

## Backlog and research discipline
1. Audit/reproduce original V5.6, V6.2/6.5/6.14/6.22 candidates with exact archived configuration and common economics.
2. V8.1 screen, then minute-resolution replays of any calibration-eligible candidates; compare long-only/short-only controls and buy/hold exposure separately. Do not select based on repeated test winners.
3. Acquire historical open interest, positioning ratios, liquidations and book/venue data with timestamps; if unavailable report blocker, never synthesize evidence. Funding/basis neutral portfolios need portfolio risk and execution constraints, separate approval if changing criteria.
4. Cross-exchange arbitrage, pairs hedges, market making, options only after demonstrating feasible data, capital, execution and user criteria. No leverage or live orders.
5. Fresh preregistered prospective validation for a frozen candidate. Do not retune after observing prospective results. Require adequate sample even if it takes months.
Research may end without a qualifying edge. Do not fabricate a pass or lower standards. No indefinite blind parameter search; report each independent hypothesis and negative findings.

## V8.1 preflight repair
Original run 48894065841 failed before downloading historical data: the carry diagnostic called mask(ts,168,period) instead of mask(ts,period,h). Converted mask to keyword-only and updated all callers. Added deterministic regression tests for split purge, stop-first ambiguity, missing execution and conservative funding boundary charges; broadened carry fixture and assert full result counts. Planned net RR is checked at signal close and next-open execution; historical funding charges ambiguous entry/timeout boundary debits without credits, and cross-month funding gaps disable dependent studies. Strategy definitions, sample requirements, risk budget and qualification gates unchanged. These accounting repairs are not optimized on historical data. Historical funding remains a proxy and the hourly OHLC model is still a coarse screen.

Corrected V8.1 run: https://github.com/andrewjaebok/gogi-operations/actions/runs/48894984391 (supersedes 48894065841; consult corrected artifacts for evaluation).
