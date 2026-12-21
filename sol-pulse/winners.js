'use strict';
// Use one row per strategy, leverage and disjoint period. No cross-period sums.
const winArchive={},winFeeds=['classic','lab78','lab79','lab80'];
let winLoading=false,winNext=0,winPeriod='All',winLevel=0,winSort='Wins',winQuery='',winCache=null,winRows=[],winStress=false;
async function winFetch(host){
 if(!host||winLoading||Date.now()<winNext)return;
 winLoading=true;
 try{
  await Promise.all(winFeeds.map(async key=>{
   try{const p=await host[key]();winArchive[key]=p?.data?p:null}
   catch{winArchive[key]=null}
  }));
 }finally{winLoading=false;winNext=Date.now()+60000;if(tab===2)render()}
}
function winReplays(){
 if(winCache===events)return winRows;
 const rows=[];
 function add(id,L,period,done){
  const vals=done.map(z=>z.net),net=vals.reduce((a,b)=>a+b,0);
  if(net>0)rows.push([id,L,'9.0',period,{n:vals.length,w:vals.filter(x=>x>0).length,net,top3:vals.filter(x=>x>0).sort((a,b)=>b-a).slice(0,3).reduce((a,b)=>a+b,0),bust:done.filter(z=>z.why==='liquidation').length}])
 }
 for(const L of levels)for(const [family,name] of strategies.entries()){
  const done=events.filter(e=>e.f===family).map(e=>replay(e,L,2,0,false,0,0,10)).filter(Boolean);
  add(name,L,'Replay',done)
 }
 const a=batchEntries(events),b=bEvaluate(events);
 for(const fresh of [true,false]){
  const period=fresh?'Forward':'History';
  batchFilters.forEach(([name],i)=>add(name,100,period,a.filter(z=>z.mask[i]&&(z.e.t>=batchStart)===fresh).map(z=>z.base)));
  bVariants.forEach(([name],i)=>add(name,100,period,b.filter(z=>z.pass&&(z.e.t>=bStart)===fresh).map(z=>z.results[i]).filter(Boolean)))
 }
 winCache=events;winRows=rows;return rows
}
function winList(){
 const rows=[],add=(id,l,source,period,r)=>{
  if(!Number.isFinite(+l)||!r?.n||!Number.isFinite(r.net)||r.net<=0)return;
  rows.push({id,l:+l,source,period,r})
 };
 const stats=k=>Object.entries(winArchive[k]?.data?.stats||{});
 for(const [id,[n,net,bust]] of stats('classic'))add(id,id.split('/')[1],'7.0','Lifetime',{n,net,bust});
 for(const [id,[n,vals,liq]] of Object.entries(feedPacket?.data?.stats||{})){
  if(Array.isArray(vals))vals.forEach((net,i)=>add(id.split('/')[0]+' · '+['15s','30s','60s','120s','Trail','Stop','Adaptive','Delay','Worse fills','Reverse'][i],id.split('/')[1],'7.2','Lifetime',{n,net,bust:liq?.[i]}))
 }
 for(const [id,[n,net,bust]] of stats('lab78'))if(!/^(reason|context)\//.test(id))add(id,+id.split('/')[0]||0,'7.8','Lifetime',{n,net,bust});
 for(const [id,r] of stats('lab79'))if(winRules79[id-1])add('#'+id+' '+winRules79[id-1][0],winRules79[id-1][1],'7.9','Lifetime',r);
 for(const [id,r] of stats('lab80')){const a=winArchive.lab80.data.rules?.[id-1];if(a)add('#'+id+' '+a[0],a[1],'8.0','Lifetime',r)}
 prev?.rules.forEach(([f,l],i)=>{const r=prev.stats[i+1];if(r)add('#'+(i+1)+' '+strategies[f],l,'8.2','Lifetime',{...r,net:r.cost[0]})});
 for(const row of winReplays())add(...row);
 for(const l of all93){
  const batch=available92()?levels92[l]?.stats:l===100?source91?.stats:null;
  for(const [k,r] of Object.entries(batch||{}))add(k,l,'A–H','Lifetime',r);
  for(const [ok,data,source,phases] of [[ready10(),snapshot10,'10.0',['History','Forward']],[ready101(),data101,'10.1',['History','Forward']],[ready102(),data102,'10.2',['History','Validation']],[ready104(),data104,'10.4',['History','Validation']],[ready103(),data103,'10.3',['History','Validation']]]){
   if(!ok)continue;
   for(const p of phases){
    const book=data.books[p][l];
    for(const [id,r] of Object.entries(source==='10.0'?book?.accounts||{}:book||{}))add(id,l,source,p,r)
   }
  }
 }
 if(ready105())for(const h of phases105)for(const p of profiles105)for(const f of filters105){
   for(const [id,r] of Object.entries(data105.books[h][p][f]))add(id+' · '+(Number(p)?'':p+' · ')+filterLabel105(f),Number(p)||0,'10.5',h,r)
 }
 return rows
}
function winDraw(){
 const all=winList(),q=winQuery.trim().toLowerCase();
 const active=all.filter(({id,source,period,r})=>matchesLab(r)&&(!winStress||(r.net>r.top3&&r.stress>0))&&
  (winPeriod==='All'||(winPeriod==='Fresh'?['Forward','Validation','Continuation'].includes(period):period===winPeriod))&&
  (id+' '+source+' '+period).toLowerCase().includes(q));
 const data=active.filter(x=>!winLevel||(winLevel===-1?!x.l:x.l===winLevel));
 const score=({r})=>winSort==='Net'?r.net:winSort==='Win %'?(r.w??-r.n)/r.n:winSort==='Less top 3'?(Number.isFinite(r.top3)?r.net-r.top3:-Infinity):r.w??-1;
 data.sort((a,b)=>score(b)-score(a)||b.r.net-a.r.net||a.id.localeCompare(b.id));
 const buttons=(key,items,val)=>'<nav class="winChoices">'+items.map(([k,name])=>'<button type="button" data-win="'+key+'" data-choice="'+esc(k)+'" aria-pressed="'+(k===val)+'" class="'+(k===val?'on':'')+'">'+esc(name)+'</button>').join('')+'</nav>';
 const missing=[...winFeeds.map((k,i)=>!winArchive[k]&&['7.0','7.8','7.9','8.0'][i]),!feedPacket?.data&&'7.2',!prev&&'8.2',!d&&'9.0',!available92()&&'A–H',!ready10()&&'10.0',!ready101()&&'10.1',!ready102()&&'10.2',!ready103()&&'10.3',!ready104()&&'10.4',!ready105()&&'10.5'].filter(Boolean);
 const head=title('Winners · '+data.length+' of '+all.length+' positive results')+
 '<div class="winTools"><input id="winSearch" type="search" placeholder="Find a strategy, e.g. TH7" aria-label="Find a winning strategy" value="'+esc(winQuery)+'"><button data-win="reset">Show all winners</button></div>'+
 buttons('period',[['All','All periods'],['Fresh','Forward + validation'],['Continuation','After validation'],['History','History'],['Lifetime','Lifetime'],['Replay','Replay']],winPeriod)+
 buttons('sort',['Wins','Win %','Net','Less top 3'].map(k=>[k,'Sort by '+k]),winSort)+
 '<div class="labChecks"><label><input type="checkbox" id="winStress" '+(winStress?'checked':'')+'>Positive without top 3 and at +1 bp</label></div>'+
 (missing.length?note((winLoading?'Loading or waiting for ':'Unavailable · ')+missing.join(', ')):'')+
 note('Each row is one positive period at one requested leverage. History and validation stay separate. Wins count closed profitable trades. A dash means the source does not report that measure. Net % uses one $10 budget. 10.5 includes separate filter and exposure comparisons. Results overlap.');
 $('leverage92').innerHTML='<strong>LEVERAGE</strong>'+buttons('level',[0,-1,...all93].map(l=>[l,(l===-1?'Dynamic':l?l+'×':'All')+' · '+(l?active.filter(x=>l===-1?!x.l:x.l===l).length:active.length)]),winLevel);
 return head+'<div id="winResults">'+(data.length?table('Strategy|Wins|Trades|Win %|Net|Net %|Leverage|Period|Source|Less top 3|+1 bp|Liquidations|Avg ×',data.map(({id,l,source,period,r})=>[
 esc(id),r.w??'—',r.n,rate(r.w,r.n),money10(r.net),netPct(r.net),l?l+'×':'Dynamic',period,source,Number.isFinite(r.top3)?money10(r.net-r.top3):'—',Number.isFinite(r.stress)?money10(r.stress):'—',r.bust??'—',Number.isFinite(r.actual)?num(r.actual/r.n,1)+'×':'—'
 ])):note('No positive results match these filters. Choose Show all winners to reset.'))+'</div>'+
 note('9.0 uses rolling $10 fills with a 2s delay and 60s exit. Adjustable replay is under Accounts. TE, TF, TG and TH run from 100× to 1,000×. The fresh view includes each lab’s own post-install period.')
}
function winRender(reset=false){
 winFetch(window.parent.solPulseHost);
 const s=$('winSearch'),focused=s&&s===document.activeElement,start=s?.selectionStart,end=s?.selectionEnd,old=$('winResults')?.firstElementChild;
 $('sizeHint').textContent='Dollar previews scale from $10. Profit and win filters use the original paper results.';
 $('view').innerHTML=winDraw();
 if(focused){$('winSearch').focus({preventScroll:true});$('winSearch').setSelectionRange(start,end)}
 const box=$('winResults')?.firstElementChild;
 if(box&&old&&!reset){box.scrollLeft=old.scrollLeft;box.scrollTop=old.scrollTop}
}
document.addEventListener('input',e=>{if(e.target.id==='winSearch'){winQuery=e.target.value;winRender(true)}});
document.addEventListener('change',e=>{if(e.target.id==='winStress'){winStress=e.target.checked;render()}},true);
document.addEventListener('click',e=>{
 const {win,choice}=e.target.dataset;
 if(!win)return;
 const box=$('winResults')?.firstElementChild;if(box){box.scrollTop=0;box.scrollLeft=0}
 if(win==='level')winLevel=+choice;
 if(win==='sort')winSort=choice;
 if(win==='period')winPeriod=choice;
 if(win==='reset'){winLevel=0;winQuery='';winSort='Wins';winPeriod='All';winStress=false;changeChecks(null);return}
 render()
});
const winRules79=[["Trend", 600, 3, "control"], ["Qualified", 600, 2, "control"], ["Qualified", 500, 2, "control"], ["Trend", 800, 4, "control"], ["Trend", 600, 3, "leaders"], ["Qualified", 600, 2, "leaders"], ["Trend", 600, 2, "both"], ["Trend", 600, 3, "both"], ["Trend", 600, 3, "range"], ["Qualified", 600, 2, "range"], ["Trend", 600, 3, "tight"], ["Trend", 600, 3, "flow"], ["Trend", 600, 3, "depth"], ["Trend", 600, 3, "ofi"], ["Trend", 600, 3, "venue"], ["Trend", 600, 3, "btc"], ["Trend", 600, 3, "eth"], ["Trend", 600, 3, "stack"], ["Qualified", 600, 2, "tight"], ["Qualified", 600, 2, "flow"], ["Qualified", 600, 2, "depth"], ["Qualified", 600, 2, "ofi"], ["Qualified", 600, 2, "venue"], ["Qualified", 600, 2, "btc"], ["Qualified", 600, 2, "eth"], ["Qualified", 600, 2, "stack"], ["Qualified", 500, 2, "tight"], ["Qualified", 500, 2, "flow"], ["Qualified", 500, 2, "depth"], ["Qualified", 500, 2, "ofi"], ["Qualified", 500, 2, "venue"], ["Qualified", 500, 2, "btc"], ["Qualified", 500, 2, "eth"], ["Qualified", 500, 2, "stack"], ["Trend", 800, 4, "tight"], ["Trend", 800, 4, "flow"], ["Trend", 800, 4, "depth"], ["Trend", 800, 4, "ofi"], ["Trend", 800, 4, "venue"], ["Trend", 800, 4, "btc"], ["Trend", 800, 4, "eth"], ["Trend", 800, 4, "stack"], ["Breakout", 700, 6, "tight"], ["Breakout", 700, 6, "flow"], ["Breakout", 700, 6, "depth"], ["Breakout", 700, 6, "ofi"], ["Breakout", 700, 6, "venue"], ["Breakout", 900, 6, "btc"], ["Breakout", 1000, 6, "eth"], ["Breakout", 700, 6, "stack"]];
