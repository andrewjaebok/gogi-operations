"use strict";
const $ = (s) => document.querySelector(s),
  el = (id) => $("#" + id),
  now = Date.now,
  labels = [
    "100ms",
    "250ms",
    "500ms",
    "1s",
    "2s",
    "5s",
    "10s",
    "15s",
    "30s",
    "1m",
    "5m",
    "15m",
    "1h",
    "1d",
  ],
  steps = [
    100, 250, 500, 1000, 2000, 5000, 10000, 15000, 30000, 60000, 300000, 900000,
    3600000, 86400000,
  ],
  pages =
    "Overview 1000×_Live Terminal Forecast Liquidity Intelligence Patterns Models Positions Simulator Accuracy Learning Replay Research System"
      .split(" ")
      .map((x) => x.replace("_", " ")),
  fmt = (n, d = 3) => (Number.isFinite(n) ? n.toFixed(d) : "—"),
  time = (t) => new Date(t).toISOString().slice(5, 23).replace("T", " "),
  card = (title, v) => "<article><h2>" + title + "</h2>" + v + "</article>",
  grid = (...a) => '<div class="grid">' + a.join("") + "</div>",
  table = (headers, rows) =>
    "<table><thead><tr>" +
    headers
      .split("|")
      .map((x) => "<th>" + x + "</th>")
      .join("") +
    "</tr></thead><tbody>" +
    rows
      .map(
        (row) =>
          "<tr>" + row.map((x) => "<td>" + x + "</td>").join("") + "</tr>",
      )
      .join("") +
    "</tbody></table>" +
    (rows.length ? "" : "<p>Waiting for observations</p>"),
  color = (n) =>
    '<span class="' +
    (n > 0 ? "up" : "down") +
    '">' +
    (n > 0 ? "+" : "") +
    fmt(n, 2) +
    "</span>",
  bars = steps.map(() => []),
  pending = new Map(),
  next = [],
  scores = [],
  paper = [],
  bids = new Map(),
  asks = new Map();
let frozen = [],
  imported = null,
  ticks = [],
  page = "Overview",
  panels = [3, 9, 10, 11, 12, 13],
  size = 100,
  paused = 0,
  cursor = 0,
  playing = false,
  clock = 0,
  socket,
  lastMsg = 0,
  retries = 0,
  lag = 0,
  issue = "",
  db,
  stored = 0,
  queue = [],
  position = null,
  historyState = "Loading",
  bookAt = 0,
  liveTick = 0;
const latest = () => ticks.at(-1),
  fresh = () =>
    socket?.readyState === 1 &&
    liveTick &&
    now() - liveTick < 5000 &&
    now() - lastMsg < 4000;
function addBar(arr, t, p, q, h) {
  const start = Math.floor(t / h) * h,
    b = arr.at(-1);
  if (!b || b.t < start) {
    arr.push({ t: start, o: p, h: p, l: p, c: p, v: q });
    if (arr.length > 1600) arr.splice(0, 200);
  } else if (b.t === start) {
    b.h = Math.max(b.h, p);
    b.l = Math.min(b.l, p);
    b.c = p;
    b.v += q;
  }
}
function record(x) {
  ticks.push(x);
  if (ticks.length > 100000) ticks.splice(0, 5000);
  steps.forEach((h, i) => addBar(bars[i], x.t, x.p, x.q, h));
}
function model(a) {
  if (a.length < 13) return null;
  const w = a.slice(-31),
    p = w.at(-1).c;
  let e = w[0].c,
    v = 0;
  for (let i = 1; i < w.length; i++) {
    e += ((w[i].c - e) * 2) / 13;
    v += (w[i].c - w[i - 1].c) ** 2;
  }
  const sd = Math.sqrt(v / (w.length - 1)),
    delta = Math.tanh((p - e) / (sd || 1)) * 0.45 * sd;
  return {
    p,
    sd,
    delta,
    target: p + delta,
    side: Math.sign(delta),
    strength: Math.round((100 * Math.abs(delta)) / (sd * 0.45 || 1)),
    regime: sd / p > 0.001 ? "Fast" : "Quiet",
  };
}
function save(store, x) {
  if (!db) return;
  try {
    let tx = db.transaction(store, "readwrite");
    tx.objectStore(store).put(x);
    tx.onabort = () => (issue = "Local write failed");
  } catch {
    issue = "Storage unavailable";
  }
}
function closeGrade(f, x) {
  const miss =
    !x || x.t - f.due > Math.min(30000, Math.max(50, steps[f.i] * 0.25));
  const result = {
    ...f,
    actual: miss ? null : x.p,
    end: miss ? null : x.t,
    grade: miss
      ? "Gap"
      : x.p === f.p
        ? "Flat"
        : Math.sign(x.p - f.p) === f.side
          ? "Hit"
          : "Miss",
  };
  scores.push(result);
  if (scores.length > 30000) scores.shift();
  save("grades", result);
  pending.delete(f.i);
}
function schedule(t) {
  for (const [i, f] of pending)
    if (t > f.due + Math.min(30000, Math.max(50, steps[i] * 0.25)))
      closeGrade(f);
  if (!fresh() || document.hidden) return;
  steps.forEach((h, i) => {
    if (pending.has(i) || next[i] > t || t - liveTick > Math.min(3000, h))
      return;
    const m = model(bars[i]);
    if (!m?.side || t - bars[i].at(-1).t >= h * 2) return;
    pending.set(i, { ...m, i, t, due: t + h });
    next[i] = t + Math.max(h, 1000);
  });
}
function settle(state, x) {
  const row = {
    ...position,
    state,
    at: x?.t || now(),
    exit: x?.p,
    net:
      state === "Win"
        ? position.stake
        : state === "Bust"
          ? -position.stake
          : null,
  };
  paper.push(row);
  save("paper", row);
  position = null;
}
function simulate(x) {
  const a = position;
  if (!a || x.t < a.start) return;
  if (x.t - a.start > 86400000) return settle("Expired", x);
  if (!a.fill) {
    a.fill = x.p;
    a.enter = x.t;
    a.tp = x.p * (1 + (a.dir * a.win) / 1e4);
    a.sl = x.p * (1 - (a.dir * a.loss) / 1e4);
    return;
  }
  if ((x.p - a.tp) * a.dir >= 0) settle("Win", x);
  else if ((x.p - a.sl) * a.dir <= 0) settle("Bust", x);
}
function trade(d) {
  const t = now(),
    x = {
      t,
      p: +d.price,
      q: +d.qty,
      s: d.side === "buy" ? 1 : -1,
      exchange: Date.parse(d.timestamp),
    };
  if (!(x.p > 0 && x.q > 0)) return;
  lag = t - x.exchange;
  liveTick = t;
  record(x);
  queue.push(x);
  for (const f of pending.values()) if (t >= f.due) closeGrade(f, x);
  simulate(x);
  lab2.tick(x);
}
function gap() {
  lab2.gap();
  liveTick = bookAt = 0;
  bids.clear();
  asks.clear();
  for (const f of pending.values()) closeGrade(f);
  if (position) settle("Feed gap");
}
function connect() {
  socket = new WebSocket("wss://ws.kraken.com/v2");
  socket.onopen = () => {
    lastMsg = now();
    for (const channel of ["trade", "book"])
      socket.send(
        JSON.stringify({
          method: "subscribe",
          params: {
            channel,
            symbol: ["SOL/USD"],
            ...(channel === "book" ? { depth: 10 } : { snapshot: false }),
          },
        }),
      );
  };
  socket.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (lastMsg && now() - lastMsg > 8000) gap();
    lastMsg = now();
    if (m.error) {
      issue = "Subscription failed";
      return;
    }
    if (m.channel === "status" && m.data?.[0]?.system !== "online") {
      gap();
      issue = "Exchange status changed";
      return;
    }
    if (m.channel === "trade" && m.type === "update") {
      m.data.forEach(trade);
      schedule(now());
    }
    if (m.channel === "book")
      for (const b of m.data) {
        for (const [map, rows, sign] of [
          [bids, b.bids, 1],
          [asks, b.asks, -1],
        ]) {
          if (m.type === "snapshot") map.clear();
          for (const r of rows || [])
            r.qty ? map.set(r.price, r.qty) : map.delete(r.price);
          for (const k of [...map.keys()]
            .sort((a, b) => sign * (b - a))
            .slice(10))
            map.delete(k);
        }
        bookAt = now();
      }
  };
  socket.onclose = () => {
    gap();
    retries++;
    setTimeout(connect, Math.min(15000, 1000 * retries));
  };
}
async function history() {
  let count = 0;
  for (const i of [9, 10, 11, 12, 13]) {
    try {
      const r = await fetch(
        "https://api.kraken.com/0/public/OHLC?pair=SOLUSD&interval=" +
          steps[i] / 60000,
        { signal: AbortSignal.timeout(7000) },
      );
      const a = Object.values((await r.json()).result).find(Array.isArray);
      const cutoff = Math.floor(now() / steps[i]) * steps[i];
      const past = a
        .filter((x) => x[0] * 1000 < cutoff)
        .map((x) => ({
          t: x[0] * 1000,
          o: +x[1],
          h: +x[2],
          l: +x[3],
          c: +x[4],
          v: +x[6],
        }));
      if (past.length) {
        const recent = bars[i].filter((b) => b.t >= cutoff);
        bars[i] = past.concat(recent);
        count++;
      }
    } catch {}
    historyState = count + "/5 history feeds";
    await new Promise((r) => setTimeout(r, 1100));
  }
}
function flush() {
  if (queue.length && db) {
    const a = queue.splice(0);
    save("ticks", { t: a[0].t, a });
    stored += a.length;
  } else if (!db) queue = [];
}
async function init() {
  try {
    const req = indexedDB.open("sol-pulse-v1", 1);
    req.onupgradeneeded = () => {
      for (const n of ["ticks", "grades", "paper"])
        req.result.createObjectStore(n, {
          keyPath: n === "grades" ? ["t", "i"] : "t",
        });
    };
    db = await new Promise((ok, no) => {
      req.onsuccess = () => ok(req.result);
      req.onerror = no;
    });
    for (const n of ["ticks", "grades", "paper"]) {
      const st = db.transaction(n, "readwrite").objectStore(n),
        cut = now() - (n === "ticks" ? 86400000 : 30 * 86400000);
      st.delete(IDBKeyRange.upperBound(n === "grades" ? [cut, 99] : cut));
      const req = st.openCursor(null, "prev"),
        rows = [];
      let count = 0;
      await new Promise((ok, no) => {
        req.onerror = no;
        req.onsuccess = () => {
          const c = req.result;
          if (!c || count >= (n === "ticks" ? 100000 : 30000)) return ok();
          rows.push(c.value);
          count += c.value.a?.length || 1;
          c.continue();
        };
      });
      for (const r of rows.reverse())
        if (n === "ticks") r.a.forEach(record);
        else (n === "paper" ? paper : scores).push(r);
    }
    stored = ticks.length;
  } catch {
    issue = "Local history unavailable";
  }
  connect();
  history();
}
function build() {
  const replay = page === "Replay";
  el("terminal").hidden = ![
    "Overview",
    "1000× Live",
    "Positions",
    "Terminal",
    "Replay",
    "Forecast",
  ].includes(page);
  el("params").hidden = page !== "Simulator";
  el("player").style.display = replay ? "flex" : "none";
  el("freeze").hidden = replay;
  $("h1").textContent = page;
  document
    .querySelectorAll("nav button")
    .forEach((b) => b.classList.toggle("on", b.textContent === page));
  const n = +el("layout").value,
    box = el("charts");
  box.className = n === 1 ? "single" : "";
  box.style.setProperty("--cols", n === 6 ? 3 : Math.min(2, n));
  box.innerHTML = panels
    .slice(0, n)
    .map(
      (i, k) =>
        '<article><div class="row"><select aria-label="Interval ' +
        (k + 1) +
        '">' +
        labels
          .map(
            (v, j) =>
              '<option value="' +
              j +
              '" ' +
              (j === i ? "selected" : "") +
              ">" +
              v +
              "</option>",
          )
          .join("") +
        "</select><output></output></div><canvas></canvas></article>",
    )
    .join("");
  box.querySelectorAll("article").forEach((b, k) => {
    b.querySelector("select").onchange = (e) => {
      panels[k] = +e.target.value;
      draw();
    };
    const c = b.querySelector("canvas");
    c.onpointermove = (e) => {
      if (c.scale) {
        cursor = c.scale(e.offsetX);
        draw();
      }
    };
    c.onpointerleave = () => {
      cursor = 0;
      draw();
    };
  });
  draw();
  render();
}
function draw() {
  if (el("terminal").hidden) return;
  const replay = page === "Replay",
    end = replay ? clock : paused || now();
  document.querySelectorAll("canvas").forEach((c, k) => {
    const i = panels[k],
      step = steps[i],
      w = c.clientWidth,
      H = c.clientHeight,
      d = devicePixelRatio;
    if (!w) return;
    c.width = w * d;
    c.height = H * d;
    const ctx = c.getContext("2d");
    ctx.scale(d, d);
    ctx.font = "11px monospace";
    const plot = w - 68,
      start = Math.floor(end / step) * step - step * (size - 1),
      unit = (plot - 10) / (size + 10),
      X = (t) => 8 + ((t - start) / step) * unit,
      a = [],
      out = c.parentNode.querySelector("output");
    if (paused && !replay) a.push(...frozen[i].slice(-size - 31));
    else if (replay) {
      for (const x of (replay && imported) || ticks)
        if (x.t <= end && x.t >= start - 31 * step)
          addBar(a, x.t, x.p, x.q, step);
    } else a.push(...bars[i].slice(-size - 31));
    const v = a.filter((b) => b.t >= start && b.t <= end),
      m = model(a),
      last = v.at(-1);
    c.scale = (x) => start + Math.floor((x - 8) / unit) * step;
    const line = (x, y, u, z, col, dash = []) => {
      ctx.strokeStyle = col;
      ctx.setLineDash(dash);
      ctx.beginPath();
      ctx.moveTo(x, y);
      ctx.lineTo(u, z);
      ctx.stroke();
    };
    for (let j = 0; j < 5; j++)
      line(
        0,
        18 + (j * (H - 62)) / 4,
        plot,
        18 + (j * (H - 62)) / 4,
        "#243342",
      );
    if (!last) {
      out.textContent = "No trades in window";
      ctx.fillStyle = "#99aabd";
      ctx.fillText(
        replay ? "No recorded ticks here" : "Waiting for market data",
        14,
        H / 2,
      );
      return;
    }
    const show =
      m &&
      el("projection").checked &&
      end - last.t < 2 * step &&
      (replay || paused || fresh());
    let hi = Math.max(...v.map((b) => b.h), show ? m.target + m.sd : last.h),
      lo = Math.min(...v.map((b) => b.l), show ? m.target - m.sd : last.l);
    const marks =
      position?.fill && !replay && !paused
        ? [
            [position.fill, "#f7faff"],
            [position.tp, "#51dfbd"],
            [position.sl, "#ff8d9e"],
          ]
        : [];
    for (const [p] of marks) {
      hi = Math.max(p, hi);
      lo = Math.min(p, lo);
    }
    const cone = [];
    if (show) {
      const closes = a.slice(-61).map((b) => b.c);
      for (let h = 1; h <= 8; h++) {
        const changes = closes
          .slice(h)
          .map((p, j) => p - closes[j])
          .sort((x, y) => x - y);
        const q = (r) => m.p + changes[Math.floor((changes.length - 1) * r)];
        cone.push([q(0.1), q(0.5), q(0.9)]);
        hi = Math.max(hi, q(0.9));
        lo = Math.min(lo, q(0.1));
      }
    }
    if (hi === lo) {
      hi += 0.01;
      lo -= 0.01;
    }
    const Y = (p) => 18 + ((hi - p) / (hi - lo)) * (H - 68),
      maxV = Math.max(...v.map((b) => b.v), 1);
    ctx.fillStyle = "#99aabd";
    for (let j = 0; j < 5; j++) {
      const p = hi - ((hi - lo) * j) / 4;
      ctx.fillText(fmt(p), plot + 5, Y(p) + 4);
    }
    for (let j = 0; j < 3; j++) {
      const t = start + step * Math.floor((size * j) / 3);
      ctx.fillText(
        time(t).slice(
          step >= 3600000 ? 0 : 6,
          step >= 3600000 ? 11 : step < 1000 ? 18 : 14,
        ),
        X(t),
        H - 4,
      );
    }
    let prev,
      ema = a[0].c;
    for (const b of a) {
      const x = X(b.t),
        col = b.c >= b.o ? "#51dfbd" : "#ff8d9e",
        old = ema;
      ema += ((b.c - ema) * 2) / 13;
      if (x < 7) continue;
      ctx.fillStyle = col + "55";
      ctx.fillRect(x, H - 20, Math.max(1, unit * 0.68), (-24 * b.v) / maxV);
      if (el("styleType").value === "Candles") {
        line(x, Y(b.h), x, Y(b.l), col);
        ctx.fillStyle = col;
        ctx.fillRect(
          x - unit * 0.32,
          Y(Math.max(b.o, b.c)),
          Math.max(1, unit * 0.64),
          Math.max(1, Math.abs(Y(b.o) - Y(b.c))),
        );
      } else {
        ctx.fillStyle = "#51dfbd";
        ctx.fillRect(x - 1, Y(b.c) - 1, 2, 2);
        if (prev && b.t - prev.t === step)
          line(X(prev.t), Y(prev.c), x, Y(b.c), "#51dfbd");
      }
      if (prev && b.t - prev.t === step && el("ema").checked)
        line(X(prev.t), Y(old), x, Y(ema), "#edbe6a");
      prev = b;
    }
    if (el("levels").checked)
      for (const p of [
        Math.max(...v.slice(-30).map((b) => b.h)),
        Math.min(...v.slice(-30).map((b) => b.l)),
      ])
        line(0, Y(p), plot, Y(p), "#7892ae", [3, 5]);
    if (show) {
      const x = X(last.t),
        z = X(last.t + step);
      ctx.fillStyle = "#b8a1ff44";
      ctx.beginPath();
      ctx.moveTo(x, Y(m.p));
      ctx.lineTo(z, Y(m.target + m.sd));
      ctx.lineTo(z, Y(m.target - m.sd));
      ctx.fill();
      ctx.lineWidth = 2;
      line(x, Y(m.p), z, Y(m.target), "#c2a5ff", [3, 2]);
      ctx.fillStyle = "#c2a5ff";
      ctx.fillRect(z - 2, Y(m.target) - 2, 4, 4);
    }
    for (const [price, col] of marks)
      line(0, Y(price), plot, Y(price), col, [5, 3]);
    if (show) {
      let px = X(last.t),
        py = Y(last.c);
      cone.forEach(([low, mid, high], j) => {
        const x = X(last.t + (j + 1) * step);
        ctx.fillStyle = "#b69aff30";
        ctx.fillRect(x - unit / 2, Y(high), unit, Y(low) - Y(high));
        line(px, py, x, Y(mid), "#bb9aff", [2, 2]);
        px = x;
        py = Y(mid);
      });
    }
    const hit = cursor
      ? v.find((b) => b.t <= cursor && cursor < b.t + step)
      : last;
    if (cursor && cursor >= start && cursor <= end)
      line(X(cursor), 0, X(cursor), H - 16, "#a6bbc9", [3, 3]);
    out.textContent = !hit
      ? "No matching bar"
      : cursor
        ? time(hit.t) +
          " O " +
          fmt(hit.o) +
          " H " +
          fmt(hit.h) +
          " L " +
          fmt(hit.l) +
          " C " +
          fmt(hit.c)
        : "$" +
          fmt(last.c) +
          (show
            ? " → " + fmt(m.target, 4) + " ± " + fmt(m.sd, 4)
            : " · Collecting");
  });
}
function summary(a) {
  const valid = a.filter((x) => ["Hit", "Miss"].includes(x.grade)),
    hit = valid.filter((x) => x.grade === "Hit").length,
    mae =
      valid.reduce((s, f) => s + Math.abs(f.target - f.actual), 0) /
      valid.length,
    base =
      valid.reduce((s, f) => s + Math.abs(f.p - f.actual), 0) / valid.length;
  return [
    valid.length,
    fmt((100 * hit) / valid.length, 1) + (valid.length ? "%" : ""),
    a.filter((f) => f.grade === "Flat").length,
    a.filter((f) => f.grade === "Gap").length,
    fmt(mae, 5),
    fmt(base, 5),
  ];
}
function accuracy() {
  return card(
    "Forward results · Kraken only",
    table(
      "Window|Scored|Hit rate|Flat|Gap|Mean error $|Unchanged price error $",
      labels.map((v, i) => [v, ...summary(scores.filter((f) => f.i === i))]),
    ) +
      "<p>Hit rate uses directional outcomes only. Compare absolute errors on those same observations. Missing or late ticks are excluded. A high hit rate does not establish profitability.</p>",
  );
}
function forecast() {
  return card(
    "Locked forecasts · next observed trade at or after expiry",
    table(
      "Horizon|Start|Projected|Move bp|Strength left|Remaining",
      labels.map((l, i) => {
        const f = pending.get(i);
        if (!f) return [l, "—", "—", "—", "—", "Waiting"];
        const r = Math.max(0, (f.due - now()) / steps[i]);
        return [
          l,
          fmt(f.p),
          fmt(f.target, 5),
          color((f.delta / f.p) * 1e4),
          '<progress max="100" value="' +
            f.strength * r +
            '"></progress>' +
            fmt(f.strength * r, 0) +
            "/100",
          fmt((r * steps[i]) / 1000, 2) + " s",
        ];
      }),
    ) +
      "<p>Charts recalculate continuously. This ledger locks one forecast per horizon, at most once per second. Strength decays to zero at expiry and is not a probability.</p>",
  );
}
function book() {
  const b = [...bids].sort((a, b) => b[0] - a[0]),
    a = [...asks].sort((a, b) => a[0] - b[0]),
    total = (r) => r.reduce((s, v) => s + v[1], 0),
    B = total(b),
    A = total(a);
  return {
    b,
    a,
    B,
    A,
    spread: a[0]?.[0] - b[0]?.[0],
    imb: ((B - A) / (B + A)) * 100,
    ok: bookAt && now() - bookAt < 5000,
  };
}
function tape() {
  return card(
    "Recent trades · receipt UTC",
    table(
      "Time|Side|USD|SOL",
      ticks
        .slice(-10)
        .reverse()
        .map((x) => [
          time(x.t).slice(6),
          x.s > 0 ? "Buy" : "Sell",
          fmt(x.p),
          fmt(x.q),
        ]),
    ),
  );
}
function liquidity(o) {
  const mx = Math.max(...o.a.concat(o.b).map((x) => x[1]));
  return card(
    "Top 10 · " +
      (o.ok ? "bid imbalance " + fmt(o.imb, 1) + "%" : "stale or unavailable"),
    table(
      "Bid SOL|Bid|Ask|Ask SOL",
      o.b.map(([p, q], j) => [
        fmt(q) + '<progress max="' + mx + '" value="' + q + '"></progress>',
        fmt(p),
        fmt(o.a[j]?.[0]),
        fmt(o.a[j]?.[1]) +
          '<progress max="' +
          mx +
          '" value="' +
          (o.a[j]?.[1] || 0) +
          '"></progress>',
      ]),
    ),
  );
}
function signals() {
  return card(
    "Structure · observed bars",
    table(
      "Window|Trend vs EMA|Low|High|RMS move bp|Volume SOL",
      bars.map((a, i) => {
        const b = a.slice(-30),
          m = model(b);
        return !m
          ? [labels[i], "Warming up", "—", "—", "—", "—"]
          : [
              labels[i],
              m.side > 0 ? "Above" : m.side < 0 ? "Below" : "Flat",
              fmt(Math.min(...b.map((x) => x.l))),
              fmt(Math.max(...b.map((x) => x.h))),
              fmt((1e4 * m.sd) / m.p, 2),
              fmt(
                b.reduce((s, x) => s + x.v, 0),
                1,
              ),
            ];
      }),
    ),
  );
}
function log(a) {
  return card(
    "Forecast ledger · UTC",
    table(
      "Issued|Window|From|Forecast|Observed|Grade",
      a
        .slice(-30)
        .reverse()
        .map((f) => [
          time(f.t),
          labels[f.i],
          fmt(f.p),
          fmt(f.target, 5),
          fmt(f.actual),
          f.grade,
        ]),
    ),
  );
}
function research() {
  const group = [
    ["Up", (f) => f.side > 0],
    ["Down", (f) => f.side < 0],
    ["Fast", (f) => f.regime === "Fast"],
    ["Quiet", (f) => f.regime === "Quiet"],
    ["Strength ≥ 70", (f) => f.strength >= 70],
    ["Strength < 70", (f) => f.strength < 70],
  ];
  return (
    grid(
      card(
        "Failure analysis",
        table(
          "Group|Scored|Hit rate|Flat|Gap|Error $|Baseline $",
          group.map(([n, test]) => [n, ...summary(scores.filter(test))]),
        ),
      ),
      card(
        "Model 01 · momentum baseline",
        "<p>After 13 observed bars, compare the close with its 12-period EMA using up to 31 bars. Scale the difference by the RMS price change, apply tanh, then multiply by 0.45 × RMS. The band shows ±1 RMS, without calibrated coverage.</p><p>Fast means RMS above 10 bp. Strength is absolute tanh × 100. No fitted probabilities. Grades use browser receipt time with a tolerance of 25% of horizon, bounded to 50 ms–30 s. Sparse trading and browser scheduling limit short horizons.</p>",
      ),
    ) + log(scores.filter((f) => f.grade === "Miss"))
  );
}
const fields = [
  ["Stake $", 10],
  ["Delay ms", 2000],
  ["Close bp", 0.2],
  ["Win fee %", 5],
  ["Trim %", 30],
  ["Target bp", 0],
  ["Bust bp", 0],
];
el("fields").innerHTML = fields
  .map(
    ([name, v], i) =>
      "<label>" +
      name +
      '<input type="number" min="0" step="any" id="f' +
      i +
      '" value="' +
      v +
      '"></label>',
  )
  .join("");
function config() {
  const [stake, delay, fee, tax, trim, tp, sl] = fields.map(
      (_, i) => el("f" + i).valueAsNumber,
    ),
    win = tp || (10 / (1 - tax / 100) + fee) / (1 - trim / 100),
    loss = sl || 10 - fee;
  if (
    [stake, delay, fee, tax, trim, tp, sl, win, loss].some(
      (x) => !Number.isFinite(x) || x < 0,
    ) ||
    !stake ||
    fee >= 10 ||
    tax >= 100 ||
    trim >= 100 ||
    !loss ||
    win >= 10000 ||
    loss >= 10000
  )
    return null;
  return { stake, delay, fee, tax, trim, win, loss };
}
function simulator() {
  const a = config(),
    p = position;
  for (const id of ["long", "short"]) el(id).disabled = !!p || !fresh() || !a;
  el("cancel").disabled = !p;
  return (
    grid(
      card(
        "Paper boundaries",
        a
          ? "Target " +
              fmt(a.win, 2) +
              " bp · Bust " +
              fmt(a.loss, 2) +
              " bp<p>Zero overrides use a fixed trim estimate. A win nets one stake and a bust loses one. This is 1:1. Trades start on the first print after the delay. First boundary touched wins or busts. Gaps and 24-hour timeouts are unscored.</p>"
          : "Check numeric inputs",
      ),
      card(
        "Active test",
        p
          ? (p.dir > 0 ? "Long" : "Short") +
              " · " +
              (p.fill
                ? "Entry " +
                  fmt(p.fill) +
                  " · Target " +
                  fmt(p.tp, 5) +
                  " · Bust " +
                  fmt(p.sl, 5)
                : "Awaiting delayed fill")
          : "No position · " +
              (fresh() ? "Ready" : "Waiting for a fresh trade"),
      ),
    ) +
    card(
      "Paper results · UTC",
      table(
        "Start|Side|Entry|Target|Bust|Exit print|Result|Net $",
        paper
          .slice(-25)
          .reverse()
          .map((x) => [
            time(x.t),
            x.dir > 0 ? "Long" : "Short",
            fmt(x.fill),
            fmt(x.tp),
            fmt(x.sl),
            fmt(x.exit),
            x.state,
            fmt(x.net, 2),
          ]),
      ),
    )
  );
}
function render() {
  const o = book(),
    t = now(),
    x = latest(),
    a = ticks.slice(-10000).filter((x) => x.t >= t - 60000),
    delta = a.reduce((s, x) => s + x.s * x.q, 0),
    replay = page === "Replay";
  el("status").textContent = fresh()
    ? "● Market live"
    : socket?.readyState === 1
      ? "Market · Waiting"
      : "Market disconnected";
  el("status").className = "end " + (fresh() ? "up" : "down");
  const stats = replay
    ? [
        ["Replay UTC", clock ? time(clock) : "—"],
        [
          imported ? "Imported ticks" : "Recorded ticks",
          (imported || ticks).length,
        ],
      ]
    : [
        ["Last trade $", fmt(x?.p)],
        ["60s move · bp", a.length > 1 ? color((x.p / a[0].p - 1) * 1e4) : "—"],
        ["Spread $", o.ok ? fmt(o.spread) : "—"],
        ["60s net buys · SOL", a.length ? color(delta) : "—"],
        ["Trade age", x ? fmt((t - x.t) / 1000, 1) + "s" : "—"],
      ];
  el("metrics").innerHTML = stats
    .map(
      ([title, v]) =>
        '<div class="card"><small>' + title + "</small><b>" + v + "</b></div>",
    )
    .join("");
  const content = el("content"),
    scroll = [...content.querySelectorAll("article")].map((b) => b.scrollLeft);
  const extra = lab2.view(page);
  el("priority").innerHTML = page === "1000× Live" ? extra : "";
  content.innerHTML =
    (page === "1000× Live" ? "" : extra) +
    ({
      Overview: () => grid(liquidity(o), tape()),
      Terminal: () => "",
      Forecast: forecast,
      Liquidity: () => grid(liquidity(o), tape()),
      Intelligence: () => signals() + grid(liquidity(o), tape()),
      Simulator: simulator,
      Accuracy: () => accuracy() + log(scores),
      Replay: () =>
        "<p>Replay uses recorded trades only. Projections are recomputed up to the cursor. Live grading continues separately.</p>",
      Research: research,
      System: () =>
        grid(
          card(
            "Connection",
            table("Metric|Reading", [
              ["Trade feed", "Kraken WS v2"],
              ["Reconnects", retries],
              ["Last message", lastMsg ? time(lastMsg) : "—"],
              ["Receipt − exchange", liveTick ? fmt(lag, 0) + " ms" : "—"],
              ["Order book", o.ok ? "Recent" : "Unavailable / stale"],
              ["OHLC", historyState],
              ["Storage", db ? "IndexedDB" : "Memory only"],
              ["Ticks buffered", ticks.length],
              ["Grades loaded", scores.length],
              ["Warning", issue || "None"],
            ]),
          ),
          card(
            "Local research archive",
            '<p>Exports include the loaded window only. Up to 100,000 ticks and 30,000 grades are restored. At startup, ticks older than 24 hours and results older than 30 days are pruned. Closing discards pending forecasts and open paper positions. Use one tab per browser.</p><button data-dl="ticks">Ticks</button> <button data-dl="grades">Grades</button> <button data-dl="paper">Paper</button><p>Times in UTC. Receipt lag includes local clock offset. Order book depth is indicative and not checksum verified.</p>',
          ),
        ),
    }[page]?.() || "");
  content
    .querySelectorAll("article")
    .forEach((b, i) => (b.scrollLeft = scroll[i] || 0));
  el("foot").textContent =
    (issue ? issue + " · " : "") +
    "Kraken spot · Browser recording while open · " +
    scores.length +
    " results · No wallet or orders · " +
    (paused ? "Chart paused · live grading continues" : "UTC");
}
for (const name of pages) {
  const b = document.createElement("button");
  b.textContent = name;
  $("nav").append(b);
  b.onclick = () => {
    page = name;
    b.scrollIntoView({ block: "nearest", inline: "nearest" });
    paused = cursor = 0;
    playing = false;
    el("play").textContent = "Play";
    el("freeze").textContent = "Pause";
    clock = (imported || ticks)[0]?.t || 0;
    build();
  };
}
el("exit").textContent = "← Workspaces";
el("exit").onclick = () => {
  if (parent !== window && parent.solPulseHost) parent.solPulseHost.close();
  else location.href = "../";
};
el("layout").onchange = build;
el("more").onclick = () => {
  size = Math.max(20, Math.round(size / 1.4));
  draw();
};
el("less").onclick = () => {
  size = Math.min(600, Math.round(size * 1.4));
  draw();
};
el("freeze").onclick = () => {
  paused = paused ? 0 : now();
  frozen = paused ? bars.map((a) => a.map((b) => ({ ...b }))) : [];
  el("freeze").textContent = paused ? "Resume" : "Pause";
  draw();
};
el("seek").oninput = (e) => {
  clock = +e.target.value;
  draw();
};
el("play").onclick = () => {
  const a = imported || ticks;
  if (clock >= a.at(-1)?.t) clock = a[0].t;
  playing = !playing;
  el("play").textContent = playing ? "Pause" : "Play";
};
for (const id of ["long", "short"])
  el(id).onclick = () => {
    const a = config(),
      t = now();
    if (!position && a && fresh())
      position = {
        ...a,
        t: Math.max(t, (paper.at(-1)?.t || 0) + 1),
        start: t + a.delay,
        dir: id === "long" ? 1 : -1,
        initial: lab2.initial(id === "long" ? 1 : -1),
      };
    render();
  };
el("stopTrack").onclick = el("cancel").onclick = () => {
  if (position) settle("Cancelled");
  render();
};
el("content").onclick = (e) => {
  const n = e.target.dataset.dl;
  if (!n) return;
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify({ ticks, grades: scores, paper }[n])], {
      type: "application/json",
    }),
  );
  a.download = "sol-" + n + ".json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 3000);
};
let prev = now(),
  lastRender = 0;
setInterval(() => {
  const t = now();
  if (position && t - position.start > 86400000) settle("Expired");
  if (socket?.readyState === 1 && t - lastMsg > 8000) {
    gap();
    socket.close();
  }
  const archive = imported || ticks;
  if (page === "Replay" && archive.length) {
    const s = el("seek");
    s.max = archive.at(-1).t;
    s.min = archive[0].t;
    clock = Math.max(clock, archive[0].t);
    if (playing)
      clock = Math.min(
        archive.at(-1).t,
        clock + (t - prev) * +el("speed").value,
      );
    s.value = clock;
    el("stamp").textContent = time(clock);
  }
  prev = t;
  schedule(t);
  if (!document.hidden) {
    draw();
    if (t - lastRender >= (page === "Forecast" ? 200 : 950)) {
      render();
      lastRender = t;
    }
  }
}, 100);
setInterval(flush, 2000);
window.addEventListener("pagehide", flush);
window.addEventListener("resize", draw);
build();
init();
el("reset").onclick = () => {
  imported = null;
  clock = ticks[0]?.t || 0;
  el("import").value = "";
  render();
};
el("import").onchange = async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  try {
    if (file.size > 3e7) throw Error();
    const raw = (await file.text()).trim(),
      a = raw.startsWith("[")
        ? JSON.parse(raw)
        : raw.split(/\r?\n/).map((line) => JSON.parse(line));
    if (
      !a.length ||
      a.some(
        (x) =>
          !Number.isSafeInteger(x.t) ||
          x.t < 1e12 ||
          x.t > 4e12 ||
          !Number.isFinite(x.p) ||
          x.p <= 0 ||
          !Number.isFinite(x.q) ||
          x.q <= 0,
      )
    )
      throw Error();
    imported = a.sort((x, y) => x.t - y.t);
    clock = imported[0].t;
    playing = false;
    el("play").textContent = "Play";
    draw();
    render();
  } catch {
    alert("Choose a SOL Pulse tick JSON or JSONL file under 30 MB.");
  }
};
