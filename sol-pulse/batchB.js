'use strict';
// Fixed discovery boundary. All entry decisions use only features available at signal time.
const bStart=Date.parse('2026-12-21T00:15:00Z')/1000;
const bVariants=[['B1 · Standard',2,0],['B2 · Pullback',2,.5],['B3 · Wait',5,0]];
function bEvaluate(items){
 return items.filter(e=>e.f===2).map(e=>{
  const has=[e.x.btc,e.x.eth].every(Number.isFinite);
  const pass=has&&e.x.btc*e.d<0&&e.x.eth*e.d<0;
  const fill=(delay,pull)=>{
   const run=cost=>replay(e,100,delay,0,false,pull,cost,10);
   const r=run(0);
   return r?{...r,stress:run(1)?.net,severe:run(3)?.net}:null
  };
  const base=fill(2,0);
  return {e,has,pass,base,results:pass?[base,fill(2,.5),fill(5,0)]:[null,null,null],shared:batchFilters.some(([,test])=>test(e))}
 })
}
function bReport(rows){
 function line(label,a){
  const results=a.filter(Boolean),n=results.length;
  const total=key=>results.reduce((v,z)=>v+z[key],0);
  return [label,a.length,n,a.length-n,n?rate(results.filter(z=>z.net>0).length,n):'—',n?color(total('net')):'—',n?netPct(total('net')):'—',a.length?color(total('net')/a.length):'—',n?color(total('stress')):'—',n?color(total('severe')):'—',n>1&&results.some(z=>z.net>0)?color(total('net')-Math.max(...results.map(z=>z.net))):'—']
 }
 const accepted=rows.filter(z=>z.pass);
 const a=bVariants.map(([name],i)=>line(name,accepted.map(z=>z.results[i])));
 a.push(line('All Range Fade',rows.map(z=>z.base)),line('Rejected · standard entry',rows.filter(z=>z.has&&!z.pass).map(z=>z.base)));
 return table('Test|Signals|Fills|Missed|Win rate|Net|Net %|Net / signal|+1 bp per side|+3 bp per side|Excl. best win',a)
}
function bPage(){
 const records=bEvaluate(events),forward=records.filter(z=>z.e.t>=bStart),past=records.filter(z=>z.e.t<bStart);
 const chosen=forward.filter(z=>z.pass);
 const fmt=z=>z?color(z.net):'—';
 let h=title('Batch B · SOL reversals')+note('Fresh signals from Dec 20 at 4:15 PM Pacific (Dec 21, 00:15 UTC). Fixed $10 paper margin at 100× with a 60s hold. All three variants use the same Range Fade signals. BTC and ETH must both have moved against the SOL trade over the prior 15 seconds.')+
 cards(['Completed Range Fade',forward.length],['Qualified signals',chosen.length],['Also in Batch A',chosen.filter(z=>z.shared).length],['Missing leader data',forward.filter(z=>!z.has).length])+
 '<div class="split"><section><h2>B1 · Standard</h2>'+note('Enter two seconds after the signal.')+'</section><section><h2>B2 · Pullback</h2>'+note('Wait up to 10 seconds for a 0.5 bp adverse move from the signal midpoint. Enter two seconds later. Otherwise skip.')+'</section><section><h2>B3 · Wait</h2>'+note('Enter after five seconds to test whether waiting alone helps.')+'</section></div>'+
 title('Forward results')+note('HQ replays the latest '+events.length+' resolved setups across all families. '+(events.length?'Window starts '+stamp(events[0].t)+' UTC. ':'')+((events[0]?.t>bStart&&d?.health.valid>events.length)?'Earlier forward results may have rolled off. ':'')+'Shared signals count once per rule. Do not add these rows together.')+
 (chosen.length?'':note('Waiting for a qualifying close. No fills are shown as a dash.'))+bReport(forward)+note('Net per signal includes missed entries at $0. Stress columns add adverse execution costs. Rejected trades exclude missing leader data.')+
 title('Signal review')+table('Setup UTC|Side|BTC bp|ETH bp|Decision|Batch A|B1|Net %|B2|Net %|B3|Net %|Control|Net %',forward.slice().reverse().map(z=>[stamp(z.e.t),z.e.d>0?'Long':'Short',num(z.e.x.btc,3),num(z.e.x.eth,3),z.pass?'Qualified':z.has?'Skipped':'Missing',z.shared?'Yes':'No',...[...z.results,z.base].flatMap(x=>[fmt(x),netPct(x?.net)])]));
 if(past.length)h+='<details><summary>Earlier signals in the current window · discovery only</summary>'+bReport(past)+'</details>';
 return h
}
function watch82(){
 const factor=window.sizePreview.amount/10;
 if(!prev?.stats)return '';
 const a=[[65,'Elite Momentum'],[68,'Elite Pullback'],[88,'Extreme Pullback'],[48,'Strict Pullback'],[85,'Extreme Momentum']];
 return title('8.2 · five tracked accounts')+note(winnerLabel91()+' Additional stress is a $0.005 worse exit price per SOL. Account signals can overlap.')+table('Account|Rule|Closed|Wins|'+(factor===1?'Net':'Projected net')+'|Net %|Stress|Last close UTC|Eligible',a.map(([id,k])=>{const s=prev.stats[id];return ['#'+String(id).padStart(3,'0'),k,Number(s?.n||0),Number(s?.w||0),s?.n?color(s.cost[0]*factor):'—',s?.n?netPct(s.cost[0]):'—',s?.n?color(s.cost[1]*factor):'—',s?.last?stamp(s.last):'—',s?.eligible?'Yes':'No']}))
}
