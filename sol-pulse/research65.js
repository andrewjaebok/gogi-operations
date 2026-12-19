"use strict";
const research65=(()=>{
  const names={Trend:"5.8 · Trend alignment",Pullback:"5.9 · EMA pullback",Exhaustion:"5.9 · Exhaustion",Sweep:"6.0 · Sweep reclaim",Breakout:"6.0 · Range break",Flow:"6.1 · Order flow",Absorption:"6.1 · Absorption",Lead:"6.2 · Venue lead",Regime:"6.3 · Regime filter",Qualified:"6.4 · Combined entry",Selector:"6.5 · Selector",Control:"Control · 1s + 5s"};
  const spans={1:"1 sec",5:"5 sec",60:"1 min",300:"5 min",600:"10 min",900:"15 min",3600:"1 hour"};
  let snapshot=null,last=-Infinity,pending=false,failed=false,loaded=false,epoch=0;
  function reset(){snapshot=null;last=-Infinity;epoch++;loaded=failed=false}
  function read(){
    if(!host?.read65||document.hidden||pending||performance.now()-last<30000)return;
    last=performance.now();pending=true;const key=epoch;
    Promise.resolve().then(()=>host.read65()).then(x=>{
      if(key!==epoch)return;
      if(x&&x.data?.version!=="6.5")throw Error();
      snapshot=x;loaded=true;failed=false;
    }).catch(()=>{if(key===epoch)failed=true}).finally(()=>{pending=false});
  }
  function rules(){
    return card("Simulator check · SOL at 1,000×",
      table("Rule|V3 legacy|V5 / 5.7 paths|6.5 research",[
        ["Profit move","15.3233 bp","15.1 bp","15.1098 bp"],
        ["Bust move","9.8 bp","7 bp","7 bp"],
        ["Earliest profit","Immediate","5 seconds","5 seconds"],
        ["24-hour limit","Unscored","Unscored","Estimated payout¹"],
        ["Price source","Kraken","Kraken","Kraken"]
      ])+p("One basis point (bp) equals 0.01%. Jupiter uses the onchain Pyth Pro execution price. All three simulations use a 2-second entry assumption. Real fills, fee changes, keeper timing and rounding may differ.")+
      p("6.5 locks positions. An early target touch must still meet the target at or after five seconds. Liquidation can happen immediately. No fill after 20 seconds. ¹Uses the first print within five seconds of expiry, otherwise unscored.")+
      '<a style="color:var(--mint)" href="https://docs.jup.ag/user-docs/trade/1000x/trading" target="_blank" rel="noopener noreferrer">Jupiter rules ↗</a>');
  }
  function duration(n){
    n=Math.floor(n);
    return (n>=86400?Math.floor(n/86400)+"d ":"")+[Math.floor(n/3600)%24,Math.floor(n/60)%60,n%60].map(x=>String(x).padStart(2,"0")).join(":");
  }
  function heartbeat(d,age,stale){
    if(!d)return "";
    const reported=Number.isFinite(age)&&age>=-5;
    const fresh=reported&&age<=90&&!failed;
    const hasRun=d.build==="6.5.1"&&Number.isFinite(d.uptime)&&d.uptime>=0;
    const state=failed?"Unavailable":!reported?"Clock mismatch":!fresh?"Stale":age>60?"Delayed":"Online";
    return '<div class="stats">'+
      stat("Heartbeat",state,reported?"Last upload "+sec(age)+" ago":"Check workstation time")+
      stat("Runner uptime",hasRun?duration(d.uptime):"—",hasRun?"At last report · 6.5.1":"Requires runner 6.5.1")+
      stat("Kraken feed",!fresh?"Unknown":stale?"Waiting":"Receiving",d.last>0?"Last trade "+utc(d.last)+" UTC":"Awaiting first trade")+
      stat("Worker recoveries",hasRun?esc(d.restarts):"—",hasRun?"This supervisor · Beat "+esc(d.beat):"Original 6.5 runner")+'</div>';
  }
  function panel(full=false){
    try{
      read();
      const d=snapshot?.data,v=d?.view||{},age=now()-Date.parse(snapshot?.seen)/1000;
      const stale=failed||!Number.isFinite(age)||age>90||age< -5||!(now()-d?.last<95&&now()-d?.last>=-2);
      const state=failed?"Report unavailable":!host?.read65?"Refresh HQ":!loaded?"Checking connection":!d?"Awaiting separate runner":age>90||age< -5?"Report stale":stale?"Waiting for Kraken":!v.ready?"Building history":"Research active";
      const header='<article class="lab55"><small>6.5.1 &nbsp; / &nbsp; PAPER RESEARCH ONLY</small><h2>'+state+'</h2>'+
        p(!d?"Install the 6.5.1 Windows runner or start the existing 6.5 console. V3 continues to control the original accounts.":"Last sample "+utc(v.t)+" UTC · "+esc(v.regime||"Collecting")+" · "+esc(v.gate||"Awaiting sample")+" · V3 controls the original accounts.")+
        heartbeat(d,age,stale)+(full?"":tab("Research 6.5"))+'</article>';
      if(!full)return header;
      const rows=Object.entries(names).map(([key,name])=>{
        const [w,l,e,g,t,net]=d?.stats?.[key]||[0,0,0,0,0,0],n=w+l;
        const sig=v.votes?.[key];
        return [name,stale?"—":d?.active?.includes(key)?"Open":!sig?"—":side(sig),+w,+l,n?pc(w/n):"—",+e,+g,+t,fmt(net,2)];
      });
      const chart=Object.entries(spans).map(([h,label])=>{
        const [direction,x,y,z,slope]=d?.lines?.[h]||[];
        return [label,x==null?"Warming":direction>0?"Rising":direction<0?"Falling":"Mixed",price(x),price(y),price(z),fmt(slope,5)];
      });
      return header+grid(stat("Last upload",d?sec(age):"—","Updates about every 30s"),stat("Open studies",d?.active?.length??"—","One per rule"),stat("Selector",esc(v.champion||"Collecting"),"No automatic promotion"),stat("Feed resets",+d?.breaks||0,"This session"))+
        card("Strategy comparison · last report",table("Study|State|Wins|Losses|Win rate|Expired|Gaps|24h|Net stakes",rows)+
        p("Directions are sampled research votes, including blocked candidates. Each row runs independently. Studies can share a price move. Win rate uses wins and losses only. Net stakes include estimated 24-hour payouts. Empty rates indicate no scored outcomes.")+
        p("The selector uses prior results within the same regime. Each candidate needs 100 outcomes and a Wilson 95% lower bound above 50%. Selection is experimental."))+
        card("Closed bars · EMA alignment",table("Interval|Structure|EMA 9|EMA 21|EMA 50|Δ EMA 21",chart)+p("Rising requires 9 above 21 above 50 and a rising EMA 21. Falling reverses the rule. Each interval needs 51 closed bars."))+
        grid(card("Flow · last sample",table("Measure|Value",[["60s VWAP",price(v.vwap)],["Signed volume share",pc(v.flow)],["Order flow imbalance",fmt(v.ofi)],["Book depth imbalance",fmt(v.depth)],["Spread (bp)",fmt(v.spread)]])),
        card("Venue moves · about 3 seconds",table("Venue|Move (bp)",["Coinbase","OKX","Bybit","Binance"].map(n=>[n,fmt(v.moves?.[n])]))+p("Requires two fresh external moves leading Kraken by at least 2 bp in the same direction. Missing quotes abstain.")))+rules();
    }catch{return card("6.5 · Report unavailable",p("Other engines continue independently."))+ (full?rules():"")}
  }
  return {panel,reset};
})();
