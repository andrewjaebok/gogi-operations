'use strict';
const SolStudy=(()=>{
// Development reference: median 10000*(high-low)/open on 128814 nonempty
// Q1 2026 SOL minutes in AQRE Core / research/check/2026Q1SOL.csv.
const median=5.872680291284609;
const num=x=>Number.isFinite(x)?x.toLocaleString():'—';
const time=t=>Number.isFinite(t)?new Date(t*1000).toLocaleString():'—';
const pct=x=>Number.isFinite(x)?(100*x).toFixed(1)+'%':'—';
function analyze(data){
 const {sets,version,rules}=data;
 if(version!=='sol-study-1'||!sets||!rules)throw Error('Select SOL-study.json from the Windows export.');
 const {target_bp:tp,bust_bp:sl,delay_ms:ms}=rules;
 if(![tp,sl,ms].every(Number.isFinite)||tp<=0||sl<=0||tp>=1000||sl>=1000||ms<0||ms>=60000)throw Error('Invalid simulation rules.');
 const parts=[sets.history||[],sets.ticks||[]];
 let last=0,first=0,total=0;
 for(const ticks of parts){
  if(!Array.isArray(ticks)||ticks.length>150000)throw Error('Unsupported trade window.');
  for(const r of ticks){
   if(!Array.isArray(r)||r.length!==2||!r.every(Number.isFinite)||r[0]<last||r[0]<1e9||r[0]>1e10||r[1]<=0)throw Error('Invalid or unordered prices.');
   last=r[0];if(!first)first=last;total++;
  }
 }
 if(total<2)throw Error('More trades needed.');
 if(sets.history?.length&&sets.ticks?.length&&sets.history.at(-1)[0]>=sets.ticks[0][0])throw Error('Overlapping sources');
 const split=first+(last-first)*.7, sides=[];
 for(const side of [1,-1]){
  const base={},extra={},bins=[[0,0],[0,0]];
  let skipped=0,train=0,n=0,a=0,b=0;
  for(const rows of parts){
   // Separate catch-up and recorded clocks. Only the first observation
   // at each eligible second can start a case. No concurrent paths per side.
   let start=0,back=0,next=0;
   for(let i=1;i<rows.length;i++){
    const [t,p]=rows[i];
    if(t-rows[i-1][0]>20)start=back=i;
    while(start<i&&rows[start+1][0]<=t-60)start++;
    while(back<i&&rows[back+1][0]<=t-5)back++;
    if(t<next||t-rows[start][0]<60||t-rows[start][0]>65||t-rows[back][0]<5||t-rows[back][0]>10)continue;
    next=Math.floor(t)+1;
    const m=Math.sign(p-rows[back][1]);
    let hi=p,lo=p;
    for(let k=start;k<=i;k++){hi=Math.max(hi,rows[k][1]);lo=Math.min(lo,rows[k][1]);}
    const vol=Number((hi-lo)/rows[start][1]*10000>=median),key=m+'/'+vol;
    let j=i+1;
    while(j<rows.length&&rows[j][0]<t+ms/1000&&rows[j][0]-rows[j-1][0]<=20)j++;
    if(j>=rows.length){skipped++;break;}
    const [fill,entry]=rows[j];
    if(fill-t-ms/1000>10||fill<t+ms/1000||fill-rows[j-1][0]>20){skipped++;next=fill+1;continue;}
    let y=null,end=fill;
    for(let k=j+1;k<rows.length;k++){
     end=rows[k][0];
     if(end-fill>=600||end-rows[k-1][0]>20)break;
     const move=side*(rows[k][1]/entry-1)*10000;
     if(move>=tp||move<=-sl){y=Number(move>=tp);break;}
    }
    next=end+1;
    if(y===null||(t<split&&end>=split)){skipped++;continue;}
    if(t<split){
     train++;
     for(const [map,id] of [[base,m],[extra,key]]){
      const v=map[id]??=[0,0];v[0]+=y;v[1]++;
     }
    }else{
     const [wins,count]=base[m]||[0,0], [w,c]=extra[key]||[0,0];
     const q=(wins+1)/(count+2),r=(w+20*q)/(c+20);
     a+=(q-y)**2;b+=(r-y)**2;n++;
     bins[vol][0]+=y;bins[vol][1]++;
    }
   }
  }
  sides.push({train,n,bins,skipped,base:n&&train?a/n:null,aug:n&&train?b/n:null});
 }
 return {total,first,last,split,sides,tp,sl,ms};
}
let report=null,station=null,operation=null,owner=null,epoch=0,busy=false,error='',note='',hidden=false,checked=0;
const element=()=>document.getElementById('aq-sol-study');
function chart(rows){
 const a=rows.filter(x=>Array.isArray(x)&&Number.isFinite(x[0])&&Number.isFinite(x[4])).slice(-180);
 if(a.length<2)return '<p>Waiting for one-second observations.</p>';
 const high=Math.max(...a.map(x=>x[4])),low=Math.min(...a.map(x=>x[4])),end=a.at(-1)[0],begin=a[0][0];
 const points=a.map(([t,,,,p],i)=>[4+592*(t-begin)/Math.max(1,end-begin),high===low?40:7+66*(high-p)/(high-low),t]);
 return '<svg style="width:100%;height:80px;display:block" viewBox="0 0 600 80" preserveAspectRatio="none" role="img" aria-label="SOL observed one-second closes in the latest station summary"><path stroke="currentColor" opacity=".13" d="M0 7H600M0 40H600M0 73H600"/><path stroke="#269d89" stroke-width="2" fill="none" vector-effect="non-scaling-stroke" d="'+points.map(([x,y,t],i)=>(!i||t-points[i-1][2]>=6?'M':'L')+x+' '+y).join(' ')+'"/>'+points.map(([x,y])=>'<circle r="1.6" fill="#269d89" cx="'+x+'" cy="'+y+'"/>').join('')+'</svg><small>'+num(end-begin)+' seconds · $'+num(low)+' – $'+num(high)+' · gaps ≥6s shown as breaks</small>';
}
function recentRange(rows){
 if(!Array.isArray(rows)||!rows.length)return '—';
 const end=rows.at(-1)[0],r=rows.filter(x=>x[0]>end-60);
 if(!r.length||end-r[0][0]<54||r.some((x,i)=>i&&x[0]-r[i-1][0]>20))return 'Sparse';
 const v=(Math.max(...r.map(x=>x[2]))-Math.min(...r.map(x=>x[3])))/r[0][1]*10000;
 return Number.isFinite(v)?v.toFixed(2)+' bp · '+(v>=median?'active':'quiet'):'—';
}
function view(){
 if(hidden)return '<button class="aq-link" type="button" data-study="show">Show SOL history study</button>';
 const r=station?.summary,d=r?.delays,op=operation?.data,w=op?.workload_confirmed;
 const age=Date.now()-Date.parse(station?.seen);
 const recent=Date.now()-Date.parse(operation?.received_at);
 const mode=recent>=-10000&&recent<900000?(w?.active_profile==='Collection Only'&&w.parallel_workers===0?'Collection only · 0 research workers':w?.active_profile==='Paused'?'Paused':w?.parallel_workers>0?'Research enabled':'Unconfirmed'):'Awaiting AQRE status';
 const metric=(v,s)=>'<div><strong style="display:block;font-size:1.08rem">'+v+'</strong><small>'+s+'</small></div>';
 const grid=html=>'<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,150px),1fr));gap:14px;margin:14px 0">'+html+'</div>';
 const file=report?'<div style="border-top:1px solid #8885;margin-top:12px;padding-top:12px"><b>Local test · '+num(report.total)+' SOL prints</b><p>'+time(report.first)+' – '+time(report.last)+' · Last 30% by time scored from '+time(report.split)+'</p><p>Entry delay '+num(report.ms)+' ms · target '+num(report.tp)+' bp · bust '+num(report.sl)+' bp · 10 min limit</p>'+report.sides.map((s,i)=>'<b>'+(i?'Short':'Long')+' · '+num(s.train)+' training / '+num(s.n)+' test / '+num(s.skipped)+' excluded</b>'+grid(metric(s.base?.toFixed(4)??'—','Momentum error')+metric(s.aug?.toFixed(4)??'—','With AQRE range')+s.bins.map(([w,c],j)=>metric(pct(w/c),'Target first · '+(j?'active':'quiet')+' ('+w+'/'+c+')')).join(''))).join('')+'<small>Lower Brier error is better. Overlapping sides cannot be added. Sparse and unresolved paths can bias results. This compares two research models, not production accuracy.</small></div>':'';
 return '<section class="aq-panel" style="padding:18px;margin-bottom:16px;line-height:1.5;overflow-wrap:anywhere"><div class="aq-panel-head"><div><h2>SOL history study</h2><p>Kraken proxy · research only · AQRE '+mode+'</p></div><button type="button" class="aq-link" data-study="hide">Hide</button></div>'+
 (error?'<p role="alert">'+error+'</p>':'')+
 (r?'<p>'+(age>=-10000&&age<95000?'Station summary':'Stale station summary')+' · '+time(Date.parse(station.seen)/1000)+' · 1s closes</p>'+chart(r.charts?.['1']||[]):'<p>Waiting for a paired Sol Pulse V3 summary.</p>')+
 grid(metric(num(operation?.count),'AQRE · 1m SOL candles')+metric('5.87 bp','Q1 2026 median 1m range')+metric(recentRange(r?.charts?.['1']),'Last 60s in summary')+metric(num(d?.rows),'Trades in station replay'))+
 (Array.isArray(d?.out)?'<details><summary style="cursor:pointer">Station delay study · '+time(d.at)+'</summary><div style="max-height:220px;overflow:auto"><table style="width:100%;text-align:left"><thead><tr><th>Extra wait</th><th>Side</th><th>Target first</th><th>Unscored</th></tr></thead><tbody>'+d.out.filter(Array.isArray).map(([s,k,w,l,u])=>'<tr><td>'+num(s)+'s</td><td>'+(k===1?'Long':'Short')+'</td><td>'+pct(w/(w+l))+' ('+num(w)+'/'+num(w+l)+')</td><td>'+num(u)+'</td></tr>').join('')+'</tbody></table></div><small>Overlapping historical trials. No forward credit.</small></details>':'')+
 '<p>Compare 5s momentum with and without AQRE’s historical range threshold. Run the Windows export, then choose SOL-study.json. Prices stay in this tab.</p><div style="display:flex;flex-wrap:wrap;gap:12px;align-items:center"><button class="aq-link" type="button" data-study="file">Analyze trade file</button><button class="aq-link" type="button" data-study="refresh">Refresh summary</button></div><div role="status">'+note+'</div>'+file+'<details><summary style="cursor:pointer">How the study works</summary><p>The median uses 128,814 nonempty SOL minutes from AQRE’s Q1 2026 development archive. At the long thresholds of +15.3233 and −9.8 bp from the open, 717 candles touched both boundaries. Their order is unknown.</p><p>Replay uses observed SOL trades after the configured delay. It groups five-second price changes by sign, then adds the preceding minute’s range. Each side waits for the prior path to finish. Gaps over 20 seconds, late fills, unresolved trials and paths crossing the split are excluded. Quiet and active estimates shrink toward momentum using 20 prior observations. No simulated seconds are added.</p></details><small>No changes to live signals, paper accounts or Jupiter orders.</small></section>';
}
function draw(){const el=element();if(!el)return;const open=el.querySelector('details')?.open;el.innerHTML=view();if(open&&el.querySelector('details'))el.querySelector('details').open=true;}
async function refresh(){
 if(busy||!element()||!session||hidden)return;
 busy=true;const id=epoch;
 try{
  const t=await token();
  const [s,rows]=await Promise.all([request('/rest/v1/rpc/solpulse_my_station','POST',{},t),request('/rest/v1/aqre_v10_snapshot?select=kind,source_at,received_at,profile:data->workload_confirmed,coverage:data->native_coverage&worker_id=eq.AQRE-LOCAL-01','GET',undefined,t)]);
  if(id!==epoch||owner!==session?.user?.id)return;
  station=s;const op=rows.find(x=>x.kind==='operation');
  operation={received_at:op?.source_at??op?.received_at,data:{workload_confirmed:op?.profile},count:rows.find(x=>x.kind==='summary')?.coverage?.find(x=>x.asset==='SOL'&&x.interval===1)?.stored_rows};
  checked=Date.now();error='';
 }catch{if(id===epoch)error='Refresh failed. Check HQ sign-in. Any previous observations below are retained.';}
 finally{if(id===epoch){busy=false;draw();}}
}
function reset(){epoch++;owner=report=station=operation=null;busy=hidden=false;checked=0;error=note='';}
function mount(){
 const el=element();if(!el||!session)return;
 if(owner!==session.user.id){reset();owner=session.user.id;}
 el.onclick=e=>{
  const a=e.target.closest('[data-study]')?.dataset.study;
  if(a==='hide'||a==='show'){hidden=a==='hide';draw();if(!hidden)refresh();}
  if(a==='refresh')refresh();
  if(a==='file'){
   const input=document.createElement('input'),id=epoch;
   input.type='file';input.accept='.json';
   input.onchange=async()=>{
    if(id!==epoch||!input.files.length)return;
    report=null;note='Checking trade history…';draw();
    try{
     const file=input.files[0];if(file.size>24000000)throw Error();
     const data=JSON.parse(await file.text());
     if(id!==epoch||owner!==session?.user?.id)return;
     report=analyze(data);note='Local study complete. Reload the file after leaving AQRE.';
    }catch{if(id===epoch)note='Unable to analyze. Choose a valid SOL-study.json under 24 MB.';}
    if(id===epoch)draw();
   };input.click();
  }
 };
 draw();if(Date.now()-checked>30000)refresh();
}
return {mount,reset,analyze,refresh,tick(){if(Date.now()-checked>=30000)refresh()}};
})();
