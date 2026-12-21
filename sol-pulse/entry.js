'use strict';
const el=id=>document.getElementById(id),host=window.parent.solPulseHost,
levels=[50,100,200,300,400],tiers=['Moderate','Selective','Strict','Elite','Extreme'],
cash=x=>Number.isFinite(x)?(x<0?'−$':'$')+(Math.abs(x)*window.sizePreview.amount/10).toFixed(2):'—',
color=x=>x>0?'up':x<0?'down':'',pct=(x,y)=>y?(100*x/y).toFixed(0)+'%':'—',
date=t=>new Date(t*1000).toLocaleString(),age=t=>t?Math.max(0,Math.round(Date.now()/1000-t))+'s ago':'waiting';
let data,lev=0,group=-1,filter='All',busy=false;
el('home').onclick=()=>host?host.close():location.assign('../');
function buttons(id,labels,fn){
 labels.forEach((label,i)=>{let b=document.createElement('button');b.textContent=label;b.onclick=()=>{fn(label,i);render()};el(id).append(b)})
}
const names=['Momentum','Reclaim','Range fade','Pullback'],exits=['60s','60s','Adaptive','Trailing'],levelsCost=['Base','$0.005','$0.01','$0.02','$0.03'];
const defaults=Array.from({length:100},(_,i)=>[i%4,levels[Math.floor(i%20/4)],Math.floor(i/20)]);
let stress=4;
buttons('tabs',['All','Pending','Settled','Profitable','Stress positive','Eligible'],x=>filter=x);
buttons('tiers',['All tiers',...tiers],(x,i)=>group=i-1);
buttons('overview',levels,x=>lev=lev===x?0:x);
buttons('stress',levelsCost.slice(1),(x,i)=>stress=i+1);
const safe=x=>String(x).replace(/[^a-zA-Z0-9 .-]/g,'');
function render(){
 renderLife(data,names,levels,cash,color);
 const stats=data?.stats||{},list=Object.values(stats),opened=new Set([...document.querySelectorAll('details[open]')].map(x=>x.id));
 el('since').textContent=data?'Since '+date(data.since)+' · '+data.scans+' scans · '+data.gaps+' gap resets':'Waiting for first sync';
 el('frames').innerHTML=[1,5,60,300,600,900,3600].map((h,i)=>'<span class="'+(!data?'':data.ready.includes(h)?'up':'down')+'">'+['1s','5s','1m','5m','10m','15m','1h'][i]+(!data?' —':data.ready.includes(h)?' ✓':' warming')+'</span>').join('');
 el('families').innerHTML=names.map((n,i)=>'<span><b>'+safe(data?.signals[i]??'–')+'</b> '+n+' setups</span>').join('');
 el('metrics').innerHTML=[['Accounts synced',list.length+' / 100'],['In progress',Object.keys(data?.pending||{}).length],['Net positive',list.filter(s=>s.cost[0]>0).length],['Rolling test passed',list.filter(s=>s.eligible).length]].map(([k,v])=>'<article><small>'+k+'</small><strong>'+v+'</strong></article>').join('');
 [...el('overview').children].forEach((b,i)=>{
 const L=levels[i],s=defaults.map((r,j)=>r[1]===L?stats[j+1]:null).filter(x=>x?.n).map(x=>x.cost[0]).sort((a,b)=>a-b),n=s.length,m=n?(s[(n-1)>>1]+s[n>>1])/2:null;
 b.setAttribute('aria-pressed',lev===L);b.innerHTML=`${L}×<strong class="${color(m)}">${cash(m)}</strong><small>${n}/20 settled · ${s.filter(x=>x>0).length} positive</small>`;
 });
 for(const b of el('tabs').children)b.setAttribute('aria-pressed',b.textContent===filter);
 [...el('tiers').children].forEach((b,i)=>b.setAttribute('aria-pressed',group===i-1));
 [...el('stress').children].forEach((b,i)=>b.setAttribute('aria-pressed',stress===i+1));
 el('cost').textContent=levelsCost[stress]+' worse';
 el('hint').textContent=(lev?lev+'× · ':'')+'All tiers can test entries. Eligibility requires positive base and half-cent stressed net across the last 20–30 observations. Expand a row for timing and rejection details.';
 el('rows').innerHTML=defaults.map(([f,L,k],i)=>{
 const j=i+1,s=stats[j],p=data?.pending[j],has=s?.n>0,net=has?s.cost[0]:null,z=has?s.cost[stress]:null;
 if(lev&&L!==lev||group>=0&&group!==k||!(filter==='All'||filter==='Pending'&&p||filter==='Settled'&&has||filter==='Profitable'&&net>0||filter==='Stress positive'&&z>0||filter==='Eligible'&&s?.eligible))return '';
 const reason=!data?'Awaiting sync':data.state!=='Scanning'?safe(data.state):p?(p[1]>0?'Long':'Short')+' · '+safe(s.why):safe(s.why);
 return `<details id="a${j}" ${opened.has('a'+j)?'open':''}><summary><span><b>${String(j).padStart(3,'0')}</b> · ${names[f]}<small>${reason}</small></span>
 <span>${L}× · ${exits[f]}<small>${tiers[k]}</small></span><span>${s?.n??'—'}<small class="mob">Trades</small></span><span>${pct(s?.w,s?.n)}<small class="mob">Wins</small></span>
 <span class="${color(net)}">${cash(net)}<small class="mob">Net</small></span><span>${netPct(net)}<small class="mob">Net %</small></span><span class="${color(z)}">${cash(z)}<small class="mob">${levelsCost[stress]} worse</small></span><span>${cash(has?s.dd:null)}</span></summary>
 <aside>Requires ${k+2} of 8 checks across EMA direction, distance, range and leader confirmation. ${k>=2?'Requires fresh BTC and ETH data and at least one aligned leader. ':''}${k>=3?'Requires higher timeframe support. ':''}${k===4?'Requires both leaders and two short timeframes.':''}
 ${s?`<p>${s.seen} setups · ${s.skip} rejected · ${s.missing} missing inputs · ${s.invalid} interrupted · ${s.nofill} missed pullbacks</p>
 Next timing · ${s.dip?'Wait for pullback':'Immediate'} (both simulate 2s latency) · Rolling advantage of waiting ${cash(s.observations?s.timing:null)}<br>
 ${s.eligible?'Eligible':'Exploratory'} · ${s.observations} rolling observations · Half-cent net ${cash(s.observations?s.support:null)}<br>
 ${trace82(data?.life?.accounts?.[j],cash)} Qualified subset · ${s.approved} closes · ${cash(s.approved?s.qualifiedNet:null)}<br>
 Drawdown ${cash(has?s.dd:null)} · ${s.bust} liquidations ${s.last?' · Last close '+date(s.last):''}
 <p>${s.cost.map((x,j)=>levelsCost[j]+' → '+cash(has?x:null)).join(' &nbsp; · &nbsp; ')}</p>`:' Waiting for workstation.'}</aside></details>`;
 }).join('')||'<p>No accounts match this selection.</p>';
}
function valid(r){
 return r?.version==='8.1'&&r.rules?.length===100&&Object.keys(r.stats).length===100&&r.rules.every((x,i)=>{
 const s=r.stats[i+1];return JSON.stringify(x)===JSON.stringify(defaults[i])&&s?.cost?.length===5&&s.cost.every(Number.isFinite)&&['n','w','seen','skip','missing','invalid','nofill','approved','bust','observations'].every(k=>Number.isFinite(s[k]))
 });
}
async function poll(){
 if(busy||document.hidden)return;
 const h=el('health');
 if(!host?.lab81){h.innerHTML='<a href="../?sol=open">Open through signed-in Workspaces →</a> · Refresh HQ if already signed in.';return}
 busy=true;
 try{
  const r=await host.lab81();
  if(!r){h.textContent='Waiting for the first 8.2 heartbeat. Run Install.cmd on the paired PC.';return}
  if(!valid(r.data))throw Error();
  data=r.data;
  const t=Date.parse(r.seen)/1000,now=Date.now()/1000;
  h.textContent=(now-t>75?'Stale heartbeat':data.warn||now-data.last>30?'Check source feeds':safe(data.state))+' · Worker '+safe(data.build||data.version)+' · HQ '+age(t)+' · Uptime '+Math.floor(data.uptime/3600)+'h '+Math.floor(data.uptime/60%60)+'m · SOL '+age(data.last)+' · BTC '+age(data.feeds.BTC)+' · ETH '+age(data.feeds.ETH);
  render();
 }catch{h.textContent='Sync unavailable. Displayed data may be stale. Retry in 20 seconds.'}finally{busy=false}
}
window.sizePreview.connect(render);render();poll();setInterval(poll,20000);document.addEventListener('visibilitychange',poll);
