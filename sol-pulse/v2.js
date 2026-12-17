"use strict";
const lab2 = (() => {
  const host = (() => {
    try {
      return parent !== window ? parent.solPulseHost : null;
    } catch {
      return null;
    }
  })();
  let report = null,
    message = "",
    active = [],
    next = 0,
    history = [],
    mode = true,
    seen = 0,
    loaded = false;
  const hash = async (s) =>
    Array.from(
      new Uint8Array(
        await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)),
      ),
      (x) => x.toString(16).padStart(2, "0"),
    ).join("");
  const rpc = async (n, body, token) => {
    const headers = {
      apikey: "sb_publishable_lcV-T3krwfGUWhFo-UPElA_ktOlx_hh",
      "Content-Type": "application/json",
    };
    if (token) headers.Authorization = "Bearer " + token;
    const r = await fetch(
      "https://kamgahzeybudbazrfkbz.supabase.co/rest/v1/rpc/solpulse_" + n,
      {
        method: "POST",
        headers,
        body: JSON.stringify(body),
        signal: AbortSignal.timeout(10000),
      },
    );
    if (!r.ok) throw Error("Connection rejected");
    return r.json();
  };
  const esc = (x) =>
    String(x ?? "—").replace(/[&<>"']/g, (s) => "&#" + s.charCodeAt(0) + ";");
  let state = "Checking",
    checking = false;
  function monitor(name) {
    const seconds = Math.floor((now() - seen) / 1000);
    const status =
      state === "Received"
        ? seconds < -10
          ? "Clock mismatch"
          : seconds >= 95
            ? "Stale"
            : "Reporting"
        : state;
    const fresh = status === "Reporting",
      body = el("watch");
    el("wsButton").textContent = "Workstation · " + status;
    el("wsButton").className = fresh
      ? "up"
      : status === "Checking"
        ? ""
        : "down";
    body.hidden = !["Overview", "System"].includes(name);
    if (body.hidden) return;
    el("wsRefresh").disabled = checking;
    el("wsManage").hidden = name === "System";
    el("wsManage").textContent = report ? "View system" : "Connect";
    el("wsTitle").textContent = "Windows workstation · " + status;
    el("wsTime").textContent = seen
      ? "Last upload " +
        new Date(seen).toLocaleString() +
        " · " +
        Math.max(0, seconds) +
        "s ago"
      : "No upload visible";
    let info = {
      Checking: "Checking HQ…",
      "Not linked here":
        "Market prices come directly from Kraken. To see PC activity, connect using the code from C:\\SOLPulse\\pairing.txt.",
      "Awaiting first report":
        "HQ saved the link. Allow one minute. If no report arrives, run C:\\SOLPulse\\Start.cmd and check data\\status.json on the PC.",
      Reconnect:
        "This read key no longer matches a station. Reconnect in System.",
      "Check failed":
        "HQ could not verify a report. Retrying every 30 seconds.",
      "Clock mismatch":
        "The report appears to be in the future. Check this device’s clock.",
      Stale:
        "No recent upload. Showing the last known counts. Check that Windows is awake and the engine is running.",
    }[status];
    if (fresh) {
      const sampleAge = now() / 1000 - (report.signals?.t || 0);
      info =
        report.feeds?.Kraken !== "Connected"
          ? "The PC is reporting. Waiting for the Kraken feed."
          : sampleAge > 100
            ? "Kraken connected. Waiting for a fresh paper trial."
            : "Testing long and short outcomes across six entry delays. The PC reports about every 30 seconds.";
    }
    el("wsInfo").textContent = info || "";
    const n = report?.independent || [],
      total = (report?.results || []).reduce(
        (a, r) => a + (Number(r[2]) || 0),
        0,
      );
    el("wsNumbers").innerHTML = report
      ? "<div><small>Open paper trials</small><b>" +
        esc(report.active) +
        "</b></div><div><small>Resolved · all delays</small><b>" +
        total.toLocaleString() +
        "</b></div>" +
        [0, 1]
          .map(
            (i) =>
              "<div><small>" +
              (i ? "Short" : "Long") +
              " · independent outcomes</small><b>" +
              esc(n[i]) +
              ' <small>/ 600 to begin evaluation</small></b><progress max="600" value="' +
              (Number(n[i]) || 0) +
              '"></progress></div>',
          )
          .join("")
      : "";
  }
  async function poll() {
    if (checking) return;
    checking = true;
    try {
      const k = localStorage.getItem("sp-read");
      if (!host && !k) {
        state = "Not linked here";
        report = null;
        seen = 0;
        return;
      }
      const data = host ? await host.account() : await rpc("view", { k });
      if (!host && localStorage.getItem("sp-read") !== k) return;
      report = data?.summary;
      state = !data
        ? host
          ? "Not linked here"
          : "Reconnect"
        : !data.seen || !report
          ? "Awaiting first report"
          : "Received";
      seen = Date.parse(data?.seen) || 0;
      message = data
        ? "Paired · " +
          (seen
            ? "received " + time(seen) + " UTC"
            : "waiting for first upload")
        : host
          ? "No workstation paired to your HQ account yet."
          : "Pairing expired";
    } catch {
      state = "Check failed";
      message = "Summary unavailable · retrying";
    } finally {
      checking = false;
      monitor(page);
    }
  }
  const names = [
    "Momentum",
    "Reversion",
    "Order book",
    "Trade flow",
    "Liquidity walls",
    "Volatility impulse",
    "Similar paths",
    "Breakout",
    "Reversal",
    "BTC + ETH",
    "Liquidation flow",
    "Range position",
  ];
  const side = (d) => (d === 1 ? "Long" : "Short"),
    pct = (p) => (Number.isFinite(p) ? fmt(100 * p, 1) + "%" : "—");
  function setup() {
    if (loaded) return;
    loaded = true;
    const manage = () => {
      Array.from(document.querySelectorAll("nav button"))
        .find((b) => b.textContent === "System")
        .click();
      el("watch").scrollIntoView({ block: "start" });
    };
    el("accountLink").hidden = !!host;
    el("forget").hidden = !!host;
    if (!host) {
      el("stationKey").hidden = true;
      el("pairButton").textContent = "Connect through HQ";
    }
    if (location.hash === "#system") setTimeout(manage, 0);
    el("wsButton").onclick = manage;
    el("wsManage").onclick = manage;
    el("wsRefresh").onclick = poll;
    window.addEventListener("storage", (e) => {
      if (e.key === "sp-read") poll();
    });
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden) poll();
    });
    try {
      history = JSON.parse(localStorage.getItem("sp-trials") || "[]");
      mode = localStorage.getItem("sp-auto") !== "off";
    } catch {}
    el("pairButton").onclick = async () => {
      if (!host) {
        location.href = "../?sol=pair";
        return;
      }
      const button = el("pairButton");
      button.disabled = true;
      try {
        const secret = el("stationKey").value.trim();
        el("stationKey").value = "";
        if (!/^[a-f0-9]{64}$/.test(secret))
          throw Error("Use all 64 characters from pairing.txt.");
        const k = await hash("read:" + secret);
        await host.connectStation(await hash(secret), await hash(k), k);
        message = "Pairing saved. Checking the first report…";
        await poll();
      } catch (e) {
        message = e.message.includes("duplicate key")
          ? "Station already paired to another account."
          : e.message;
      } finally {
        button.disabled = false;
        render();
      }
    };
    el("forget").onclick = () => {
      localStorage.removeItem("sp-read");
      report = null;
      seen = 0;
      state = "Not linked here";
      message = "Disconnected on this device";
      render();
    };
    el("toggleAuto").onclick = () => {
      mode = !mode;
      localStorage.setItem("sp-auto", mode ? "on" : "off");
      render();
    };
    for (const d of [1, -1])
      el("track" + d).onclick = () => {
        const fill = el("entry").valueAsNumber,
          tp = el("target").valueAsNumber,
          sl = el("bust").valueAsNumber;
        if (!fresh() || position || !config()) return;
        if (
          ![fill, tp, sl].every((x) => Number.isFinite(x) && x > 0) ||
          d * (tp - fill) <= 0 ||
          d * (fill - sl) <= 0
        )
          return (el("manualError").textContent =
            "Check that target and bust are on the correct sides of entry.");
        const t = now();
        position = {
          ...config(),
          dir: d,
          fill,
          tp,
          sl,
          t,
          start: t,
          enter: t,
          manual: true,
        };
        el("manualError").textContent = "";
        render();
      };
    poll();
    setInterval(poll, 30000);
  }
  function windowData() {
    const a = ticks.slice(-3000).filter((x) => now() - x.t <= 60000);
    if (a.length < 5 || now() - a[0].t < 15000) return null;
    const p = a.at(-1).p,
      delta = (h) =>
        1e4 * (p / (a.findLast((x) => now() - x.t >= h)?.p || a[0].p) - 1);
    const r = delta(15000),
      f = delta(5000),
      flow =
        a.reduce((s, x) => s + x.s * x.q, 0) /
        (a.reduce((s, x) => s + x.q, 0) || 1);
    const range =
      ((Math.max(...a.map((x) => x.p)) - Math.min(...a.map((x) => x.p))) *
        1e4) /
      p;
    const regime = range > 25 ? "Fast" : Math.abs(r) > 5 ? "Trend" : "Range";
    return {
      r,
      f,
      flow,
      range,
      regime,
      key: regime + ":" + Math.sign(r + f + flow),
    };
  }
  const rule = (c) => [c.win, c.loss, c.delay].join("/");
  function rate(rows) {
    const n = rows.length,
      p = rows.filter((r) => r.win).length / n,
      z = 1.96;
    const bound = (s) =>
      (p +
        (z * z) / (2 * n) +
        s * z * Math.sqrt((p * (1 - p) + (z * z) / (4 * n)) / n)) /
      (1 + (z * z) / n);
    return { n, p, lo: bound(-1), hi: bound(1) };
  }
  function estimate(d, w, c) {
    const rows =
      w && c
        ? history.filter(
            (x) => x.d === d && x.key === w.key && x.rule === rule(c),
          )
        : [];
    const s = rate(rows),
      test = rows.filter((r) => Number.isFinite(r.pred)),
      brier =
        test.reduce((a, x) => a + (x.pred - Number(x.win)) ** 2, 0) /
        test.length;
    const base =
      test.reduce((a, x) => a + (x.base - Number(x.win)) ** 2, 0) / test.length;
    return {
      ...s,
      valid: s.n >= 100 && test.length >= 50 && brier < base && s.lo > 0.5,
      brier,
      base,
      test: test.length,
    };
  }
  function tick(x) {
    for (const a of [...active]) {
      if (x.t < a.due) continue;
      if (x.t - a.t > 86400000) {
        active.splice(active.indexOf(a), 1);
        continue;
      }
      if (!a.fill) {
        a.fill = x.p;
        continue;
      }
      const move = a.d * (x.p / a.fill - 1) * 10000;
      const bucket = Math.floor((10 * (move + a.stop)) / (a.target + a.stop));
      if (bucket >= 0 && bucket < 10 && !a.visits.includes(bucket))
        a.visits.push(bucket);
      if (move < a.target && move > -a.stop) continue;
      history.push({ ...a, end: x.t, win: move >= a.target, exit: x.p });
      history = history.slice(-3000);
      active.splice(active.indexOf(a), 1);
      try {
        localStorage.setItem("sp-trials", JSON.stringify(history));
      } catch {
        issue = "Trial storage full";
      }
    }
    if (!mode || active.length || x.t < next || document.hidden) return;
    const c = config(),
      w = windowData();
    if (!c || !w) return;
    for (const d of [1, -1]) {
      const s = estimate(d, w, c),
        base = rate(history.filter((a) => a.d === d && a.rule === rule(c))).p;
      active.push({
        t: x.t,
        due: x.t + c.delay,
        d,
        visits: [],
        key: w.key,
        rule: rule(c),
        target: c.win,
        stop: c.loss,
        pred: s.n >= 100 ? s.p : null,
        base: Number.isFinite(base) ? base : 0.5,
        features: [w.f, w.r, w.flow, w.range],
      });
    }
    next = x.t + 10000;
  }
  function station() {
    const age = (now() - seen) / 1000,
      ok = state === "Received" && report && age < 95 && age >= -10;
    return card(
      "Workstation · " +
        (ok
          ? '<span class="up">Reporting</span>'
          : report
            ? "Stale"
            : "No live report"),
      "<p>" +
        esc(
          message ||
            "Pair in System to display the independent Windows engine here.",
        ) +
        "</p>" +
        (report
          ? table("Activity|Latest report", [
              ["Regime", esc(report.state)],
              ["Pending paper tests", esc(report.active)],
              ["Independent L / S", esc(report.independent?.join(" / "))],
              ["Unscored gaps / timeouts", esc(report.invalid)],
              ["Free disk", esc(report.disk) + " GiB"],
              ["Supervisor", esc(report.decision)],
            ]) +
            table(
              "Feed|Status",
              Object.entries(report.feeds || {}).map((r) => r.map(esc)),
            )
          : ""),
    );
  }
  function timing() {
    return card(
      "Workstation · entry delay study",
      table(
        "Extra wait|Side|Resolved|Wins|Win rate|Mean duration",
        (report?.results || []).map(([w, d, n, k, s]) => [
          esc(w) + " s",
          side(d),
          esc(n),
          esc(k),
          pct(k / n),
          esc(s) + " s",
        ]),
      ) +
        "<p>Overlapping trials. Extra wait is added to execution latency. Estimates can be correlated.</p>",
    );
  }
  function signals() {
    const s = report?.signals;
    return card(
      "Workstation · market inputs",
      table(
        "Input|Raw value|Direction",
        names.map((n, i) => {
          let v = s?.values?.[i];
          return [
            n,
            fmt(v, 4),
            v == null ? "Unavailable" : v > 0 ? "↑" : v < 0 ? "↓" : "Neutral",
          ];
        }),
      ) +
        "<p>Inputs have different units. These are not independent votes. Last sample " +
        (s?.t ? time(s.t * 1000) + " UTC" : "pending") +
        ".</p>",
    );
  }
  function peers() {
    return card(
      "Price references",
      table(
        "Feed|Price $|Age at upload",
        Object.entries(report?.refs || {})
          .filter(([k]) => k !== "Liquidations")
          .map(([k, v]) => [esc(k), fmt(v[0]), fmt(v[1], 1) + " s"]),
      ) +
        "<p>Pyth is a separate reference. Neither it nor Kraken confirms a Jupiter fill.</p>",
    );
  }
  function study() {
    const a = history.filter((x) => Number.isFinite(x.pred)),
      nowT = now();
    function metrics(label, rows) {
      let sum = 0,
        top = 0,
        draw = 0,
        run = 0,
        loss = 0;
      for (const row of rows) {
        sum += row.win ? 1 : -1;
        top = Math.max(top, sum);
        draw = Math.max(draw, top - sum);
        run = row.win ? 0 : run + 1;
        loss = Math.max(loss, run);
      }
      return [label, rows.length, pct(rate(rows).p), sum, draw, loss];
    }
    return (
      card(
        "Browser · rolling paper performance",
        table(
          "Window|Tests|Win rate|Net stakes|Drawdown|Loss streak",
          [1, 7, 30]
            .map((d) =>
              metrics(
                d + "d",
                history.filter((x) => nowT - x.end <= d * 86400000),
              ),
            )
            .concat(
              ["Range", "Trend", "Fast"].map((n) =>
                metrics(
                  n,
                  history.filter((x) => x.key.startsWith(n)),
                ),
              ),
              [metrics("With prior estimate", a)],
            ),
        ) +
          "<p>Maximum 3,000 retained outcomes. Paired sides are correlated. Equal one-stake wins and losses. Excludes manual positions.</p>",
      ) +
      card(
        "By start hour · UTC",
        table(
          "Hour|Tests|Win rate|Net stakes|Drawdown|Loss streak",
          Array.from({ length: 24 }, (_, h) =>
            metrics(
              h + "h",
              history.filter((x) => new Date(x.t).getUTCHours() === h),
            ),
          ).filter((v) => v[1]),
        ),
      )
    );
  }
  function votes() {
    return (
      card(
        "Workstation · conditional models",
        table(
          "Feature|Long matches|Long wins %|Short matches|Short wins %",
          names.map((n, i) => {
            const row = [n];
            for (const d of [1, -1]) {
              const data = report?.votes?.[d]?.[i];
              row.push(esc(data?.[0] || 0), pct(data?.[1]));
            }
            return row;
          }),
        ) +
          "<p>Each model groups prior non-overlapping trials by signal sign and regime. Rates require 100 matches. Inputs can be correlated.</p>",
      ) +
      card(
        "Selected models · paper forecasts",
        table(
          "Side|Last estimate|Resolved|Brier",
          [1, -1].map((d) => {
            const row = report?.performance?.find((x) => x[0] === d);
            return [
              side(d),
              now() - seen < 95000 && now() - report?.signals?.t * 1000 < 45000
                ? pct(report?.prob?.[d])
                : "—",
              esc(row?.[1] || 0),
              fmt(row?.[2], 4),
            ];
          }),
        ) +
          "<p>Experimental scores only. Browser decisions are evaluated separately.</p>",
      )
    );
  }
  function learning() {
    return card(
      "Walk-forward selection",
      table(
        "Side|Rows|Candidate|Test Brier|Baseline|Selected",
        [1, -1].map((d) => {
          let v = report?.training?.[d];
          return [
            side(d),
            esc(v?.n || 0),
            esc(v?.challenger),
            fmt(v?.heldout, 4),
            fmt(v?.baseline, 4),
            esc(v?.selected || "Collecting"),
          ];
        }),
      ) +
        "<p>At least 600 non-overlapping outcomes per side. Logistic regression, LightGBM and XGBoost compete on 100 validation cases. A separate 200-case block checks improvement over the base rate. Lower Brier scores are better. Selected models stay in paper evaluation.</p>",
    );
  }
  function historyPlot(rows) {
    const a = rows.slice(-180),
      points = a
        .map((v, i) =>
          [
            (i * 600) / Math.max(1, a.length - 1),
            104 - 100 * rate(a.slice(Math.max(0, i - 29), i + 1)).p,
          ].join(","),
        )
        .join(" ");
    return (
      '<svg viewBox="0 0 600 110" style="width:100%;max-height:145px" role="img" aria-label="Rolling win rate, dashed line at 50 percent"><path d="M0 54H600" stroke="#8192aa" stroke-dasharray="5 4"/><polyline points="' +
      points +
      '" fill="none" stroke="#51dfbd" stroke-width="2"/></svg>'
    );
  }
  function stats() {
    const row = (title, a) => {
      let s = rate(a);
      return [
        title,
        s.n,
        pct(s.p),
        s.n ? pct(s.lo) + " – " + pct(s.hi) : "—",
        a.reduce((total, x) => total + (x.win ? 1 : -1), 0),
      ];
    };
    return (
      card(
        "Browser · automatic paper outcomes",
        table(
          "Side|Resolved|Win rate|95% Wilson interval|Net stakes",
          [1, -1].map((d) =>
            row(
              side(d),
              history.filter((x) => x.d === d),
            ),
          ),
        ) +
          historyPlot(history) +
          "<p>Rolling 30 outcomes · dashed midpoint 50%. Includes all rule settings. The interval does not account for market dependence. Gaps excluded.</p>",
      ) +
      card(
        "Forecast reliability",
        table(
          "Predicted|Count|Observed wins",
          Array.from({ length: 10 }, (_, i) => {
            const a = history.filter(
              (x) =>
                Number.isFinite(x.pred) &&
                Math.min(9, Math.floor(x.pred * 10)) === i,
            );
            return [
              i * 10 + "–" + (i + 1) * 10 + "%",
              a.length,
              pct(rate(a).p),
            ];
          }).filter((r) => r[1]),
        ),
      )
    );
  }
  function live() {
    const w = windowData(),
      c = config(),
      a = [1, -1].map((d) => estimate(d, w, c)),
      best = a[0].p > a[1].p ? 0 : 1;
    const signal =
      fresh() && w && c && a[best].valid && !a[1 - best].valid
        ? best
          ? "SHORT"
          : "LONG"
        : "WAIT";
    return (
      grid(
        ...a.map((s, i) =>
          card(
            i ? "Short" : "Long",
            '<strong class="' +
              (i ? "down" : "up") +
              '">' +
              (s.n >= 100 && fresh() ? pct(s.p) : "Insufficient data") +
              "</strong><p>" +
              s.n +
              " matching trials · " +
              s.test +
              ' forward checks</p><progress max="150" value="' +
              s.n +
              '"></progress>',
          ),
        ),
        card(
          "Paper signal · " + (w?.regime || "Warming up"),
          "<strong>" +
            signal +
            "</strong><p>Requires 100 matches, 50 forward checks beating the baseline and a lower confidence bound above 50%.</p>",
        ),
      ) +
      "<p>Independent historical win rates for each side under the current rules and market state. These are estimates, with no verified trading edge.</p>" +
      positionCard()
    );
  }
  function positionCard() {
    const a = position,
      p = latest()?.p;
    if (!a)
      return card(
        "No position tracked",
        "<p>Use Simulator to start a paper position or enter a confirmed fill below. Tracking begins when marked. There is no connection to your wallet.</p>",
      );
    const progress = a.fill ? (100 * (p - a.sl)) / (a.tp - a.sl) : 0;
    const pool = history.filter(
      (x) =>
        x.d === a.dir &&
        x.rule === rule(a) &&
        x.visits?.includes(Math.floor(progress / 10)),
    );
    const empirical =
      !a.manual && fresh() && a.fill && pool.length >= 100
        ? pct(rate(pool).p)
        : "Insufficient matching data";
    return card(
      (a.manual ? "Marked fill" : "Paper") +
        " · " +
        side(a.dir) +
        " · " +
        fmt((now() - a.t) / 1000, 1) +
        " s",
      table("Entry|Target|Bust|Last|To target (bp)", [
        [
          fmt(a.fill, 5),
          fmt(a.tp, 5),
          fmt(a.sl, 5),
          fmt(p),
          fmt(a.dir * (a.tp / p - 1) * 1e4, 2),
        ],
      ]) +
        '<progress value="' +
        Math.min(100, Math.max(0, progress)) +
        '" max="100"></progress><p>Distance from bust to target · ' +
        (a.fill ? fmt(progress, 1) + "%" : "Waiting for fill") +
        " · " +
        (fresh() ? "Kraken estimate" : "Stale") +
        "</p><p>Prior win rate from this price band · " +
        empirical +
        " · Entry estimate " +
        pct(a.initial) +
        "</p>",
    );
  }
  function patterns() {
    const w = windowData(),
      a = !w
        ? []
        : history
            .filter(
              (x) => x.d === 1 && x.features && x.rule === rule(config() || {}),
            )
            .map((x) => ({
              ...x,
              dist: Math.hypot(
                ...[w.f, w.r, w.flow * 5, w.range].map(
                  (v, i) => v - x.features[i] * (i === 2 ? 5 : 1),
                ),
              ),
            }))
            .sort((a, b) => a.dist - b.dist)
            .slice(0, 12);
    return (
      card(
        "Nearest browser observations",
        table(
          "UTC|Distance|5s bp|15s bp|Flow|Long outcome",
          a.map((x) => [
            time(x.t),
            fmt(x.dist, 2),
            ...x.features.slice(0, 3).map((v) => fmt(v, 2)),
            x.win ? "Win" : "Bust",
          ]),
        ) +
          "<p>Distance compares short returns, signed flow and range. Similarity is descriptive.</p>",
      ) +
      card(
        "Workstation · multiscale comparison",
        table(
          "Window|Change (bp)",
          ["5s", "15s", "30s", "1m", "5m", "15m", "1h"].map((v, i) => [
            v,
            fmt(report?.signals?.windows?.[i], 2),
          ]),
        ) +
          "<p>" +
          esc(report?.signals?.wins || 0) +
          " long wins among " +
          esc(report?.signals?.matches || 0) +
          " nearest independent samples.</p>",
      )
    );
  }
  function view(name) {
    setup();
    monitor(name);
    el("pairNote").textContent =
      message ||
      (host
        ? "Connected to your HQ account."
        : "Open HQ to see your account’s workstation. No pairing code is needed on a second device.");
    el("pairing").hidden = name !== "System";
    el("manual").hidden = name !== "1000× Live";
    el("autoBox").hidden = !["1000× Live", "Simulator"].includes(name);
    el("toggleAuto").textContent = mode
      ? "Pause auto tests"
      : "Resume auto tests";
    el("autoText").textContent =
      active.length +
      " pending · " +
      history.length +
      " resolved in this browser";
    for (const d of [1, -1])
      el("track" + d).disabled = !!position || !fresh() || !config();
    return (
      (report && now() - seen > 95000
        ? '<p class="down">Workstation data is stale. Browser measurements are separate.</p>'
        : "") +
      (
        {
          Overview: () => grid(station(), peers()),
          "1000× Live": live,
          Models: () => grid(signals(), learning()) + votes(),
          Learning: () => grid(learning(), station()) + stats(),
          Patterns: patterns,
          Positions: () => positionCard() + simulator(),
          Accuracy: () => stats() + study(),
          Research: () => timing() + learning(),
          Simulator: timing,
          System: () => grid(station(), peers()),
          Liquidity: peers,
        }[name] || (() => "")
      )()
    );
  }
  return {
    view,
    tick,
    initial: (d) => {
      const s = estimate(d, windowData(), config());
      return s.n >= 100 ? s.p : null;
    },
    gap: () => {
      active = [];
    },
    auto: () => history,
  };
})();
