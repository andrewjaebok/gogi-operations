# SOL Pulse 3.0

Sign in via HQ and open SOL Pulse. The dashboard consumes the owner's workstation reports. It never opens an exchange feed, generates recommendations or manages positions locally. V2 summaries stay visible during migration. V3 views require the V3 Windows installation.

## Source and freshness

The engine publishes a summary about every 15 seconds. Viewing the site requests an on-demand frame through the authenticated relay. Refresh intervals include network transit. The frame is designed for approximately one-second viewing, not exchange-rate execution. Inactive viewing sessions allow streaming to idle. Stale information remains labelled. A manual mark requires an active feed, is confirmed by the workstation and can be refused if late. No order, cancellation, funding or wallet integration exists.

The station keeps full-resolution records locally. The authenticated report includes a short tick window, summaries, account metrics, prices, order book levels and machine statistics. Requested replay samples cross the relay. Replay is limited to recorded trades and sampled model decisions. Older V2 captures have no V3 predictions. Charts show recorded buckets, and historical closed candles may include different time conventions from local observations. The first-passage simulation is a Kraken proxy. It cannot establish a Jupiter outcome.

## Evaluation

Only resolved observations count. The matching cohort combines market regime and five-second momentum sign, separately by direction and configured execution rules. The 23 inputs are conditional studies, plus a pooled ensemble. They are correlated. A historical delay experiment or chart resemblance never counts as a live forward test. The estimated win rate is withheld until 100 matching trials. Another 50 scored forward cases, a Brier loss below baseline, a lower Wilson bound above 0.5 and 600 independent research samples for the side are required. If both sides qualify the engine waits. Probabilities are experimental and selection effects can overstate reliability.

Each paper account locks direction, simulated stake and execution rules, then determines final boundaries at the first observed print at or after the delay. The reference is Kraken, not an on-chain settlement oracle. A gap, late fill or expiry may be unscored. The four accounts are separate shadow portfolios, so the same opportunity can appear in multiple accounts.

## HQ 3.0.3 chart transport

The dashboard still reads the authenticated workstation relay, with one request in flight and a target cadence of one second including transit, bounded outage backoff and inactive-tab idling. Observed bars are merged by timestamp between summaries; unchanged canvases are reused. A frame-scheduled viewport moves on arriving buckets, not invented prices. The local chart overlays are cached by input bars and settings; hovering updates only the inspection cursor. The workstation's decisions, paper fills, settlement and archived data are unchanged. The browser has no direct exchange feed.


## HQ 3.0.4 sub-second price line

The 100 ms, 250 ms and 500 ms line charts connect observed closes across normal relay delays and retain breaks at gaps of six seconds or longer (the existing frame freshness threshold). No intermediate ticks or bars are fabricated. Longer intervals retain the previous 1.5-bucket gap rule; EMA, projections, paper trading and archived records are unchanged.


## HQ 3.0.5 one-second price line

Extend the six-second gap rule to the 1 s interval, as the one-second relay can skip one or more chart buckets. Lines join observed prices only; six-second or longer missing-data gaps remain broken. Intervals above one second, EMA calculation, forecasts and station/paper records are unchanged.
