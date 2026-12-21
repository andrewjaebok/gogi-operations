'use strict';
let labPacket,labError=false,labBusy=false;
const ruleNames=['Momentum','Mean reversion','Book imbalance','Absorption','Coinbase basis','Cross-market','Expansion','Breakout','Entry delay','Forecast + flow'];
const ruleName=i=>i===0?'Baseline':i+' · '+ruleNames[Math.floor((i-1)/5)]+' '+((i-1)%5+1);
function initLab(){
 for(let i=0;i<=50;i++)$('rule').add(new Option(ruleName(i),i));
 $('rule').onchange=$('source').onchange=render;
}
async function loadLab(){
 if(labBusy||!host?.research||document.hidden)return;
 labBusy=true;
 try{labPacket=await host.research();labError=false}catch{labError=true}finally{labBusy=false;if(page>=2)render()}
}
function labHealth(){
 const d=labPacket?.data;
 return labError?'Research sync unavailable · Last report may be stale':!host?.research?'Open from the signed-in HQ to load private research.':
 labPacket===undefined?'Checking research…':!d?'Waiting for the 7.2 Windows installer':now()-Date.parse(labPacket.seen)/1000>55?'Research heartbeat stale':
 now()-d.readAt>20?'Waiting for the 7.0 ledger':!d.last||now()-d.last>45?'Waiting for new research prices':
 'Research connected · Heartbeat '+dur(Math.max(0,now()-Date.parse(labPacket.seen)/1000))+' ago';
}
function layout(){
 const archive=page===3,old=archive&&$('source').value==='v5';
 $('title').textContent=['Performance by leverage','Paper positions','Exit lab by leverage','Historical replay','System health','Strategy lab'][page];
 $('badge').textContent=['7.0 baseline','7.0 baseline','7.2 shadow','Replay only','Diagnostics','7.8 paper only'][page];
 $('badge').className='tag'+(page>=2?' hist':'');
 $('filters').hidden=page!==3;
 $('chart').hidden=page>1;
 $('sourceLabel').hidden=!archive;$('strategyLabel').hidden=old;$('ruleLabel').hidden=!old;
 $('scope').textContent=archive?'Archived entries · Separate from forward results':'New 7.0 entries · Matched comparisons only';
 $('sideStatus').textContent=page===2||page===4||archive&&!old?labHealth():'';
}
function diagnostics(){
 const d=labPacket?.data,c=d?.coverage||{},excluded=['missing','interrupted','gap','restart','mismatch'].reduce((a,k)=>a+(+c[k]||0),0);
 return '<article><h2>7.2 research checks</h2><p>'+labHealth()+'</p>'+
 (d?'<p>Uptime '+dur(d.uptime)+' · Feed breaks '+(+d.cuts||0)+' · Verified '+(+c.verified||0)+' · Tracking '+(+c.tracking||0)+' · Excluded '+excluded+'</p><p>Missing prices '+(+c.missing||0)+' · Interrupted '+(+c.interrupted||0)+' · Gaps '+(+c.gap||0)+' · Restarts '+(+c.restart||0)+' · Baseline mismatch '+(+c.mismatch||0)+'</p>':'<p>Install the separate 7.2 worker once on the paired PC. Leave Classic 7.0 running.</p>')+'</article>';
}
function researchView(n,l){
 const archive=page===3,old=archive&&$('source').value==='v5',d=labPacket?.data,
 data=old?labPacket?.archive:archive?d?.history:d,group=old?$('rule').value:n,
 title=old?ruleName(+group):n,stats=data?.stats||{},a=stats[group+'/'+l],num=+a?.[0]||0;
 let html='';
 if(!data||archive&&data.state&&data.state!=='complete'){
  const desc=labError?'Research unavailable. The baseline runs independently.':!host?.research?'Open SOL Pulse through Workspaces to see your results.':labPacket===undefined?'Checking the private report…':old?'No archived results for this account.':!d?'Run Install.cmd from the 7.2 Windows folder. Keep 7.0 running. The V5 replay is available in History.':data?.state==='missing'?'The local archive was not found. Check the old price and audit files.':data?.state==='error'?'The archive could not be read. See the research log.':'Matching archived fills with recorded prices…';
  return '<div class="note">'+desc+'</div>'+method();
 }
 if(archive)html+='<p>'+ (+data.matched)+' of '+(+data.total)+' source records had coverage for every scenario. '+(old?'Dec 19 · 9:55 AM to 3:15 PM Pacific · Approximate time matching.':'Exact fill time and price matching.')+' The selected rule uses a subset.</p>';
 else{
  const active=(d.active||[]).filter(x=>names.includes(x[1])).map(([id,key,side,t,p,variants])=>{
   const [mark,peak,low,action,closed]=variants[levels.indexOf(l)];
   const label=({hold:'Hold',closing:'Close requested',limit:'Loss exit',fade:'Fade exit',trail:'Trail exit',bust:'Liquidated',timer:'Timed exit'})[action]||'—';
   return [key===n,key,side===1?'Long':'Short',dur(Math.max(0,d.last-t)),label,color(closed??mark),netPct(closed??mark),money(peak),money(low)];
  });
  html+=table('Tracking · '+l+'× · all strategies','Strategy|Side|Age|Adaptive|Mark or exit|Net %|Peak|Low',active);
 }
 if(!num){
  const options=(old?Array.from({length:51},(_,i)=>String(i)):names).filter(k=>stats[k+'/'+l]);
  return html+'<div class="note">No complete comparisons for '+title+' yet. '+(options.length?'Available here · '+options.slice(0,4).map(k=>old?ruleName(+k):k).join(', '):'Allow time for all exits to settle.')+'</div>'+method();
 }
 const v=a[1],b=a[2],delta=v[6]-v[3],labels=['15 seconds','30 seconds','60 seconds','120 seconds','Trailing exit','Loss limit','Adaptive','Extra delay','Worse fills','Reverse'];
 html+='<div class="metrics">'+metric('Adaptive net',color(v[6])+' · '+netPct(v[6]))+metric('vs. 120 seconds',color(delta))+metric('Matched entries',num)+metric('Max drawdown',money(a[6]))+'</div>';
 if(num<100||v[8]<=0)html+='<div class="note warn">'+(num<100?'Small sample. ':'')+(v[8]<=0?'The adverse fill test was flat or negative. ':'')+'Research only. No rules are promoted automatically.</div>';
 const row=i=>[i===6,labels[i],color(v[i]),netPct(v[i]),money(v[i]/num),+b[i],color(v[i]-v[3])];
 const cols='Exit|Net PnL|Net %|Per trade|Liquidations|vs. 120s';
 html+=table(title+' · '+l+'×',cols,[0,1,2,3,4,5,6].map(row))+
 '<p>Adaptive averages · '+(a[7]/num).toFixed(1)+'s held · '+money(a[3]/num)+' peak · '+money(a[4]/num)+' low · '+(+a[8])+' early closes</p>'+
 table('Execution and direction tests','Scenario|Net PnL|Net %|Per trade|Liquidations|vs. adaptive',[7,8,9].map(i=>[false,labels[i],color(v[i]),netPct(v[i]),money(v[i]/num),+b[i],color(v[i]-v[6])]))+
 '<p>Extra delay adds 3s to each leg. Worse fills move both prices 1¢ against you. Reverse flips the entry direction.</p>'+
 table('Adaptive by leverage','Leverage|Net PnL|Net %|vs. 120s|Worse fills|Drawdown',levels.map(x=>{const r=stats[group+'/'+x]||[],u=r[1]||[];return [x===l,x+'×',color(u[6]),netPct(u[6]),color(u[6]-u[3]),color(u[8]),money(r[6])]}));
 return html+method();
}
function method(){
 return '<details id="method"><summary>How these exits work</summary><p>Every simulated position uses $10. Liquidation comes first. Voluntary exits start after 15 seconds and fill on the first observed trade at least 2 seconds after the request. A 120-second request caps the normal hold.</p><p>Trail activates once eligible net PnL reaches $1 and requests a close if 40% of the peak is given back. Loss limit requests a close at −$3. Adaptive also exits when a still-positive mark drops at least $0.50 versus the last observation at or before five seconds ago. Prices can move during delays. No exit is guaranteed.</p><p>Peaks and lows use modeled dollar PnL through the adaptive exit. Reverse applies the same rules to the opposite direction. Forward comparisons must reproduce all 24 fixed settlements. Results exclude missing paths and include modeled trading fees. Kraken is a proxy for Jupiter fills. No network or conversion costs.</p></details>';
}
