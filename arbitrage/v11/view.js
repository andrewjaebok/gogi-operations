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
const names=['Cross-exchange','Triangular','Atomic DEX','Flash loan'],desc=['Coinbase + Kraken','Three Coinbase pairs','Own funds · Orca','Borrowed USDC'];
const routes=['Simultaneous SOL/USD legs with inventory on both exchanges. A missed leg requires a hedge.','Three sequential taker legs through USD, SOL and BTC. Each leg uses a fresh book.','A self-funded USDC and SOL cycle through two fixed-fee pools in a single Solana transaction.','The same Solana cycle with simulated USDC borrowing, repayment and a higher compute allowance.'];
const caps=[100,500,1000,5000,10000],views=['Overview','Accounts','Research','Activity','Feeds'];
const paths={Research:"M3 3v18h18M7 15l5-5 3 3 6-8",Overview:'M3 18V6m0 12h18M6 14l4-5 4 3 6-8',Accounts:'M20 7H5a2 2 0 010-4h11l3 4M3 5v13a2 2 0 002 2h15V7m0 5h-6v4h6',Strategies:'M12 3 2 8l10 5 10-5zM2 12l10 5 10-5M2 16l10 5 10-5',Activity:'M2 12h5l3-9 4 18 3-9h5',Feeds:'M2 8q10-9 20 0M5 12q7-6 14 0M9 16q3-3 6 0M12 20h.1',clock:'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M12 7v5l3 2',check:'M4 12l5 5L20 6',off:'M4 4h16v16H4z',refresh:'M20 11a8 8 0 0 0-14-5L3 9m0-5v5h5M4 13a8 8 0 0 0 14 5l3-3m0 5v-5h-5',csv:'M12 3v12m-4-4 4 4 4-4M4 16v4h16v-4'};
const icon=k=>`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${paths[k]}"/></svg>`;
let host;const local=false;
try{host=window.parent!==window&&window.parent.arbitrageWorkspace}catch{}
let page=0,cap=1000,selected=[0,1,2,3],month=today().slice(0,7),receipt='',data=null,state={},busy=false,syncError=false;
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
 const v=current()?data.pools.length:null;
 const hold=data.accounts.filter(x=>x.reason==='Open hedge').length;
 return `<div class="metrics">
 ${metric('Strategies','Accounts current',ok+' / 20',hold?hold+' pending hedges':'Recent valid prices',ok===20?'ok':'warn')}
 ${metric('Activity','Market feeds',n+' / 5',data.paused?'Mac paused':!current()?'Check Mac connection':'Round '+int(data.round),n===5?'ok':'warn')}
 ${metric('clock','Last scan',data.asof?when(data.asof).split(', ').pop().replace(' PT',''):'—',data.asof?when(data.asof).split(',')[0]+' · Pacific time':'Awaiting first scan')}
 ${metric('Overview','Verified pools',v==null?'—':v+' / '+int(data.candidates),'Orca · SOL / USDC',v>=2?'ok':'warn')}</div>`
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
const percent=(n,d)=>d?(100*n/d).toFixed(1)+'%':'—';
const seconds=n=>n>=3600?(n/3600).toFixed(2)+' h':n>=60?(n/60).toFixed(1)+' min':n?Math.floor(n)+' s':'—';
const ms=n=>n==null?'—':n>=1000?(n/1000).toFixed(2)+' s':int(n)+' ms';
const rate=v=>+(v/100).toFixed(6)+'%';
const num=(v,n=2)=>v==null?'—':Number(v).toFixed(n);
let focus=0;
function group(title,sub,body,foot='',act=''){
 return `<section class="panel"><div class="line head"><div><h2>${title}</h2><p class="dim">${sub}</p></div>${act}</div>${body}${foot?'<div class="notes">'+foot+'</div>':''}</section>`
}
function table(headers,rows){
 return `<div class="scroll"><table><thead><tr>${headers.map(x=>'<th>'+x+'</th>').join('')}</tr></thead><tbody>${rows.map(row=>'<tr>'+row.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')}</tbody></table></div>`
}
function selectMethod(){
 return `<div class="line heading"><div class="segments" aria-label="Paper strategy">${names.map((n,i)=>`<button data-method="${i}" class="${i===focus?'chosen':''}" aria-pressed="${i===focus}">${n}</button>`).join('')}</div>${filterBar()}</div>`
}
function activity(){
 const hours=data.coverage[data.today]||[];
 const btn='<button data-page="2">Open research ›</button>';
 return group('Completed paper trades','One independent account per row at '+currency(cap,0)+' each · '+esc(data.today)+' PT',
  table(['Strategy','Today','Last 24 h','24 h net','Valid time today','Open hedges','Unpriced · 24 h'],names.map((n,i)=>{
   const a=account(i);
   const x=a.checks?int(a.last24):'—';
   return [`<button class="textbtn" data-method="${i}" data-go="1">${n} ›</button>`,hours[i]?int(a.today):'—',x,
    a.checks?`<span class="${hue(a.net24)}">${money(a.net24)}</span>`:'—',seconds(hours[i]),a.open?'<span class="warn">1 pending</span>':'0',int(a.unknown24)]
  })),'Only completed cycles count. Net includes settled hedges and failed transaction costs. The 24-hour window ends at the last sample and can include downtime. A dash means insufficient data.',btn)
}
function strategies(){
 const a=account(focus);
 const completed=a.fills;
 const c=data.coverage;
 const calendarDays=Object.keys(c).filter(k=>k<data.today&&c[k][focus]>0).sort().reverse().slice(0,14);
 const recent=calendarDays.map(d=>{
  const r=data.daily.find(x=>x[0]===d&&x[1]===focus&&x[2]===cap);
  return [esc(d),seconds(c[d][focus]),int(r?.[3]||0),int(r?.[5]||0),int(r?.[6]||0),money(r?.[4]||0)]
 });
 const recentHTML=recent.length?table(['Date PT','Valid time','Attempts','Completed','Unpriced','Settled net'],recent):'<div class="blank">Daily counts appear after the first Pacific midnight with valid prices.</div>';
 const arr=a.delay;
 const badge=`<button data-account="${focus}-${cap}">View account ›</button>`;
 const stale=a.unresolved||a.open?'<div class="notice">Some outcomes are unpriced or still exposed. Net profit is incomplete.</div>':'';
 const root=selectMethod()+stale+`<section class="metrics research-stats">
  ${metric('Overview','Opportunities',int(a.windows),int(a.ended)+' timed to close')}
  ${metric('clock','Mean lifetime',ms(a.avgms),int(a.censored)+' cut short')}
  ${metric('Activity','Completed',int(completed),int(a.signals)+' attempts')}
  ${metric('Accounts','Settled net',a.checks?money(a.net):'—',currency(cap,0)+' starting capital',hue(a.net))}
 </section>`;
 const lag=group('How long does the edge last?',names[focus]+' · '+currency(cap,0)+' · Same route and quantity at five delays',
 table(['Target delay','Mean observed','Still profitable','Above minimum','Priced','Unpriced','Mean quoted net'],arr.map(d=>[
   ms(d.ms),ms(d.priced?d.elapsed/d.priced:null),`<div class="barcell"><progress aria-label="Rate above the net minimum" max="100" value="${d.priced?100*d.kept/d.priced:0}"></progress>${percent(d.kept,d.priced)}</div>`,int(d.kept),int(d.priced),int(d.unpriced),d.priced?money(d.net/d.priced):'—'])),
 'Each comparison reprices a single observed opportunity. Late samples, missing depth, gaps and unchanged Solana slots are unpriced. Only the primary paper simulation affects P&L. The measured lifetime runs from detection to the first observed loss of the edge.',badge);
 const flow=group('Why a trade didn’t complete','Since this fee profile started · '+esc(when(data.start)),`<div class="two">
 <dl>${stats([['Price checks',int(a.checks)],['Below minimum',int(a.filtered)],['No usable depth',int(a.shallow)],['Open opportunity',a.live?'Yes':'No'],['Last lifetime',ms(a.lastms)],['Longest lifetime',ms(a.ended?a.maxms:null)],['Lost observation',int(a.censored)]])}</dl>
 <dl>${stats([['Busy / rebalancing',int(a.busy)+' / '+int(a.cooled)],['Risk limit',int(a.never)],['Missed attempts',int(a.miss)],['Incomplete fills',int(a.oneleg)],['Hedged / still open',int(a.hedged)+' / '+(a.open?'1':'0')],['Reverted',int(a.breaks)],['Unpriced attempts',int(a.unresolved)]])}</dl></div>`,
 'A price check can repeat while one opportunity is open. Incomplete fills include trades later hedged. These categories can overlap.');
 const sizes=group('Order size & liquidity','Available depth in '+names[focus]+' · Fixed trade amounts, independent of starting capital',
 table(['Order budget','Priced','No depth / cap','Above minimum','Distinct openings','Latest net','Mean quoted net'],data.sizes[focus].map(r=>[
  currency(r.size,0),int(r.priced),int(r.n-r.priced),percent(r.positive,r.priced),int(r.edges),money(r.last),r.priced?money(r.net/r.priced):'—'])),
 'Quotes walk visible order book levels or stay within the current pool tick. Each size is tested separately. These are estimated quotes before execution delays and missed fills.');
 const fees=group('Taker fee comparison','Independent $100 quotes at the same market observation · Fees per order',
 table(['Market','Model','Coinbase','Kraken','Priced','Above minimum','Openings','Mean quoted net'],data.tiers.flatMap((rows,i)=>rows.map((r,j)=>[
  names[i],j?['','$0','$15k','$75k','$150k'][j]+' vol.':'<span class="mint">Configured</span>',rate(r.cb),i===0?rate(r.kr):'—',int(r.priced),percent(r.positive,r.priced),int(r.edges),r.priced?money(r.net/r.priced):'—']))),
 'Reference tiers use 30-day spot volume per venue on <a class="mint" href="https://exchange.coinbase.com/fees" target="_blank" rel="noopener noreferrer">Coinbase Exchange</a> and <a class="mint" href="https://www.kraken.com/pro/fees" target="_blank" rel="noopener noreferrer">Kraken Pro</a> as of Dec 26, 2026. Coinbase Advanced and personal rates may differ. Set both actual taker percentages on your Mac to open an independent ledger.');
 const days=group('Daily trade counts','Up to 14 past active dates · '+names[focus]+' · '+currency(cap,0),recentHTML,'Compare dates with similar valid time. The 20 accounts and five timing checks are separate experiments.');
 return root+lag+days+volume()+flow+sizes+fees+group('Paper assumptions','Profile '+esc(data.profile),`<div class="two"><dl>${stats([['Exchange delay per step',ms(data.cex)],['Pool delay target',ms(data.dex)],['Exchange cooldown',seconds(data.cooldown)],['Daily loss limit',data.losslimit+'%']])}</dl><dl>${stats([['Minimum net',money(data.minimum)],['Minimum edge',data.edge+' bps'],['Miss per exchange leg',data.drop+'%'],['Missed pool auction',data.auction+'%']])}</dl></div>`,
 'Both net minimums must pass. Miss rates are model inputs. Pool swaps require an updated confirmed slot. Flash borrowing is simulated and can exceed the paper balance.');
}
function setup(){
 const paired=state.paired;
 return `<section class="panel setup">
 <div class="line"><span class="tag">PAPER ONLY</span><span class="dim">Mac workstation &nbsp; / &nbsp; 1.1</span></div>
 <h2>${paired?'Waiting for the first report':'Connect your Mac to Arbitrage HQ'}</h2>
 <p>${paired?'Leave the Mac awake and the scanner running. A fresh report normally arrives within a minute.':'The scanner runs on your Mac. Only paper results and feed health are shared with this private workspace. The installer checks itself and keeps your 1.0 ledger in place.'}</p>
 ${paired?'<pre><code>~/bin/arbitrage-hq-11 status</code></pre>':`<div class="row"><a class="action" href="./Arbitrage-HQ-1.1-Mac.zsh" download="Arbitrage-HQ-1.1-Mac.zsh">Download 1.1 for Mac</a><span class="dim">Python 3.10 or newer</span></div><p>Save to Downloads and run this in Terminal.</p><pre><code>/bin/zsh -f "$HOME/Downloads/Arbitrage-HQ-1.1-Mac.zsh"</code></pre><p>Compare the code on this page with Terminal before connecting. If 1.1 is already installed, run <code>~/bin/arbitrage-hq-11 connect</code>.</p>`}</section>
 <div class="welcome">${[['Activity','Market feeds','Stream four order books and check eight candidate Solana pools.'],['clock','Execution timing','Compare five delays from 50 milliseconds to one second.'],['Overview','Daily activity','Review completed trades, costs and missed opportunities for each account.']].map(([i,t,d])=>`<article class="panel context"><span class="badge">${icon(i)}</span><h2>${t}</h2><p class="desc">${d}</p></article>`).join('')}</div>`+volume()
}
function device(){
 if(local)return group('Local scanner','Running on this Mac','<div class="notes">Use <code>~/bin/arbitrage-hq-11 connect</code> to pair your workspace. <a class="mint" href="/events.csv">Export local events</a></div>');
 return `<section class="panel context"><div class="line"><div><h2>Mac · ${esc(state.id)}</h2><p class="dim">One-way paper summary</p></div><button data-unlink="1">Disconnect Mac</button></div>
 <p class="desc">Reports arrive about every 35 seconds while your Mac is awake. After a restart, run <code>~/bin/arbitrage-hq-11 start</code>. To stop sending new reports without removing the latest one, use <code>~/bin/arbitrage-hq-11 offline</code>.</p></section>`
}
function coverage(){
 return group('Market coverage','Public data · Trading is disabled',
 table(['Feed','Transport','Last reading PT','Reconnects / errors'],data.feeds.map((f,i)=>[esc(f.name),i===4?'Confirmed RPC':'WebSocket',esc(when(f.time)),int(f.resets)]))+
 `<div class="two"><dl>${stats([['Verified pools',data.pools.length+' / '+data.candidates],['Tick spacing',data.pools.join(', ')||'—'],['Sampling gaps',int(data.gaps)],['Last gap',data.gap?data.gap+' s':'—']])}</dl>
 <dl>${stats(names.map((n,i)=>[n+' today',seconds(data.coverage[data.today]?.[i])]))}</dl></div>`,'Coinbase sends 50 ms batches. Kraken book updates are checksum verified. Orca prices come from one confirmed slot per snapshot. Current prices alone do not guarantee a trade.')
}
let budget=1000,margin=10,goal=100;
function volumeAnswer(){
 const edge=budget*margin/10000;
 const count=Math.ceil((goal*10000)/(budget*margin));
 const span=Math.floor(86400/Math.max(.01,data?.cooldown||600));
 return `<div class="need"><div><small>Net per completed cycle</small><strong>${currency(edge,edge<.1?4:2)}</strong></div><div><small>Trades needed per day</small><strong>${int(count)}</strong></div><div><small>Required daily order volume</small><strong>${currency(budget*count,0)}</strong></div></div>
 <div class="notes">${data?.cooldown===0?'No exchange cooldown set.':`At the ${int(data?.cooldown||600)}-second rebalance setting, one cross-exchange account can complete at most ${int(span)} cycles in 24 hours. ${count>span?'This example exceeds that limit.':'The price gaps may never appear.'}`} Volume counts the buy side once. This illustration assumes the same net margin every time and excludes extra losses on failed attempts.</div>`
}
function volume(){
 const control=(key,label,values,selected,format)=>`<label>${label}<select data-volume="${key}">${values.map(v=>`<option value="${v}" ${selected===v?'selected':''}>${format(v)}</option>`).join('')}</select></label>`;
 return group('How many trades would it take?', 'Illustration only · The amount traded can be smaller than the account balance.',
  `<div class="vol">${control('size','Trade amount',[25,100,250,500,1000,2500,5000,10000],budget,x=>currency(x,0))}
  ${control('rate','Net margin after costs',[1,2,5,10,15,20,25,50],margin,x=>(x/100).toFixed(2)+'%')}
  ${control('goal','Daily goal',[10,25,50,100,200,300,500],goal,x=>currency(x,0))}</div><div id="volume-answer" aria-live="polite">${volumeAnswer()}</div>`)
}
document.addEventListener('change',e=>{
 const k=e.target.dataset.volume;
 if(!k)return;
 const value=Number(e.target.value);
 if(!(value>0&&value<=10000))return;
 if(k==='size')budget=value;
 if(k==='rate')margin=value;
 if(k==='goal')goal=value;
 $('volume-answer').innerHTML=volumeAnswer();
});
function feeds(){
 return `<section class="panel"><div class="line head"><div><h2>Market feeds</h2><p class="dim">Exchange update age at receipt or RPC response time</p></div>${page===4?'':'<button data-page="4">All feeds ›</button>'}</div><div class="feedgrid">${data.feeds.map(f=>`<article><h3>${esc(f.name)}</h3><strong>${f.ok?int(f.ms)+' ms':'—'}</strong><span class="status ${current()&&f.ok?'ok':'warn'}">${esc(!current()?'Last known':f.ok?'Current':f.note)}</span><small>${f.slot?'Slot '+int(f.slot):when(f.time)}</small></article>`).join('')}</div></section>`
}
function historyTable(){
 const events=data.recent.filter(r=>r[2]===cap&&selected.includes(r[1]));
 return `<section class="panel"><div class="line head"><div><h2>Trade journal</h2><p class="dim">Matches in the latest 40 attempts across all accounts</p></div><button data-download="events">${icon('csv')} CSV</button></div>${!events.length?'<div class="waiting">No matching attempts in the latest summary.</div>':`<div class="scroll"><table><thead><tr><th>Time PT</th><th>Strategy</th><th>Route</th><th>Size</th><th>Delay</th><th>Outcome</th><th>Costs</th><th>Net</th></tr></thead><tbody>${events.map(r=>`<tr><td>${esc(when(r[0]))}</td><td>${names[r[1]]}</td><td>${esc(r[8])}</td><td>${money(r[4])}</td><td>${int(r[7])} ms</td><td>${esc(r[3])}</td><td>${money(r[6])}</td><td class="${hue(r[5])}">${money(r[5])}</td></tr>`).join('')}</tbody></table></div>`}</section>`
}
function stats(kv){return kv.map(([k,v])=>`<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}
function modal(title,body){$('popTitle').textContent=title;$('popBody').innerHTML=body;$('popup').showModal()}
function detail(i,n){
 const a=account(i,n);
 modal(names[i]+' · '+currency(n,0),`<p class="desc">${esc(status(a))} · ${esc(a.reason)} · Last check ${when(a.seen)}</p><dl>${stats([
 ['Settled balance',money(a.cap+a.net)],['Net P&L',a.checks?money(a.net):'—'],['Costs included',money(a.costs)],['Peak drawdown',(100*a.dd).toFixed(2)+'%'],
 ['Valid checks / blocked',int(a.checks)+' / '+int(a.blocked)],['Signals / filled',int(a.signals)+' / '+int(a.fills)],['Trades today / 24 h',int(a.today)+' / '+int(a.last24)],['Hedged / open',int(a.hedged)+' / '+(a.open?'1':'0')],['Wins / losses',int(a.wins)+' / '+int(a.losses)],['Missed / reverted',int(a.miss)+' / '+int(a.breaks)],['Unpriced',int(a.unresolved)],['Last delay',a.latency?int(a.latency)+' ms':'—'],
 ...(i===3?[['Cumulative flash volume',money(a.borrowed)],['Borrowing fees',money(a.loanfees)]]:[])])}</dl><p class="desc">${routes[i]}</p>`)
}
function render(){
 $('title').textContent=['Paper overview','All accounts','Execution research','Paper activity','Feed health'][page];
 $('tabs').hidden=!data;
 $('tabs').innerHTML=views.map((n,i)=>`<button data-page="${i}" class="${page===i?'chosen':''}" aria-pressed="${page===i}">${icon(n)}${n}</button>`).join('');
 const ok=current()?data.accounts.filter(x=>x.ok).length:0;
 $('health').className=ok===20?'ok':'warn';
 $('health').innerHTML=icon('Activity')+esc(syncError?'Refresh failed':state.denied?'Access restricted':!state.paired?'Not connected':!data?'Awaiting sync':data.paused?'Scanner paused':data.failure?'Check scanner':!current()?'Stale summary':ok+' of 20 current');
 $('message').innerHTML=syncError?'<div class="notice">Could not refresh. Reopen central HQ and check your sign-in. Any figures below are the last received values.</div>':
 data&&!current()?'<div class="notice">The scanner is paused or the last summary is delayed. Figures below are historical. Check the Mac before relying on them.</div>':'';
 $('pair').innerHTML=state.code?`<div class="notice good line"><div><h2>Pairing code · ${esc(state.code)}</h2><p>Only continue if this matches Terminal on your own Mac. ${state.paired?'This will replace the current connection.':''}</p></div><button class="main" data-confirm="1">Connect this Mac</button></div>`:'';
 $('time').textContent=receipt?(local?'Local refresh · ':'Last delivery · ')+when(Date.parse(receipt)/1000):'No summary received';
 let html='';
 if(state.denied)html='<section class="panel waiting">This account does not have access to the Arbitrage HQ summary.</section>';
 else if(!data)html=syncError?'':(state.code?'<section class="panel context"><h2>Ready to pair</h2><p class="desc">Leave Terminal open until the code is confirmed above.</p></section>':setup()+(state.paired?device():''));
 else html=(page===2?'':sumStats())+[()=>selection()+activity()+calendar()+feeds(),()=>matrix()+selection(),strategies,()=>selection()+historyTable(),()=>feeds()+coverage()+device()][page]();
 const scrollers=Array.from($('screen').querySelectorAll('.scroll'),e=>e.scrollLeft);
 $('screen').innerHTML=html;
 $('screen').querySelectorAll('.scroll').forEach((e,i)=>{if(scrollers[i])e.scrollLeft=scrollers[i]})
}
function exportRows(kind){
 const rows=kind==='accounts'?[['Strategy','Capital USD','Net USD','Fees and costs USD','Checks','Blocked','Fills','State'],...data.accounts.map(a=>[names[a.s],a.cap,a.net,a.costs,a.checks,a.blocked,a.fills,status(a)])]:
 kind==='days'?[['Day PT','Strategy','Capital USD','Attempts','Net USD','Completed','Unpriced'],...data.daily.filter(r=>r[0].startsWith(month)&&selected.includes(r[1])&&r[2]===cap).map(r=>[r[0],names[r[1]],...r.slice(2)])]:
 [['Time PT','Strategy','Start USD','Outcome','Size USD','Net USD','Costs USD','Latency ms','Route'],...data.recent.filter(r=>r[2]===cap&&selected.includes(r[1])).map(r=>[when(r[0]),names[r[1]],...r.slice(2)])];
 const text=rows.map(row=>row.map(v=>'"'+String(v??'').replace(/^(\s*[=+@-])/,(m)=>typeof v==='number'?m:"'"+m).replace(/"/g,'""')+'"').join(',')).join('\r\n');
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:'text/csv'}));a.download='Arbitrage-'+kind+'-'+today()+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}
async function sync(full=false,operation=''){
 if(busy||!host||document.hidden||(!full&&document.activeElement?.tagName==='SELECT'))return;
 busy=true;$('refresh').disabled=true;
 try{
  if(operation)await host[operation]();
  const r=await host.read(full?'':receipt);
  if(r.same&&!syncError&&(!data||current()))return;
  if(!r.same){
   const v=r.summary;
   if(v&&(v.v!==11||!Array.isArray(v.tiers)||!Array.isArray(v.sizes)||!Array.isArray(v.pools)||!v.coverage||/[<>]/.test(JSON.stringify(v))||v.accounts?.length!==20||v.feeds?.length!==5||!Array.isArray(v.recent)||!Array.isArray(v.daily)||!names.every((_,i)=>caps.every(c=>v.accounts.some(a=>a.cap===c&&a.s===i)))))throw Error('Invalid summary');
   state=r;receipt=r.when||'';data=v||null;
   if(!data&&$('popup').open)$('popup').close()
  }
  syncError=false;render()
 }catch{syncError=true;render()}
 finally{busy=false;$('refresh').disabled=false}
}
$('refresh').innerHTML=icon('refresh')+'Refresh';
$('refresh').onclick=()=>sync(true);
$('home').onclick=()=>host?host.close():location.replace('../../');
$('close').onclick=()=>$('popup').close();
document.addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b)return;
 const d=b.dataset;
 if(d.confirm)return sync(true,'pair');
 if(d.unlink)return sync(true,'unlink');
 if(d.method!=null){focus=Number(d.method);if(d.go){page=2;window.scrollTo(0,0)}}
 else if(d.page!=null){page=Number(d.page);window.scrollTo(0,0)}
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
$('legacy').hidden=local||!host?.switchVersion;
$('legacy').onclick=()=>host?.switchVersion?.();
if(!host){
 $('health').textContent='Sign in required';
 $('screen').innerHTML='<section class="panel setup"><h2>Open your private workspace</h2><p>Use your central HQ session to review paper accounts.</p><a class="action" href="../../?arbitrage=open" target="_top">Open Arbitrage HQ</a></section>'+volume();
 $('refresh').hidden=true;
}else{sync(true);setInterval(()=>sync(),local?4000:15000);document.addEventListener('visibilitychange',()=>sync(true))}
})();
