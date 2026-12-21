// The combined view reads each lab's own snapshot. Never pool overlapping outcomes.
const savedKey='solPulse.labs.filters.v1';
const filterNames=['Win rate 80–100%','Net 80–100%','Over 10 trades','Net 50–70%'];
let checks=filterNames.map(()=>false);
try{
 const saved=JSON.parse(localStorage.getItem(savedKey));
 if(Array.isArray(saved))checks=checks.map((_,i)=>saved[i]===true)
}catch{}
function matchesLab(r){
 // Stored indices 0–2 retain the previous selections. Both net bands use $10 base margin.
 const netOK=(!checks[1]&&!checks[3])||(r.n>0&&(
   (checks[3]&&r.net>=5&&r.net<=7)||(checks[1]&&r.net>=8&&r.net<=10)));
 return netOK&&(!checks[0]||(r.n>0&&r.w*5>=4*r.n&&r.w<=r.n))&&
        (!checks[2]||r.n>10)
}
function syncChecks(){filter101=checks.some(Boolean)?'Filtered':'All positive'}
syncChecks();
function filterBar(){
 return '<div class="labChecks">'+[0,3,1,2].map(i=>'<label><input type="checkbox" data-check="'+i+'" '+(checks[i]?'checked':'')+'>'+filterNames[i]+'</label>').join('')+
 '<button type="button" id="clearLab">Clear filters</button></div>'+
 note('Select both net ranges to include either band. Win rate and trade count narrow the results. Net % uses cumulative net after fees divided by one trade’s margin. Over 10 means 11 or more closed trades.')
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
 if(ready101())add('Variant',phase101,data101.books[phase101][l]);
 return a
}
function combinedLab(){
 const a=labs(selected92).sort((x,y)=>Number(!!y.r.n)-Number(!!x.r.n)||y.r.net-x.r.net||x.id.localeCompare(y.id));
 const closed=a.filter(x=>x.r.n);
 return title('All strategies · '+selected92+'×')+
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
