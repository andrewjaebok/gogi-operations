'use strict';
const AQPulse=(()=>{
 let host,owner,box,timer,gen=0,loading=false,fast=[],slow=[],lastSlow=0,failed=false,span=900,focus=0,pin=0,hover=0,source='',frozen=null;
 const labels=['System CPU','Memory','Disk I/O','V5.0 rules'],groups=['V5.0 Discovery','Collection','Supervisor','Other AQRE incl. 5.5','Ollama'];
 const $=s=>box.querySelector(s),F=Number.isFinite,fmt=x=>F(x)?x.toLocaleString(undefined,{maximumFractionDigits:1}):'—',pc=x=>F(x)?fmt(x)+'%':'—',clock=t=>new Date(t).toLocaleTimeString(),age=t=>Math.max(0,Math.round((Date.now()-t)/1000));
 function active(){return owner&&session?.user?.id===owner&&host?.classList.contains('aqre-active')&&box?.isConnected&&!document.hidden}
 async function poll(){
  if(!active()||loading)return;
  const id=gen;loading=true;
  try{
   const jwt=await token(),now=Date.now();
   const read=path=>request('/rest/v1/'+path,'GET',undefined,jwt);
   const from=fast.length?'&at=gt.'+encodeURIComponent(new Date(fast.at(-1)[0]).toISOString()):'&at=gte.'+encodeURIComponent(new Date(now-3600000).toISOString());
   const [p,m]=await Promise.allSettled([read('aqre_pulse?select=at,data&order=at.desc&limit=370'+from),now-lastSlow>45000?read('aqre_v10_history?select=source_at,data&worker_id=eq.AQRE-LOCAL-01&kind=eq.resource&order=source_at.desc&limit=240'):null]);
   if(id!==gen||!active())return;
   failed=p.status==='rejected'||m.status==='rejected';
   if(Array.isArray(m.value)){
    lastSlow=now;slow=m.value.map(({source_at,data:d})=>[Date.parse(source_at),d.cpu_percent,d.ram_percent,d.core_usage||[],[],null,null,null,null,null,d.total_worker_cpu_percent,d.worker_count]).filter(r=>F(r[0])).reverse();
   }
   if(Array.isArray(p.value)){
    const map=new Map(fast.map(r=>[r[0],r]));
    for(const pkt of p.value)for(const r of pkt.data)if(Array.isArray(r)&&F(r[0])&&r.length===10)map.set(r[0],r);
    fast=[...map.values()].filter(r=>r[0]>=now-3600000).sort((a,b)=>a[0]-b[0]);
   }
   paint();
  }catch{if(gen===id)failed=true}finally{if(gen===id)loading=false}
 }
 function series(){
  if(pin&&frozen)return frozen;
  const high=fast.length&&(!slow.length||fast.at(-1)[0]>=slow.at(-1)[0]-25000);
  return (pin?source==='pulse':high)?fast:slow;
 }
 function inspect(t){
  let a=series();if(!a.length)return;
  const limit=(pin||Date.now())-1000*span;a=a.filter(r=>r[0]>=limit);if(!a.length)return;
  hover=a.reduce((p,r)=>Math.abs(r[0]-t)<Math.abs(p-t)?r[0]:p,a[0][0]);paint();
 }
 function build(){
  box=document.createElement('section');box.className='aq-panel ap';
  box.innerHTML='<div class="ap-head"><div><h2>Performance</h2><small class="ap-status"></small></div><div class="ap-options">'+[120,900,3600].map((s,i)=>'<button data-span="'+s+'">'+['2 min','15 min','1 hr'][i]+'</button>').join('')+'<button class="ap-freeze">Pause</button></div></div><div class="ap-stats">'+labels.map((l,i)=>'<button data-focus="'+i+'">'+l+'<strong>—</strong></button>').join('')+'</div><div class="ap-caption"></div><canvas tabindex="0" role="img" aria-label="Measurement history. Use arrow keys to inspect samples and Escape to resume."></canvas><div class="ap-axis"></div><div class="ap-sub"><div><h3>Logical processors</h3><div class="ap-cores"></div><small class="ap-corelabel"></small></div><div><h3>Process groups</h3><div class="ap-process"></div></div></div><div class="ap-progress"><i></i></div><div class="ap-note"></div>';
  const canvas=$('canvas');
  box.onclick=ev=>{
   const btn=ev.target.closest('button');
   if(btn?.dataset.span){span=+btn.dataset.span;hover=0}
   if(btn?.dataset.focus){
    focus=+btn.dataset.focus;
    if(focus>=4) $('canvas').focus({preventScroll:true});
   }
   if(btn?.classList.contains('ap-freeze')){if(!pin){frozen=series().slice();source=series()===fast?'pulse':'minute';pin=Date.now()}else{pin=hover=0;poll()}}
   paint();
  };
  const point=ev=>{const b=canvas.getBoundingClientRect();return (pin||Date.now())-span*1000*(1-(ev.clientX-b.left)/b.width)};
  canvas.onpointermove=ev=>{if(!pin&&ev.pointerType==='mouse')inspect(point(ev))};
  canvas.onpointerleave=()=>{if(!pin){hover=0;paint()}};
  canvas.onclick=ev=>{if(!pin){frozen=series().slice();source=series()===fast?'pulse':'minute';pin=Date.now()}inspect(point(ev))};
  canvas.onkeydown=ev=>{
   if(ev.key==='Escape'){pin=hover=0;paint();return}
   if(!['ArrowLeft','ArrowRight'].includes(ev.key))return;
   ev.preventDefault();let a=series();if(!a.length)return;
   if(!pin){frozen=a.slice();source=a===fast?'pulse':'minute';pin=Date.now()}
   let i=hover?a.findIndex(r=>r[0]===hover):a.length-1;
   hover=a[Math.min(a.length-1,Math.max(0,i+(ev.key==='ArrowRight'?1:-1)))][0];
   if(hover<pin-span*1000||hover>pin)pin=hover+1000;paint()
  };
 }
 function paint(){
  if(!active())return;
  const rows=series(),hi=pin?source==='pulse':rows===fast,latest=rows.at(-1),end=pin||Date.now(),start=end-span*1000;
  $('.ap-freeze').textContent=pin?'Resume':'Pause';
  for(const btn of box.querySelectorAll('[data-span]'))btn.setAttribute('aria-pressed',+btn.dataset.span===span);
  const c=$('canvas'),ctx=c.getContext('2d'),w=c.clientWidth,h=c.clientHeight,scale=Math.min(window.devicePixelRatio||1,2);
  if(!w)return;
  if(c.width!==Math.round(w*scale)||c.height!==Math.round(h*scale)){c.width=Math.round(w*scale);c.height=Math.round(h*scale)}
  ctx.setTransform(scale,0,0,scale,0,0);ctx.clearRect(0,0,w,h);
  if(!latest){for(const el of box.querySelectorAll('strong,.ap-axis,.ap-caption,.ap-cores,.ap-corelabel,.ap-process,.ap-note'))el.textContent='—';$('.ap-progress i').style.width='0%';$('.ap-status').textContent=failed?'Telemetry query failed':'Waiting for workstation samples';return}
  const stale=age(latest[0])>(hi?25:130),r=rows.find(x=>x[0]===hover)||rows.filter(x=>x[0]<=end+5000).at(-1)||latest;
  $('.ap-status').textContent=(pin?'Paused · ':stale?'Delayed · ':'')+(hi?'2s samples · 10s batches':'Minute samples · Pulse offline')+' · Latest '+age(latest[0])+'s ago'+(failed?' · Query error':'');
  const data=rows.filter(x=>x[0]>=start&&x[0]<=end),colors=['#4196df','#a082da','#cc8933','#1ca68b'];
  if(!hi&&focus>=4)focus=0;
  const value=(row,i)=>i>=4?row[4][i-4]?.[1]:i===2?F(row[8])&&F(row[9])?row[8]+row[9]:null:row[[1,2,8,6][i]];
  const metric=(row,i)=>i<2||i>=4?pc(value(row,i)):fmt(value(row,i))+(i===2&&F(value(row,i))?' MiB/s':'');
  for(const btn of box.querySelectorAll('.ap-stats [data-focus]')){
   const i=+btn.dataset.focus;btn.setAttribute('aria-pressed',i===focus);btn.style.setProperty('--line',colors[i]);btn.querySelector('strong').textContent=metric(r,i);
  }
  const pts=data.filter(x=>F(value(x,focus))),max=(focus<2||focus>=4)?100:Math.max(1,...pts.map(x=>value(x,focus)));
  if(focus>=4)colors[focus]='#4196df';
  const X=t=>(t-start)/(end-start)*w,Y=v=>h-6-v/max*(h-12);
  ctx.strokeStyle=getComputedStyle(box).getPropertyValue('--aq-border').trim()||'#8994a5';ctx.lineWidth=1;
  ctx.beginPath();for(let i=0;i<=4;i++){ctx.moveTo(0,Y(max*i/4));ctx.lineTo(w,Y(max*i/4))}
  for(let i=0;i<=8;i++){ctx.moveTo(w*i/8,0);ctx.lineTo(w*i/8,h)}ctx.stroke();
  const line=i=>{
   let prev;ctx.strokeStyle=ctx.fillStyle=colors[i];ctx.lineWidth=2;ctx.beginPath();
   for(const row of data){
    const v=value(row,i);if(!F(v)){prev=null;continue}
    const x=X(row[0]),y=Y(v);
    if(!prev||row[0]-prev[0]>(hi?3800:95000))ctx.moveTo(x,y);
    else{if(i===3)ctx.lineTo(x,Y(value(prev,i)));ctx.lineTo(x,y)}
    if(data.length<80)ctx.fillRect(x-1.6,y-1.6,3.2,3.2);prev=row
   }ctx.stroke()
  };
  if(focus<2){ctx.globalAlpha=.42;line(1-focus);ctx.globalAlpha=1}line(focus);
  if(r[0]>=start&&r[0]<=end){ctx.fillStyle=colors[focus];ctx.fillRect(X(r[0]),0,1,h)}
  $('.ap-caption').textContent=clock(r[0])+' · '+(labels[focus]||groups[focus-4])+' '+metric(r,focus)+(focus<2?' · Blue CPU / Purple RAM':focus>=4?' · Share of system CPU':focus===2?' · Read '+fmt(r[8])+' / Write '+fmt(r[9]):' · Cumulative V5.0 screens');
  if(pts.length){ctx.fillStyle=getComputedStyle(box).color;ctx.font='11px sans-serif';ctx.fillText(fmt(max)+(focus<2||focus>=4?'%':''),4,16);ctx.fillText(fmt(max/2),4,h/2-4)}
  if(!pts.length){ctx.fillStyle=getComputedStyle(box).color;ctx.font='13px sans-serif';ctx.fillText(hi?'No measurements in this window':'Requires HQ Pulse',10,h/2)}
  $('.ap-axis').textContent=clock(start)+'   —   '+clock(end)+'   ·   Scale 0–'+fmt(max)+(focus<2||focus>=4?'%':'')+'   ·   Select a point to inspect';
  const cores=(Array.isArray(r[3])?r[3]:[]).filter(F);
  $('.ap-cores').innerHTML=cores.map((v,i)=>'<span title="CPU '+(i+1)+' · '+pc(v)+'" style="background:rgba(65,150,223,'+(.07+v*.005)+')">'+fmt(Math.round(v))+'%</span>').join('');
  $('.ap-corelabel').textContent=cores.length?cores.length+' logical CPUs · ordered by processor number':'No per-core sample';
  const proc=$('.ap-process');
  if(hi){
   if(!proc.querySelector?.('button')||proc.dataset?.mode!=='fast'){
    proc.innerHTML='<small>Choose a group · CPU share · resident memory</small>'+groups.map((g,i)=>'<button type="button" data-focus="'+(4+i)+'"><b>'+g+'</b><span></span><span></span><i></i></button>').join('');
    if(proc.dataset)proc.dataset.mode='fast';
   }
   proc.querySelectorAll('button').forEach((btn,i)=>{
    const [count,cpu,mem]=r[4][i];btn.children[0].textContent=groups[i]+' × '+fmt(count);btn.children[1].textContent=pc(cpu);btn.children[2].textContent=fmt(mem)+' MiB';btn.children[3].style.width=(F(cpu)?cpu:0)+'%';btn.setAttribute('aria-pressed',focus===4+i);
   });
  }else{
   if(proc.dataset)proc.dataset.mode='slow';
   proc.innerHTML='<p>'+fmt(r[11])+' reported workers · '+pc(r[10])+' worker CPU</p><small>Install HQ Pulse for grouped process readings and disk rates.</small>';
  }
  const batches=r[5];$('.ap-progress').hidden=focus!==3;$('.ap-progress i').style.width=(F(batches)?Math.min(100,batches/1.2):0)+'%';
  const delta=focus===3&&pts.length>1?' · '+fmt(pts.at(-1)[6]-pts[0][6])+' assessed in view':'';
  const notes=[];
  if(focus===3&&hi&&['error','deferred'].includes(r[7]))notes.push('Check V5.0 status for the blocker');
  if(stale)notes.push('Check workstation sync');
  if(F(r[1])&&r[1]>=90)notes.push('High system CPU');
  if(F(r[2])&&r[2]>=90)notes.push('High memory usage');
  if(focus===3&&hi&&F(batches)&&batches<120){
   const past=rows.filter(x=>x[0]<=r[0]&&x[0]>=r[0]-1200000);
   if(past.length>540&&past.every(x=>x[5]===batches))notes.push('V5.0 unchanged across recent samples (~20 min)');
  }
  $('.ap-note').textContent=notes.join(' · ')+(notes.length?' · ':'')+(hi&&focus===3?'V5.0 only · '+(r[7]||'unknown').replaceAll('_',' ')+' · '+fmt(batches)+'/120 batches'+delta+' · Process CPU needs two samples.':'Click a chart to inspect it. Process CPU needs two samples.');
 }
 function stop(){clearInterval(timer);gen++;host=owner=box=null;frozen=null;fast=[];slow=[];pin=hover=lastSlow=focus=0;loading=failed=false}
 function start(el){stop();host=el;owner=session?.user?.id;build();mount();poll();let next=Date.now()+5000;timer=setInterval(()=>{if(!active())return;paint();if(Date.now()>=next){next=Date.now()+(fast.length?5000:15000);poll()}},1000)}
 function mount(){const slot=host?.querySelector('#aq-pulse');if(slot&&box){slot.replaceChildren(box);paint()}}
 return {start,stop,mount};
})();
