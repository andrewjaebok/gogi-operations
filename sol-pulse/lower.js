'use strict';
const el=id=>document.getElementById(id),host=window.parent.solPulseHost,
levels=[50,100,200,300,400],tiers=['Moderate','Selective','Strict','Elite','Extreme'],
exits=['15s','30s','60s','120s','Trailing','Stop','Adaptive','Extra lag','Friction','Reverse'],
names=['Trend','Qualified','Regime','Exhaustion','Flow','Sweep','Pullback'],
notes=['Avoid fast, quiet and extended moves. Require two short timeframes and two quality checks.',
'Also require a tight spread, all three short timeframes, three higher timeframes and three quality checks.',
'Also require all four higher timeframes, EMA slope, positive order flow, four quality checks and BTC or ETH support.',
'Also require both leaders, two external SOL venues, strong flow and depth, five checks, 4–16 bp range and positive replay over at least 20 entries.',
'Also require all six checks, stronger order flow, 5–12 bp range and positive stressed replay.'],
cash=x=>Number.isFinite(x)?(x<0?'−$':'$')+Math.abs(x).toFixed(2):'—',
color=x=>x>0?'up':x<0?'down':'',pct=(x,y)=>y?(100*x/y).toFixed(0)+'%':'—',
date=t=>new Date(t*1000).toLocaleString(),age=t=>t?Math.max(0,Math.round(Date.now()/1000-t))+'s ago':'waiting';
let data,lev=0,group=-1,filter='All',busy=false;
el('home').onclick=()=>host?host.close():location.assign('../');
function buttons(id,labels,fn){
 labels.forEach((label,i)=>{let b=document.createElement('button');b.textContent=label;b.onclick=()=>{fn(label,i);render()};el(id).append(b)})
}
buttons('tabs',['All','Settled','Profitable','Stress positive','Pending'],x=>filter=x);
buttons('tiers',['All tiers',...tiers],(x,i)=>group=i-1);
buttons('overview',levels,x=>lev=lev===x?0:x);
const defaults=Array.from({length:100},(_,i)=>[['Qualified','Trend','Trend','Replay pick'][i%4],levels[Math.floor(i%20/4)],[2,3,4,null][i%4]]);
function render(){
 const rules=data?.rules||defaults,stats=data?.stats||{},list=Object.values(stats),settled=list.filter(s=>s.n),
 open=new Set([...document.querySelectorAll('details[open]')].map(x=>x.id));
 el('since').textContent=data?'Since '+date(data.since)+' · '+data.matched+' / '+data.eligible+' historical signals replayed · '+data.missed+' late entries omitted':'Waiting for the first sync';
 el('metrics').innerHTML=[['Accounts synced',list.length+' / 100'],['With trades',settled.length],['Net positive',settled.filter(s=>s.net>0).length],['Stress positive',settled.filter(s=>s.stress>0).length]].map(([k,v])=>'<article><small>'+k+'</small><strong>'+v+'</strong></article>').join('');
 [...el('overview').children].forEach((b,i)=>{
 const L=levels[i],s=rules.map((r,j)=>r[1]===L?stats[j+1]:null).filter(x=>x?.n).map(x=>x.net).sort((a,b)=>a-b),n=s.length,m=n?(s[(n-1)>>1]+s[n>>1])/2:null;
 b.setAttribute('aria-pressed',lev===L);b.innerHTML=`${L}×<strong class="${color(m)}">${cash(m)}</strong><small>${n}/20 settled · ${s.filter(x=>x>0).length} positive</small>`;
 });
 for(const b of el('tabs').children)b.setAttribute('aria-pressed',b.textContent===filter);
 [...el('tiers').children].forEach((b,i)=>b.setAttribute('aria-pressed',group===i-1));
 el('hint').textContent=(lev?lev+'× only · Select again to clear. ':'All leverages · ')+(notes[group]||'Each tier adds stricter conditions. The same entry can appear in multiple accounts.');
 el('rows').innerHTML=rules.map(([name,L,h,n,hist,stress],i)=>{
 const j=i+1,t=Math.floor(i/20),s=stats[j],has=s?.n>0,p=data?.pending?.[j],ok=filter==='All'||filter==='Pending'&&p||filter==='Settled'&&has||filter==='Profitable'&&s?.net>0||filter==='Stress positive'&&s?.stress>0;
 if(!ok||lev&&L!==lev||group>=0&&group!==t)return '';
 const net=has?s.net:null,z=has?s.stress:null;
 return `<details id="a${j}" ${open.has('a'+j)?'open':''}><summary><span><b>${String(j).padStart(3,'0')}</b> · ${name}<small>${tiers[t]}${i%4===3&&data?' · replay pick':''}${p?' · '+(p[1]>0?'Long':'Short')+' pending':''}</small></span>
 <span>${L}×<small>${exits[h]||'At install'}</small></span><span>${s?.n??'—'}<small class="mob">Trades</small></span><span>${pct(s?.n,s?.sample)}<small class="mob">Accepted</small></span>
 <span class="${color(net)}">${cash(net)}<small class="mob">Net</small></span><span>${netPct(net)}<small class="mob">Net %</small></span><span class="${color(z)}">${cash(z)}<small class="mob">Stress</small></span><span>${cash(has?s.dd:null)}</span></summary>
 <aside><p>${notes.slice(0,t+1).join(' ')}</p>Quality checks cover spread, trade flow, order flow, book depth, other SOL venues and EMA slope.
 ${s?`<p>Win rate ${pct(s.w,s.n)} · Avg ${cash(has?s.net/s.n:null)} · Max drawdown ${cash(has?s.dd:null)} · Liquidations ${s.bust}</p>
 Comparable ${s.sample} · Skipped ${s.skip} · Missing inputs ${s.unknown} · Unverified ${s.excluded}<br>Unfiltered ${cash(s.sample?s.base:null)} · Filter impact ${cash(s.sample?s.net-s.base:null)}<br>Historical unfiltered replay · ${n} trades · Net ${cash(n?hist:null)} · Stressed ${cash(n?stress:null)}${s.last?'<br>Last close '+date(s.last[0])+' · '+cash(s.last[1]):''}`:' Awaiting workstation.'}</aside></details>`;
 }).join('')||'<p>No accounts match these filters.</p>';
}
function valid(r){
 return r?.version==='8.0'&&r.rules?.length===100&&Object.keys(r.stats).length===100&&r.rules.every(([name,L,h,n],i)=>{
 const s=r.stats[i+1];return names.includes(name)&&L===defaults[i][1]&&Number.isInteger(h)&&h>=0&&h<=9&&Number.isInteger(n)&&['n','sample','skip','unknown','excluded','bust','net','stress'].every(k=>Number.isFinite(s?.[k]))
 });
}
async function poll(){
 if(busy||document.hidden)return;
 const h=el('health');
 if(!host?.lab80){h.innerHTML='<a href="../?sol=open">Open through signed-in Workspaces →</a> · Refresh HQ if already signed in.';return}
 busy=true;
 try{
  const r=await host.lab80();
  if(!r){h.textContent='Waiting for the first 8.0 heartbeat. Run Install.cmd on the paired PC.';return}
  if(!valid(r.data))throw Error();
  data=r.data;
  const t=Date.parse(r.seen)/1000,now=Date.now()/1000;
  h.textContent=(now-t>75?'Stale heartbeat':data.warn||now-data.last>30?'Check source feeds':'Connected')+' · HQ '+age(t)+' · Uptime '+Math.floor(data.uptime/3600)+'h '+Math.floor(data.uptime/60%60)+'m · SOL '+age(data.last)+' · BTC '+age(data.feeds.BTC)+' · ETH '+age(data.feeds.ETH);
  render();
 }catch{h.textContent='Sync unavailable. Displayed data may be stale. Retry in 20 seconds.'}finally{busy=false}
}
render();poll();setInterval(poll,20000);document.addEventListener('visibilitychange',poll);
