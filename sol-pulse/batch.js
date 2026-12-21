'use strict';
// Rules fixed before evaluating any post-cutoff signals. Match research.py gate() and model.py breakeven().
const batchStart=Date.parse('2026-12-21T00:08:00Z')/1000;
const requiredBp=(()=>{
 let l=0,h=100;
 for(let i=0;i<40;i++){let m=(l+h)/2;if(unit(m,100)>0)h=m;else l=m}
 return h
})();
const batchFilters=[
 ['A · Persistence',e=>e.x.persist>=2],
 ['B · Venue + range',e=>Number.isFinite(e.x.cross)&&e.x.cross*e.d>0&&e.x.range>e.x.spread+requiredBp]
];
function batchEntries(items){
 return items.filter(e=>e.f===2).map(e=>{
  const base=replay(e,100,2,0,false,0,0,10);
  if(!base)return null;
  const mask=batchFilters.map(([,test])=>test(e));
  return {e,base,mask,net:base.net,stress:replay(e,100,2,0,false,0,1,10)?.net}
 }).filter(Boolean)
}
function batchMetrics(a){
 const n=a.length,net=a.reduce((sum,r)=>sum+r.net,0),best=Math.max(0,...a.map(r=>r.net));
 return [n,n?rate(a.filter(r=>r.net>0).length,n):'—',n?color(net):'—',n?netPct(net):'—',n?color(net/n):'—',n&&a.every(r=>Number.isFinite(r.stress))?color(a.reduce((s,r)=>s+r.stress,0)):'—',n>1&&best?color(net-best):'—']
}
function batchSummary(rows){
 const grid=batchFilters.map(([k],i)=>[k,...batchMetrics(rows.filter(r=>r.mask[i]))]);
 grid.push(['Either · unique',...batchMetrics(rows.filter(r=>r.mask.some(Boolean)))],['Skipped by both',...batchMetrics(rows.filter(r=>!r.mask.some(Boolean)))],['All Range Fade',...batchMetrics(rows)]);
 return table('Rule|Filled|Wins|Net|Net %|Mean / fill|+1 bp each side|Without best win',grid)
}
function outcome(z){
 return z.net>0?'Win':z.net===0?'Flat':z.why==='liquidation'?'Liquidation':z.partial?'Partial exit loss':z.bp>=0?'Costs erased gain':z.peak>0?'Gave back gain':'Never positive'
}
function winnerReview(r){
 const a=r.done;
 if(!a.length)return '';
 const pos=a.filter(z=>z.net>0),neg=a.filter(z=>z.net<0),sum=l=>l.reduce((v,z)=>v+z.net,0);
 return title('What separated wins and losses?')+cards(['Total winning P&L',color(sum(pos))],['Total losses',color(sum(neg))],['Average win',pos.length?color(sum(pos)/pos.length):'—'],['Average loss',neg.length?color(sum(neg)/neg.length):'—'])+
 table('Outcome|Trades|Net|Total margin %|Mean peak|Mean trough',Array.from(new Set(a.map(outcome)),k=>{const m=a.filter(z=>outcome(z)===k);return [k,m.length,color(sum(m)),netPct(sum(m),m.reduce((v,z)=>v+z.m,0),"total"),usd(m.reduce((s,z)=>s+z.peak,0)/m.length),usd(m.reduce((s,z)=>s+z.low,0)/m.length)]}))+note('Uses current replay settings. Peak and trough are measured after entry. They explain the path and never qualify a trade.')+'<button data-tab="7">Open Range Fade batch →</button>'
}
let importRows=null,importMessage='';
function batchPage(){
 const rows=batchEntries(events),fresh=rows.filter(r=>r.e.t>=batchStart),early=rows.filter(r=>r.e.t<batchStart),selected=fresh.filter(r=>r.mask.some(Boolean));
 const time=events.length?stamp(events[0].t)+' – '+stamp(events.at(-1).t)+' UTC':'waiting for data';
 const limited=d&&d.health.valid>events.length&&events[0]?.t>batchStart;
 let out=title('Range Fade · paper batch A')+note('Locked for signals from Dec 20, 2026 at 4:08 PM Pacific (Dec 21, 00:08 UTC). Fixed $10 margin, 100× leverage, 2s entry delay and 60s timer. One fill per rule per setup. No automatic promotion.')+
 '<div class="split"><section><h2>A · Persistence</h2>'+note('At least two of the last three 2-second moves aligned with the signal.')+'</section><section><h2>B · Venue + range</h2>'+note('Coinbase versus Kraken SOL midpoint difference agrees with direction. Prior 60s range exceeds spread plus '+num(requiredBp,3)+' bp. Missing venue data skips this rule.')+'</section></div>'+
 title('Fresh results')+note('HQ window · '+time+' · '+events.length+' paths across all families. '+(limited?'Some earlier batch results may have rolled off. Import closed.csv below for the full period.':'Only signals after the cutoff count here.'))+
 cards(['Range Fade setups',fresh.length],['Unique accepted',selected.length],['Both rules',fresh.filter(r=>r.mask.every(Boolean)).length],['Rejected',fresh.length-selected.length])+
 (selected.length?'':note('Waiting for the first qualifying close in this window. A dash means no evidence yet.'))+batchSummary(fresh)+note('The last two columns test higher costs and dependence on one win. The control and skipped rows use the same exits. Overlapping rules share the same price path.')+
 title('Entry decisions · recent forward window')+table('Setup UTC|Side|Matched|Aligned / 3|Venue bp¹|Room bp²|Net if taken|Net %|Outcome',fresh.slice().reverse().map(r=>{const e=r.e;return [stamp(e.t),e.d>0?'Long':'Short',r.mask.map((v,i)=>v?'AB'[i]:'').join('')||'Skip',Number(e.x.persist),Number.isFinite(e.x.cross)?num(e.x.cross*e.d,3):'—',num(e.x.range-e.x.spread-requiredBp,3),color(r.net),netPct(r.net),outcome(r.base)]}))+note('¹ Positive values favor the signal. ² Prior range minus spread and break-even move. Both are measured before entry.');
 if(early.length)out+='<details><summary>Earlier examples in this window · discovery only</summary>'+batchSummary(early)+'</details>';
 out+=title('Full batch from workstation export')+note('Optional · Run Export.cmd from the 9.0 folder and choose closed.csv. This reads the exported history in this tab only. It replaces the window for the table below. Stress pricing requires quote paths, so the CSV leaves it blank.')+'<input style="width:auto" aria-label="Load closed.csv" type=file id="batchCsv" accept=".csv">'+note(importMessage);
 if(importRows)out+=batchSummary(importRows)+'<button id="clearBatch">Clear file</button>';
 return out
}
function parseBatch(text){
 const lines=text.replace(/^\uFEFF/,'').trim().split(/\r?\n/),keys=lines.shift().split(',');
 const need=['id','signal_utc','family','direction','reference_net_usd','range','spread','persist','cross'];
 if(!need.every(k=>keys.includes(k)))throw Error('header');
 const records=[],seen=new Set();
 for(const line of lines){
  if(!line.trim())continue;
  const cells=line.split(','),get=k=>cells[keys.indexOf(k)];
  if(cells.length!==keys.length||seen.has(get('id'))||!/^\d+$/.test(get('id')))throw Error('record');
  seen.add(get('id'));
  const t=Date.parse(get('signal_utc'))/1000;
  if(!Number.isFinite(t))throw Error('time');
  if(t<batchStart||get('family')!=='Range fade')continue;
  const read=k=>{if(!get(k).trim()||!Number.isFinite(+get(k)))throw Error('value');return +get(k)};
  if(!['Long','Short'].includes(get('direction')))throw Error('direction');
  const e={d:get('direction')==='Long'?1:-1,x:{range:read('range'),spread:read('spread'),persist:read('persist'),cross:get('cross')===''?null:read('cross')}};
  records.push({mask:batchFilters.map(([,fn])=>fn(e)),net:read('reference_net_usd')})
 }
 return records
}
function bindBatch(){
 const input=$('batchCsv');if(!input)return;
 input.onchange=async()=>{
  const f=input.files[0];if(!f)return;
  try{
   if(f.size>25000000)throw Error('size');
   importRows=parseBatch(await f.text());importMessage='File snapshot · '+importRows.length+' forward Range Fade closes.'
  }catch{importRows=null;importMessage='Use an unedited 9.0 closed.csv up to 25 MB. Invalid or duplicate records were rejected.'}
  if(tab===7)render()
 };
 if($('clearBatch'))$('clearBatch').onclick=()=>{importRows=null;importMessage='';render()}
}
