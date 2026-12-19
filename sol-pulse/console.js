"use strict";
const $ = (id) => document.getElementById(id),
  host = (() => {
    try {
      return window.parent.solPulseHost;
    } catch {
      return null;
    }
  })(),
  now = () => Date.now() / 1000,
  fmt = (x, n = 2) => (Number.isFinite(x) ? x.toFixed(n) : "—"),
  pc = (x) => (Number.isFinite(x) ? fmt(x * 100, 1) + "%" : "—"),
  esc = (x) =>
    String(x ?? "—").replace(/[<>&"']/g, (c) => "&#" + c.charCodeAt(0) + ";"),
  utc = (t) =>
    Number.isFinite(t) && Math.abs(t) < 8e12
      ? new Date(t * 1000).toISOString().slice(5, 23).replace("T", " ")
      : "—",
  side = (x) => (x === 1 ? "Long" : "Short"),
  sec = (t) => (Number.isFinite(t) ? fmt(Math.max(0, t), 0) + "s" : "—"),
  price = (p) => (Number.isFinite(p) ? "$" + fmt(p, 4) : "—"),
  card = (title, html) =>
    "<article><h2>" + title + "</h2>" + html + "</article>",
  grid = (...v) => '<div class="grid">' + v.join("") + "</div>",
  p = (x) => "<p>" + x + "</p>",
  big = (x, cls = "") => '<b class="' + cls + '">' + x + "</b>",
  meter = (n, m) =>
    '<progress max="' +
    m +
    '" value="' +
    Math.max(0, Number(n) || 0) +
    '"></progress>',
  stat = (t, v, l = "") =>
    "<article><h3>" +
    t +
    "</h3>" +
    big(v) +
    "<small>" +
    l +
    "</small></article>",
  tab = (n) => '<button class="tab" data-tab="' + n + '">' + n + " →</button>",
  table = (h, rows) =>
    "<table><thead><tr>" +
    h
      .split("|")
      .map((v) => "<th>" + v + "</th>")
      .join("") +
    "</tr></thead><tbody>" +
    rows
      .map(
        (r) => "<tr>" + r.map((c) => "<td>" + c + "</td>").join("") + "</tr>",
      )
      .join("") +
    "</tbody></table>" +
    (rows.length ? "" : p("No observations yet.")),
  groups = {
    STATION: ["Overview", "Research 6.5", "Reverse Test", "Intelligence Lab", "Data Quality", "1000× Live", "Strategy Lab", "Paper Trading", "Positions"],
    MARKET: [
      "Market Terminal",
      "Forecast",
      "Liquidity",
      "Patterns",
      "Intelligence",
    ],
    VALIDATION: [
      "Models",
      "Simulator",
      "Accuracy",
      "Learning",
      "Research",
      "Failures",
      "Replay",
    ],
    OPERATIONS: ["Workstation", "Settings"],
  };
let page = location.hash === "#system" ? "Settings" : "Overview",
  r = {},
  f = {},
  seen = 0,
  err = "",
  checking = true,
  v3 = false,
  connected = false,
  live = false,
  waitId = "",
  answerKind = "",
  sentAt = 0,
  zoom = 50,
  panels = [1, 5, 60, 300, 900, 3600],
  candles = false,
  frozen = null,
  inspectAt = null,
  archive = [],
  snapshots = [],
  play = false,
  at = 0,
  renderKey = "",
  chosen = "Aggressive",
  lastSummary = 0,
  latency = null,
  streamError = "",
  historyBars = {}, chartRequest = 0, nextRelayDelay = 1000;
const panelCache = new WeakMap(), layerCache = new Map();
// Public market display only. Never feed browser prices back to the workstation.
const motion=matchMedia("(prefers-reduced-motion: reduce)");
let wire=null, retryAt=0, backoff=1500, wireSeen=0, lastTradeId=-1;
let direct=[], relayTape=[], tapeRevision=0, lastStationTick=0, lastStamp=0;
const clockOrigin=Date.now()/1000-performance.now()/1000;
function screenTime(){return clockOrigin+performance.now()/1000;}
function stopTape(){
  const old=wire;wire=null;
  if(old){old.onclose=old.onmessage=old.onopen=old.onerror=null;old.close();}
}
function resetTape(){
  stopTape();direct=[];relayTape=[];lastTradeId=-1;lastStationTick=0;lastStamp=0;tapeRevision++;
}
function receiveStation(frame){
  if(!Array.isArray(frame.ticks))return;
  for(const pair of frame.ticks){
    const [t,p]=pair;
    if(t<=lastStationTick||!Number.isFinite(t)||!Number.isFinite(p)||p<=0)continue;
    relayTape.push([t,p]);
  }
  if(relayTape.length)lastStationTick=relayTape.at(-1)[0];
  relayTape=relayTape.slice(-2400);
  lastStamp=screenTime();tapeRevision++;
}
function manageTape(){
  const need=v3&&connected&&!document.hidden&&!$("chart").hidden;
  if(!need){stopTape();return;}
  const ms=performance.now();
  if(wire && ms-wireSeen>12000){stopTape();retryAt=ms+backoff;}
  if(wire||ms<retryAt)return;
  const retry=()=>{retryAt=performance.now()+backoff;backoff=Math.min(30000,backoff*2);};
  let sock;
  try{sock=new WebSocket("wss://ws.kraken.com/v2");}catch{retry();return;}
  wire=sock;wireSeen=ms;
  sock.onopen=()=>{if(sock===wire)sock.send(JSON.stringify({method:"subscribe",params:{channel:"trade",symbol:["SOL/USD"],snapshot:true}}));};
  sock.onerror=()=>{if(sock===wire){stopTape();retry();}};
  sock.onclose=()=>{if(sock===wire){wire=null;retry();}};
  sock.onmessage=e=>{
    if(sock!==wire)return;
    let msg;try{msg=JSON.parse(e.data);}catch{return;}
    wireSeen=performance.now();
    if(msg.success===false){stopTape();retry();return;}
    if(msg.channel!=="trade"||!Array.isArray(msg.data))return;
    const tnow=screenTime();
    let changed=false;
    for(const tick of msg.data.slice().sort((a,b)=>a.trade_id-b.trade_id)){
      const t=Date.parse(tick.timestamp)/1000,p=tick.price,id=tick.trade_id;
      if(tick.symbol!=="SOL/USD"||!Number.isFinite(t)||t>tnow+2||tnow-t>300||
         !Number.isFinite(p)||p<=0||!Number.isSafeInteger(id)||id<=lastTradeId||t<(direct.at(-1)?.[0]||0))continue;
      lastTradeId=id;direct.push([t,p]);changed=true;
    }
    if(changed){direct=direct.slice(-2400);backoff=1500;tapeRevision++;draw();}
  };
}
function displayFeed(){
  const t=screenTime(),last=direct.at(-1);
  if(wire&&last&&t-last[0]<6)return {tape:direct,name:"Kraken live",time:Math.max(t,last[0])};
  const stationTime=(f.at||0)+(t-lastStamp);
  return {tape:relayTape,name:"Station relay",time:stationTime};
}
// Retain real trade times for the short line charts. Never manufacture empty bars.
function displaySeries(rows,h,tape) {
  if(!tape.length||!h)return rows;
  const first=Math.floor(tape[0][0]*1000/Math.round(h*1000))*Math.round(h*1000)/1000;
  const merged=rows.filter(b=>b[0]<first-.0001);
  const prev=rows.find(b=>Math.abs(b[0]-first)<.0001);
  if(prev)merged.push(prev.slice(0,5));
  for(const [t,p] of tape){
    const k=Math.floor(t*1000/Math.round(h*1000))*Math.round(h*1000)/1000;
    const last=merged.at(-1);
    if(!last||last[0]<k-.0001)merged.push([k,p,p,p,p,t]);
    else if(Math.abs(last[0]-k)<.0001){
      last[2]=Math.max(p,last[2]);last[3]=Math.min(p,last[3]);last[4]=p;last[5]=t;
    }
  }
  return merged.slice(-160);
}
function liveLabel(feed){
  const el=$("tape-status");if(!el)return;
  const last=feed.tape.at(-1),age=last?Math.max(0,feed.time-last[0]):Infinity;
  setText(el,frozen?"Paused":!connected||age>=6?"Waiting for trades":feed.name+" · "+price(last[1]));
  el.style.color=(!frozen&&connected&&age<6)?"var(--mint)":"var(--mut)";
}
window.addEventListener("pagehide",stopTape);
motion.addEventListener?.("change",()=>{tapeRevision++;draw();});

function validBar(b) { return Array.isArray(b) && b.length >= 5 && b.slice(0,5).every(Number.isFinite); }
function ingestBars(charts = {}, bars = {}) {
  for (const h of new Set([...Object.keys(charts), ...Object.keys(bars)])) {
    const map = new Map((historyBars[h] || []).map(b => [b[0],b]));
    for (const b of charts[h] || []) if (validBar(b)) map.set(b[0],b);
    if (validBar(bars[h])) map.set(bars[h][0],bars[h]);
    historyBars[h] = [...map.values()].sort((a,b)=>a[0]-b[0]).slice(-160);
  }
}
function acceptFrame(frame) {
  if (!frame || !(frame.at > (f.at || 0))) return false;
  receiveStation(frame); f = frame; ingestBars({}, f.bars || {}); draw(); return true;
}
function setText(el,value) { if (el.textContent !== value) el.textContent=value; }
const nav = document.querySelector("nav");
nav.innerHTML = Object.entries(groups)
  .map(
    ([h, items]) =>
      "<small>" +
      h +
      "</small>" +
      items
        .map((x) => '<button data-tab="' + x + '">' + x + "</button>")
        .join(""),
  )
  .join("");
function go(n) {
  page = n;
  play = false;
  $("play").textContent = "Play";
  renderKey = "";
  render();
  nav
    .querySelector(".active")
    ?.scrollIntoView({ block: "nearest", inline: "nearest" });
  window.scrollTo(0, 0);
}
document.addEventListener("click", (e) => {
  const n = e.target.closest("[data-tab]")?.dataset.tab;
  if (n) go(n);
  let a = e.target.closest("[data-account]")?.dataset.account;
  if (a) {
    chosen = a;
    go("Positions");
  }
});
$("home").onclick = () => (host ? host.close() : location.assign("../"));
$("state").onclick = () => go("Settings");
const hash = async (s) =>
  Array.from(
    new Uint8Array(
      await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)),
    ),
    (x) => x.toString(16).padStart(2, "0"),
  ).join("");
$("pair").onsubmit = async (e) => {
  e.preventDefault();
  let code = $("secret").value.trim();
  $("secret").value = "";
  if (!/^[0-9a-f]{64}$/.test(code))
    return ($("paired").textContent =
      "Use all 64 characters from pairing.txt.");
  try {
    let k = await hash("read:" + code);
    await host.connectStation(await hash(code), await hash(k), k);
    $("paired").textContent = "Pairing confirmed. Waiting for a fresh report.";
    await refresh();
  } catch (e) {
    $("paired").textContent = e.message;
  }
};
function spark(points, col = "#58dfbe", lo, hi) {
  const a = points.filter(Number.isFinite);
  if (a.length < 2) return p("Collecting a time series…");
  const max = hi ?? Math.max(...a),
    min = lo ?? Math.min(...a),
    coords = a.map((y, i) => [
      (i * 600) / (a.length - 1),
      5 + 70 * (1 - (y - min) / (max - min || 1)),
    ]);
  return (
    '<svg class="spark" viewBox="0 0 600 82" preserveAspectRatio="none"><path d="M0 82 L' +
    coords.join(" L") +
    ' L600 82Z" fill="' +
    col +
    '18"/><polyline points="' +
    coords.join(" ") +
    '" fill="none" stroke="' +
    col +
    '" stroke-width="2" vector-effect="non-scaling-stroke"/>' +
    coords
      .map(
        ([x, y], i) =>
          '<circle cx="' +
          x +
          '" cy="' +
          y +
          '" r="4" fill="transparent"><title>' +
          fmt(a[i]) +
          "</title></circle>",
      )
      .join("") +
    "</svg>" +
    p("Low " + fmt(Math.min(...a)) + " · High " + fmt(Math.max(...a)))
  );
}
const total = () => (r.results || []).reduce((s, x) => s + Number(x[2]), 0);
function gate(d) {
  const a = f.forecasts?.[d] || {},
    n = r.independent?.[d === 1 ? 0 : 1] ?? 0;
  if (!v3) return "Requires station V3";
  if (!connected) return "Last report";
  if (r.independent?.[d === 1 ? 0 : 1] == null) return "Awaiting station count";
  if (n < 600) return "Collecting independent trials";
  if (a.n == null) return "Awaiting market assessment";
  if ((a.n || 0) < 100) return "Collecting similar market states";
  if ((a.checks || 0) < 50) return "Recording forward checks";
  if (!(a.brier < a.reference)) return "Baseline still competitive";
  if (!(a.low > 0.5)) return "Confidence bound too low";
  return a.eligible ? "Passed paper gate" : "Insufficient probability";
}
function readiness() {
  return grid(
    ...[1, -1].map((d) => {
      const a = f.forecasts?.[d] || {},
        n = r.independent?.[d === 1 ? 0 : 1] ?? 0;
      const eta = r.etas?.[d === 1 ? 0 : 1];
      return card(
        side(d) + " · " + gate(d),
        big(n + " / 600") +
          (n < 600
            ? p(
                eta
                  ? "Estimated " +
                      fmt(eta[0] / 3600, 1) +
                      "–" +
                      fmt(eta[1] / 3600, 1) +
                      " hours at recent rates"
                  : "ETA available after 30 trials",
              )
            : "") +
          "<small>Non-overlapping outcomes for model evaluation</small>" +
          meter(n, 600) +
          p(
            "V3 outcomes across all conditions · " +
              esc(r.evidence?.[d === 1 ? 0 : 1]),
          ) +
          p("V3 matching trials · " + (a.n ?? "—") + " / 100") +
          meter(a.n, 100) +
          p("Forward checks · " + (a.checks ?? "—") + " / 50") +
          meter(a.checks, 50) +
          p(
            "Brier " +
              fmt(a.brier, 4) +
              " · Baseline " +
              fmt(a.reference, 4) +
              " · Lower bound " +
              pc(a.low),
          ),
      );
    }),
  );
}
function status() {
  return card(
    "Data connections",
    table(
      "Feed|Station status",
      Object.entries(r.feeds || {}).map(([k, v]) => [esc(k), esc(v)]),
    ) +
      p(
        "Last summary " +
          utc(seen) +
          " UTC · " +
          esc(r.gaps) +
          " feed gaps · " +
          esc(r.invalid) +
          " invalid research trials",
      ),
  );
}
let sessionBase, topMarkup;
function sessionProgress() {
  if (!sessionBase || !connected) return "";
  const counts = [total(), ...(r.independent || [])];
  if (counts.length !== 3 || counts.some((v, i) => v < sessionBase[i]))
    return "";
  const diff = counts.map((x, i) => x - sessionBase[i]);
  return (
    "<small>Since opening HQ · +" +
    diff[0] +
    " resolved simulations · +" +
    diff[1] +
    " independent long · +" +
    diff[2] +
    " independent short</small>"
  );
}
function progressRow(label, n, target) {
  return (
    '<div class="stepline"><span>' +
    label +
    "</span><strong>" +
    esc(n) +
    " / " +
    target +
    "</strong></div>" +
    meter(n, target)
  );
}
function qualification(d, i) {
  const a = f.forecasts?.[d],
    n = r.independent?.[i],
    eta = r.etas?.[i];
  const remaining =
    n == null
      ? "Awaiting count"
      : n < 600
        ? 600 -
          n +
          " more to evaluate models" +
          (eta && connected
            ? " · roughly " +
              fmt(eta[0] / 3600, 1) +
              "–" +
              fmt(eta[1] / 3600, 1) +
              " h"
            : "")
        : "Model sample target reached";
  return card(
    side(d) + " · " + gate(d),
    progressRow("Independent outcomes", n, 600) +
      "<small>" +
      remaining +
      "</small>" +
      progressRow("Current matches", a?.n, 100) +
      progressRow("Forward checks", a?.checks, 50) +
      p("V3 outcomes across all conditions · " + esc(r.evidence?.[i])) +
      tab(i ? "1000× Live" : "Learning"),
  );
}
function explanation() {
  return (
    '<div class="pathnote">The six delay simulations overlap. Only independent outcomes count toward 600 per side. ' +
    "V3 separately matches the current market regime and momentum, so matches can fall to zero when conditions change. " +
    "After 100 matches, new forecasts can be scored. A paper signal also needs 50 scored checks, better accuracy than the baseline, an estimate and lower confidence bound above 50% and only one qualifying side.</div>"
  );
}
function stages() {
  const prices = r.trend || [],
    start = prices[0],
    end = prices.at(-1);
  const pace =
    start && end && end[0] > start[0] && end[4] >= start[4]
      ? "+" + (end[4] - start[4]) + " SOL prints in " + sec(end[0] - start[0])
      : "Awaiting trend";
  const trained = Object.keys(r.training || {}).length;
  const names = ["Aggressive", "Balanced", "Conservative"].filter(
    (k) => r.portfolios?.[k],
  );
  const locked = names.filter((k) => f.positions?.[k]).length;
  const rows = [
    [
      "A · Infrastructure",
      connected
        ? r.feeds?.Kraken === "Connected"
          ? "Kraken connected"
          : "Check Kraken"
        : "Last report",
      pace,
      "Workstation",
    ],
    [
      "B · Intelligence",
      (r.models || []).length + " studies listed",
      r.state || "Awaiting regime",
      "Models",
    ],
    [
      "C · Learning",
      trained ? trained + " of 2 sides evaluated" : "Collecting",
      r.throttle ? "Heavy jobs deferred" : r.studyStage,
      "Learning",
    ],
    [
      "D · HQ",
      live ? "Live price" : connected ? "Waiting for price" : "Stale",
      "Station " + r.version + " · HQ 6.5.2",
      "Settings",
    ],
    [
      "E · Paper trading",
      names.length + " of 3 accounts",
      locked +
        " open · " +
        names.reduce(
          (sum, k) => sum + r.portfolios[k].wins + r.portfolios[k].losses,
          0,
        ) +
        " scored",
      "Paper Trading",
    ],
  ];
  return (
    '<div class="pathway">' +
    rows
      .map(
        ([title, state, detail, page]) =>
          '<button data-tab="' +
          page +
          '"><span>' +
          title +
          "</span>" +
          esc(state) +
          "<small>" +
          esc(detail) +
          "</small></button>",
      )
      .join("") +
    "</div>"
  );
}
function accountSummary() {
  return card(
    "V3 paper accounts · original rules",
    table(
      "Account|Entry threshold|Balance|Position|Wins / scored|Win rate",
      ["Aggressive", "Balanced", "Conservative"].map((name) => {
        const x = r.portfolios?.[name],
          pos = f.positions?.[name];
        if (!x) return [name, "—", "—", "Awaiting report", "—", "—"];
        const scored = x.wins + x.losses;
        return [
          name,
          pc(x.threshold),
          "$" + fmt(x.balance),
          !f.positions
            ? "—"
            : pos
              ? side(pos.side) + (pos.fill ? " · Locked" : " · Pending")
              : "None",
          esc(x.wins) + " / " + esc(scored),
          scored ? pc(x.wins / scored) : "Unscored",
        ];
      }),
    ) +
      p(
        "The frozen comparison tracks a fixed rule separately. Open positions settle automatically.",
      ) +
      tab("Paper Trading") +
      tab("Positions"),
  );
}

function overview() {
  if (v3)
    return (
      quality56() + labPanel() + accountSummary() +
      grid(
        status(),
        card(
          "Recent SOL prints · since launch " + esc(r.received),
          spark((r.trend || []).map((x) => x[4])) +
            p("Cumulative trade count · " + fmt(r.disk, 1) + " GiB free") +
            tab("Workstation"),
        ),
      )
    );
  return (
    grid(
      card(
        "Current work",
        big(esc(r.state), "violet") +
          p(esc(r.studyStage || r.decision)) +
          p(
            "Current station version " +
              esc(r.version) +
              " · " +
              fmt(r.disk, 1) +
              " GiB available",
          ) +
          tab("Learning") +
          tab("Research"),
      ),
      card(
        "Market activity · recent SOL trades",
        spark((f.ticks || []).map((x) => x[1])) + tab("Market Terminal"),
      ),
    ) +
    readiness() +
    grid(
      status(),
      card(
        "Recording pace · cumulative SOL prints",
        spark(
          (r.trend || []).map((x) => x[4]),
          "#baa7ff",
        ) +
          p("Since launch · " + esc(r.received) + " observations") +
          tab("Workstation"),
      ),
    )
  );
}
function lab65(full=false){
  return typeof research65==="undefined"?card("Research 6.5",p("Refresh HQ to load this panel.")):research65.panel(full);
}
function bridgePanel(){
  const title="5.7 · Shadow comparison";
  try{
    if(typeof shadow57==="undefined"||!host?.shadow57)return card(title,p("Comparison unavailable. Refresh HQ to retry. V3 controls paper accounts."));
    const a=r.learn55||{},c=r.lab5?.coverage,j=r.journal56;
    if(connected&&!document.hidden)shadow57.refresh(host.shadow57,a.signal,1797713047);
    const {data,failed}=shadow57.state;
    if(!data||failed)return card(title,p(failed?"Comparison offline · V3 unchanged":"Waiting for paired snapshots · V3 controls paper accounts"));
    const {latest,sides}=data;
    const age=now()-latest;
    const clear=latest>=1797713047&&live&&connected&&age>=-2&&age<12&&latest===a.signal&&c?.verified&&!c.current&&j&&!j.waiting&&!j.fault&&!j.outstanding;
    const label=i=>i?"Short":"Long";
    const pick=(a.board||[]).find(b=>b[5]);
    const timing=pick?(pick[0]%2?"Long":"Short")+" +"+[0,1,2,3,5,10][Math.floor((pick[0]-1)/2)]+"s · "+(pick[6]?"qualified for review":"below gate"):"No timing selected";
    const row=(s,i)=>{
      const [, , ,v3,eligible,v5,n,safe,cut,accepted]=s.last;
      const pass=clear&&sides[1-i].last[4]===false&&s.mix&&eligible===true&&accepted===true&&safe>=.8&&Number.isFinite(cut)&&s.mix.p>=cut;
      return [label(i),pc(v3),n>=50?pc(v5):"Collecting",pc(safe),pc(s.mix?.p),pc(s.mix?.w),!clear?"Snapshot":!s.mix?"Withheld":pass?"Shadow only":"Wait"];
    };
    const score=(s,i)=>[label(i),s.n,...s.losses.map(x=>s.n?fmt(x/s.n,4):"—"),s.wins+" / "+s.entries,s.entries?pc(s.wins/s.entries):"—"];
    const leader=s=>s.same<50?s.same+" / 50 paired":["V3","V5","Blend"][s.reg.indexOf(Math.min(...s.reg))]+" · "+s.same+" paired";
    return card(title,
      p("V3 controls paper accounts · Automatic promotion off")+
      p((clear?"Fresh comparison":"Last snapshot · signals withheld")+" · "+utc(latest)+" UTC · "+esc(sides[0].last[2]))+
      table("At +0s|V3|V5|V5 survival 5s|Blend|V3 weight|Review",sides.map(row))+
      p("V5 timing at snapshot · "+(a.signal===latest?timing:"Awaiting update")+". Delayed entries stay separate.")+
      p("The blend needs both estimates and 50 V5 outcomes. V3 starts at 25% weight. After 50 checks its recorded error versus baseline sets a 15–65% weight. Shadow entries require both gates and the V5 cutoff.")+
      table("Side|Paired|V3 error|V5 error|Blend error|Shadow wins / entries|Win rate",sides.map(score))+
      p("Current regime · Long "+leader(sides[0])+" · Short "+leader(sides[1]))+
      p("Lower Brier error is better. Up to 512 recent snapshots since 5.7 launch, non-overlapping per side. Gaps and expiries excluded. Kraken simulation only. No Jupiter orders."));
  }catch{return card(title,p("Comparison unavailable · V3 unchanged"))}
}
function signals() {
  return (
    grid(
      ...[1, -1].map((d) => {
        const a = f.forecasts?.[d] || {};
        return card(
          "V3 · "+side(d) +
            (a.eligible && (r.independent?.[d === 1 ? 0 : 1] || 0) >= 600
              ? " · paper estimate"
              : " · research estimate"),
          big(
            live && now() - f.signalAt < 12 && a.prob != null
              ? pc(a.prob)
              : "Withheld",
            d === 1 ? "up" : "down",
          ) +
            p(
              (a.n ?? "—") +
                " current matches · " +
                (a.checks ?? "—") +
                " forward checks",
            ) +
            p(
              "All V3 conditions · " +
                esc(r.evidence?.[d === 1 ? 0 : 1]) +
                " outcomes",
            ) +
            p(gate(d)),
        );
      }),
      card(
        "V3 station decision",
        big(
          live && now() - f.signalAt < 12 ? esc(f.signal) : "WAIT",
          "violet",
        ) +
          p("Regime · " + esc(f.regime)) +
          p("Last evaluation " + utc(f.signalAt) + " UTC") +
          p(
            "Only one side can qualify. Each account then applies its entry threshold.",
          ),
      ),
    ) +
    p(
      "Estimates use settled Kraken paper trials. Both sides can lose. A direction requires passing all validation gates and no competing eligible side.",
    )
  );
}
function positions() {
  const rows = Object.entries(f.positions || {}).map(([n, x]) => [
    '<button class="tab" data-account="' + esc(n) + '">' + esc(n) + "</button>",
    side(x.side),
    x.fill ? "Locked" : "Awaiting fill",
    price(x.fill),
    price(x.tp),
    price(x.sl),
    pc(x.prob),
    sec(now() - x.t),
    x.fill ? meter(((f.price - x.sl) / (x.tp - x.sl)) * 100, 100) : "—",
  ]);
  return card(
    "Open positions · no discretionary exits",
    table(
      "Account|Side|Status|Fill|Target|Bust|At entry|Elapsed|Bust → target",
      rows,
    ) +
      p(
        "First crossing on a subsequent station print resolves a filled position. Missing paths and 24h expiries are unscored. Select a position to show its boundaries on the chart.",
      ),
  );
}
function log() {
  return card(
    "Latest paper records · UTC",
    table(
      "Locked|Account|Side|Estimate|Entry|Exit|Elapsed|Result|Net $|Model|Failure pattern",
      (r.closed || []).map((x) => [
        utc(x.t),
        esc(x.account),
        side(x.side),
        pc(x.prob),
        price(x.fill),
        price(x.exit),
        sec(x.end - x.t),
        esc(x.state),
        fmt(x.net),
        esc(x.model),
        esc(x.failure),
      ]),
    ),
  );
}
function quality56(full=false){
  const c=r.lab5?.coverage||{},j=r.journal56,ok=c.verified&&j;
  const stale=now()-seen>95;
  const state=stale?"Report stale":!ok?"Awaiting Windows 5.6":j.fault?"Check journal":j.waiting?"Repairing sequence":j.outstanding?"Catching up":c.current?"Check continuity":"In sync";
  const s=card("Data quality · 5.6",
    big(esc(state),ok&&!stale&&!j.waiting&&!j.fault&&!c.current?"up":"violet")+
    p((+c.incidents||0)+" gap incidents · "+(+c.affected||0)+" paths unscored · "+(+c.bridges||0)+" delayed reports bridged since deployment")+
    (ok?p("Backup "+esc(j.backup)+" · "+(+j.restored||0)+" historical trades recovered · "+(+j.outstanding||0)+" IDs pending upload"):"")+
    (full?"":tab("Data Quality")));
  if(!full)return s;
  const latest=c.when ? esc(utc(c.when))+" UTC · "+esc(c.reason):"None recorded since 5.6";
  return s+grid(
    card("Workstation journal",table("Measurement|Latest",[
      ["Primary feed",esc(r.feeds?.Kraken)],["Backup stream",esc(j?.backup||"Awaiting patch")],
      ["Latest trade ID on PC",esc(j?.head||"—")],["Last accepted ID",esc(c.cursor||"—")],
      ["Latest accepted trade",c.watermark?esc(utc(c.watermark))+" UTC":"—"],
      ["Backup arrived first",esc(j?.backupFirst??"—")],["Sequence interruptions",esc(j?.interruptions??"—")],
      ["Sequences restored",esc(j?.rejoined??"—")],["Missing IDs left unresolved",esc(j?.unresolved??"—")],
      ["Journal error",esc(j?.fault||"—")]])),
    card("Local paper research",table("Shared path|Count",["open","win","loss","gap","expired","timeout"].map(k=>[k,ok?Number(j.local?.[k]||0):"—"]))+
      p("The workstation runs the 50 rules locally. Matching entries share a path. These counts stay separate from HQ validation.")))+
    card("Coverage history",p("Latest affected report · "+latest)+p("Legacy audit at rollout · 109 paths affected by four events. Legacy misses remain unscored.")+
    p("The journal processes trades in exchange ID order. If an ID is missing, new research entries wait for recovery. A confirmed break keeps affected paths out of the win rate. The original accounts and V4 simulator use their existing feeds.")+
    tab("Strategy Lab")+tab("Intelligence Lab"));
}

function intelligence55(full=false) {
  const a=r.learn55, local=r.replay55||{};
  if(!a?.block) return card("Intelligence Lab · 5.5", p(esc(a?.status||"Waiting for new observations")));
  const b=a.block, rows=a.board||[], pool=a.pool||[], waits=[0,1,2,3,5,10];
  const pick=rows.find(z=>z[5]), trial=pick||rows[0];
  const pending=now()-seen>95, ready=local.version==="5.5";
  const mode=pending?"Report stale":!trial?"Waiting for a fresh comparison":!pick?"Tracking previous selection":
    pick[6]?"Qualified for paper review":pick[1]<50?"Collecting baseline":pick[3]<.8?"Survival check failed":"Below entry threshold";
  const label=c=> (c%2?"Long":"Short")+" +"+waits[Math.floor((c-1)/2)]+"s";
  const gain=x=>Number.isFinite(x)?fmt(x,5):"—";
  const heading='<article class="lab55"><small>5.6 &nbsp; / &nbsp; PAPER RESEARCH ONLY</small><h2>'+esc(mode)+'</h2>'+
    p((trial&&pick?label(pick[0])+" · ":"")+esc(a.status)+" · Cycle "+(+a.cycle)+" · "+(+a.scored)+" non-overlapping outcomes")+
    '<div class="stats">'+stat("Entry threshold",pc(a.gate),"Adaptive · 55–75%")+
    stat("Qualified outcomes",(+b.n)+" / 100","Current review block")+
    stat("Candidate rules",String(pool.length),"AQRE and failure studies")+
    stat("Local replay",ready?(local.running?"Running":"5.5"): "Awaiting patch",esc(local.stage||"Live evaluation works independently"))+'</div>'+
    meter(+b.n,100)+p("Kraken price proxy · Jupiter execution unverified. Overlapping paths share outcomes.")+
    (full?tab("Strategy Lab"):tab("Intelligence Lab"))+'</article>';
  if(!full)return heading;
  const causes=Object.entries(a.causes||{}).sort((a,b)=>b[1]-a[1]);
  const report=card("Live predictions · "+(a.signal?utc(a.signal)+" UTC":"waiting"),
    table("Direction + wait|History|Win estimate|Survive 5s|Resolve ≤30s|Review",rows.map(([code,n,q,speed,fast,selected,ok,cut])=>
      [label(code),+n,n?pc(q):"—",n?pc(speed):"—",n?pc(fast):"—",!selected?"Comparison":ok?"Qualified":n<50?"Need 50":speed<.8?"Survival":"Below "+pc(cut)]))+
    p("Each path learns from its own completed outcomes. Historical support of 50, at least 80% estimated survival and the adaptive win threshold are required. Estimates are experimental."));
  const results=grid(card("Non-overlapping review",table("Outcome|Count",causes.map(([k,n])=>[esc(k),+n]))+
    p("One selected path at a time, including signals below the entry threshold. Gaps and expiries are unscored.")),
    card("Calibration",table("Forecast|Observed wins|Scored",(a.bins||[]).map(([,n,pred,obs])=>[pc(pred),pc(obs),+n]))+
    p("The threshold rises when recent predictions are overconfident.")));
  const stages=card("Policy review · "+esc(a.status),
    p((+b.w)+" wins / "+(+b.n)+" scored · Lower confidence bound "+(b.n?pc(b.lower):"—")+" · Brier improvement "+gain(b.gain))+
    table("Cycle|Stage|Wins / scored|Lower bound|Brier improvement",(a.recent||[]).map(z=>[+z.generation,esc(z.stage),(+z.details.w)+" / "+(+z.details.n),pc(z.details.lower),gain(z.details.gain)]))+
    p("Two consecutive 100-entry blocks must each beat the baseline Brier score and have a 95% Wilson lower bound above 50%. A failed block resets discovery. Paper champion is a research label only."));
  const names=["Momentum","Reversion","Acceleration","Expansion","Compression","Depth","Flow","Walls","Withdrawal","Absorption","Breakout","Failed break","Reversal","Similar paths","Coinbase","BTC","ETH","Liquidations","Regime","Session","Range position","Momentum change","Flow divergence"];
  const feed=card("AQRE 6.2 bridge · source "+esc(a.aq||"pending"),
    p("Last AQRE report "+(a.seen?esc(utc(Date.parse(a.seen)/1000))+" UTC":"pending")+
      " · Only feature combinations are imported. Rules learn against the current simulator.")+
    table("Source|Direction|Features|Checks|Brier improvement|State",pool.map(([d,keys,n,delta,status,origin])=>
      [esc(origin||"AQRE"),side(d),keys.map(k=>names[k]||"Forecast").join(" + "),+n,gain(delta),esc(status)]))+
    p("Each match needs 12 earlier outcomes. After 100 scored checks, rules with no improvement retire. Those improving by more than 0.002 contribute to zero-wait predictions. Stale or missing features abstain."));
  const replay=card("Workstation · historical replay",
    p(ready?esc(local.stage)+" · "+(+local.files||0)+" files · "+(+local.ticks||0)+" ticks · "+(+local.rounds||0)+" rounds":"Install the consolidated 5.5 Windows patch to enable local replay and expanded candidate import.")+
    (local.win?table("Model|Brier score|Baseline|Improvement",["win","survival","fast"].map((key,i)=>[["Win","Five-second survival","Resolution within 30s"][i],gain(local[key][0]),gain(local[key][1]),gain(local[key][1]-local[key][0])]))+
    p((+local.train)+" training paths · "+(+local.holdout)+" later paths · "+(+local.selected[0])+" wins across "+(+local.selected[1])+" non-overlapping complete replay selections. Replay is separate from live validation."):""));
  return heading+results+report+stages+feed+replay;
}

function labPanel(full = false) {
  const x = r.lab5;
  if (!x?.scores || x.scores.length !== 63)
    return card("Strategy Lab · V5",p(esc(x?.status || "Waiting for a workstation report")));
  const open = x.open || {}, sc = x.scores, base = sc[0];
  const n = s => s[0]+s[1], rate = s => n(s) ? pc(s[0]/n(s)) : "—";
  const seconds = v => Number.isFinite(v) ? fmt(v,2)+"s" : "—";
  const unscored = s => s[2]+s[3]+s[4];
  const locked = Object.keys(open).filter(k => +k>0);
  const delay = [0,1,2,3,5,10];
  const labels = [
    ["Momentum",["5s","15s","30s","60s","5m"]],
    ["Mean reversion",["0","1","2","3","4"].map(t=>t+" bp")],
    ["Book imbalance"],["Absorption proxy"],["Coinbase basis"],
    ["Cross-market",["BTC","ETH","Combined","Agreement","SOL confirms"]],
    ["Expansion"],["Breakout"],["Entry timing"],["Forecast + flow"]
  ];
  const label = i => {
    const j=(i-1)%5, g=Math.floor((i-1)/5), [title, rules]=labels[g];
    return title+" · "+(rules?.[j] ?? [null,null,10*(j+1)+"%",15*(j+1)+"%",(j+1)/2+" bp",null,"≥ "+(j+1),j+" bp","+"+delay[j+1]+"s",(j+1)+" pp"][g]);
  };
  const state = i => open[i] ? side(open[i][0])+(open[i][1]==null?" pending":" locked") :
    i>=21 && i<=25 && !x.coinbase ? "No fresh quote" : "Waiting";
  const summary = card("V5 · Parallel paper research",
    big(now()-seen>95?"Stale report":esc(x.status),"violet") +
    p(locked.length+" / 50 strategies pending or locked · "+sc.slice(1,51).filter(n).length+" with scored outcomes")+
    p("V4.1 baseline · "+state(0)+" · "+base[0]+" wins · "+base[1]+" losses · "+rate(base)+" · "+unscored(base)+" unscored")+
    p((x.coverage?.verified?"Trade journal":x.extended?"Extended ticks":"Standard ticks")+" · "+x.ticks+" new prints"+(x.gap?" · Continuity unavailable":"")+" · Kraken proxy only")+
    (full?"":tab("Strategy Lab")));
  if(!full) return summary;
  const rules = card("V4.1 · Double or Nothing approximation",
    p("The baseline follows the recent move, using book pressure on a tie. Each strategy can lock one position. New comparisons start at most once a minute on fresh data.")+
    p("First observed price after the extra wait + 2s. Orders expire after 20s from simulated submission. Bust at −7 bp from fill. Target about +15.1 bp, eligible after 5s. A gap, expiry or 24h timeout receives no win/loss credit.")+
    p("Baseline · "+seconds(base[6])+" mean fill delay · "+seconds(base[7])+" mean scored duration · "+base[5]+" early target touches · "+base[2]+" gaps · "+base[3]+" expired · "+base[4]+" timed out")+
    p("Oracle execution and payouts remain unverified. Strategies share price paths. The same outcome can appear in multiple rows. No-trade returns zero units."));
  const ids=Array.from({length:50},(_,j)=>j+1);
  const rows = ids.map(i=>{
    const s=sc[i];
    return [i,label(i),state(i),s[0]+" / "+s[1],rate(s),s[2]+" / "+s[3]+" / "+s[4],n(s)?fmt((s[0]-s[1])/n(s),3):"—",s[8],s[9],seconds(s[7])];
  });
  const ranked=ids.filter(i=>n(sc[i])>=50).sort((i,j)=>sc[j][0]/n(sc[j])-sc[i][0]/n(sc[i])||n(sc[j])-n(sc[i])).slice(0,5);
  return summary+rules+card("Research leaders · 50 scored minimum",
    (ranked.length?table("Rule|Scored|Win rate|Unscored",ranked.map(i=>[label(i),n(sc[i]),rate(sc[i]),unscored(sc[i])])):p("No rule has 50 scored trades yet."))+
    p("Exploratory ranking only. No automatic promotion to the three original accounts."))+
    card("Long vs short · latest comparison "+(x.round?utc(x.round)+" UTC":""),
    table("Wait|Side|Fill|Total delay|Early touch|Outcome|Exit|All W / L|Win rate|Unscored",(x.latest||[]).map(([c,d,w,px,lag,early,result,exit])=>{
      const s=sc[50+c];return [w+"s",side(d),price(px),seconds(lag),early?"Yes":"—",esc(result||(px?"Locked":"Pending")),price(exit),s[0]+" / "+s[1],rate(s),unscored(s)];
    })) + p("Extra wait is added before submission. Total delay includes that wait and time to the observed fill. Opposite directions and waits overlap."))+
    card("50 strategies · fixed rule order",
    p("W / L counts scored trades. G / E / T counts gaps, expired orders and timeouts. EV and maximum drawdown use ±1 unit per scored trade before external costs. PP means percentage points.")+
    table("#|Rule|Position|W / L|Rate|G / E / T|EV|Max drawdown|Worst streak|Mean hold",rows));
}

function selectivePanel(full) {
  const x = r.selective;
  if (!x) return "";
  const a = x.recent?.[0], e = a?.evidence;
  const tier = row => row.qualified ? "Qualified" : row.filtered ? "Aligned" : "Research";
  const direction = row => row.side === 1 ? "Long" : "Short";
  const clock = t => new Date(t * 1000).toISOString().slice(11,19);
  let html = big(now()-seen>95 ? "Report stale" : esc(x.status),"violet");
  if (a && !a.result) html += p([tier(a),direction(a),esc(a.regime),a.price == null ? "Awaiting tick" : price(a.price),clock(a.decision)+" UTC"].join(" · "));
  html += table("Sample|Wins|Losses|Gaps|Win rate",["Research","Aligned","Qualified"].map(label=>{
    const [w,l,g] = x.stats?.[label] || [0,0,0];
    return [label,+w,+l,+g,w+l ? pc(w/(w+l)) : "—"];
  })) + p("Paper only · Workstation ticks, 2s delay, +15.32 / −9.8 bp. Gaps are unscored. Nested samples overlap. Jupiter settlement is unverified.");
  if (!full) return card("Selective entry · Research",html+tab("Paper Trading"));
  if (e) {
    const modelOK = e.eligible && e.checks>=50 && e.prob>=.55 && e.brier!=null && e.reference!=null && e.brier<e.reference;
    html += table("Last decision|Evidence at signal|Gate",[
      ["Momentum + book", esc(e.move)+" bp · "+pc(e.pressure)+" imbalance",a.filtered?"Aligned":"Research only"],
      ["Same direction + regime",(+e.wins)+" wins / "+(+e.matches)+" aligned",e.matches>=50 && e.wins/e.matches>=.55?"Passed":"Need 50 scored and 55% wins"],
      [esc(e.model||"Model"),pc(e.prob)+" · "+(+e.checks||0)+" checks",modelOK?"Passed":"Waiting for model approval"]
    ]);
  }
  return card("Legacy V4 · original simulation",html +
    p("Research follows recent momentum. Aligned requires a 1–12 bp move with at least 10% supporting book imbalance in Range, Trend or Fast markets. Qualified also requires historical support and an eligible V3 forecast at 55% or higher with 50 checks and better Brier score than baseline.") +
    table("Signal UTC|Sample|Side|Fill|Exit|Result",(x.recent||[]).map(z=>[clock(z.decision),tier(z),direction(z),price(z.price),price(z.exit_price),esc(z.result || (z.price==null?"Pending":"Locked"))])) +
    p("One research position at a time. These observations do not affect the account balances below."));
}

function accounts() {
  return (labPanel() + selectivePanel(true) +
    grid(
      ...Object.entries(r.portfolios || {}).map(([n, x]) =>
        card(
          esc(n) + " · " + pc(x.threshold) + " gate",
          big(
            "$" + fmt(x.balance),
            x.balance > 1000 ? "up" : x.balance < 1000 ? "down" : "",
          ) +
            p("Equity · $1,000 start · $10 fixed stake") +
            spark(x.equity) +
            p(
              x.wins +
                " wins · " +
                x.losses +
                " busts · " +
                x.unscored +
                " unscored · Best win streak " +
                esc(x.best),
            ) +
            p("Rolling win rate") +
            spark(x.rolling, "#b9a5ff", 0, 1) +
            table("Return|Drawdown|Loss streak|Wins", [
              [
                pc(x.balance / 1000 - 1),
                "$" + fmt(x.drawdown),
                esc(x.streak),
                pc(x.wins / (x.wins + x.losses)),
              ],
            ]) +
            p(
              "Daily net USD · " +
                (x.daily || [])
                  .map((y) => esc(y[0]) + " " + fmt(y[1]))
                  .join(" / "),
            ),
        ),
      ),
    ) +
    card(
      "Frozen verification cohort",
      p(
        r.frozen
          ? "The first eligible side, market state, estimated probability and rules are locked until " +
              utc(r.frozen.until) +
              " UTC."
          : "Waiting for the first qualifying 65% decision. Its cohort rule stays fixed for 30 days. No retraining affects the locked cohort.",
      ),
    ) +
    positions() +
    card(
      "Account breakdown · combined paper accounts",
      table(
        "Segment|Cases|Wins|Win rate|Net $",
        Object.entries(r.segments || {})
          .sort()
          .map(([k, v]) => [esc(k), v[0], v[1], pc(v[1] / v[0]), fmt(v[2])]),
      ),
    ) +
    log()
  );
}
function liquidity() {
  return (
    grid(
      ...[0, 1].map((i) => {
        let a = f.book?.[i] || [],
          m = Math.max(1, ...a.map((x) => x[1]));
        return card(
          (i ? "Asks" : "Bids") + " · " + utc(f.bookAt),
          table(
            "Price|SOL|Size",
            a.map((x) => [price(x[0]), fmt(x[1], 3), meter(x[1], m)]),
          ),
        );
      }),
    ) +
    p(
      "Last observed top ten levels. The feed is indicative and checksum verification is unavailable.",
    )
  );
}
function intelligence() {
  return (
    grid(
      card(
        "Reference markets",
        table(
          "Source|Price|Age at report",
          Object.entries(r.refs || {})
            .filter(([k]) => k !== "Liquidations")
            .map(([k, v]) => [esc(k), price(v[0]), sec(v[1])]),
        ),
      ),
      card(
        "SOL price movement",
        table(
          "Window|Basis points",
          ["5s", "15s", "30s", "1m", "5m", "15m", "1h"].map((label, i) => [
            label,
            fmt(r.signals?.windows?.[i]),
          ]),
        ),
      ),
    ) + status()
  );
}
function models() {
  const info = (d, i) => {
    const a = r.grades?.[d]?.detail?.[i];
    return a ? [esc(a[0]), pc(a[1]), fmt(a[2], 4)] : ["—", "—", "—"];
  };
  return (
    card(
      "Conditional studies and ensemble",
      table(
        "Input|Bucket|Long N|Rate|Edge|Short N|Rate|Edge",
        (r.models || []).map((n, i) =>
          i === 23
            ? [
                esc(n),
                "Combined",
                ...[1, -1].flatMap((d) => {
                  let a = r.grades?.[d];
                  return [
                    esc(a?.n),
                    pc(a?.prob),
                    a?.brier != null ? fmt(a.reference - a.brier, 4) : "—",
                  ];
                }),
              ]
            : [esc(n), esc(r.context?.x?.[i]), ...info(1, i), ...info(-1, i)],
        ),
      ) +
        p(
          "Edge is the reduction in forward Brier error against the side baseline. Higher is better. Missing inputs have no vote. Studies are correlated.",
        ),
    ) + learning()
  );
}
function learning() {
  return card(
    "Walk-forward model selection",
    table(
      "Direction|Independent|Candidate|Holdout|Base error|Selected",
      [1, -1].map((d, i) => {
        const a = r.training?.[d];
        return [
          side(d),
          esc(r.independent?.[i]),
          esc(a?.challenger),
          fmt(a?.heldout, 4),
          fmt(a?.baseline, 4),
          esc(a?.selected || "Collecting"),
        ];
      }),
    ) +
      p(
        "Logistic regression, LightGBM and XGBoost compete on 100 validation observations, followed by 200 later outcomes. Lower Brier error is better. Model evaluation starts at 600 independent cases per direction.",
      ) +
      p(esc(r.decision)),
  );
}
function study() {
  return (
    card(
      "Legacy V3 · six extra waits",
      table(
        "Delay|Side|Resolved|Wins|Win rate|Mean time",
        (r.results || []).map(([w, d, n, k, s]) => [
          sec(w),
          side(d),
          esc(n),
          esc(k),
          pc(k / n),
          sec(s),
        ]),
      ) +
        p(
          "Overlapping timing variants do not count as independent validation.",
        ),
    ) +
    card(
      "Retrospective delay sweep",
      table(
        "Extra wait|Side|Wins|Busts|Unscored|Rate",
        (r.delays?.out || []).map(([w, d, k, l, u]) => [
          fmt(w, 2) + "s",
          side(d),
          esc(k),
          esc(l),
          esc(u),
          pc(k / (k + l)),
        ]),
      ) +
        p(
          "Uses stored prints with a ten-minute observation limit. Unresolved paths are excluded. Research only.",
        ),
    )
  );
}
function accuracy() {
  return (
    card(
      "V3 forward calibration",
      table(
        "Estimated|Cases|Wins|Observed",
        (r.bins || []).map(([i, n, w]) => [
          i * 10 + "–" + (i + 1) * 10 + "%",
          esc(n),
          esc(w),
          pc(w / n),
        ]),
      ) +
        p(
          "Each estimate was recorded before its outcome. Includes shadow forecasts that never triggered a paper account.",
        ),
    ) + readiness()
  );
}
function failures() {
  return (
    card(
      "Recent adverse paths · shadow trials",
      table(
        "Time|Side|State|Prediction|Best bp|Worst bp|Duration",
        (r.misses || []).map(([t, d, k, q, b, w, u]) => [
          utc(t),
          side(d),
          esc(k),
          pc(q),
          fmt(b),
          fmt(w),
          sec(u),
        ]),
      ),
    ) +
    card(
      "Bust frequency by market state",
      table(
        "Regime and momentum sign|Bust count",
        (r.failures || []).map((x) => x.map(esc)),
      ) +
        p(
          "Counts include research trials. They describe conditions at entry and do not establish why a trade failed.",
        ),
    ) +
    log()
  );
}
function research() {
  return (
    card(
      "Entry rules · historical comparison",
      table(
        "Rule|Direction|Wins|Busts|Missed or unresolved|Rate",
        (r.delays?.methods || []).map(([method, d, k, l, u]) => [
          esc(method),
          side(d),
          esc(k),
          esc(l),
          esc(u),
          pc(k / (k + l)),
        ]),
      ) +
        p(
          "Historical experiments only. Last run " +
            utc(r.delays?.at) +
            " UTC · " +
            esc(r.delays?.rows) +
            " prints · " +
            fmt(r.delays?.seconds) +
            "s",
        ),
    ) +
    learning() +
    card(
      "Historical coverage · closed candles",
      table(
        "Period|Bars|From UTC|Through UTC",
        Object.entries(r.archive || {}).map(([k, v]) => [
          esc(k) + "m",
          esc(v[0]),
          utc(v[1]),
          utc(v[2]),
        ]),
      ) +
        p(
          "Backfill is limited to data returned by Kraken. Raw trades come from locally recorded Parquet files. Historical results are excluded from forward counts.",
        ),
    ) +
    study()
  );
}
function hardware() {
  const s = r.system || {},
    trend = r.trend || [];
  return (
    grid(
      ...[
        ["CPU %", s.cpu, 1],
        ["RAM %", s.ram, 2],
        ["Process memory · MiB", s.rss, 3],
        ["SOL prints", r.received, 4],
      ].map(([n, v, i]) =>
        card(n, big(fmt(v, 1)) + spark(trend.map((x) => x[i]))),
      ),
    ) +
    grid(
      card(
        "Workload",
        table("Metric|Measured", [
          ["Logical cores", esc(s.cores?.length)],
          ["GPU utilization", pc(s.gpu == null ? NaN : s.gpu / 100)],
          ["GPU temperature °C", fmt(s.temp, 0)],
          ["Disk KiB/s", fmt(s.ioRate, 1)],
          ["Network KiB/s", fmt(s.netRate, 1)],
          ["Research files MiB", fmt(r.storage, 1)],
          ["Process uptime", sec(s.up)],
          ["Heavy jobs", r.throttle ? "Deferred under load" : "Available"],
          ["HQ round trip", latency == null ? "—" : fmt(latency, 0) + " ms"],
        ]),
      ),
      status(),
    ) +
    card(
      "Logical processors",
      grid(
        ...(s.cores || []).map(
          (x, i) =>
            "<div>CPU " +
            i +
            " · " +
            fmt(x, 0) +
            "%" +
            meter(x, 100) +
            "</div>",
        ),
      ),
    )
  );
}
function paths(pattern = false) {
  let a = r.paths || {};
  if (!a.past)
    return card(
      "Price paths",
      p("Waiting for 60 recorded SOL trades and a new station report."),
    );
  const lines = pattern
    ? (a.near || []).map((x) => x[2])
    : [0, 1, 2].map((k) => a.past.concat(a.cone.map((row) => row[k])));
  lines.push(a.past);
  const min = Math.min(...lines.flat()),
    max = Math.max(...lines.flat()),
    n = Math.max(...lines.map((x) => x.length));
  const svg =
    '<svg viewBox="0 0 600 180">' +
    lines
      .map(
        (l, i) =>
          '<polyline points="' +
          l
            .map((v, j) =>
              [
                (j * 600) / (n - 1),
                170 - (160 * (v - min)) / (max - min || 1),
              ].join(","),
            )
            .join(" ") +
          '" stroke="' +
          (i === lines.length - 1
            ? "#54ebbf"
            : ["#ef8f9e", "#b9a5ff", "#7dbbff", "#ffbd72", "#c1e89f"][i]) +
          '" stroke-width="' +
          (i === lines.length - 1 ? 3 : 1.5) +
          '" fill="none"/>',
      )
      .join("") +
    "</svg>";
  return card(
    pattern ? "Closest recorded paths" : "2,000 resampled paths",
    svg +
      p(
        pattern
          ? "Mint shows the most recent 20 trades. Historical matches are shifted to the same ending price and extended ten trades."
          : "Mint shows observed trades. The next 30 trades show 10th, median and 90th percentile price paths. These are uncalibrated scenarios, not time-based forecasts.",
      ) +
      (pattern
        ? table(
            "UTC|Distance $|Following 10 trades $",
            a.near.map(([t, d, v]) => [
              utc(t),
              fmt(d, 5),
              fmt(v[29] - v[19], 5),
            ]),
          )
        : table(
            "Ahead|10th|Median|90th",
            [1, 5, 10, 15, 30].map((i) => [
              i + " prints",
              ...a.cone[i - 1].map(price),
            ]),
          )),
  );
}
const periods = {
  ".1": "100 ms",
  ".25": "250 ms",
  ".5": "500 ms",
  1: "1s",
  3: "3s",
  5: "5s",
  10: "10s",
  15: "15s",
  30: "30s",
  60: "1m",
  300: "5m",
  900: "15m",
  3600: "1h",
  14400: "4h",
  86400: "1d",
};
function setupCharts() {
  const n = +$("layout").value,
    box = $("panels");
  box.className = n === 1 ? "single" : "";
  box.style.setProperty("--cols", n === 6 ? 3 : Math.min(n, 2));
  box.innerHTML = panels
    .slice(0, n)
    .map(
      (h, i) =>
        '<div><select aria-label="Interval ' +
        (i + 1) +
        '">' +
        Object.keys(periods)
          .sort((a, b) => a - b)
          .map(
            (k) =>
              '<option value="' +
              k +
              '" ' +
              (+k === h ? "selected" : "") +
              ">" +
              periods[k] +
              "</option>",
          )
          .join("") +
        "</select><output></output><div class=plot-stage><canvas></canvas><span class=chart-crosshair hidden></span></div><small class=legend></small></div>",
    )
    .join("");
  [...box.children].forEach((el, i) => {
    el.querySelector("select").onchange = (e) => {
      panels[i] = +e.target.value;
      c.viewport = null; panelCache.delete(el);
      draw();
    };
    const c = el.querySelector("canvas");
    c.onpointermove = (e) => {
      inspectAt = c.getTime?.(e.offsetX) ?? null;
      inspectCharts();
    };
    c.onpointerleave = () => {
      inspectAt = null;
      inspectCharts();
    };
  });
  draw();
}
const options = ["ema", "projection", "band", "prior"];
for (const key of options) {
  const input = $(key);
  try {
    input.checked =
      (localStorage.getItem("pulse.overlay." + key) ??
        String(input.checked)) === "true";
  } catch {}
  input.onchange = () => {
    try {
      localStorage.setItem("pulse.overlay." + key, String(input.checked));
    } catch {}
    draw();
  };
}
const comparisons = new Map();
function overlays(rows, h, enabled) {
  const prices = rows.map((v) => v[4]),
    p = prices.at(-1);
  let e = prices[0];
  const ema = prices.map((v) => (e += ((v - e) * 2) / 13));
  const result = { ema: $("ema").checked ? ema : [], prior: [], message: "" };
  if (!rows.length) return result;
  const t = rows.at(-1)[0];
  let state = comparisons.get(h);
  if (!state) {
    state = { history: [] };
    comparisons.set(h, state);
  }
  // Only grade a forecast recorded before the following bar, once its close is in a station summary.
  if (!frozen && live && state.pending && t > state.pending.t) {
    state.history.push(state.pending);
    state.history = state.history.slice(-56);
    state.pending = null;
  }
  if ($("prior").checked) {
    for (const record of state.history) {
      const i = rows.findIndex((v) => v[0] === record.t);
      if (i >= 0 && i + 2 < rows.length && rows[i + 1][0] > record.issued)
        result.prior.push([rows[i + 1][0], record.target, rows[i + 1][4]]);
    }
  }
  if (!$("projection").checked && !$("band").checked) return result;
  if (!enabled || rows.length < 13) {
    result.message = enabled
      ? "Projection needs 13 bars"
      : "Projection withheld · stale report";
    return result;
  }
  const w = prices.slice(-31);
  let mean = w[0],
    v = 0;
  for (let i = 1; i < w.length; i++) {
    mean += ((w[i] - mean) * 2) / 13;
    v += (w[i] - w[i - 1]) ** 2;
  }
  const sd = Math.sqrt(v / (w.length - 1)),
    target = p + Math.tanh((p - mean) / (sd || 1)) * 0.45 * sd;
  if (!frozen && live && !state.pending && f.at < t + h && f.at >= t)
    state.pending = { t, target, issued: f.at };
  const cone = [[p, p, p]];
  for (let k = 1; k <= 8; k++) {
    const moves = prices
      .slice(k)
      .map((x, j) => x - prices[j])
      .sort((a, b) => a - b);
    cone.push(
      [0.1, 0.5, 0.9].map((q) => p + moves[Math.floor((moves.length - 1) * q)]),
    );
  }
  result.cone = cone;
  result.target = target;
  return result;
}

// A chart interval is a bucket width, not the browser relay's delivery cadence.
// On one-second and faster views, connect actual observed closes through ordinary relay
// delays; retain a break at the station's existing six-second stale threshold.
// Standard intervals retain their existing missing-bucket rule.
function priceGap(h, delta) {
  return h > 0 && delta >= (h <= 1 ? 6 : h * 1.5);
}

function plot(c, a, h, marks, ohlc = true, layer = null, cursor = null) {
  const w = c.clientWidth,
    H = c.clientHeight,
    d = devicePixelRatio;
  if (!w) return;
  if (c.width !== Math.round(w*d) || c.height !== Math.round(H*d)) {
    c.width = Math.round(w*d); c.height = Math.round(H*d);
  }
  const z = c.getContext("2d");
  z.setTransform(d,0,0,d,0,0); z.clearRect(0,0,w,H);
  z.lineJoin = "round"; z.lineCap = "round";
  z.font = "11px monospace";
  z.fillStyle = "#aebdd3";
  if (!a.length) {
    z.fillText("No station samples in view", 8, 40);
    c.getTime = c.inspect = c.viewport = null; c.animating=false;
    return;
  }
  let hi = Math.max(...a.map((x) => x[2]), ...marks.map((x) => x[0])),
    lo = Math.min(...a.map((x) => x[3]), ...marks.map((x) => x[0]));
  const extra = layer
    ? [
        ...layer.ema.slice(-a.length),
        ...layer.prior.filter((x) => x[0] >= a[0][0]).map((x) => x[1]),
      ]
    : [];
  if (layer?.cone)
    for (const row of layer.cone) {
      if ($("band").checked) extra.push(row[0], row[2]);
      if ($("projection").checked) extra.push(row[1], layer.target);
    }
  hi = Math.max(hi, ...extra);
  lo = Math.min(lo, ...extra);
  const reserve = !!layer && ($("projection").checked || $("band").checked);
  const width = Math.max(20,w-72-(reserve?Math.max(40,(w-72)*.23):0));
  const pad = Math.max((hi-lo)*.12,.0001), desiredHi=hi+pad, desiredLo=lo-pad;
  const latest=a.at(-1)[0],timed=!!layer&&h>0,stamp=performance.now();
  const rolling=timed&&h<=5&&!frozen&&!motion.matches&&connected&&Number.isFinite(cursor);
  const ts=i=>timed&&!candles&&h<=5?(a[i][5]??a[i][0]):a[i][0];
  const tail=ts(a.length-1),endPrice=a.at(-1)[4];
  const span=timed?Math.max(h,h*(zoom-1)):Math.max(h||.001,latest-a[0][0]);
  let anchor=tail,animating=false,tip=endPrice;
  if(timed){
    const key=[h,zoom,w,H,reserve,!!frozen,candles,motion.matches].join("|");
    let view=c.viewport;
    if(!view||view.key!==key||tail<view.tail||tail-view.tail>Math.max(6,h*2))
      view=c.viewport={key,hi:desiredHi,lo:desiredLo,tail,stamp,tip:endPrice,anchor:tail,shrink:stamp};
    const dt=Math.min(80,Math.max(0,stamp-view.stamp));
    view.stamp=stamp;view.tail=tail;
    const smooth=timed&&!frozen&&!motion.matches?1-Math.exp(-dt/55):1;
    if(timed && !frozen && !motion.matches && !candles && Math.abs(endPrice-view.tip)>.00001){
      tip=view.tip+(endPrice-view.tip)*smooth;animating=true;
    }
    view.tip=tip;
    // The clock advances independently of the relay. Freeze at stale data.
    const desired=rolling?Math.max(tail,Math.min(cursor,tail+Math.min(6,span*.65))):tail;
    if(frozen && h<=5&&Number.isFinite(cursor))anchor=Math.max(tail,Math.min(cursor,tail+Math.min(6,span*.65)));
    if(rolling){
      const lag=desired-view.anchor;
      anchor=lag>Math.max(6,span*.6)||lag<-.5?desired:
        Math.min(desired,view.anchor+dt/1000+Math.max(0,lag-dt/1000)*(1-Math.exp(-dt/125)));
      animating ||= desired<tail+Math.min(6,span*.65)||desired-anchor>.001;
    }
    anchor=Math.max(tail,anchor);view.anchor=anchor;
    if(hi>view.hi||lo<view.lo){
      view.hi=Math.max(hi,view.hi);view.lo=Math.min(lo,view.lo);view.shrink=stamp;
    }
    if(frozen||motion.matches){view.hi=desiredHi;view.lo=desiredLo;}
    else {
      const contract=stamp-view.shrink>10000;
      const k=1-Math.exp(-dt/(contract?550:130));
      if(desiredHi>view.hi||contract)view.hi+=(desiredHi-view.hi)*k;
      if(desiredLo<view.lo||contract)view.lo+=(desiredLo-view.lo)*k;
    }
    hi=Math.max(view.hi,tip+.00001);lo=Math.min(view.lo,tip-.00001);
  } else {hi=desiredHi;lo=desiredLo;}
  const unit=width/(h?span/h+1:Math.max(a.length,2)),
    X=(i)=>7+width-unit*.5+((ts(i)-anchor)/span)*(width-unit),
    Y=(p)=>14+((hi-p)/(hi-lo))*(H-44);
  c.animating=animating;
  function line(x, y, x2, y2, col, dash = []) {
    z.strokeStyle = col;
    z.setLineDash(dash);
    z.beginPath();
    z.moveTo(x, y);
    z.lineTo(x2, y2);
    z.stroke();
  }
  for (let j = 0; j <= 4; j++) {
    let v = lo + (j * (hi - lo)) / 4;
    line(7, Y(v), w - 62, Y(v), "#243143");
    z.fillStyle="#aebdd3"; z.fillText(fmt(v, 4), w - 59, Y(v) + 3);
  }
  for (const [p, col] of marks) line(6, Y(p), w - 63, Y(p), col, [5, 4]);
  if (!(candles && ohlc)) {
    z.beginPath();z.setLineDash([]);z.strokeStyle="#58deb9";z.lineWidth=1.5;
    a.forEach(([t,o,high,low,close],i)=>{
      if(i===a.length-1)close=tip;
      if(!i||priceGap(h,h<=1?ts(i)-ts(i-1):t-a[i-1][0]))z.moveTo(X(i),Y(close));
      else z.lineTo(X(i),Y(close));
    });z.stroke();z.lineWidth=1;
  }
  a.forEach(([t, o, high, low, close], i) => {
    const col = close >= o ? "#57dfb6" : "#ff8c9f",
      x = X(i);
    if (candles && ohlc) {
      line(x, Y(low), x, Y(high), col);
      z.fillStyle = col;
      z.fillRect(
        x - unit * 0.33,
        Math.min(Y(o), Y(close)),
        Math.max(1, unit * 0.66),
        Math.max(1, Math.abs(Y(o) - Y(close))),
      );
    } else {
      if(i===a.length-1)close=tip;
      if(!i||i===a.length-1||priceGap(h,h<=1?ts(i)-ts(i-1):t-a[i-1][0])){
        z.fillStyle="#58deb9";z.beginPath();z.arc(x,Y(close),1.8,0,2*Math.PI);z.fill();
      }
    }
    if ((i === 0 && x>=0) || (i === a.length - 1 && i && width > 160)) {
      z.fillStyle = "#9cacc1";
      z.fillText(
        utc(t).slice(h >= 3600 ? 0 : 6, h >= 3600 ? 11 : 14),
        i ? Math.max(6, width - 76) : 6,
        H - 8,
      );
    }
  });
  if (layer) {
    if(!candles && (rolling||frozen) && anchor>tail && cursor-tail<6)line(X(a.length-1),Y(tip),7+width-unit*.5,Y(tip),"#58deb988",[2,4]);
    const start = a.length - layer.ema.length;
    if (layer.ema.length)
      for (let i = 1; i < a.length; i++) {
        line(
          X(i - 1),
          Y(layer.ema[i - 1 - start]),
          X(i),
          Y(layer.ema[i - start]),
          "#edbe6a",
          a[i][0] - a[i - 1][0] > h * 1.5 ? [2, 3] : [],
        );
      }
    for (const [t, value] of layer.prior) {
      const i = a.findIndex((b) => b[0] === t);
      if (i < 0) continue;
      z.fillStyle = "#81cfff";
      z.fillRect(X(i) - 2, Y(value) - 2, 4, 4);
    }
    if (layer.cone) {
      const edge = timed ? 7+width-unit*.5 : X(a.length - 1),
        right = w - 66,
        F = (j) => edge + ((right - edge) * j) / 8;
      line(edge, 5, edge, H - 24, "#706093", [3, 4]);
      z.fillStyle = "#c7b6ff";
      z.fillText("+8 bars", right - 46, H - 8);
      if ($("band").checked) {
        z.beginPath();
        layer.cone.forEach((row, i) => z.lineTo(F(i), Y(row[2])));
        for (let i = 8; i >= 0; i--) z.lineTo(F(i), Y(layer.cone[i][0]));
        z.closePath();
        z.fillStyle = "#ad87ff40";
        z.fill();
      }
      if ($("projection").checked) {
        z.lineWidth = 1.7;
        z.setLineDash([4, 3]);
        z.strokeStyle = "#c2a5ff";
        z.beginPath();
        layer.cone.forEach((row, i) => z.lineTo(F(i), Y(row[1])));
        z.stroke();
        line(edge, Y(tip), F(1), Y(layer.target), "#e1cdff");
        z.fillStyle = "#e1cdff";
        z.fillRect(F(1) - 2.5, Y(layer.target) - 2.5, 5, 5);
        z.lineWidth = 1;
      }
    }
  }
  c.getTime = (x) =>
    a[
      a.reduce(
        (best, b, i) => (Math.abs(x - X(i)) < Math.abs(x - X(best)) ? i : best),
        0,
      )
    ][0];
  c.inspect = t => {
    const j=t==null?a.length-1:a.findIndex(v=>v[0]<=t&&v[0]+h>t);
    return j<0?null:{bar:a[j],x:X(j)};
  };
  return a.at(-1);
}
let refreshCanvas=true;
function draw(refresh=true) {
  if(refresh!==false)refreshCanvas=true;
  if(chartRequest||$("chart").hidden||document.hidden)return;
  chartRequest=requestAnimationFrame(drawNow);
}
function inspectCharts() {
  for(const el of $("panels").children){
    const c=el.querySelector("canvas"),cross=el.querySelector(".chart-crosshair");
    const point=c.inspect?.(inspectAt),v=point?.bar;
    cross.hidden=inspectAt==null||!point;
    if(!cross.hidden)cross.style.left=point.x+"px";
    setText(el.querySelector("output"),v?utc(v[0])+" · "+price(v[4])+
      (inspectAt!=null?" O "+fmt(v[1],4)+" H "+fmt(v[2],4)+" L "+fmt(v[3],4):""):"No matching bar");
  }
}
function drawNow() {
  chartRequest=0;
  if($("chart").hidden||document.hidden)return;
  let animate=false;
  const feed=frozen?.feed||displayFeed();liveLabel(feed);
  const fast=!refreshCanvas&&!frozen;refreshCanvas=false;
  const charts = frozen?.charts || historyBars,
    pos = (frozen?.pos || f.positions || {})[chosen],
    marks = pos?.fill
      ? [
          [pos.fill, "white"],
          [pos.tp, "#58deb9"],
          [pos.sl, "#ff8c9f"],
        ]
      : [];
  [...$("panels").children].forEach((el, i) => {
    const canvas=el.querySelector("canvas");
    if(fast&&canvas.plan&&canvas.plan.feed===feed.name){
      if(canvas.animating){
        const plan=canvas.plan;
        plot(canvas,plan.rows,plan.h,plan.marks,true,plan.layer,feed.time);
        animate ||= canvas.animating;
      }
      return;
    }
    const h = panels[i],
      a = (charts[h] || []).slice(),
      bar = (frozen ? frozen.bars : f.bars)?.[h];
    if (bar) {
      if (!a.length || bar[0] > a.at(-1)[0]) a.push(bar);
      else if (bar[0] === a.at(-1)[0]) a[a.length - 1] = bar;
    }
    const enabled=frozen?frozen.enabled:connected&&now()-f.last<95;
    const overlayKey=[JSON.stringify(a),enabled,live,!!frozen,...options.map(k=>$(k).checked)].join("|");
    let cachedLayer=layerCache.get(h);
    if(cachedLayer?.key!==overlayKey){
      cachedLayer={key:overlayKey,value:overlays(a,h,enabled)};
      layerCache.set(h,cachedLayer);
    }
    const c=el.querySelector("canvas");
    const seriesKey=[overlayKey,frozen?"paused":tapeRevision,feed.name].join("|");
    if(c.seriesKey!==seriesKey){
      const rows=displaySeries(a,h,feed.tape);
      let e=rows[0]?.[4];
      const ema=$("ema").checked?rows.map(v=>e+=(v[4]-e)*2/13):[];
      c.series={rows,layer:{...cachedLayer.value,ema}}; c.seriesKey=seriesKey;
    }
    const {rows,layer}=c.series;
    const key=[seriesKey,connected,JSON.stringify(marks),zoom,candles,c.clientWidth,c.clientHeight,devicePixelRatio].join("|");
    if(panelCache.get(el)!==key||c.animating){
      c.plan={rows:rows.slice(-zoom),h,marks,layer,feed:feed.name};plot(c,c.plan.rows,h,marks,true,layer,feed.time);panelCache.set(el,key);
    }
    animate ||= !!c.animating;
    const notes = [];
    if (layer.ema.length) notes.push("EMA " + price(layer.ema.at(-1)));
    if (layer.cone && $("projection").checked)
      notes.push("Next " + price(layer.target));
    if (layer.message) notes.push(layer.message);
    if (frozen) notes.push("Paused");
    else if (layer.cone && !live)
      notes.push("Last print · " + sec(now() - f.last) + " ago");
    if ($("prior").checked) {
      const last = layer.prior.at(-1);
      const scored = layer.prior
        .map(([t, y, x]) => {
          const base = a[a.findIndex((b) => b[0] === t) - 1]?.[4];
          return Math.sign(y - base) * Math.sign(x - base);
        })
        .filter(Boolean);
      notes.push(
        last
          ? "Last estimate " +
              price(last[1]) +
              " vs " +
              price(last[2]) +
              " · " +
              scored.length +
              " scored · " +
              (scored.length
                ? pc(scored.filter((x) => x > 0).length / scored.length)
                : "—") +
              " hit"
          : "Waiting for completed bars",
      );
    }
    setText(el.querySelector(".legend"),notes.join(" · "));
  });
  inspectCharts();
  if(animate)draw(false);
}
$("layout").onchange = setupCharts;
$("style").onclick = () => {
  candles = !candles;
  $("style").textContent = candles ? "Line" : "Candles";
  draw();
};
$("pause").onclick = () => {
  frozen = frozen
    ? null
    : {
        charts: {...historyBars},feed:(feed=>({...feed,tape:feed.tape.slice()}))(displayFeed()),
        pos: f.positions || {},
        bars: f.bars,
        enabled: connected && now() - f.last < 95,
      };
  $("pause").textContent = frozen ? "Resume" : "Pause view";
  draw();
};
$("more").onclick = () => {
  zoom = Math.max(10, zoom - 10);
  draw();
};
$("less").onclick = () => {
  zoom = Math.min(55, zoom + 10);
  draw();
};
window.onresize = draw;
let lastHighMarkup = "";
function render() {
  if (!host) {
    $("offline").hidden = false;
    $("connection").hidden = true;
    $("state").textContent = "Sign in through HQ";
    return;
  }
  const age = now() - seen;
  connected = !!seen && age >= -10 && age < 95 && !err;
  live =
    connected &&
    v3 &&
    f.live &&
    now() - f.last < 6 &&
    now() - f.at < 6 &&
    now() - f.at >= -2;
  $("title").textContent = page;
  $("fresh").textContent = seen
    ? "Report " +
      sec(age) +
      " ago" +
      (v3 ? " · Frame " + sec(now() - f.at) + " ago" : "")
    : "";
  $("state").textContent = checking
    ? "Checking HQ"
    : err
      ? "Check failed"
      : !seen
        ? "Set up station"
        : !connected
          ? "Stale report"
          : v3
            ? live
              ? "● Streaming"
              : "Reporting · price stale"
            : "● V2 reporting";
  $("state").className = connected ? "up" : "down";
  const warn =
    err ||
    (!seen
      ? checking
        ? "Checking the signed-in account…"
        : "Open Settings to connect your Windows workstation."
      : !connected
        ? "Station stale. Last observations only. Paper signal suspended."
        : !v3
          ? "V2 is still recording. Install the V3 workstation package to activate charts and paper accounts. Counts below come from your PC."
          : !live
            ? "Waiting for fresh station trades. Signals are withheld. " +
              streamError
            : "");
  $("notice").className = warn ? "warn" : "";
  $("notice").textContent = warn;
  const highMarkup =
    stat(
      "Last SOL / USD",
      price(f.price ?? r.refs?.SOL?.[0]),
      v3 ? "Station print" : "V2 reference",
    ) +
    stat(
      "Open simulations",
      esc(f.active ?? r.active),
      "Overlapping research",
    ) +
    stat(
      "Resolved simulations",
      seen ? total().toLocaleString() : "—",
      "Six overlapping delays",
    ) +
    stat(
      "V3 paper decision",
      live && now() - f.signalAt < 12 ? esc(f.signal) : "WAIT",
      "No live orders",
    );
  if(highMarkup!==lastHighMarkup)$("high").innerHTML=lastHighMarkup=highMarkup;
  nav
    .querySelectorAll("button")
    .forEach((b) => b.classList.toggle("active", b.dataset.tab === page));
  $("connection").hidden = page !== "Settings";
  $("mark").hidden = !["Positions", "1000× Live"].includes(page) || !v3;
  $("chart").hidden =
    ![
      "Market Terminal",
      "Overview",
      "1000× Live",
      "Positions",
      "Forecast",
    ].includes(page) || !v3;
  $("playback").hidden = page !== "Replay" || !v3;
  $("send").disabled = !live || !!waitId || !!f.positions?.Manual;
  $("get").disabled = !connected || !!waitId;
  manageTape();
  const nextTop =
    page === "1000× Live"
      ? signals()+bridgePanel()+p("V3 uses legacy thresholds. V5 and 6.5 use different paper rules. ")+tab("Research 6.5")
      : page === "Positions"
        ? positions()
        : page === "Overview" && v3
          ? lab65() + intelligence55() + tab("1000× Live") + stages() +
            sessionProgress() +
            grid(qualification(1, 0), qualification(-1, 1)) +
            explanation()
          : page === "Overview"
            ? grid(
                card(
                  "Qualification · long",
                  p(gate(1) + " · " + (r.independent?.[0] ?? 0) + " / 600") +
                    meter(r.independent?.[0], 600) +
                    tab("Learning"),
                ),
                card(
                  "Qualification · short",
                  p(gate(-1) + " · " + (r.independent?.[1] ?? 0) + " / 600") +
                    meter(r.independent?.[1], 600) +
                    tab("Learning"),
                ),
              )
            : "";
  if (nextTop !== topMarkup) {
    const focused =
      $("top").contains(document.activeElement) &&
      document.activeElement.dataset.tab;
    $("top").innerHTML = topMarkup = nextTop;
    if (focused)
      [...$("top").querySelectorAll("button")]
        .find((x) => x.dataset.tab === focused)
        ?.focus({ preventScroll: true });
  }
  const key = [
    page,
    ["Research 6.5","Reverse Test"].includes(page)?Math.floor(now()/3):0,
    connected,
    page === "Overview"
      ? JSON.stringify(
          Object.entries(f.positions || {}).map(([k, v]) => [
            k,
            v.side,
            v.fill,
          ]),
        )
      : "",
    seen,
    live,
    ["Positions", "Liquidity", "Paper Trading", "1000× Live"].includes(page)
      ? f.at
      : "",
  ].join("|");
  if (renderKey !== key) {
    const body = $("body"),
      scroll = [...body.querySelectorAll("article")].map((x) => x.scrollLeft);
    body.innerHTML =
      !v3 &&
      ![
        "Overview",
        "Settings",
        "Research",
        "Simulator",
        "Intelligence",
        "Learning",
        "Workstation",
      ].includes(page)
        ? card("Awaiting V3", p("This view requires the Windows V3 engine."))
        : {
            Overview: overview,
            "Research 6.5": () => tab("Reverse Test")+lab65(true),
            "Reverse Test": () => typeof reverse652==="undefined"?p("Refresh HQ to load the comparison."):reverse652.panel(),
            "Market Terminal": () => intelligence(),
            "1000× Live": () => explanation() + positions() + readiness(),
            "Paper Trading": accounts,
            "Strategy Lab": () => labPanel(true),
            "Intelligence Lab": () => intelligence55(true),
            "Data Quality": () => quality56(true),
            Positions: log,
            Forecast: () => paths(),
            Patterns: () => paths(true),
            Liquidity: liquidity,
            Intelligence: intelligence,
            Models: models,
            Learning: () =>
              readiness() + (v3 ? explanation() : "") + learning() + accuracy(),
            Simulator: study,
            Accuracy: accuracy,
            Research: research,
            Failures: failures,
            Workstation: hardware,
            Replay: () => "",
            Settings: () =>
              status() +
              card(
                "Station rules",
                table(
                  "Setting|Value",
                  Object.entries(r.rules || {}).map((v) => v.map(esc)),
                ) +
                  p(
                    "Rules are configured on the PC. No remote order execution, cancellation or balance editing.",
                  ),
              ),
          }[page]();
    body
      .querySelectorAll("article")
      .forEach((x, i) => (x.scrollLeft = scroll[i] || 0));
    renderKey = key;
  }
  draw();
}
async function refresh() {
  try {
    let s = await host.account();
    if (!s) {
      if(typeof shadow57!=="undefined")shadow57.reset();
      if(typeof research65!=="undefined")research65.reset();
      if(typeof reverse652!=="undefined")reverse652.reset();
      r = {};
      f = {};
      seen = 0;
      sessionBase = null;
      comparisons.clear(); layerCache.clear(); historyBars={};resetTape();
      frozen = null;
      v3 = false;
    } else {
      const nr = s.summary || {};
      seen = Date.parse(s.seen) / 1000 || 0;
      r = nr;
      v3 = String(r.version).startsWith("3.");
      if (!v3) sessionBase = null;
      else if (
        !sessionBase &&
        Math.abs(now() - seen) < 95 &&
        r.independent?.length === 2 &&
        r.results?.length
      )
        sessionBase = [total(), ...r.independent];
      if(!v3){f=r.frame||{};historyBars={};}
      else {ingestBars(nr.charts||{},f.bars||{});acceptFrame(nr.frame);}
    }
    err = "";
  } catch {
    err = "Unable to check HQ. Last known report only.";
  }
  checking = false;
  render();
}
async function stream() {
  if (waitId && now() - sentAt > 65)
    reply({
      message:
        "No confirmation received. Check Positions before submitting again.",
    });
  const started=performance.now();
  if (v3 && (!document.hidden || waitId) && connected) {
    try {
      let start = performance.now(),
        s = await host.console("read", waitId ? { id: waitId } : {});
      latency = performance.now() - start;
      acceptFrame(s?.frame);
      if (waitId && s?.reply?.id === waitId) reply(s.reply);
      streamError = ""; nextRelayDelay=1000;
    } catch {
      streamError = "Relay unavailable.";nextRelayDelay=Math.min(8000,nextRelayDelay*2);
    }
  }
  setTimeout(stream,document.hidden&&!waitId?2000:Math.max(150,nextRelayDelay-(performance.now()-started)));
}
function reply(x) {
  $(answerKind === "mark" ? "ack" : "archiveMsg").textContent = x.message;
  if (answerKind === "replay" && x.trades) {
    archive = x.trades;
    snapshots = x.signals || [];
    play = false;
    at = archive[0]?.[0] || 0;
    $("seek").max = Math.max(0, archive.length - 1);
    showReplay();
  }
  waitId = "";
  render();
}
async function send(kind, args) {
  if (waitId) return;
  answerKind = kind;
  waitId = crypto.randomUUID();
  sentAt = now();
  $(kind === "mark" ? "ack" : "archiveMsg").textContent =
    "Awaiting station acknowledgement…";
  render();
  try {
    await host.console(kind, { id: waitId, ...args });
  } catch (e) {
    reply({ message: e.message + " · Check station status." });
  }
}
$("manual").onsubmit = (e) => {
  e.preventDefault();
  if (!live || f.positions?.Manual) return;
  const a = Object.fromEntries(
    ["side", "entry", "tp", "sl"].map((k) => [k, +$(k).value]),
  );
  if ((a.tp - a.entry) * a.side <= 0 || (a.entry - a.sl) * a.side <= 0)
    return ($("ack").textContent = "Check the target and bust direction.");
  if (confirm("Lock this simulated position until resolution?"))
    send("mark", a);
};
$("load").onsubmit = (e) => {
  e.preventDefault();
  send("replay", {
    start: new Date($("start").value).getTime() / 1000,
    seconds: +$("span").value,
  });
};
$("start").value = new Date(
  Date.now() - 600000 - new Date().getTimezoneOffset() * 60000,
)
  .toISOString()
  .slice(0, 16);
function showReplay() {
  if (!archive.length) {
    $("inspect").textContent = "No trades";
    plot($("record"), [], 0, []);
    return;
  }
  let j = Math.max(
    0,
    archive.findLastIndex((x) => x[0] <= at),
  );
  $("seek").value = j;
  const a = archive
    .slice(Math.max(0, j - 180), j + 1)
    .map(([t, p]) => [t, p, p, p, p]);
  plot($("record"), a, 0, [], false);
  const s = snapshots.findLast((x) => x[0] <= at);
  $("inspect").textContent =
    utc(archive[j][0]) +
    " · " +
    price(archive[j][1]) +
    (s
      ? " · Previous station decision " +
        s[1][1] +
        " · " +
        s[1][2] +
        " · " +
        utc(s[0])
      : " · No earlier decision in this window");
}
$("seek").oninput = () => {
  at = archive[+$("seek").value]?.[0] || 0;
  showReplay();
};
$("play").onclick = () => {
  if (!archive.length) return;
  if (at >= archive.at(-1)[0]) at = archive[0][0];
  play = !play;
  $("play").textContent = play ? "Pause" : "Play";
};
let previous = performance.now();
setInterval(() => {
  let t = performance.now();
  if (play) {
    at += (+$("speed").value * (t - previous)) / 1000;
    if (at >= archive.at(-1)[0]) {
      play = false;
      $("play").textContent = "Play";
    }
    showReplay();
  }
  previous = t;
}, 50);
setupCharts();
render();
if (host) {
  refresh();
  stream();
  setInterval(() => {
    if (!document.hidden) refresh();
  }, 15000);
  setInterval(() => {
    if (!document.hidden) render();
  }, 1000);
  document.onvisibilitychange = () => {
    if (!document.hidden) {refresh();draw();} else {stopTape();if(chartRequest)cancelAnimationFrame(chartRequest);chartRequest=0;}
  };
}


