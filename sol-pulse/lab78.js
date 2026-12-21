'use strict';
let report78,failed78=false,busy78=false;
const policies78={fixed:'120 seconds',adaptive:'Adaptive exit',scale:'Scale in',reentry:'Re-entry',aligned:'BTC + ETH agree',wait:'Wait 5 seconds',reverse:'Reverse'};
async function load78(){
 if(busy78||document.hidden||!host?.lab78)return;
 busy78=true;
 try{report78=await host.lab78();failed78=false}catch{failed78=true}
 finally{busy78=false;if(page===4||page===5)render()}
}
function lab78Health(){
 const d=report78?.data,age=now()-Date.parse(report78?.seen)/1000;
 const state=failed78?'Report unavailable · Results may be stale':!host?.lab78?'Open from the signed-in HQ':report78===undefined?'Checking connection':!d?'Waiting for installation':age>75?'Stale heartbeat':!d.last||now()-d.last>50?'Waiting for SOL prices':'Receiving SOL prices';
 return '<article><div class="row"><h2>7.8 worker</h2><span class="tag">'+state+'</span></div>'+
 (!d?'<p>Run the 7.8 installer once on the paired PC. Keep both existing workers running.</p>':
 '<p>Heartbeat '+dur(Math.max(0,age))+' ago · Uptime '+dur(d.uptime)+' · Restarts '+(+d.restarts||0)+' · SOL feed breaks '+(+d.gaps||0)+' · Reference resets '+(+d.refcuts||0)+'</p><p>Last trade at report · '+['SOL','BTC','ETH'].map(k=>{const t=k==='SOL'?d.last:d.feeds?.[k];return k+' '+(t?dur(Math.max(0,d.at-t))+' ago':'waiting')}).join(' · ')+'</p>')+'</article>';
}
function lab78View(){
 const d=report78?.data||{},stats=d.stats||{},count=+d.count||0,choice=String(d.choice||'warmup'),[lev,policy]=choice.split('/');
 const mode=choice==='skip'?'Skip this block':levels.includes(+lev)&&Object.hasOwn(policies78,policy)?(+lev)+'× '+policies78[policy]:'Collecting data';
 const active=d.active,pretty=x=>Number.isFinite(x)?x.toFixed(2)+' bp':'—';
 const grid=(k,i)=>levels.map(l=>stats[l+'/'+k]?.[i]),net=k=>grid(k,1).flatMap(v=>[color(v),netPct(v)]);
 const block=(label,rows)=>table(label,'Paper rule|'+levels.map(l=>l+'×'+(label==='Net PnL by leverage'?'|Net %':'')).join('|'),rows);
 let html='<div class="lab78"><p>Independent SOL reversal tests · $10 maximum per scenario · All six leverage levels</p>'+lab78Health();
 if(!report78?.data)return html+'<article><h2>What appears here</h2><p>After the first reversal settles, compare a single entry with scaling in, re-entry, a delayed entry and a reversed trade. The optimizer needs 80 complete cycles before its first forward test.</p></article></div>';
 html+='<div class="metrics">'+metric('Completed cycles',count)+metric('Current signal',active?(active.side===1?'Long':'Short'):'Scanning')+metric('Excluded cycles',+d.excluded||0)+metric('Optimizer',mode)+'</div>';
 if(active)html+='<div class="note">Signal at '+money(active.price)+' · '+dur(Math.max(0,d.last-active.at))+' elapsed · Prior move '+pretty(active.features?.move)+' · Rebound '+pretty(active.features?.bounce)+' · Testing '+(+active.leverage)+'× adaptive leverage</div>';
 html+=block('Net PnL by leverage',Object.entries(policies78).map(([k,name])=>[k==='adaptive',name,...net(k)]))+
 '<p>One cycle starts with a reversal and ends when every scenario settles. The agreement rule stays in cash unless BTC and ETH both confirm. Each two-leg test reserves $5 for the second leg.</p>'+
 block('Difference from a single adaptive entry',['scale','reentry','aligned','wait','reverse'].map(k=>[false,policies78[k],...grid(k,1).map((v,i)=>color(v-grid('adaptive',1)[i]))]))+
 '<p>Second legs filled across leverage settings · Scale in '+(+d.extras?.[0]||0)+' · Re-entry '+(+d.extras?.[1]||0)+'</p>';
 const row=(k,label)=>{const a=stats[k]||[];return [false,label,+a[0]||0,color(a[1]),netPct(a[1]),money(a[4])]};
 html+=table('Leverage and optimizer checks','Rule|Cycles|Net PnL|Net %|Max drawdown',[row('dynamic','Adaptive leverage'),row('500/adaptive','Fixed 500×'),row('optimizer','Optimizer · forward'),row('reference','500× · same window')])+
 '<p>Adaptive leverage starts at 500× and uses prior results from the same move size. '+(count<80?(80-count)+' more cycles before optimizer testing.':'The optimizer refreshes every 20 cycles. '+(+d.skips||0)+' forward cycles stayed in cash.')+'</p>'+
 table('BTC and ETH at entry · SOL 500×','Context|Cycles|Net PnL|Net %|Max drawdown',['aligned','mixed','opposed','missing'].map((k,i)=>row('context/'+k,['Both agree','Mixed','Both oppose','Missing prices'][i])))+
 block('Adaptive exit outcomes · cycle counts',[['positive','Positive'],['liquidation','Liquidated'],['giveback','Gave back $1+ peak'],['adverse','Never positive loss'],['smallLoss','Other loss'],['flat','Flat']].map(([k,label])=>[false,label,...levels.map(l=>+stats['reason/'+l+'/'+k]?.[0]||0)]))+
 '<details id="method"><summary>How these experiments work</summary><p>A reversal requires a prior 4 bp move, at least 1.5 bp recovery and confirming five-second trade flow. A scale-in tests adding once on strength. A re-entry needs renewed strength after the first exit. Delay and reverse use the same signal.</p><p>Leverage selection uses 20–40 prior cycles by move size. The optimizer ranks rules on 60 completed cycles, screens the winner on the next 20, then freezes it or stays in cash for 20 new cycles. The score subtracts half the drawdown and the largest winning cycle from net PnL.</p><p>Kraken prices, simulated fees and two-second delays approximate fills. Signals can overlap with other labs. No real orders, automatic promotion or changes to the other workers.</p></details></div>';
 return html;
}
