// The combined view reads each lab's own snapshot. Never pool overlapping outcomes.
const savedKey='solPulse.labs.filters.v1';
const filterNames=['Win rate 80–100%','Net 80–100%','Over 10 trades','Net 50–70%','Net over 100%'];
let checks=filterNames.map(()=>false);
try{
 const saved=JSON.parse(localStorage.getItem(savedKey));
 if(Array.isArray(saved))checks=checks.map((_,i)=>saved[i]===true)
}catch{}
function matchesLab(r){
 // Stored indices 0–3 retain the previous selections. All net bands use $10 base margin.
 const netOK=(!checks[1]&&!checks[3]&&!checks[4])||(r.n>0&&(
   (checks[4]&&r.net>10)||(checks[3]&&r.net>=5&&r.net<=7)||(checks[1]&&r.net>=8&&r.net<=10)));
 return netOK&&(!checks[0]||(r.n>0&&r.w*5>=4*r.n&&r.w<=r.n))&&
        (!checks[2]||r.n>10)
}
function syncChecks(){filter101=checks.some(Boolean)?'Filtered':'All positive'}
syncChecks();
function filterBar(){
 return '<div class="labChecks">'+[0,3,1,4,2].map(i=>'<label><input type="checkbox" data-check="'+i+'" '+(checks[i]?'checked':'')+'>'+filterNames[i]+'</label>').join('')+
 '<button type="button" id="clearLab">Clear filters</button></div>'+
 note('Choose multiple net ranges to include any of them. Net % compares cumulative profit after fees with one trade’s margin. Win rate is the share of closed trades that were profitable.')
}
function changeChecks(i){
 if(i===null)checks.fill(false);else checks[i]=!checks[i];
 try{localStorage.setItem(savedKey,JSON.stringify(checks))}catch{}
 syncChecks();render();
 if(i!==null)document.querySelector('[data-check="'+i+'"]')?.focus({preventScroll:true})
}
document.addEventListener('change',e=>{if(e.target.dataset.check!=null)changeChecks(+e.target.dataset.check)});
document.addEventListener('click',e=>{if(e.target.id==='clearLab')changeChecks(null)});
function labs(l){
 const a=[];
 function add(source,period,stats){
  for(const [id,r] of Object.entries(stats||{}))if(matchesLab(r))a.push({source,period,id,r})
 }
 add('Batch','Lifetime',available92()?levels92[l]?.stats:l===100?source91?.stats:null);
 if(ready10())add('Shadow',period10,snapshot10.books[period10][l].accounts);
 if(ready105()&&profiles105.includes(String(l)))for(const f of filters105)add('10.5',phase105,Object.fromEntries(keys105.map(k=>['V105-'+k+' · '+filterLabel105(f),data105.books[phase105][l][f][k]])));
 if(ready104()&&levels104.includes(+l))add('10.4',phase104,Object.fromEntries(keys104.map(k=>['V104-'+k,data104.books[phase104][l][k]])));
 if(ready103()&&levels103.includes(+l))add('10.3',phase103,Object.fromEntries(keys103.map(k=>['V103-'+k,data103.books[phase103][l][k]])));
 if(ready102())add('10.2',phase102,Object.fromEntries(keys102.map(k=>['V102-'+k,data102.books[phase102][l][k]])));
 if(ready101())add('Variant',phase101,data101.books[phase101][l]);
 return a
}
function combinedLab(){
 const a=labs(selected92).sort((x,y)=>Number(!!y.r.n)-Number(!!x.r.n)||y.r.net-x.r.net||x.id.localeCompare(y.id));
 const closed=a.filter(x=>x.r.n);
 return (ready105()&&profiles105.includes(String(selected92))?'<strong>10.5 · Fixed exposure</strong>'+phaseMenu105()+'<button data-tab="16">Dynamic comparisons</button>':'')+(ready104()&&levels104.includes(+selected92)?'<strong>10.4 · Research</strong>'+phaseMenu104():'')+(ready103()&&levels103.includes(+selected92)?'<strong>10.3 · Validation</strong>'+phaseMenu103():'')+(ready102()?'<strong>10.2 · C03</strong>'+phaseMenu102():'')+title('All strategies · '+selected92+'×')+
 cards(['Matching rows',a.length],['With trades',closed.length],['Positive after fees',closed.filter(x=>x.r.net>0).length])+
 '<div class="split"><div>Shadows'+picks10('period',['History','Forward'],period10)+'</div><div>Variants'+controls101('phase',['Forward','History','Combined'],phase101)+'</div></div>'+
 note('Batches A–H use lifetime results. Forward periods start at each lab’s installation. Signals can overlap. Dollar previews scale from $10. Some accounts cap leverage.')+
 note(status10())+note(status101())+
 table('Strategy|Source|Period|Trades|Win rate|Net|Net %|Less top 3|+1 bp|Liquidations',a.map(({id,source,period,r})=>{
 const money=x=>r.n&&Number.isFinite(x)?money10(x):'—';
 return [esc(id),source,period,r.n,rate(r.w,r.n),money(r.net),r.n?netPct(r.net):'—',money(r.net-r.top3),money(r.stress),r.bust??'—']
 }))+note('Less top 3 is unavailable for A–H. A dash means no fills or no reported value.')
}
function recovery82(){
 if(!Array.isArray(prev?.ready))return '';
 const missing=[[1,'1s'],[5,'5s'],[60,'1m'],[300,'5m'],[600,'10m'],[900,'15m'],[3600,'1h']].filter(([s])=>!prev.ready.includes(s)).map(x=>x[1]);
 return note('8.2 · '+prev.state+' · '+(7-missing.length)+'/7 timeframes ready'+(missing.length?' · Waiting for '+missing.join(', '):'')+' · '+prev.gaps+' cumulative resets · '+prev.scans+' scans')
}

let feedPacket=null,feedFailed=false;
function continuityPanel(){
 const data=feedPacket?.data,x=data?.continuity;
 const age=seen=>Number.isFinite(Date.parse(seen))?Math.max(0,Math.floor((Date.now()-Date.parse(seen))/1000)):null;
 const lag=age(feedPacket?.seen),lag82=age(oldSeen);
 const time=t=>Number.isFinite(t)&&Math.abs(t)<8e12?new Date(t*1000).toISOString().slice(5,19).replace('T',' '):'—';
 const duration=t=>Number.isFinite(t)?t.toFixed(1)+'s':'—';
 const stale=feedFailed||lag==null||lag>90;
 let html='<section id="feedHealth">'+title('SOL feed · 7.2 → 8.2');
 html+=note('7.2 · '+(stale?'Sync unavailable or stale':lag+'s since sync')+' · '+(data?.cuts??'—')+' lifetime cuts');
 if(!x||x.build!=='10.1.2'){
   html+=data&&!stale
   ? '<strong style="color:#ffcf85">Recovery diagnostics missing</strong>'+note('7.2 is reporting without 10.1.2 recovery data. Last SOL trade '+time(data.last)+' UTC. Recovery totals are unavailable. Check the active worker with Check.cmd in the R3 folder.')
   : note('Waiting for a current 7.2 report. Recovery status is unknown.');
 }else{
   const state=stale?'Last known report':!x.connected?'Reconnecting':x.pending?'Waiting for a fresh trade':x.age>30?'Quiet feed':'Receiving trades';
   html+='<strong>'+state.toUpperCase()+'</strong>'+note('Worker '+x.build+(x.revision?' '+x.revision:'')+' · Last trade '+time(data.last)+' UTC · Monitoring since '+time(x.since)+' UTC');
   if(x.pending)html+=note('Checking continuity since '+time(x.pending.at)+' UTC · '+x.pending.cause+' · Latest event '+x.pending.latest+' · '+x.waiting+' snapshot rows awaiting verification.');
   html+=cards(['Trades recovered',esc(x.recovered)],['Verified reconnects',esc(x.kept)],['Unrecovered gaps',esc(x.cuts)],['Quiet intervals',esc(x.quiet)]);
   if(x.revision==='R3'){
    html+=note('Recent-trade fallback · '+(x.fallbackStatus||'Not needed')+' · '+x.fallbackAttempts+' attempts · '+x.fallbackRecovered+' recovered through fallback · '+x.resumedReports+' open reports resumed · '+x.excludedOnReload+' excluded on reload.');
    const a=x.priorAudit;
    if(a)html+=note('Before R3 · '+a.prints+' prints inspected · cut markers with skipped IDs '+a.missing+' · consecutive IDs 30–120s apart '+a.quiet+' · time discontinuity '+a.clock+' · other '+a.other+'. These counts describe the saved sequence, not the cause.');
   }
   html+='<details id="feedDetails"><summary>Recent feed events · UTC</summary>'+note('Recovery time runs from detection until the next verified live update. Trade interval measures time between observed prints. A cut excludes unverified history. Quiet intervals have consecutive trade IDs.')+
   table('Detected|Cause|Result|Verification|Live again|Recovery time|Trade interval|Restored|Missing IDs', (Array.isArray(x.events)?x.events:[]).map(e=>[time(e.at),esc(e.cause),esc(e.result),esc(e.detail),time(e.end),e.at===e.end?'—':duration(e.seconds),duration(e.interval),esc(e.restored),esc(e.missing)]))+'</details>';
 }
 if(lag82==null||lag82>90)html+=note('8.2 sync is stale or unavailable. Showing the last known candle state.');
 if(prev?.state==='Restoring candles'&&lag82!=null&&lag82<=90)html+=note('8.2 rebuilds indicators after a cut. The 1s and 5s indicators each need 51 closed candles. A fresh trade is required before scanning resumes.');
 return html+recovery82()+'</section>'
}
