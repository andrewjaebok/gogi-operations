# SOL Pulse 2.0

Open HQ → SOL Pulse. Public market data only. No account access, orders or transfers.

## Browser

1000× Live tracks the first observed target or bust crossing. Mark an entry with its actual target and bust. Only subsequent Kraken prints count. The original Jupiter execution and settlement are not synchronized. Cancel tracking if the entered boundaries are wrong. Simulator creates delayed paper entries, with fees approximated via editable distances. A win or bust is modeled as one stake.

Paired automatic trials begin after warmup on fresh trades, with one pair at a time. The next pair starts after both outcomes resolve and at least 10 seconds since the previous start. Automatic entries pause when hidden. Detected gaps invalidate open tests and closing discards pending work. One browser tab is recommended. The last 3,000 resolved automatic outcomes stay locally. Manual and simulator results are stored separately in IndexedDB.

The paper signal compares previous matching outcomes by side, execution rules, 60-second range, 15-second trend and short momentum/flow. At least 100 matching outcomes are required for a historical win rate. A direction requires another 50 scored estimates, lower Brier loss than the contemporaneous side baseline and a Wilson lower bound above 50%. The opposing direction must fail this test. Otherwise WAIT. Dependence and selection bias can make this optimistic. No verified edge. Active price-band statistics pool prior paths touching the same tenth of the range and cannot verify actual payouts.

Forecast uses the short EMA model. Shaded extensions use recent empirical 10th, 50th and 90th percentiles of observed bar changes, not calibrated future probabilities. 100 ms through daily refer to bucket widths, not guaranteed tick frequency. Historical minute to daily backfills use Kraken exchange timestamps. Live entries use receipt times.

## Workstation

System accepts the station pairing code. First pairing requires HQ tab sign-in. Browser reads aggregate reports every 30 seconds. Raw ticks, manual positions and credentials are never uploaded. The read capability stays on this browser until forgotten. Pairing a replacement invalidates the prior key. The Windows package includes setup, tests, model rules and retention instructions. Browser and workstation forecasts are separate studies. The workstation does not execute trades or drive the live paper recommendation.
