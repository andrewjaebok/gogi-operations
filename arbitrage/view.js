'use strict';
(()=>{
const $=x=>document.getElementById(x);
const esc=x=>String(x??'').replace(/[&<>"']/g,k=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[k]));
const currency=(v,n=2)=>v==null?'—':(v<0?'−':'')+'$'+Math.abs(v).toLocaleString('en-US',{minimumFractionDigits:n,maximumFractionDigits:n});
const money=v=>currency(v,Math.abs(v)<.1&&v!==0?5:2),int=v=>Number(v).toLocaleString('en-US',{maximumFractionDigits:0});
const hue=x=>x>0?'pos':x<0?'neg':'';
const tiny=v=>v===0?'$0':Math.abs(v)<.01?(v<0?'−<1¢':'<1¢'):Math.abs(v)>=1e3?(v<0?'−':'')+currency(Math.abs(v)/1e3,1)+'k':currency(v,Math.abs(v)>=100?0:2);
const when=x=>x?new Date(x*1000).toLocaleString('en-US',{month:'short',day:'numeric',hour:'numeric',minute:'2-digit',second:'2-digit',timeZone:'America/Los_Angeles'})+' PT':'—';
const today=()=>new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Los_Angeles',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());
const names=['Cross-exchange','Triangular','Atomic DEX','Flash loan'],desc=['Coinbase + Kraken','Three Coinbase pairs','Own funds · 2 pools','Borrowed USDC'];
const routes=['Simultaneous SOL/USD legs with inventory on both exchanges. A missed leg requires a hedge.','Three sequential taker legs through USD, SOL and BTC. Each leg uses a fresh book.','A self-funded USDC and SOL cycle through two fixed-fee pools in a single Solana transaction.','The same Solana cycle with simulated USDC borrowing, repayment and a higher compute allowance.'];
const caps=[100,500,1000,5000,10000],views=['Overview','Accounts','Strategies','Activity','Feeds'];
const paths={Overview:'M3 18V6m0 12h18M6 14l4-5 4 3 6-8',Accounts:'M20 7H5a2 2 0 010-4h11l3 4M3 5v13a2 2 0 002 2h15V7m0 5h-6v4h6',Strategies:'M12 3 2 8l10 5 10-5zM2 12l10 5 10-5M2 16l10 5 10-5',Activity:'M2 12h5l3-9 4 18 3-9h5',Feeds:'M2 8q10-9 20 0M5 12q7-6 14 0M9 16q3-3 6 0M12 20h.1',clock:'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M12 7v5l3 2',check:'M4 12l5 5L20 6',off:'M4 4h16v16H4z',refresh:'M20 11a8 8 0 0 0-14-5L3 9m0-5v5h5M4 13a8 8 0 0 0 14 5l3-3m0 5v-5h-5',csv:'M12 3v12m-4-4 4 4 4-4M4 16v4h16v-4'};
const icon=k=>`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${paths[k]}"/></svg>`;
let host;
try{host=window.parent!==window&&window.parent.arbitrageWorkspace}catch{}
let page=0,cap=100,selected=[0,1,2,3],month=today().slice(0,7),receipt='',data=null,state={},busy=false,syncError=false;
const current=()=>!syncError&&!!data&&!data.paused&&!data.failure&&Date.now()-Date.parse(receipt)<125000&&Math.abs(Date.now()/1000-data.asof)<Math.max(125,data.interval*2+15);
function status(a){return !data?'No data':!current()?(data.paused?'Paused':'Stale'):a.ok?'Current':a.reason}
const point=a=>`<span class="status ${current()&&a.ok?'ok':'warn'}">${esc(status(a))}</span>`;
const account=(i,n=cap)=>data?.accounts.find(a=>a.s===i&&a.cap===n);
function metric(i,k,v,sub,tint=''){return `<div class="metric"><span>${icon(i)}${esc(k)}</span><b class="${tint}">${esc(v)}</b><small>${esc(sub)}</small></div>`}
function filterBar(){
 return `<div class="segments" aria-label="Starting capital">${caps.map(n=>`<button data-cap="${n}" aria-pressed="${n===cap}" class="${n===cap?'chosen':''}">${currency(n,0)}</button>`).join('')}</div>`
}
function sumStats(){
 const ok=current()?data.accounts.filter(x=>x.ok).length:0,n=current()?data.feeds.filter(x=>x.ok).length:0;
 const a=account(2),f=account(3),v=a.checks&&f.checks?f.net-a.net:null;
 const hold=data.accounts.filter(x=>x.reason==='Open hedge').length;
 return `<div class="metrics">
 ${metric('Strategies','Accounts current',ok+' / 20',hold?hold+' pending hedges':'Last two sync samples',ok===20?'ok':'warn')}
 ${metric('Activity','Market feeds',n+' / 5',data.paused?'Mac paused':!current()?'Check Mac connection':'Round '+int(data.round),n===5?'ok':'warn')}
 ${metric('clock','Last scan',data.asof?when(data.asof).split(', ').pop().replace(' PT',''):'—',data.asof?when(data.asof).split(',')[0]+' · Pacific time':'Awaiting first scan')}
 ${metric('Overview','Flash advantage',money(v),'Flash minus atomic · '+currency(cap,0),hue(v))}</div>`
}
function selection(){
 return `<div class="line heading"><div><h2>Paper accounts</h2><p class="dim">Select a balance and the strategies to compare.</p></div>${filterBar()}</div>
 <div class="cards">${names.map((n,i)=>{
 const a=account(i),chosen=selected.includes(i);
 return `<article class="strategy ${chosen?'':'off'}"><div class="line"><div class="unit"><span class="badge color${i}">${icon(['Overview','Activity','Strategies','Accounts'][i])}</span><div><h3>${n}</h3><small>${desc[i]}</small></div></div><button class="check" aria-label="Include ${n}" aria-pressed="${chosen}" data-toggle="${i}">${icon(chosen?'check':'off')}</button></div>
 <div class="detail ${hue(a.net)}">${a.checks?money(a.net):'—'}</div><div class="line">${point(a)}<small>${int(a.fills)} filled</small></div>
 <div class="line actions"><button data-only="${i}">Only this</button><button data-account="${i}-${cap}">Details ›</button></div></article>`
 }).join('')}</div>`
}
function dayRows(day){return data.daily.filter(r=>r[0]===day&&r[2]===cap&&selected.includes(r[1]))}
function calendar(){
 const [yr,m]=month.split('-').map(Number);
 const first=new Date(yr,m-1,1),end=new Date(yr,m,0).getDate(),gap=first.getDay(),title=first.toLocaleString('en-US',{month:'long',year:'numeric'});
 let c=['Sun','Mon','Tue','Wed','Thu','Fri','Sat'].map(v=>`<div class="weekday">${v}</div>`).join('');
 for(let i=0;i<Math.ceil((gap+end)/7)*7;i++){
   const d=i-gap+1,day=month+'-'+String(d).padStart(2,'0');
   if(d<1||d>end){c+='<div class="day empty"></div>';continue}
   const rows=dayRows(day),v=rows.reduce((t,x)=>t+Number(x[4]),0);
   const cl='day '+(day===today()?'today ':'');
   c+=rows.length?`<button class="${cl}${hue(v)}" data-day="${day}" title="${money(v)} · ${rows.length} strategies"><span>${d}</span><strong>${esc(tiny(v))}</strong><i>${int(rows.reduce((t,x)=>t+Number(x[3]),0))} attempts</i></button>`:`<div class="${cl}"><span>${d}</span><span>—</span></div>`
 }
 return `<section class="panel"><div class="line head"><div><h2>Paper P&amp;L</h2><p class="dim">${selected.length} of 4 strategies · ${currency(cap,0)} each · Settled by date PT</p></div><div class="row"><button data-all="1">All four</button><button data-download="days">${icon('csv')} CSV</button></div></div>
 <div class="line subhead"><small>${selected.map(i=>names[i]).join(' · ')}</small><div class="row"><button class="square" data-month="-1" aria-label="Previous month">‹</button><b>${esc(title)}</b><button class="square" data-month="1" aria-label="Next month" ${month>=today().slice(0,7)?'disabled':''}>›</button></div></div>
 <div class="cal">${c}</div><div class="notes">Daily totals combine independent paper accounts. A dash means no recorded outcome. Open a day for the split. ${data.partial?'Historical coverage is limited.':''}</div></section>`
}
function matrix(){
 return `<section class="panel"><div class="line head"><div><h2>Profit after costs</h2><p class="dim">Select a result for its balance, risks and execution details.</p></div><button data-download="accounts">${icon('csv')} CSV</button></div><div class="scroll"><table><thead><tr><th>Strategy</th>${caps.map(x=>'<th>'+currency(x,0)+'</th>').join('')}</tr></thead><tbody>${names.map((s,i)=>`<tr><td>${s}</td>${caps.map(n=>{let a=account(i,n);return `<td><button data-account="${i}-${n}" class="cell ${n===cap?'chosen':''} ${hue(a.net)}">${a.checks?money(a.net):'—'}<small>${esc(status(a))}</small></button></td>`}).join('')}</tr>`).join('')}</tbody></table></div><div class="notes">A dash means the account has no valid price yet. Zero profit can mean prices were valid and no trade met the minimum.</div></section>`
}
function strategies(){
 return `<div class="line heading"><div><h2>Strategy comparison</h2><p class="dim">Independent experiments at ${currency(cap,0)} each.</p></div>${filterBar()}</div>`+names.map((name,i)=>{const a=account(i);return `<section class="panel context"><div class="line"><h2>${name}</h2>${point(a)}</div><p class="desc">${routes[i]}</p><dl>${stats([['Net profit',a.checks?money(a.net):'—'],['Modeled costs',money(a.costs)],['Valid checks / blocked',int(a.checks)+' / '+int(a.blocked)],['Signals / fills',int(a.signals)+' / '+int(a.fills)],['Wins / losses',int(a.wins)+' / '+int(a.losses)],['Last attempt delay',a.latency?int(a.latency)+' ms':'—']])}</dl><button data-account="${i}-${cap}">Account details</button></section>`}).join('')
}
function feeds(){
 return `<section class="panel"><div class="line head"><div><h2>Market feeds</h2><p class="dim">Last reported response time and source health</p></div>${page===4?'':'<button data-page="4">All feeds ›</button>'}</div><div class="feedgrid">${data.feeds.map(f=>`<article><h3>${esc(f.name)}</h3><strong>${f.ms?int(f.ms)+' ms':'—'}</strong><span class="status ${current()&&f.ok?'ok':'warn'}">${esc(!current()?'Last known':f.ok?'Current':f.note)}</span><small>${f.slot?'Slot '+int(f.slot):when(f.time)}</small></article>`).join('')}</div></section>`
}
function historyTable(){
 const events=data.recent.filter(r=>r[2]===cap&&selected.includes(r[1]));
 return `<section class="panel"><div class="line head"><div><h2>Trade journal</h2><p class="dim">Matches in the latest 40 attempts across all accounts</p></div><button data-download="events">${icon('csv')} CSV</button></div>${!events.length?'<div class="waiting">No matching attempts in the latest summary.</div>':`<div class="scroll"><table><thead><tr><th>Time PT</th><th>Strategy</th><th>Size</th><th>Delay</th><th>Outcome</th><th>Costs</th><th>Net</th></tr></thead><tbody>${events.map(r=>`<tr><td>${esc(when(r[0]))}</td><td>${names[r[1]]}</td><td>${money(r[4])}</td><td>${int(r[7])} ms</td><td>${esc(r[3])}</td><td>${money(r[6])}</td><td class="${hue(r[5])}">${money(r[5])}</td></tr>`).join('')}</tbody></table></div>`}</section>`
}
function setup(){
 return `<section class="panel setup"><h2>${state.paired?'Waiting for the Mac':'Connect your MacBook Air'}</h2>
 <p>${state.paired?'HQ has approved the connection. The first report normally arrives in about a minute. Keep your Mac awake and the local scanner running.':'Use the Mac that runs Arbitrage HQ. Your phone only needs your usual central HQ sign-in. The Mac sends account summaries and feed health. Trading controls stay local.'}</p>
 ${state.paired?'<pre><code>~/bin/arbitrage-hq-mobile status</code></pre>':`<div class="row"><a class="action" href="./Arbitrage-HQ-Mobile.zsh" download="Arbitrage-HQ-Mobile.zsh">Download Mac helper</a></div><p>Save the file in Downloads, then paste this in Terminal.</p><pre><code>/bin/zsh -f "$HOME/Downloads/Arbitrage-HQ-Mobile.zsh" connect</code></pre><p>Compare the code shown here with Terminal before approving the connection.</p>`}
 </section>`
}
function device(){
 return `<section class="panel context"><div class="line"><div><h2>MacBook Air · ${esc(state.id)}</h2><p class="dim">Local scanner · Read-only remote summary</p></div><button data-unlink="1">Disconnect Mac</button></div>
 <p class="desc">Reports arrive about every 45 seconds while your Mac is awake and the helper is running. After signing out or restarting the Mac, reopen the scanner and run <code>~/bin/arbitrage-hq-mobile connect</code>.</p></section>`
}
function stats(kv){return kv.map(([k,v])=>`<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}
function modal(title,body){$('popTitle').textContent=title;$('popBody').innerHTML=body;$('popup').showModal()}
function detail(i,n){
 const a=account(i,n);
 modal(names[i]+' · '+currency(n,0),`<p class="desc">${esc(status(a))} · ${esc(a.reason)} · Last check ${when(a.seen)}</p><dl>${stats([
 ['Settled balance',money(a.cap+a.net)],['Net P&L',a.checks?money(a.net):'—'],['Costs included',money(a.costs)],['Peak drawdown',(100*a.dd).toFixed(2)+'%'],
 ['Valid checks / blocked',int(a.checks)+' / '+int(a.blocked)],['Signals / filled',int(a.signals)+' / '+int(a.fills)],['Wins / losses',int(a.wins)+' / '+int(a.losses)],['Missed / reverted',int(a.miss)+' / '+int(a.breaks)],['Unpriced',int(a.unresolved)],['Last delay',a.latency?int(a.latency)+' ms':'—'],
 ...(i===3?[['Cumulative flash volume',money(a.borrowed)],['Borrowing fees',money(a.loanfees)]]:[])])}</dl><p class="desc">${routes[i]}</p>`)
}
function render(){
 $('title').textContent=['Paper overview','All accounts','Strategies','Paper activity','Feed health'][page];
 $('tabs').innerHTML=views.map((n,i)=>`<button data-page="${i}" class="${page===i?'chosen':''}" aria-pressed="${page===i}">${icon(n)}${n}</button>`).join('');
 const ok=current()?data.accounts.filter(x=>x.ok).length:0;
 $('health').className=ok===20?'ok':'warn';
 $('health').innerHTML=icon('Activity')+esc(syncError?'Refresh failed':state.denied?'Access restricted':!state.paired?'Not connected':!data?'Awaiting sync':data.paused?'Scanner paused':data.failure?'Check scanner':!current()?'Stale summary':ok+' of 20 current');
 $('message').innerHTML=syncError?'<div class="notice">Could not refresh. Reopen central HQ and check your sign-in. Any figures below are the last received values.</div>':
 data&&!current()?'<div class="notice">The scanner is paused or the last summary is delayed. Figures below are historical. Check the Mac before relying on them.</div>':'';
 $('pair').innerHTML=state.code?`<div class="notice good line"><div><h2>Pairing code · ${esc(state.code)}</h2><p>Only continue if this matches Terminal on your own Mac. ${state.paired?'This will replace the current connection.':''}</p></div><button class="main" data-confirm="1">Connect this Mac</button></div>`:'';
 $('time').textContent=receipt?'Last delivery · '+when(Date.parse(receipt)/1000):'No summary received';
 let html='';
 if(state.denied)html='<section class="panel waiting">This account does not have access to the Arbitrage HQ summary.</section>';
 else if(!data)html=syncError?'':setup()+(state.paired?device():'');
 else html=sumStats()+[()=>selection()+calendar()+feeds(),()=>matrix()+selection(),strategies,()=>selection()+historyTable(),()=>feeds()+device()+`<section class="panel context"><h2>Coverage</h2><p class="desc">Checks must advance for each of the 20 accounts, and each required feed must have fresh data. The Solana slot must also advance. A valid scan may produce zero trades.</p><dl>${stats([['Scan interval',data.interval+' seconds'],['Last reported gap',data.gap?int(data.gap)+' seconds':'None recorded'],['Ledger started',when(data.start)]])}</dl></section>`][page]();
 $('screen').innerHTML=html
}
function exportRows(kind){
 const rows=kind==='accounts'?[['Strategy','Capital USD','Net USD','Fees and costs USD','Checks','Blocked','Fills','State'],...data.accounts.map(a=>[names[a.s],a.cap,a.net,a.costs,a.checks,a.blocked,a.fills,status(a)])]:
 kind==='days'?[['Day PT','Strategy','Capital USD','Attempts','Net USD'],...data.daily.filter(r=>r[0].startsWith(month)&&selected.includes(r[1])&&r[2]===cap).map(r=>[r[0],names[r[1]],...r.slice(2)])]:
 [['Time PT','Strategy','Start USD','Outcome','Size USD','Net USD','Costs USD','Latency ms'],...data.recent.filter(r=>r[2]===cap&&selected.includes(r[1])).map(r=>[when(r[0]),names[r[1]],...r.slice(2)])];
 const text=rows.map(row=>row.map(v=>'"'+String(v??'').replace(/^(\s*[=+@-])/,(m)=>typeof v==='number'?m:"'"+m).replace(/"/g,'""')+'"').join(',')).join('\r\n');
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:'text/csv'}));a.download='Arbitrage-'+kind+'-'+today()+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}
async function sync(full=false,operation=''){
 if(busy||!host||document.hidden)return;
 busy=true;$('refresh').disabled=true;
 try{
  if(operation)await host[operation]();
  const r=await host.read(full?'':receipt);
  if(!r.same){
   const v=r.summary;
   if(v&&(v.v!==1||v.accounts?.length!==20||v.feeds?.length!==5||!Array.isArray(v.recent)||!Array.isArray(v.daily)||!names.every((_,i)=>caps.every(c=>v.accounts.some(a=>a.cap===c&&a.s===i)))))throw Error('Invalid summary');
   state=r;receipt=r.when||'';data=v||null;
   if(!data&&$('popup').open)$('popup').close()
  }
  syncError=false;render()
 }catch{syncError=true;render()}
 finally{busy=false;$('refresh').disabled=false}
}
$('refresh').innerHTML=icon('refresh')+'Refresh';
$('refresh').onclick=()=>sync(true);
$('home').onclick=()=>host?host.close():location.replace('../');
$('close').onclick=()=>$('popup').close();
document.addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b)return;
 const d=b.dataset;
 if(d.confirm)return sync(true,'pair');
 if(d.unlink)return sync(true,'unlink');
 if(d.page!=null){page=Number(d.page);window.scrollTo(0,0)}
 else if(d.cap)cap=Number(d.cap);
 else if(d.toggle!=null){let i=Number(d.toggle);selected=selected.includes(i)?(selected.length===1?[0,1,2,3]:selected.filter(x=>x!==i)):[...selected,i].sort()}
 else if(d.only!=null)selected=[Number(d.only)];
 else if(d.all)selected=[0,1,2,3];
 else if(d.account)return detail(...d.account.split('-').map(Number));
 else if(d.month){let [y,m]=month.split('-').map(Number);month=new Date(Date.UTC(y,m-1+Number(d.month),1)).toISOString().slice(0,7)}
 else if(d.day)return modal(d.day+' · '+currency(cap,0)+' each',`<div class="scroll"><table><thead><tr><th>Strategy</th><th>Attempts</th><th>Net</th></tr></thead><tbody>${dayRows(d.day).map(r=>`<tr><td>${names[r[1]]}</td><td>${int(r[3])}</td><td class="${hue(r[4])}">${money(r[4])}</td></tr>`).join('')}</tbody></table></div>`);
 else if(d.download)return exportRows(d.download);
 else return;
 render()
});
if(!host){
 $('health').textContent='Sign in required';
 $('screen').innerHTML='<section class="panel setup"><h2>Open your private workspace</h2><p>Use your central HQ session to review paper accounts.</p><a class="action" href="../?arbitrage=open" target="_top">Open Arbitrage HQ</a></section>';
 $('refresh').hidden=true;
}else{sync(true);setInterval(()=>sync(),15000);document.addEventListener('visibilitychange',()=>sync(true))}
})();
