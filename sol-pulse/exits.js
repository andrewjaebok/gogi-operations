'use strict';
function exitView(){
 const d=labPacket?.data;
 if(!d)return researchView(names[0],levels[0]);
 const labels=['15s','30s','60s','120s','Trail','Loss limit','Adaptive','Extra delay','Worse fills','Reverse'];
 const row=(label,cells,cls='')=>'<tr class="'+cls+'"><th scope="row">'+label+'</th>'+cells.map(x=>'<td>'+x+'</td>').join('')+'</tr>';
 const grid=(caption,cols,rows)=>'<div class="scroll"><table><caption>'+caption+'</caption><thead><tr>'+cols.map(x=>'<th scope="col">'+x+'</th>').join('')+'</tr></thead><tbody>'+rows+'</tbody></table></div>';
 const cash=v=>Number.isFinite(v)&&Math.abs(v)<.005?'$0.00':color(v);
 const summaries=[];
 const cards=levels.map((L,index)=>{
  const all=names.map(n=>d.stats?.[n+'/'+L]);
  const ready=all.filter(a=>a?.[0]>0&&a[1]?.length===10&&a[2]?.length===10&&a[1].every(Number.isFinite)&&a[2].every(Number.isFinite));
  const count=ready.reduce((s,a)=>s+a[0],0);
  const sum=(k,i)=>count?ready.reduce((s,a)=>s+a[k][i],0):undefined;
  const net=labels.map((_,i)=>sum(1,i)),diff=net[6]-net[3];
  summaries.push(row('<a id="jump'+L+'" href="#exit'+L+'">'+L+'× ↓</a>',[cash(net[3]),netPct(net[3]),cash(net[6]),netPct(net[6]),cash(diff),cash(net[8]),netPct(net[8])]));
  const results=labels.map((label,i)=>row(label,[cash(net[i]),netPct(net[i]),cash(net[i]/count),sum(2,i)??'—',cash(net[i]-net[3])],i===6?'total':'')).join('');
  const strategies=(title,idx)=>grid(title,['Strategy',...idx.flatMap(i=>[labels[i],'Net %'])],names.map((n,i)=>{
   const a=all[i];
   return row(n+(a?.[0]?'<small> · '+(+a[0])+'</small>':''),idx.flatMap(j=>[cash(a?.[1]?.[j]),netPct(a?.[1]?.[j])]));
  }).join(''));
  const risk=names.map((n,i)=>{
   const a=all[i];return row(n,[money(a?.[6]),money(a?.[3]/a?.[0]),money(a?.[4]/a?.[0]),a?.[0]?Math.round(a[7]/a[0])+'s':'—']);
  }).join('');
  const live=(d.active||[]).filter(x=>names.includes(x[1])&&x[5]?.[index]).map(([,n,side,t,p,variants])=>{
   const [mark,peak,low,action,closed]=variants[index];
   const state=({hold:'Hold',closing:'Closing',limit:'Loss exit',fade:'Fade',trail:'Trail',bust:'Liquidated',timer:'Timed'})[action]||'—';
   return row(n+'<small> '+(side===1?'Long':'Short')+' · '+dur(Math.max(0,d.last-t))+'</small>',[state,cash(closed??mark),netPct(closed??mark),money(peak),money(low)]);
  }).join('');
  const detail=names.map((n,i)=>{
   const a=all[i];return row(n,[cash(a?.[1]?.[6]-a?.[1]?.[3]),a?.[2]?.[6]??'—',a?.[8]??'—',cash(a?.[1]?.[6]/a?.[0])]);
  }).join('');
  return '<article class="lev" id="exit'+L+'"><div class="row"><h2>'+L+'×</h2><a id="up'+L+'" href="#exitOverview">All leverage ↑</a></div>'+
   '<p>'+count+' matched entries · '+ready.length+' strategies with results</p>'+
   grid('All exits and execution tests',['Exit','Net PnL','Net %','Per trade','Liq.','vs. 120s'],results)+
   strategies('Net PnL by strategy · entry count beside name',[3,4,5,6])+
   (live?grid('Tracking · excluded from totals',['Strategy','Status','Net mark or exit','Net %','Peak','Low'],live):'<p>No signals tracking.</p>')+
   '<details id="risk'+L+'"><summary id="toggle'+L+'">Fixed exits and execution tests by strategy</summary>'+
   strategies('Fixed exit PnL',[0,1,2,3])+strategies('Execution and direction PnL',[6,7,8,9])+'</details>'+
   '<details id="more'+L+'"><summary id="expand'+L+'">Adaptive risk and trade details</summary>'+
   grid('Adaptive results',['Strategy','vs. 120s','Liq.','Early exits','Per trade'],detail)+
   grid('Drawdown and average path',['Strategy','Max drawdown','Avg peak','Avg low','Avg hold'],risk)+'</details></article>';
 }).join('');
 return '<div class="performance exitgrid"><article class="compare" id="exitOverview"><h2>Adaptive vs. 120-second exits</h2>'+
 '<p>'+(+d.coverage?.verified||0)+' verified signals · '+(+d.coverage?.tracking||0)+' tracking. Each column uses the same verified 7.2 entries. Performance includes the longer 7.0 history.</p>'+
 grid('Net paper PnL after modeled fees',['Leverage','120s','Net %','Adaptive','Net %','Difference','Worse fills','Net %'],summaries.join(''))+
 '<p>Positive difference means the adaptive exit did better, even if both lost money. The worse-fill test moves each price 1¢ against you. Extra delay adds 3s to each leg. Liq. counts liquidations.</p></article>'+
 '<div class="leverage-grid">'+cards+'</div>'+method()+'</div>';
}
