'use strict';
let lab91=null,seen91=null,error91='',focus91='A',winnerGroup='*',filter91='all';
const letters91=[...'ABCDEFGH'],ids91=Object.keys(catalog91),assets91=['SOL','BTC','ETH','XRP','ADA','LTC'];
const scope91='Leverage changes the simulated fills, costs, liquidation and exits. Rules can share a setup. Do not sum their P&L.';
const desc91=[
 'Range Fade near a recent extreme. A01 and A02 repeat the original persistence and venue tests on the new feed.',
 'Range Fade while both BTC and ETH moved against the SOL direction over 15s. B01–03 repeat the original timing tests.',
 'Price sweeps beyond the older range, then returns inside. Tests include speed of rejection, depth and leader direction.',
 'Top-of-book quantities, pressure and replenishment. These are proxies for absorption. Cancellations and trades can look identical.',
 'Momentum and pullback setups screened by adapted Elite and Extreme checks using rolling SOL returns, leader agreement and trend support. Needs one hour.',
 'Recent 10s range must expand at least 50% versus the prior 10s. Compares entry timing, breakout and exit rules.',
 'Filter candidate losses using information available at signal time. Compare net with control and check what skipped entries would have earned.',
 'Market proxy excluding SOL. The median uses BTC, ETH and at least two of XRP, ADA and LTC. All seven horizons must have valid returns. Consensus means at least five point in the trade direction.'
];
function receive91(c){
 error91='';
 if(c.status!=='fulfilled'){error91='9.1 refresh failed';return}
 const z=c.value?.data;
 if(!z){lab91=null;seen91=null;return}
 if(z.version!=='9.1'||!z.health||!Array.isArray(z.market)||!Array.isArray(z.wins)||!Array.isArray(z.recent)||!Number.isFinite(Date.parse(c.value.seen))||!ids91.every(k=>Number.isFinite(z.stats?.[k]?.net)&&Number.isInteger(z.stats[k].n))){
  error91='9.1 snapshot incomplete';return
 }
 lab91=z;seen91=Date.parse(c.value.seen)
}
function short91(){
 if(!lab91)return error91||'9.1 awaiting install or sync';
 const age=Math.floor((Date.now()-seen91)/1000);
 return (error91?error91+' · ':'9.1 ')+(age>120?'stale ':age< -10?'check clock ':lab91.at-lab91.health.last>10?'SOL waiting ':'synced ')+age+'s ago'
}
function original91(){return note('Original 9.0 rolling comparison. Open Batches A–H for the new cumulative worker.')+'<button data-tab="9">View all batches</button>'}
function groupIds(letter){return ids91.filter(k=>letter==='*'||k[0]===letter)}
function ready91(){return lab91?.market.filter(x=>x[2]!=null&&x[1][0]!=null).length||0}
function summary91(){
 const h=lab91?.health;
 return '<section><strong>PAPER LAB　 /　 A–H</strong>'+title('160 strategies · up to 15 leverage levels')+note(progress92())+note('Showing '+selected92+'× · 9.1 supplies signals and market data.')+(h?
 cards(['Reporting',Object.keys(lab91.stats).length+' / 160'],['With closes',ids91.filter(k=>lab91.stats[k].n).length],['Positive net',ids91.filter(k=>lab91.stats[k].net>0).length],['Market windows',ready91()+' / 7'])+note(short91()+' · '+h.scans+' scans · '+h.resolved+' resolved setup groups · '+h.gaps+' SOL gaps'):
 note('Waiting for the separate 9.1 Windows worker. Older results remain available below.'))+'<button data-tab="9">Explore A–H</button> <button data-tab="2">Winners</button></section>'
}
function market91(){
 const h=lab91?.health,rows=lab91?.market||[];
 const labels=['1s','5s','10s','1m','5m','10m','1h'];
 return title('H · Market direction')+note(desc91[7])+
 table('Window|SOL bp|Median ex-SOL|Up / valid|BTC|ETH|XRP|ADA|LTC',labels.map((label,i)=>{
  const row=rows[i],r=row?.[1]||[],n=row?.[4]||0;
  return [label,num(r[0]),num(row?.[2]),n?r.slice(1).filter(x=>x>0).length+' / '+n:'—',...assets91.slice(1).map((_,j)=>num(r[j+1]))]
 }))+(h?note('Quote ages at sync · '+Object.entries(h.ages).map(([k,v])=>k+' '+(v==null?'missing':num(v,1)+'s')).join(' · ')+'. Continuous SOL '+num(h.continuous/60,1)+' min. Longer windows rebuild after restart or SOL feed gaps.'):'')
}
function status91(k){
 if(!lab91)return 'Awaiting sync';
 const h=lab91.health,s=lab91.stats[k];
 if(lab91.at-h.last>10)return 'SOL stale';
 if(h.pending[k])return 'Tracking';
 if(k[0]==='E'&&h.continuous<3600)return 'Warming';
 if(k[0]==='H'&&ready91()<7)return 'Waiting for market';
 return s.n?'Scoring':s.seen?'No fill yet':'Scanning'
}
function winnerLabel91(){
 const amount=window.sizePreview.amount;
 return amount===10?'Recorded at $10 per trade · 100×.':'Projected at '+usd(amount)+' per trade · 100×. Linear scaling of $10 outcomes. No new fills, slippage or balance checks.';
}
function leaderboard91(keys,onlyWinners=false){
 const factor=window.sizePreview.amount/10;
 const money=n=>color(n*factor);

 const stats=lab91?.stats;
 const sorted=keys.slice();
 if(onlyWinners)sorted.sort((a,b)=>stats[b].net-stats[a].net);
 return table('Rule|'+(factor===1?'Net':'Projected net')+'|Net %|Closed|Wins|+1 bp/side|+3 bp/side|Excl. best|Max DD|Liquidations|Control|Skipped net|Net %|Filtered|Missing|No fill|Status|Entry|Exit',sorted.map(k=>{
 const r=catalog91[k],s=stats?.[k],n=s?.n;
 return ['<b style="font-size:14px">'+k+' · '+esc(r.name)+'</b>',n?money(s.net):'—',n?netPct(s.net):'—',s?n:'—',n?rate(s.w,n):'—',n?money(s.stress):'—',n?money(s.severe):'—',n>1&&s.best>0?money(s.net-s.best):'—',n?usd(s.dd*factor):'—',s?.bust??'—',s?.seen>s?.missing?money(s.control):'—',s?.filtered?money(s.rejected):'—',s?.filtered?netPct(s.rejected):'—',s?.filtered??'—',s?.missing??'—',s?.missed??'—',status91(k),(r.pull?'Pull '+r.pull+' bp + ':'')+r.delay+'s',exits[r.policy]]
 }))
}
function recent91(key,letter,win){
 const a=[];
 for(const row of (lab91?.[key]||[]).slice().reverse()){
  const picks=(win?row[4]:[...row[4],...row[5]]).filter(([k])=>catalog91[k]&&(letter==='*'||k[0]===letter));
  for(const [k,n,w] of picks)a.push(['#'+Number(row[0])+' · '+stamp(row[1]),esc(k),row[2]>0?'Long':'Short',esc(row[3]),color(n*window.sizePreview.amount/10),netPct(n),esc(({cost:'Costs',gave:'Gave back gain',never:'Never positive',flat:'Flat',win:'Win'})[w]||'Other')])
 }
 return table('Signal UTC|Rule|Side|Regime|'+(window.sizePreview.amount!==10?'Projected net':'Net')+'|Net %|Outcome',a)
}
function tabs91(kind,active,all=false){
 return '<nav>'+(all?['*',...letters91]:letters91).map(k=>'<button data-'+kind+'="'+k+'" aria-pressed="'+(k===active)+'" class="'+(k===active?'on':'')+'">'+(k==='*'?'All':k)+'</button>').join('')+'</nav>'
}
function labView91(){
 const h=lab91?.health,idx=letters91.indexOf(focus91);
 let html=title('A–H · cumulative paper results')+note(label92())+note(scope91)+note(short91());
 if(h)html+=cards(['Uptime',num(h.uptime/3600,2)+' h'],['Tracking rules',Object.keys(h.pending).length],['Interrupted groups',h.interrupted],['SOL gaps',h.gaps],['Restarts',h.restarts],['Market windows',ready91()+' / 7']);
 else html+=note('The catalog is available before installation. Closed counts begin when the paired 9.1 worker sends its first report.');
 html+=table('Batch|Rules|Closed ≥1|Positive|Positive +1 bp|Tracking',letters91.map((k,i)=>{
 const keys=groupIds(k),count=fn=>h?keys.filter(j=>fn(lab91.stats[j],j)).length:'—';
 return ['<button data-group="'+k+'">'+k+' · '+groups91[i]+'</button>',keys.length,count(s=>s.n),count(s=>s.net>0),count(s=>s.stress>0),count((s,j)=>h.pending[j])]
 }));
 html+='<div id="strategyList">'+tabs91('group',focus91)+title(focus91+' · '+groups91[idx])+note(desc91[idx]);
 if(focus91==='H')html+=market91();
 html+=compare92()+leaderboard91(groupIds(focus91))+note('Control replays the same available opportunities without the filter at 2s entry and 60s hold. Skipped net is the control result on filtered entries. A dash means no observation.')+'</div>';
 if(h)html+=title('Recent decisions · '+focus91)+recent91('recent',focus91,false);
 return html
}
function winners91(){
 const a=groupIds(winnerGroup).filter(k=>pass101(lab91?.stats[k])),passing=a.filter(k=>lab91.stats[k].stress>0&&lab91.stats[k].net>lab91.stats[k].best);
 return lab103(true)+lab102(true)+lab101(true)+winner10()+'<section id="win91">'+title('Winners · batches A–H')+note(label92()+' Shared signals can appear on several rows.')+tabs91('winner',winnerGroup,true)+(filter101==='All positive'?compare92():'')+(lab91?
 cards(['Positive rules',a.length],['Positive under both tests',passing.length])+note('Both tests require positive net with 1 extra bp per side and, separately, after removing the largest win. These are diagnostic checks only.')+
 '<button data-screen="all" class="'+(filter91==='all'?'on':'')+'">All positive</button> <button data-screen="stress" class="'+(filter91==='stress'?'on':'')+'">Both tests</button>'+leaderboard91(filter91==='all'?a:passing,true)+ (filter101==='All positive'?title('Recent winning trades · including net-negative rules')+recent91('wins',winnerGroup,true):''):note('Awaiting 9.1 sync. Earlier results remain below.'))+'</section>'
}
document.addEventListener('click',e=>{
 const z=e.target.dataset;
 if(z.group)focus91=z.group;else if(z.winner)winnerGroup=z.winner;else if(z.screen)filter91=z.screen;else return;
 render();$(z.group?'strategyList':'win91')?.scrollIntoView({block:'start'})
});
