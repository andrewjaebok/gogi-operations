# W05 Level V | Intraday payoff review
Decision as of December 12, 2026. No live use. Require a net average winner at least twice the absolute net average loser, positive total and positive total without the best UTC day. Check execution stress separately. Figures below sum independent fixed notional trades in USD. They do not model a funded portfolio.

## Signal
W05 BTC or ETH long starting flat on the same UTC day. Trigger once cumulative buys in that episode first reach $1 million. This measures purchases, not current exposure. Level IV selected 17 large positions in August 20 to November 17 after observing performance. Fifteen reached the threshold after the opening millisecond. Median delay was 132 seconds and price had moved a median of −0.40%. The first-fill 11-minute replay lost $15.30 on those 17 trades at $250 per signal and 0.10% combined cost.

## Fixed clock
See late.md and laterule.py. Use first available one-second median print within five seconds of each scheduled time. Buy after one second, exit 660 seconds from trigger. Same USD size and cost. Discovery produced +$15.79 and 4.24 to 1. Earlier unused May 1 to June 30 and July 15 to 31, 2026 produced 33 signals on 16 days, 18 wins, +$7.06, +$2.69 excluding best day, payoff 1.41. At 0.25% the result fell to −$5.31. At 30 seconds delay and 0.10% it fell to 0.97 to 1. No protective stop in this test. July 1 to 14 and August 1 to 14 had been reviewed separately. No inference for unobserved days.

## Exploratory W05 bracket
After seeing those results I applied the separate candle test's exits directly to the same wallet events. This is a new hypothesis using previously examined data. See wallet_bracket.py and wallet_bracket.csv. Enter at the open two minute boundaries after the crossing, $600 per signal, target +1.90%, stop −0.50%, exit after 120 minutes or skip if it could extend into another UTC day. Stop first on ambiguous candles after checking the open. Adverse opening gaps included. Overlap blocked per asset only. At 0.10% round trip a normal target earns $10.80 and stop loses $3.60. At 0.25% those become $9.90 and $4.50. Neither guarantees a $5 maximum loss.

|Sample|Completed|Cost|Net|Payoff|Net excluding best day|
|---|---:|---:|---:|---:|---:|
|Earlier unused for clock test|33|0.10%|21.97|2.07|−6.83|
|Original discovery|16|0.10%|11.22|1.12|0.42|
|All including reviewed dates|52|0.10%|40.78|1.68|11.98|

One discovery signal skipped at day boundary. Earlier set had five targets, 16 stops and 12 time exits. At 0.25% it lost $7.73 with payoff 1.59. Earlier set fell below 2 around 0.113% round trip. The best day contributed $28.80. Sample selection, clustered events, spreads, funding, fill quality, latency and unknown hedges limit transfer. A Hyperliquid print is not an executable Kraken quote.

## Controls and inputs
rules5.py tested mechanical dips, rebounds and mirrored shorts without the wallet. None of 45 venue, asset, rule and time combinations had positive net and payoff at least 2 at 0.10%. Missing candles leave some paths unresolved, especially LTC. See attempts vs n in brackets.csv. contexts.csv summarizes lagged price and volume features. The 15-minute absolute move upper quartile flagged only four of nine large longs in the October 16 onward split.

Scripts use pandas and numpy. Reuse Level IV breakdown.csv and ledger4.csv for big.py and rules5.py. Supply iv/ and late/ daily wallet and print files for laterule.py, then minutes/market.csv.gz and late_events.csv for wallet_bracket.py. rules5.py also expects check/ Kraken minute CSVs. Raw workflow outputs are external and may expire. Run IDs 49002056273, 49002252330, 49009844167 and 49009713789. Sources include [Hyperliquid archive](https://huggingface.co/datasets/Hydromancer/hyperliquid-reservoir) and [Kraken fees](https://www.kraken.com/pro/fees).

## Next gate
Verify allowable product, actual fees, spread and observed fill delay before further tuning. If costs fit, freeze the bracket and record 100 fresh signals over at least 30 active days, one open position across assets, no leverage, no overnight exposure. Log skipped entries. Compare matched dips without W05. Require payoff at least 2 after actual costs, positive expectancy after removing the best day and under higher costs. Report uncertainty by resampling whole days. This is a screening milestone, not proof of profitability.
