# SOL Pulse

Open HQ → AQRE → Market lab → SOL Pulse. The standalone page also works on an HTTP server. The browser connects directly to Kraken public SOL/USD WebSocket v2 trade and 10-level book channels. Minute through daily history uses Kraken public OHLC. The System view reports connection state and backfill count.

## Recording outside the browser

On Windows, download this folder and run record.cmd with Python 3.11 or newer. This creates a local virtual environment and installs websockets from PyPI. Keep the window open. Ctrl+C stops recording. There is no startup task. Monitor disk usage and remove unwanted hourly files from recordings. In Replay, load one JSONL file at a time (under 30 MB). You can also load the tick JSON exported by System. Collector files contain trades only and never affect live grades.

## Interpretation

- Browser time buckets use local receipt timestamps. Millisecond labels describe bucket width, with no guarantee of exchange latency or trade frequency. Daily, hourly and minute backfills use exchange timestamps. The open bar may be partial. No ticks are interpolated.
- The chart projects one observed-bar step. Forecast locks a price for each wall-clock horizon when a fresh trade is available. New forecasts pause in hidden tabs. Missing outcomes become gaps. Closing the page discards pending work. Browser data stays local to the site origin. Use a single tab. No cloud sync.
- Accuracy counts hits and misses separately from flats and gaps. Overlapping horizons are correlated. The momentum rule has no demonstrated predictive edge. Replay cannot reproduce order books or fill priority.
- The paper simulator checks sequential Kraken prints after the selected delay. Ten bp is the gross 1000× stake distance. A fixed haircut and win fee estimate the upside needed to net a stake. Quote overrides in bp take priority. No oracle verification, exact fee curve, payout queue, order routing or wallet. Open tests end unscored on a detected disconnect. Actual fills and results may differ materially.
