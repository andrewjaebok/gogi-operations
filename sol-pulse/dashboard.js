'use strict';
const $=id=>document.getElementById(id),views=['Overview','Accounts','Winners','Lifecycle','Simulator','Research','Archive','A · original','B · original','Batches A–H','Shadow lab','Variant lab','Labs','10.2 · C03','10.3 · Validation','10.4 · Research','10.5 · Validation'],sizes=[10,20,50,100,200,500,1000];
const esc=s=>String(s??'—').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';'),num=(n,k=2)=>Number.isFinite(n)?n.toFixed(k):'—',usd=n=>Number.isFinite(n)?(n<0?'−':'')+'$'+Math.abs(n).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2}):'—',color=n=>'<span class="'+(n<0?'down':n>0?'up':'')+'">'+usd(n)+'</span>',stamp=t=>new Date(t*1000).toISOString().slice(5,19).replace('T',' '),rate=(n,t)=>t?num(100*n/t,1)+'%':'—';
const title=t=>'<h2>'+esc(t)+'</h2>',note=t=>'<p>'+esc(t)+'</p>',cards=(...a)=>'<div class="cards">'+a.map(([k,v])=>'<article><small>'+esc(k)+'</small><b>'+v+'</b></article>').join('')+'</div>',table=(h,a)=>a.length?'<div class="scroll"><table><thead><tr>'+h.split('|').map(v=>'<th>'+esc(v)+'</th>').join('')+'</tr></thead><tbody>'+a.map(r=>'<tr>'+r.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>':note('No matching observations yet.');
const select=(id,k,a,v)=>'<label>'+k+'<select id="'+id+'">'+a.map(([x,y])=>'<option value="'+x+'" '+(x===v?'selected':'')+'>'+y+'</option>').join('')+'</select></label>',pairs=a=>a.map((x,i)=>[i,x]),input=(id,k,v,a)=>'<label>'+k+'<input required type=number step=any min=.01 max=100000000 id="'+id+'" value="'+v+'" list="'+id+'list"><datalist id="'+id+'list">'+a.map(x=>'<option value="'+x+'">').join('')+'</datalist></label>';
$('options').innerHTML=input('balance','Starting balance $',1000,[100,500,1000,5000,10000])+select('mode','Size rule',[['fixed','Fixed margin'],['pct','% of equity'],['risk','Equal risk']], 'fixed')+input('pct','Equity %',1,[1,2,5,10])+select('withdraw','Profits',pairs(['Retain','Withdraw']),0)+select('L','Leverage',levels.map(x=>[x,x+'×']),100)+select('family','Setup',[[-1,'All families'],...pairs(strategies)],-1)+select('policy','Exit',pairs(exits),0)+select('delay','Entry delay',[.5,1,2,3,5,10].map(x=>[x,x+'s']),2)+select('pull','Pullback',[0,.5,1,2,3,5].map(x=>[x,x+' bp']),0)+select('reverse','Direction',pairs(['Original','Reverse']),0)+select('extra','Execution',[[0,'Model'],[1,'+1 bp / side'],[3,'+3 bp / side'],[-1,'Paired fills']],0)+'<button>Apply</button>';
$('pct').max=100;
$('sizeBar').insertAdjacentHTML('beforeend','<div id="spBudget"><button type="button" id="fundAll" hidden>Cover all setups</button><span id="spCoverage" aria-live="polite"></span></div>');
$('spBudget').prepend($('balance').parentElement);
$('balance').setAttribute('form','options');
$('balance').onchange=()=>render();
$('balance').onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();e.target.blur()}};
$('fundAll').onclick=()=>{$('balance').value=$('fundAll').value;render()};
// Independent fixed-size fills. Track each committed margin until its simulated exit.
function independent(o){
 let net=0,need=0,settled=0,open=[],n=0;
 for(const e of events){
  if(o.family!==-1&&o.family!==e.f)continue;
  const z=replay(e,o.L,o.delay,o.policy,o.reverse,o.pull,o.extra,o.amount,o.cal);
  if(!z)continue;
  open=open.filter(a=>{if(a.e.t+a.end>e.t)return true;settled+=o.withdraw?Math.min(0,a.net):a.net;return false});
  open.push(z);need=Math.max(need,open.length*o.amount-settled);net+=z.net;n++
 }
 return {n,net,need:Math.ceil(need*100)/100}
}
function coverage(o,r){
 const button=$('fundAll'),msg=$('spCoverage');
 button.hidden=true;msg.textContent='';
 if(!events.length)return;
 let need=0,skips=r.skips;
 if(tab===1){
  skips=0;
  for(const L of levels)for(let family=0;family<4;family++){
   const a={...o,L,family};skips+=portfolio(events,a).skips;
   if(o.mode==='fixed')need=Math.max(need,independent(a).need)
  }
 }else if(o.mode==='fixed')need=independent(o).need;
 msg.textContent=skips?skips+' skipped for insufficient margin'+(tab===1?' across 36 scenarios.':'.'):'No skips for insufficient margin.';
 if(skips&&need>o.balance&&need<=1e8){button.hidden=false;button.value=need;button.textContent='Cover all setups · '+usd(need)+' balance'}
}

let d,prev,events=[],tab=0,chosen=null,query='',all=false,study=0,oldSeen,seen,err='',busy=false;
function opts(){
 const o={};for(let k of ['amount','balance','pct','L','family','policy','delay','pull','reverse','withdraw','extra'])o[k]=k==='amount'?window.sizePreview.amount:Number($(k).value);
 o.mode=$('mode').value;
 if(o.extra<0){o.cal=d?.cal?.medians;o.extra=0;if(o.cal)o.delay=o.cal[3]/1000}
 return o
}
function chart(a,margin){
 if(a.length<2)return note('Waiting for more points.');
 const v=a.map(x=>x[1]),lo=Math.min(...v),hi=Math.max(...v),x=t=>8+684*(t-a[0][0])/(a.at(-1)[0]-a[0][0]||1),y=q=>158-142*(q-lo)/(hi-lo||1);
 return '<svg viewBox="0 0 700 176" role="img" aria-label="Path from '+usd(v[0])+' to '+usd(v.at(-1))+'">'+(lo<0&&hi>0?'<path d="M8 '+y(0)+' h684" stroke="#728297" stroke-dasharray="4 5"/>':'')+'<polyline points="'+a.map(([t,q])=>x(t)+','+y(q)).join(' ')+'" stroke="#67e0c2" fill="none" stroke-width="2.6"/>'+a.map(([t,q])=>'<circle cx="'+x(t)+'" cy="'+y(q)+'" r="5" fill="transparent"><title>'+num(t,2)+' · '+usd(q)+' · '+(margin?netPct(q,margin):netPct(q-v[0],v[0],'balance')).replace(/<[^>]+>/g,'')+'</title></circle>').join('')+'</svg>'+note('Low '+usd(lo)+'　 /　 High '+usd(hi)+'　 /　 End '+usd(v.at(-1))+' · '+(margin?netPct(v.at(-1),margin):netPct(v.at(-1)-v[0],v[0],'balance')))
}
const metrics=r=>[r.done.length,r.done.length?color(r.net):'—',r.done.length?netPct(r.net,opts().balance,'balance'):'—',usd(r.dd),rate(r.done.filter(z=>z.net>0).length,r.done.length),r.skips,r.missed],cols='Closed|Net|Balance %|Max DD|Wins|No capital|No fill';
function overview(r){
 let h=d?.health;
 let a=title('Research activity')+(h?cards(['Completed setups',h.valid],['Families with closes',d.studies.filter(x=>x.n).length+' / 4'],['Tracking',h.live.length],['Scans',h.scans],['Gaps / interrupted',h.gaps+' / '+h.skipped],['Uptime',num(h.uptime/3600,2)+' h'],['Restarts',h.restarts]):note('Awaiting the 9.0 Windows worker. Install it alongside 8.2. After a minute of continuous SOL quotes, each qualifying setup needs another 145 seconds to resolve.'));
 if(prev){let s=Object.values(prev.stats);a+=title('8.2  /  original $10 accounts')+cards(['Reporting stats',s.length+' / '+prev.rules.length],['With closed trades',s.filter(z=>z.n).length],['Positive net',s.filter(z=>z.cost[0]>0).length],['Pending',Object.keys(prev.pending||{}).length])+note('Open Accounts for projections or use the 8.2 dashboard for the original research. Overlapping accounts can share a signal.')}
 if(!h)return a;
 let c=d.cal;
 return a+title('9.0  /  selected replay')+table(cols,[metrics(r)])+chart(r.curve)+title('Market coverage at last sync')+table('Venue|SOL age|BTC age|ETH age|Reconnects',['Kraken','Coinbase'].map((v,i)=>[v,...['SOL','BTC','ETH'].map(k=>h.ages[i+k]==null?'Missing':num(h.ages[i+k],1)+' s'),h.reconnect[i]]))+note('Unavailable samples · BTC / ETH / venue difference '+h.missing.join(' / ')+' of '+h.spread[0]+' • Spread mean / max '+num(h.spread[1]/h.spread[0])+' / '+num(h.spread[2])+' bp')+title('Jupiter calibration')+note((c.n?c.n+' matched pairs • Median adverse entry / exit USD per SOL '+num(c.medians[0],5)+' / '+num(c.medians[1],5)+' • Reported fee '+usd(c.medians[2])+' • '+num(c.medians[3],0)+' ms. Paired mode adds adverse medians and replaces entry delay. Fees remain modeled.':'Pending matched execution records. Using modeled fills only.')+' Rejected rows '+c.rejected+(c.error?' • File error':''))
}
function accounts(o){
 let a=title('9.0  /  independent paper scenarios')+note('Each cell starts with its own balance. The same market move can appear in multiple rows.');
 if(events.length){
 const grid=levels.flatMap(L=>strategies.map((k,family)=>{
 const c={...o,L,family},m=metrics(portfolio(events,c)),all=o.mode==='fixed'?independent(c):null;
 return [L+'×',k,m[0],m[1],m[2],...(all?[all.n?color(all.net):'—',all.n?netPct(all.net,o.amount):'—',all.n]:[]),...m.slice(3)]
 }));
 a+=note(grid.filter(row=>row[2]>0).length+' / 36 combinations have a completed replay with these settings. Counts share underlying setups.')+table('Leverage|Setup|'+(o.mode==='fixed'?'Closed|Account net|Balance %|All fills net|Net %|All fills|Max DD|Wins|No capital|No fill':cols),grid)
 }
 a+=title('8.2  /  quick projection at '+usd(o.amount)+' margin')+note('Scales the recorded $10 results linearly. Only the dollar amount applies here. No execution or balance replay.');
 if(!prev)return a+note('No 8.2 snapshot available.');
 return a+table('Account|Leverage|Setup|Tier|Closed|Win rate|Original net|Net %|Projected net|Net %|Projected DD',prev.rules.map(([f,l,k],i)=>{let s=prev.stats[i+1];return ['#'+(i+1),l+'×',strategies[f],['Moderate','Selective','Strict','Elite','Extreme'][k],s?.n||0,s?.n?rate(s.w,s.n):'—',s?.n?color(s.cost[0]):'—',s?.n?netPct(s.cost[0]):'—',s?.n?color(s.cost[0]*o.amount/10):'—',s?.n?netPct(s.cost[0]):'—',s?.n?usd(s.dd*o.amount/10):'—']}).sort((a,b)=>parseInt(a[1])-parseInt(b[1])))
}
function simulator(o,r){
 return title('Portfolio  /  settled equity including withdrawals')+cards(['Net',color(r.net)],['Balance %',r.done.length?netPct(r.net,o.balance,'balance'):'—'],['Available at end',usd(r.cash)],['Withdrawn',usd(r.paid)],['Lowest retained equity',usd(r.trough)],['Max drawdown',usd(r.dd)],['At high water',r.dd?r.recovered?'Recovered':'Below peak':'No drop'])+chart(r.curve)+note('Open positions reserve margin at signal time. Equity uses settled trades. '+(r.ruin?'Balance depleted. ':'')+r.skips+' skipped for capital • '+r.missed+' missing fills. Break-even uses the latest signal quote held at constant relative spread for a long.')+title('Fixed margin comparison')+table('Margin|All fills net|Net %|Account net|Balance %|Closed|No capital|Exposure|Break-even bp|Max DD|Wins|No fill',[...new Set([...sizes,o.amount])].sort((a,b)=>a-b).map(amount=>{const c={...o,amount,mode:'fixed'},a=independent(c),m=metrics(portfolio(events,c));return [usd(amount),a.n?color(a.net):'—',a.n?netPct(a.net,amount):'—',m[1],m[2],m[0],m[5],usd(amount*o.L),breakEven(o.L,events.at(-1).path[0],amount,o.extra,o.cal),m[3],m[4],m[6]]}))+title('Account rules')+table('Rule|'+cols,['fixed','pct','risk'].flatMap((mode,i)=>[false,true].map(withdraw=>[['Fixed','Percent','Equal risk'][i]+(withdraw?' · withdraw':' · retain'),...metrics(portfolio(events,{...o,mode,withdraw}))])))
}
function trades(r){
 let wins=r.done.filter(z=>z.net>0),loss=r.done.filter(z=>z.net<0);
 const avg=(a,k)=>{let b=a.map(z=>z.e.x[k]).filter(Number.isFinite);return num(b.reduce((v,n)=>v+n,0)/b.length)};
 return winnerReview(r)+title('Trade explorer')+'<input id=find placeholder="ID, date, setup, direction, exit…" value="'+esc(query)+'"> <button id=toggle>'+(all?'Winners only':'Include losses & flat')+'</button><div id=matches></div>'+title('Before entry  /  mean readings')+note('Price changes in bp. Depth in SOL. Persistence counts aligned intervals. Missing observations excluded.')+table('Signal|Winners ('+wins.length+')|Losses ('+loss.length+')',Object.keys(events[0].x).map(k=>[esc(k),avg(wins,k),avg(loss,k)]))
}
const openLink=z=>'<button data-id="'+Number(z.e.id)+'">#'+Number(z.e.id)+'</button>';
function matches(r){
 let a=r.done.slice().reverse().map(z=>[openLink(z),stamp(z.e.t),strategies[z.e.f],z.d>0?'Long':'Short',esc(z.e.regime),z.why,color(z.net),netPct(z.net,z.m),z.net]).filter(row=>(all||row.at(-1)>0)&&row.slice(0,6).join(' ').toLowerCase().includes(query.toLowerCase()));
 $('matches').innerHTML=table('Inspect|Signal UTC|Setup|Side|Regime|Exit|Net|Net %',a.map(z=>z.slice(0,-1)))
}
function lifecycle(r){
 let z=r.done.find(z=>z.e.id===chosen)||r.done.at(-1);
 if(!z)return note('No completed fills for this selection. Check available margin and entry conditions.');
 let e=z.e;
 return title('Trade lifecycle')+select('trade','Select a resolved path',r.done.slice().reverse().map(z=>[Number(z.e.id),'#'+Number(z.e.id)+' · '+stamp(z.e.t)+' · '+strategies[z.e.f]]),e.id)+title((z.d>0?'Long':'Short')+' / '+strategies[e.f]+' · '+e.regime)+cards(['Net',color(z.net)],['Net %',netPct(z.net,z.m)],['Peak',color(z.peak)],['Trough',color(z.low)],['Margin',usd(z.m)],['Close',z.why+(z.partial?' · partial':'')])+title('Net P&L from fill to close')+chart(z.trace,z.m)+table('Stage|Seconds from setup|SOL price',[['Signal',0,num(e.p,5)],['Entry',num(z.lag),num(z.entry,5)],['Final fill',num(z.end),num(z.exit,5)]])+title('Prior 60 seconds')+table('Metric|Reading',Object.entries(e.x).map(([k,v])=>[esc(k),num(v,3)]))+note('Frozen forward choice at signal · '+(e.pick||'Discovery'))
}
function overlap(){
 const a=strategies.map((_,i)=>new Map(events.filter(z=>z.f===i).map(z=>[z.t,replay(z,100,2,0,false,0,0,10)?.net])));
 let pairs=[];
 a.forEach((u,i)=>a.slice(i+1).forEach((v,k)=>{
 let b=[...u].filter(([t,x])=>Number.isFinite(x)&&Number.isFinite(v.get(t))).map(([t,x])=>[x,v.get(t)]),n=b.length;
 const sum=f=>b.reduce((s,[x,y])=>s+f(x,y),0),x=sum(x=>x),y=sum((x,y)=>y),rho=(n*sum((x,y)=>x*y)-x*y)/Math.sqrt((n*sum(x=>x*x)-x*x)*(n*sum((x,y)=>y*y)-y*y));
 pairs.push([strategies[i]+' / '+strategies[i+k+1],n,b.filter(([x,y])=>x===y).length,n>=5?num(rho,3):'—'])
 }));
 return title('Shared signals  /  recent paths')+table('Families|Same time|Identical net|Correlation ≥5 pairs',pairs)
}
function research(){
 let s=d.studies[study],a=s.test;
 let html=title('Walk-forward validation')+note('Lifetime studies use $10 margin. Reference is 100×, 2s entry, 60s hold. Each family ranks its last 20 resolved setups, then locks a choice for the next ten. Passing both training halves is required. Cash counts as zero. Settings above affect replay only.')+table('Family|Resolved|Last choice|Forward N|Cash|Unscored|Selected|Net %|Reference|Net %|Mean ± 95%*',d.studies.map((v,i)=>{let b=v.test;return [strategies[i],v.n,esc(v.selection||'Discovery'),b[0],b[5],v.unscored,b[0]?color(b[1]):'—',b[0]?netPct(b[1]):'—',b[0]?color(b[2]):'—',b[0]?netPct(b[2]):'—',b[0]>1?num(b[1]/b[0],4)+' ± '+num(b[6],4):'—']}))+note('*Approximate USD per opportunity under independence. Shared moves and strategy selection can overstate confidence. No profitability certification.')+select('study','Inspect family',pairs(strategies),study)+title(s.n<20?'Discovery · '+s.n+' / 20':'Forward evidence · '+a[0]+' scored')+'<progress value="'+Math.min(s.n,20)+'" max="20"></progress>'+note(s.count+' variants · '+d.health.failed+' historical nonpositive rules across families at ≥20 opportunities · Average reference entry '+num(s.lags[1]/s.lags[0])+' s')+title('Discovery leaderboard')+table('Variant|Opportunities|Nonzero|Wins|Net|Net %|Mean $|± 95%*',s.top.map(([k,n,v,w,c,h])=>[esc(k),n,c,w,color(v),n?netPct(v):'—',num(v/n,4),num(h,4)]));
 for(let [key,label] of [['grid','Timing, exits & stress'],['reasons','Loss diagnostics'],['patterns','Recurring conditions'],['effects','Indicator present (+) or absent (−)'],['regimes','Market regimes'],['sessions','Eight-hour sessions'],['days','Last 14 observed days']]){
 html+='<details><summary>'+label+'</summary>'+table('Group|N|Net|Net %|Mean $|Wins',Object.entries(s[key]).map(([k,[n,v,w]])=>[esc(k),n,color(v),n?netPct(v):'—',num(v/n,4),w??'—']))+'</details>'}
 return html+overlap()+title('Does BTC or ETH lead SOL?')+note('Pearson correlation of earlier one-second returns with SOL. At least 30 paired samples required. Correlation alone does not establish predictive value.')+table('Lead|BTC pairs|BTC r|ETH pairs|ETH r',d.leads[0].map(([n,v],i)=>[i+1+'s',n,num(v,4),d.leads[1][i][0],num(d.leads[1][i][1],4)]))
}
function render(){
 const wasOpen=$('feedDetails')?.open;
 const matrixOpen=$('matrix92')?.open;
 $('tabs').innerHTML=[0,16,15,14,13,12,2,1,3,4,5,6].map(i=>'<button data-tab="'+i+'" class="'+(i===tab||i===12&&[9,10,11].includes(tab)?'on':'')+'">'+views[i]+'</button>').join('');
 $('settings').hidden=[2,5,6,7,8,9,10,11,12,13,14,15,16].includes(tab);
 $('sizeBar').hidden=[5,6,7,8].includes(tab);
 $('spBudget').hidden=tab===2||tab===9||tab===10||tab===11||tab===12||tab===13||tab===14||tab===15||tab===16;
 $('labNav').innerHTML=[9,10,11,12,13,14,15,16].includes(tab)?'<nav aria-label="Lab views">'+[12,16,15,14,13,9,10,11].map(i=>'<button data-tab="'+i+'" class="'+(i===tab?'on':'')+'">'+(i===12?'All strategies':views[i])+'</button>').join('')+'</nav>':'';
 if(tab===2){$('labFilters').hidden=false;$('labFilters').innerHTML=range101();$('leverage92').hidden=false;winRender();return}
 draw92();
 window.sizePreview.describe($('mode').value,tab);

 const o=opts(),v=$('view');
 $('brief').textContent='Edit replay  ·  '+(o.mode==='pct'?o.pct+'% equity':usd(o.amount)+(o.mode==='risk'?' risk':' margin'))+'  /  '+usd(o.balance)+' balance  /  '+o.L+'×  /  '+(strategies[o.family]||'All setups')+'  /  '+exits[o.policy]+'  /  '+o.delay+'s'+(o.reverse?' · reversed':'')+'  /  '+$('extra').selectedOptions[0].text;
 if(tab===16){$('sizeHint').textContent='10.5 · Dollar previews scale linearly from a $10 maximum per signal.';v.innerHTML=lab105();return}
 if(tab===15){$('sizeHint').textContent='10.4 · Linear previews from $10 maximum margin per signal.';v.innerHTML=lab104();return}
 if(tab===14){$('sizeHint').textContent='10.3 · Dollar previews scale from a $10 maximum per signal.';v.innerHTML=lab103();return}
 if(tab===13){$('sizeHint').textContent='10.2 · Linear dollar preview from $10 paper fills.';v.innerHTML=lab102();return}
 if(tab===12){$('sizeHint').textContent='All labs · dollar preview based on $10 paper fills.';v.innerHTML=combinedLab();return}
 if(tab===11){v.innerHTML=lab101();return}
 if(tab===10){v.innerHTML=lab10();return}
 if(tab===9){v.innerHTML=labView91();if(matrixOpen&&$('matrix92'))$('matrix92').open=true;return}
 if(tab===8){v.innerHTML=original91()+bPage();return}
 if(tab===7){v.innerHTML=original91()+batchPage();bindBatch();return}
 if(tab===6){v.innerHTML=title('Original A and B · 9.0')+note('These rolling comparisons still use the 9.0 feed. Their original cutoff dates and results remain separate.')+'<button data-tab="7">Original A</button> <button data-tab="8">Original B</button>'+title('Historical workspaces')+note('Existing workers and records stay separate. Each dashboard reads its own original results.')+[['v82','8.2 · Lifecycle'],['v80','8.0 · Lower leverage'],['v79','7.9 · Selective'],['archive','7.0 – 7.8 · Classic, research & exits']].map(([p,k])=>'<a href="'+p+'.html?v=1001">'+k+' ↗</a>').join('');return}
 if(tab===5){v.innerHTML=d?research():note('Research will appear after the 9.0 worker syncs.');return}
 $('fundAll').hidden=true;$('spCoverage').textContent='';
 if(!$('options').checkValidity()||($('extra').value==='-1'&&!o.cal)){v.innerHTML=(tab===0?summary91():'')+note('Check the sizing inputs. Paired fills require valid local Jupiter rows.');$('settings').open=true;return}
 const r=portfolio(events,o);
 coverage(o,r);
 const all=o.mode==='fixed'&&events.length&&tab!==1?independent(o):null;
 const info=all&&r.skips?cards(['Account net · '+r.done.length+' fills',r.done.length?color(r.net):'—'],['Balance %',r.done.length?netPct(r.net,o.balance,'balance'):'—'],['All fills net · '+all.n+' fills',all.n?color(all.net):'—'],['Net %',all.n?netPct(all.net,o.amount):'—']):'';

 v.innerHTML=info+(o.mode==='fixed'&&events.length&&(tab===1||r.skips||tab===4)?note('Account net respects available capital. All fills net replays every fill independently at the chosen margin, including trades the account could not fund.'): '')+note('Replay window · '+events.length+' recent resolved setups'+(events.length?' from '+stamp(events[0].t)+' to '+stamp(events.at(-1).t):'')+' • Full 9.0 history stays on the workstation.')+(tab===0?overview(r):tab===1?accounts(o):!events.length?note('Waiting for completed 9.0 paths. Existing results are under Accounts and Archive.'):tab===2?trades(r):tab===3?lifecycle(r):simulator(o,r));
 if(tab===0)v.insertAdjacentHTML('afterbegin',overview105()+overview104()+overview103()+overview102()+continuityPanel()+'<section><strong>10.1　 /　 12 VARIANTS · 180 COMPARISONS</strong><p id="health101">'+esc(status101())+'</p><button data-tab="11">Open variant lab</button></section>'+summary91());
 if(wasOpen&&$('feedDetails'))$('feedDetails').open=true;
 if($('find')){$('find').oninput=e=>{query=e.target.value;matches(r)};matches(r)}
}
document.addEventListener('click',e=>{let b=e.target.dataset;if(b.tab!=null)tab=+b.tab;else if(b.id!=null){chosen=+b.id;tab=3}else if(e.target.id==='toggle')all=!all;else return;render();window.scrollTo(0,0)});
$('view').onchange=e=>{if(['winSearch','winStress','batchCsv'].includes(e.target.id))return;if(e.target.id==='trade')chosen=+e.target.value;else if(e.target.id==='study')study=+e.target.value;render()};
$('options').onchange=render;$('options').onsubmit=e=>{e.preventDefault();render();$('settings').open=false};
function heartbeat(){
 const age=s=>Math.floor((Date.now()-Date.parse(s))/1000);
 $('status').textContent=short91()+'   /   '+(seen?'9.0 '+(age(seen)>120?'stale':'synced')+' · '+age(seen)+'s ago'+(d.at-d.health.last>10?' · SOL waiting':''):'9.0 awaiting sync')+(oldSeen?'   /   8.2 '+(age(oldSeen)>120?'stale ':'')+age(oldSeen)+'s ago':'');
 if($('health10'))$('health10').textContent=status10();
 if($('health105'))$('health105').textContent=status105();
 if($('health104'))$('health104').textContent=status104();
 if($('health103'))$('health103').textContent=status103();
 if($('health102'))$('health102').textContent=status102();
 if($('health101'))$('health101').textContent=status101();
 if($('progress92'))$('progress92').textContent=progress92();
 $('warn').textContent=err;if(err.startsWith("Open SOL"))$('status').innerHTML='<a target="_top" href="../?sol=open">Open HQ ↗</a>'
}
async function refresh(){
 if(busy)return;busy=true;err='';
 try{
 let host=window.parent.solPulseHost;
 if(!host){$("warn").innerHTML='';err='Open SOL Pulse from the signed-in workspace.';$('status').innerHTML='<a target="_top" href="../?sol=open">Open HQ ↗</a>';return}
 refreshShadows(host);refresh101(host);refresh102(host);refresh103(host);refresh104(host);refresh105(host);
 let [a,b,c,z92,feed]=await Promise.allSettled([host.lab90(),host.lab81(),host.lab91?.(),host.lab92?.(revision92()),host.research?.()]);
 feedFailed=feed.status==='rejected';
 if(!feedFailed)feedPacket=feed.value||null;
 lab91=source91;receive91(c);await receive92(z92);
 if(b.value?.data){prev=b.value.data;oldSeen=b.value.seen}else if(b.status==='fulfilled'){prev=oldSeen=null}
 if(a.status==='rejected'||b.status==='rejected')err='Some snapshots could not refresh. Check sign-in and snapshot ages.';
 if(a.value?.data){
 let z=a.value.data;
 if(z.history!==d?.history){const bytes=Uint8Array.from(atob(z.history),c=>c.charCodeAt(0));events=JSON.parse(await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).text())}
 d=z;seen=a.value.seen
 }else if(a.status==='fulfilled'){events=[];d=seen=null}
 }catch(e){err='Snapshot unavailable. Check connection and use an up-to-date browser.'}
 finally{busy=false;heartbeat();if(document.activeElement?.id!=='find')render()}
}
window.sizePreview.connect(()=>{$('mode').value='fixed';render()});$('refresh').onclick=refresh;render();refresh();setInterval(()=>{if(!document.hidden)refresh()},45000);setInterval(heartbeat,5000);
$('home').onclick=()=>window.parent.solPulseHost?window.parent.solPulseHost.close():location.assign('../');
