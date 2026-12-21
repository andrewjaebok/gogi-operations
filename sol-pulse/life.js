'use strict';
let family82=0,lifeData=null;
const by82=id=>document.getElementById(id);
function trace82(a,money){
 if(!a?.[0])return '<p>Lifecycle measurements start with the first 8.2 close.</p>';
 const n=a[0];
 return `<p>8.2 · ${n} closes · Average peak ${money(a[1]/n)} · Average trough ${money(a[2]/n)} · Average peak to exit ${money(a[3]/n)} · Held ${(a[8]/n).toFixed(1)}s on average</p>
 Losses · ${a[4]} liquidations · ${a[5]} positive price move but negative net · ${a[6]} gave back a gain · ${a[7]} never positive<br>`;
}
[...by82('view').children].forEach((b,i)=>b.onclick=()=>{
 by82('mainAccounts').hidden=!!i;by82('study').hidden=!i;
 [...by82('view').children].forEach((x,j)=>x.setAttribute('aria-pressed',i===j));
});
function renderLife(data,names,levs,money,clr){
 const life=data?.life,summary=by82('summary82'),content=by82('content82'),nav=by82('fam');
 if(!life){summary.textContent=data?'8.1 connected. Install the combined 8.2 update for lifecycle data.':'Waiting for the combined worker. Lifecycle results appear after paper setups.';return}
 if(!nav.children.length)names.forEach((n,i)=>{const b=document.createElement('button');b.textContent=n;b.onclick=()=>{family82=i;render()};nav.append(b)});
 [...nav.children].forEach((b,i)=>b.setAttribute('aria-pressed',family82===i));
 const f=family82,s=life.families[f],cal=life.calibration;
 const num=x=>Number.isFinite(x)?x:'—',usd=x=>'<span class="'+clr(x)+'">'+money(x)+'</span>';
 const table=(heads,rows)=>'<div class="scroller"><table><thead><tr>'+heads.map(v=>'<th>'+v+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
 const labels=['15s','30s','60s','120s','Trail','Stop','Adaptive'];
 summary.textContent=life.accepted+' family setups · '+life.waiting+' paths collecting · '+life.incomplete+' incomplete paths excluded';
 const selected=s.choice==null?'Learning':s.choice<0?'Skip':levs[Math.floor(s.choice/7)]+'× '+labels[s.choice%7];
 let html=`<p>${names[f]} · ${num(s.n)} completed paths. Each accepted family setup counts once, using the immediate entry with modeled latency. This research runs separately from account P&amp;L.</p>
 <article><strong>Exit comparison</strong><p>Net P&amp;L on identical entries, with simulated fees. Paths need 190 seconds of follow-up.</p>
 ${table(['Leverage',...labels.flatMap(k=>[k,'Net %'])],levs.map((l,i)=>[l+'×',...s.exits[i].flatMap(x=>[usd(s.n?x:null),netPct(s.n?x:null)])]))}</article>
 <article><strong>Forward test</strong><p>The first 20 completed paths train the selector. It chooses the best net per unit of leverage among alternatives profitable in both halves, then holds that choice for 10 setups. A skip counts as $0.</p>
 ${table(['Last selection','Tests','Selected net','Net %','100× baseline','Net %'],[[selected,num(s.tests),usd(s.tests?s.net:null),netPct(s.tests?s.net:null),usd(s.tests?s.baseline:null),netPct(s.tests?s.baseline:null)]])}</article>
 <article><strong>Market conditions</strong><p>100× reference · Higher timeframe EMA direction when the setup fired. Open an account for its peak, trough and loss breakdown.</p>
 ${table(['Trend','Paths','Losses','Net','Net %'],['Up','Down','Mixed'].map(k=>{const v=s.regimes[k]||[0,0,0];return [k,num(v[0]),num(v[2]),usd(v[0]?v[1]:null),netPct(v[0]?v[1]:null)]}))}</article>
 <article><strong>Entry timing</strong><p>Average change from the original 100× entry across matched paths. Earlier entries use hindsight and are never traded.</p>
 ${table(['Shift','Earlier N','Earlier Δ','Later N','Later Δ'],Array.from({length:15},(_,i)=>{const a=s.offsets[14-i],b=s.offsets[16+i];return [(i+1)+'s',num(a[0]),usd(a[0]?a[1]/a[0]:null),num(b[0]),usd(b[0]?b[1]/b[0]:null)]}))}</article>
 <article><strong>Strategy overlap</strong><p>Same-direction signals on the same scan. Correlation uses up to 300 active five-minute windows and requires 10 shared windows with varying P&amp;L.</p>
 ${table(['Pair','Shared scans','Windows','Correlation'],life.correlations.map(([i,j,n,v])=>[names[i]+' / '+names[j],num(life.overlap[i][j]),num(n),num(v)]))}</article>
 <article><strong>Execution check</strong><p>Average simulated delay ${s.n?(s.lags/s.n).toFixed(2)+'s':'—'} · Adverse entry move ${s.n?'$'+(s.slip/s.n).toFixed(4):'—'} per SOL.</p>`;
 html+=cal.n?'<p>Jupiter · '+num(cal.n)+' matched observations · '+num(cal.rejected)+' skipped. Medians from the local calibration file.</p>'+table(['Entry cost/SOL','Exit cost/SOL','Fee','Latency'],[['$'+cal.medians[0].toFixed(4),'$'+cal.medians[1].toFixed(4),'$'+cal.medians[2].toFixed(2),num(cal.medians[3])+' ms']]):'<p>Jupiter calibration pending. '+(cal.error?'Check the local CSV format.':num(cal.rejected)+' invalid rows. No matched fills loaded.')+' Model assumptions remain unchanged.</p>';
 content.innerHTML=html+'</article>';
}
