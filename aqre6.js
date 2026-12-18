'use strict';
const AQRE6=(()=>{
 let data,seen,owner,failed=false,busy=false,gen=0,side=0,view=0,offset=0,metric=0;
 const host=()=>document.getElementById('aq6'),f=x=>Number.isFinite(x)?x.toLocaleString('en-US'):'—',pct=(a,b)=>b?(100*a/b).toFixed(1)+'%':'—',stamp=x=>Number.isFinite(x)&&x>0?new Date(x*1000).toLocaleString():'—',clock=x=>new Date(x*1000).toLocaleTimeString(),age=x=>Math.round(Date.now()/1000-x),dur=x=>!Number.isFinite(x)?'Estimating…':x<60?Math.max(0,Math.ceil(x))+'s':Math.ceil(x/60)+' min';
 const group=(id,labels,current)=>'<div class="sixBtns">'+labels.map((x,i)=>'<button type="button" data-six="'+id+'" data-i="'+i+'" aria-pressed="'+(i===current)+'">'+x+'</button>').join('')+'</div>';
 function graph(rows,seconds){
  if(rows.length<2)return '<p>Waiting for two observations.</p>';
  const ts=rows.map(x=>x[0]),v=rows.map(x=>x[1]),lo=Math.min(...v),hi=Math.max(...v),start=ts[0],span=ts.at(-1)-start;
  const points=rows.map(([t,x])=>[3+594*(t-start)/Math.max(1,span),hi===lo?54:8+92*(hi-x)/(hi-lo),t]);
  return '<div class="sixRow"><small>High '+f(hi)+'</small><b>Latest '+f(v.at(-1))+'</b></div><svg class="sixPlot" viewBox="0 0 600 108" preserveAspectRatio="none" role="img" aria-label="'+(seconds?'SOL USD, observed second closes':'Research progress')+'"><path stroke="currentColor" opacity=".12" d="M0 8H600M0 54H600M0 100H600"/><path d="'+points.map(([x,y,t],i)=>(!i||t-ts[i-1]>(seconds?1:360)?'M':'L')+x+' '+y).join(' ')+'" fill="none" stroke="var(--six)" stroke-width="2" vector-effect="non-scaling-stroke"/>'+points.map(([x,y,t],i)=>'<circle cx="'+x+'" cy="'+y+'" r="2.4" fill="var(--six)"><title>'+clock(t)+' · '+f(v[i])+'</title></circle>').join('')+'</svg><div class="sixRow"><small>'+stamp(start)+'</small><small>Low '+f(lo)+'</small><small>'+clock(ts.at(-1))+'</small></div>';
 }
 function table(head,rows){
  return '<div class="sixTable"><table><thead><tr>'+head.map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
 }
 function body(p){
  const m=p.models?.[side],trend=p.trend||[];
  if(!m)return '<p>Awaiting the first completed research pass.</p>';
  if(view===0){
   const labels=['Observed seconds','V3 outcomes','Replay starts','Paired tests'];
   return '<div class="sixRow"><small>'+f(p.files)+' files indexed · '+f(p.cases)+' replay starts per side</small><small>Paired forecasts '+f(trend.at(-1)?.[4])+'</small></div>'+group('metric',labels,metric)+graph(trend.map(r=>[r[0],r[metric+1]]),false)+'<p>Last '+trend.length+' changed snapshots · Counts cover the current sample. Overlapping delay tests count once per start.</p>';
  }
  if(view===1){
    const a=p.chart||[],end=Math.max(0,a.length-offset),rows=a.slice(Math.max(0,end-100),end);
    return '<div class="sixRow"><b>SOL / USD · 1s close</b>'+group('price',['Older','Latest'],offset?0:1)+'</div>'+graph(rows,true)+'<p>Last trade per observed second. Gaps are blank. Archive starts '+stamp(p.first)+'.</p>';
  }
  const sw=group('side',['Long','Short'],side);
  if(view===2){
    const names={0:'5s momentum',4:'30s compression',5:'Depth skew',6:'Trade flow',10:'Breakout'};
    const a=m.patterns||[],w=a.filter(r=>r[0]===0).reduce((n,r)=>n+r[3],0),l=a.filter(r=>r[0]===0).reduce((n,r)=>n+r[2],0);
    return sw+'<p>Feature frequency before '+f(w)+' wins and '+f(l)+' busts · recorded V3 trials</p>'+table(['Condition','Before wins','Before busts','Win / bust counts'],a.map(([j,v,b,g])=>[names[j]+' '+(j===4?(v?'yes':'no'):v===1?'↑':v===-1?'↓':'flat'),pct(g,w),pct(b,l),f(g)+' / '+f(b)]));
  }
  if(view===3){
    const a=m.timing,waits=[0,1,2,3,5,10],best=Math.max(...a.map(x=>x[1]));
    return sw+'<p>Extra wait after '+f(p.rules[0])+' ms base delay · '+f(a[0][2])+' starts excluded across all waits</p>'+table(['Extra wait','Win / bust','Target first','Observed rate'],a.map(([l,w],i)=>[waits[i]+'s'+(w===best&&best?' · highest':''),f(w)+' / '+f(l),pct(w,w+l),'<div class="sixTrack"><div style="width:'+(w+l?100*w/(w+l):0)+'%"></div></div>']))+'<p>Same resolved starts · 10 min limit · gaps over 20s excluded. Trials overlap. Highest historical rate is exploratory.</p>';
  }
  const grades=m.grades;
  return sw+'<p>Paired forecasts · probability ≥50% predicts target first. Lower Brier error is better.</p>'+table(['Regime','Cases','V3 accuracy','V6 accuracy','Change','Brier V3 / V6'],['All','Trend','Range','Fast','Other'].filter(k=>k!=='Other'||grades.Other).map(k=>{
    const [n,a,b,c,d]=grades[k]||[0];
    return [k,n,pct(a,n),pct(b,n),n?((b-a)*100/n).toFixed(2)+' pp':'—',n?(c/n).toFixed(4)+' / '+(d/n).toFixed(4):'—'];
  }))+'<p>'+(grades.All?'V6 adjusts the recorded V3 probability using prior matching outcomes.':'Waiting for recorded V3 probabilities and 10 earlier matching outcomes per group.')+' Historical replay only. No changes to live predictions.</p>';
 }
 function draw(){
  const el=host();if(!el)return;
  const p=data||{},stale=!seen||Date.now()-Date.parse(seen)>300000||age(p.at)>300;
  const phases={scan:'Scanning closed files',index:'Indexing trade files',patterns:'Reviewing prior patterns',timing:'Replaying entry delays',waiting:'Waiting for new data',empty:'Waiting for SOL trades',paused:'V6 paused',error:'Worker error · check error.log'};
  const state=failed?'HQ refresh failed':!data?'Awaiting workstation':stale?'Heartbeat overdue':phases[p.stage]||'Unknown stage';
  const detail=!data?(failed?'Retry or sign back in.':'Start the 6.0 workstation worker to connect.'):stale?'Last report '+stamp(p.at):['waiting','empty','error'].includes(p.stage)?'Next check in '+dur(p.next-Date.now()/1000):p.stage==='paused'?'Stopped':(p.total?f(p.done)+' / '+f(p.total)+' · ':'')+'Stage ETA '+dur(p.eta==null?null:p.eta-age(p.at));
  const stats=[['SOL trades',p.prints],['Observed seconds',p.seconds],['V3 outcomes',p.evidence],['Updated passes',p.runs]];
  el.innerHTML='<div class="sixRow"><div><small>AQRE 6.0 · Kraken research</small><h2>SOL Predictive Research</h2></div><button type="button" data-six="refresh">Refresh</button></div><div class="sixRow"><b>'+state+'</b><span>'+detail+'</span></div>'+
  (!stale&&p.total>0&&['index','timing'].includes(p.stage)?'<progress value="'+Number(p.done)+'" max="'+Number(p.total)+'"></progress>':'')+
  '<div class="sixStats">'+stats.map(([name,n])=>'<div><small>'+name+'</small><strong>'+f(n)+'</strong></div>').join('')+'</div>'+
  group('view',['Progress','1s replay','Patterns','Timing','V3 vs V6'],view)+'<div class="sixBody">'+body(p)+'</div>'+
  '<div class="sixRow"><small>Heartbeat '+stamp(p.at)+'</small><small>Last change '+stamp(p.completed)+' · '+f(p.duration)+' s</small></div>'+
  (p.last&&age(p.last)>600?'<p>Latest archived trade is over 10 minutes old. Check Sol Pulse recording.</p>':'');
 }
 function reset(){gen++;owner=seen=data=null;busy=failed=false;side=view=offset=metric=0;}
 async function refresh(){
  if(!host()||!session||busy||document.hidden)return;
  const id=gen;busy=true;
  try{
   const result=await request('/rest/v1/rpc/aqre6_read','POST',{},await token());
   if(id!==gen||owner!==session?.user?.id)return;
   data=result?.payload;seen=result?.seen;failed=false;
  }catch{if(id===gen)failed=true;}
  finally{if(id===gen){busy=false;draw();}}
 }
 let timer;
 function mount(){
  clearInterval(timer);if(!host()||!session)return;
  if(owner!==session.user.id){reset();owner=session.user.id;}
  host().onclick=e=>{
   const b=e.target.closest('[data-six]');if(!b)return;
   const i=Number(b.dataset.i);
   switch(b.dataset.six){case 'refresh':refresh();return;case 'price':offset=i?0:Math.min(offset+90,Math.max(0,(data?.chart?.length||0)-100));break;case 'view':view=i;break;case 'side':side=i;break;case 'metric':metric=i;break;}
   draw();host()?.querySelector('[data-six="'+b.dataset.six+'"][data-i="'+i+'"]')?.focus({preventScroll:true});
  };
  draw();if(!seen||Date.now()-lastPoll>10000)poll();
  timer=setInterval(()=>{if(!host())clearInterval(timer);else if(Date.now()-lastPoll>10000)poll()},12000);
 }
 let lastPoll=0;
 function poll(){lastPoll=Date.now();refresh();}
 return {mount,close(){clearInterval(timer);reset()}};
})();
