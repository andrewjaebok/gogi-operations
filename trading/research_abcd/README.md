# Intraday A through D | 11 December 2026

Independent diagnostic for AI-Crypt. V8.4 and main unchanged. No orders. No passing method.

## What the other research track can use

A. On a UTC quarter-hour grid, follow a 15-minute Binance move of at least 0.30% at more than twice the prior two-hour average volume rate. Splitting by BTC agreement did not yield a consistently profitable screen. SOL against BTC returned +16.55 bp per event after a 10 bp assumption in Q3 on just 18 signals, versus -29.26 bp on 31 signals in H1. BTC flat counts as disagreement. These are exploratory comparisons on reused months.

B. Fade five-minute Binance spot aggressor imbalance of at least 40% in absolute value with above-hourly volume rate and at most 5 bp signed price progress. This includes moves against the flow. LTC gross means +1.75 / -0.38 bp and SOL +1.85 / +0.65 bp in H1 / Q3. No reliable cost cushion. This is a proxy for exhaustion. It cannot measure displayed depth, replenishment or queue position.

C. Follow the direction of a five-minute return difference of at least 10 bp versus Kraken. Also test BTC moving at least 20 bp with local movement under 10 bp. No stable effect at minute resolution. Coinbase LTC coverage was just 39 weekly five-hour windows, 34 usable primary events. USD and USDT differ. No conclusion about sub-minute delays.

D. The first signal's BTC agreement failed to separate profitable LTC days. In a second diagnostic on 30 active SOL short baseline days from the V6.22 reproduction, days starting below 2x volume earned $45.80 combined, falling to -$9.42 excluding December 4. All six exploratory cutoffs lose without their best day. Volume uses completed minutes before first trade. Do not apply this filter. Preserve days as clusters when measuring uncertainty.

## Reading the output

All study.py means and net scenarios are basis points per equal-notional event. Use completed bars, delay one or three whole minutes, proxy entry and exit using Kraken USD opening prints 15 minutes apart within the UTC day. Missing required endpoints excluded, no forward fill. Missing trades can bias results. These are directional event returns including synthetic shorts, no order book, funding, position limits, stops, margin or actual execution. Assumed 10 and 25 bp round trip are sensitivity tests only. se_day is an approximate day-clustered standard error. No multiple testing adjustment. Legacy dollar totals sum archived P&L from separately reset $1,000 simulations under original hypothetical costs, not compounded account performance. Baseline differs from selected early-exit model.

## Reproduction

Use Python with pandas 2.2.3 and NumPy. Run from this directory. For data acquisition see .github/workflows/intraday-abcd.yml at commits 4498ee29 (Binance spot files only, Kraken rejected requests), d254a0ab (Kraken and Coinbase) and aa568313 (SOL perpetual). Runs 48911748676 and 48911848567 supply data/ and 48911951015 supplies legacy_data/. Public archive artifacts expire in seven days. Each acquisition script is retained at its commit. Extract V8.3 reproduction artifact 16584519194 from run 48903676442 into x1/. Run python study.py and python legacy.py. The scripts do not place orders. 
