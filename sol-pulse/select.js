const rules=[["Trend", 600, 3, "control"], ["Qualified", 600, 2, "control"], ["Qualified", 500, 2, "control"], ["Trend", 800, 4, "control"], ["Trend", 600, 3, "leaders"], ["Qualified", 600, 2, "leaders"], ["Trend", 600, 2, "both"], ["Trend", 600, 3, "both"], ["Trend", 600, 3, "range"], ["Qualified", 600, 2, "range"], ["Trend", 600, 3, "tight"], ["Trend", 600, 3, "flow"], ["Trend", 600, 3, "depth"], ["Trend", 600, 3, "ofi"], ["Trend", 600, 3, "venue"], ["Trend", 600, 3, "btc"], ["Trend", 600, 3, "eth"], ["Trend", 600, 3, "stack"], ["Qualified", 600, 2, "tight"], ["Qualified", 600, 2, "flow"], ["Qualified", 600, 2, "depth"], ["Qualified", 600, 2, "ofi"], ["Qualified", 600, 2, "venue"], ["Qualified", 600, 2, "btc"], ["Qualified", 600, 2, "eth"], ["Qualified", 600, 2, "stack"], ["Qualified", 500, 2, "tight"], ["Qualified", 500, 2, "flow"], ["Qualified", 500, 2, "depth"], ["Qualified", 500, 2, "ofi"], ["Qualified", 500, 2, "venue"], ["Qualified", 500, 2, "btc"], ["Qualified", 500, 2, "eth"], ["Qualified", 500, 2, "stack"], ["Trend", 800, 4, "tight"], ["Trend", 800, 4, "flow"], ["Trend", 800, 4, "depth"], ["Trend", 800, 4, "ofi"], ["Trend", 800, 4, "venue"], ["Trend", 800, 4, "btc"], ["Trend", 800, 4, "eth"], ["Trend", 800, 4, "stack"], ["Breakout", 700, 6, "tight"], ["Breakout", 700, 6, "flow"], ["Breakout", 700, 6, "depth"], ["Breakout", 700, 6, "ofi"], ["Breakout", 700, 6, "venue"], ["Breakout", 900, 6, "btc"], ["Breakout", 1000, 6, "eth"], ["Breakout", 700, 6, "stack"]];
const el=id=>document.getElementById(id), host=window.parent.solPulseHost,
gates={control:['Baseline','Take all signals from this strategy.'],leaders:['BTC + ETH','Both BTC and ETH confirm the direction.'],both:['Consensus','Trend and Qualified point the same way at the signal.'],range:['SOL range','The trailing minute spans at least 4 and under 15 basis points.'],tight:['Tight spread','Spread is 2 basis points or less.'],flow:['Trade flow','Signed 5-second volume imbalance is at least 70% in the trade direction.'],depth:['Book depth','Top-of-book size imbalance is at least 40% in the trade direction.'],ofi:['Order flow','Directional 5-second order flow imbalance is at least 1× combined best bid and ask size.'],venue:['Other venues','At least two other SOL feeds moved 0.5 basis points or more in the trade direction over roughly 3 seconds.'],btc:['BTC confirms','BTC confirms the direction.'],eth:['ETH confirms','ETH confirms the direction.'],stack:['All four','Requires tight spread, trade flow, depth and order flow together.']},
cash=x=>Number.isFinite(x)?(x<0?'−$':'$')+Math.abs(x).toFixed(2):'—',
color=x=>x>0?'up':x<0?'down':'',date=t=>new Date(t*1000).toLocaleString(),
age=t=>t?Math.max(0,Math.round(Date.now()/1000-t))+'s ago':'waiting';
let filter='All',data,busy=false;
el('home').onclick=()=>host?host.close():location.assign('../');
for(const label of ['All','Core 10','Trend','Qualified','Breakout','Settled','Profitable']){
 const b=document.createElement('button');b.textContent=label;b.onclick=()=>{filter=label;render()};el('tabs').append(b);
}
function render(){
 const stats=data?.stats||{}, list=Object.values(stats),settled=list.filter(x=>x.n),opened=new Set([...document.querySelectorAll('details[open]')].map(x=>x.id));
 el('since').textContent=data?'Since '+date(data.since)+' · '+data.missed+' late signals omitted':'Waiting for first sync';
 el('metrics').innerHTML=[['Accounts synced',list.length+' / 50'],['With closed trades',settled.length],['Net positive',settled.filter(x=>x.net>0).length],['Awaiting verification',Object.keys(data?.pending||{}).length]].map(([k,v])=>'<article><small>'+k+'</small><strong>'+v+'</strong></article>').join('');
 for(const b of el('tabs').children)b.setAttribute('aria-pressed',b.textContent===filter);
 el('rows').innerHTML=rules.map(([name,L,h,k],i)=>{
 const j=i+1,s=stats[j],pending=data?.pending?.[j],has=s?.n>0,impact=s?.sample&&k!=='control'?s.net-s.base:null;
 if(!(filter==='All'||filter===name||(filter==='Core 10'&&j<=10)||(filter==='Settled'&&has)||(filter==='Profitable'&&has&&s.net>0)))return '';
 const [title,rule]=gates[k],net=has?s.net:null;
 return `<details id="a${j}" ${opened.has('a'+j)?'open':''}><summary><span><b>${String(j).padStart(2,'0')}</b> · ${title}<small>${name}${pending?' · '+(pending[1]>0?'Long':'Short')+' pending':''}</small></span>
 <span>${L}× <small>${['15s','30s','60s','120s','Trailing','Stop','Adaptive'][h]}</small></span>
 <span>${s?.n??'—'}<small class="mob">Trades</small></span><span>${has?(100*s.w/s.n).toFixed(1)+'%':'—'}<small class="mob">Wins</small></span>
 <span class="${color(net)}">${cash(net)}<small class="mob">Net</small></span><span>${netPct(net)}<small class="mob">Net %</small></span><span class="${color(impact)}">${cash(impact)}<small class="mob">Impact</small></span><span>${cash(has?s.dd:null)}</span></summary>
 <aside><p>${rule} ${['btc','eth','leaders'].includes(k)?'Confirmation requires a 15-second move of at least 0.5 basis points in the trade direction. Both price samples must be within 5 seconds of their targets.':''}</p>
 ${s?`Comparable signals ${s.sample} · Skipped ${s.skip} · Missing evidence ${s.unknown} · Unverified ${s.excluded}<br>Unfiltered net ${cash(s.sample?s.base:null)} · Max drawdown ${cash(has?s.dd:null)} · Liquidations ${s.bust} · Average per trade ${cash(has?s.net/s.n:null)}${s.last?'<br>Last close '+date(s.last[0])+' · '+cash(s.last[1]):''}`:'No account data received.'}</aside></details>`
 }).join('')||'<p>No accounts meet this filter yet.</p>';
}
async function poll(){
 if(busy||document.hidden)return;
 const h=el('health');
 if(!host?.lab79){h.innerHTML='<a href="../?sol=open">Open through signed-in Workspaces →</a> · Refresh HQ if already signed in.';return}
 busy=true;
 try{
  const r=await host.lab79();
  if(!r){h.textContent='Waiting for the first 7.9 heartbeat. Run Install.cmd on the paired PC.';return}
  if(r.data.version!=='7.9'||Object.keys(r.data.stats).length!==50)throw Error();
  data=r.data;
  const t=Date.parse(r.seen)/1000,now=Date.now()/1000;
  h.textContent=(now-t>75?'Stale heartbeat':data.warn||now-data.last>30?'Check source feeds':'Connected')+' · HQ '+age(t)+' · Uptime '+Math.floor(data.uptime/3600)+'h '+Math.floor(data.uptime/60%60)+'m · SOL '+age(data.last)+' · BTC '+age(data.feeds.BTC)+' · ETH '+age(data.feeds.ETH);
  render();
 }catch{h.textContent='Sync unavailable. Displayed data may be stale. Retry in 20 seconds.'}finally{busy=false}
}
render();poll();setInterval(poll,20000);document.addEventListener('visibilitychange',poll);
