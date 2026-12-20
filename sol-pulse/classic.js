'use strict';
const $=x=>document.getElementById(x),host=window.parent.solPulseHost,now=()=>Date.now()/1000,
names='Trend Pullback Exhaustion Sweep Breakout Flow Absorption Lead Regime Qualified Control'.split(' '),
levels=[500,600,700,800,900,1000],holds=[15,30,60,120],buttons=[...document.querySelectorAll('nav button')];
let page=location.hash==="#system"?4:0,packet,failed=false,busy=false;
$('home').onclick=()=>host?host.close():location.assign('../');
for(const [id,list,unit,val] of [['strategy',names,'','Control'],['level',levels,'×',500],['hold',holds,'s',120]]){
 const s=$(id);list.forEach(x=>s.add(new Option(x+unit,x)));s.value=val;s.onchange=render;
}
buttons.forEach((b,i)=>b.onclick=()=>{page=i;render()});
const money=x=>Number.isFinite(x)?(x<0?'−':'')+'$'+Math.abs(x).toFixed(2):'—',
color=x=>'<span class="'+(x>0?'up':x<0?'down':'')+'">'+money(x)+'</span>',
dur=x=>isFinite(x)&&x>=0?(x>=3600?Math.floor(x/3600)+'h ':'')+(x>=60?Math.floor(x%3600/60)+'m ':'')+Math.floor(x%60)+'s':'—',
metric=(label,v)=>'<div class="metric"><small>'+label+'</small><div>'+v+'</div></div>',
table=(title,cols,rows)=>'<article><h2>'+title+'</h2>'+(rows.length?'<div class="scroll"><table><thead><tr>'+cols.split('|').map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+rows.map(([sel,...cells])=>'<tr class="'+(sel?'sel':'')+'">'+cells.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>':'<p>Waiting for paper activity.</p>')+'</article>',
age=k=>packet?.[k]?now()-Date.parse(packet[k])/1000:Infinity;
function health(){
 const d=packet?.data,old=['station','original','reverse'].filter(k=>age(k)<95);
 $('alert').textContent=old.length?'Earlier workers reported within 95 seconds ('+old.join(', ')+'). Check older workers before comparing results.':'';
 $('health').textContent=!host?.classic?'Sign in through Workspaces and open SOL Pulse.':failed?'Sync unavailable · Displayed results may be stale.':!d?packet?'Awaiting Classic · Run Install.cmd on the paired Windows PC.':packet===null?'Connect a workstation from Workspaces.':'Checking connection…':
 (age('seen')>55?'Heartbeat stale':!d.last||now()-d.last>45?'Waiting for fresh prices':'Receiving prices')+' · Heartbeat '+dur(age('seen'))+' ago · Uptime '+dur(d.uptime)+' · '+Object.keys(d.active).length+' active signals';
}
function render(){
 health();buttons.forEach((b,i)=>b.setAttribute('aria-pressed',i===page));layout();
 const d=packet?.data||{},n=$('strategy').value,l=+$('level').value,h=+$('hold').value,
 get=(a,b,c)=>d.stats?.[[a,b,c].join('/')]||[],s=get(n,l,h),row=(label,sel,r)=>[sel,label,color(r[1]),+r[0]||0,money(r[5]),r[2]??'—',color(r[3])],
 cols='|Net PnL|Closed|Max drawdown|Liquidations|Exit −3¢¹';
 let html='';
 if(page===0){
 html='<div class="metrics">'+metric('Realized net PnL',color(s[1]))+metric('Closed positions',s[0]||0)+metric('Max drawdown',money(s[5]))+metric('Adverse exit¹',color(s[3]))+'</div>'+
 table(n+' · '+h+'s close','Leverage'+cols,levels.map(x=>row(x+'×',x===l,get(n,x,h))))+
 table(n+' · '+l+'×','Close request'+cols,holds.map(x=>row(x+'s',x===h,get(n,l,x))))+
 table('Strategies · '+l+'× · '+h+'s','Entry'+cols,names.slice().sort((a,b)=>(get(b,l,h)[1]??-Infinity)-(get(a,l,h)[1]??-Infinity)).map(x=>row(x,x===n,get(x,l,h))))+
 '<p>¹ Exit price moved $0.03 against the position. Net includes modeled close and profit fees. Drawdown uses closed PnL. Compare sample counts before ranking.</p>';
 }else if(page===1){
 html=table('Active signals','Strategy|Side|Entry|Age|Variants left',names.filter(x=>d.active?.[x]).map(x=>{const [t,side,p,at,left]=d.active[x];return [false,x,side===1?'Long':'Short',p?money(p):'Pending',dur(now()-(at||t)),+left]}))+
 table('Recent closes · 500× · 120s','Time|Strategy|Side|Entry|Exit|Net|Reason',(d.recent||[]).map(([a,b,c,t,p,v,r])=>[false,new Date(t*1000).toLocaleTimeString(),names.includes(a)?a:'—',b===1?'Long':'Short',money(c),money(p),color(v),r==='timed'?'Timed':'Liquidation']));
 }else if(page===2||page===3){html=researchView(n,l)}else{
 html=diagnostics()+table('EMA alignment','Timeframe|Direction|EMA 9|EMA 21|EMA 50',[1,5,60,300,600,900,3600].map((x,i)=>{const [dir,a,b,c]=d.lines?.[x]||[];return [false,['1s','5s','1m','5m','10m','15m','1h'][i],!a?'Warming':dir===1?'Up':dir===-1?'Down':'Mixed',money(a),money(b),money(c)]}))+
 '<article><h2>Workstation</h2><p>Last trade at report · '+(d.last?new Date(d.last*1000).toLocaleString():'—')+' · Feed resets '+(+d.breaks||0)+' · Worker restarts '+(+d.restarts||0)+' · Interrupted or expired signals '+(+d.excluded||0)+'</p><p>Entries · '+(d.view?.gate==='Observing'?'Monitoring signals':d.view?.gate?'Spread wide or book stale':'Warming up')+'</p><p>Earlier reports · '+['station','original','reverse'].map(k=>k+' '+(packet?.[k]?dur(age(k))+' ago':'unavailable')).join(' · ')+'</p></article>'+
 '<article><h2>How trades settle</h2><p>One signal per strategy at a time. All 24 variants share the next observed fill after 2s. Timed exits use the first trade at least 2s after the selected delay. Liquidation takes priority. Each signal must finish before re-entry.</p><p>Assumes a 2 bp liquidation buffer, 1 bp close fee and adjusted profits with tiered fees. No network or conversion costs. Actual Jupiter execution can differ. Unresolved positions across gaps are excluded. Already settled results remain.</p></article>';
 }
 const offsets=[...document.querySelectorAll('.scroll')].map(x=>x.scrollLeft);
 const expanded=$('method')?.open; $('view').innerHTML=html;if(expanded&&$('method'))$('method').open=true;document.querySelectorAll('.scroll').forEach((x,i)=>x.scrollLeft=offsets[i]||0);
}
async function refresh(){
 if(!host?.classic||busy||document.hidden)return;
 busy=true;
 try{packet=await host.classic();failed=false}catch{failed=true}finally{busy=false;render()}
}
initLab();render();refresh();loadLab();setInterval(loadLab,15000);setInterval(refresh,15000);setInterval(()=>{health();if(page===2||page===4)$('sideStatus').textContent=labHealth()},1000);document.addEventListener("visibilitychange",loadLab);document.addEventListener('visibilitychange',refresh);
const canvas=document.querySelector('canvas'),ctx=canvas.getContext('2d');
let tape=[],stream,low,high,lastDraw=0;
function connectFeed(){
 try{stream=new WebSocket('wss://ws.kraken.com/v2')}catch{return setTimeout(connectFeed,6000)}
 stream.onopen=()=>stream.send(JSON.stringify({method:'subscribe',params:{channel:'trade',symbol:['SOL/USD'],snapshot:true}}));
 stream.onclose=()=>setTimeout(connectFeed,5000);
 stream.onmessage=e=>{
  const m=JSON.parse(e.data);if(m.channel!=='trade')return;
  for(const r of m.data){
   const t=Date.parse(r.timestamp)/1000,p=+r.price,prev=tape.at(-1);
   if(!Number.isFinite(t)||!(p>0)||r.trade_id<=(prev?.[3]||0))continue;
   tape.push([t,p,prev&&t-prev[0]<30?prev[2]+(p-prev[2])/11:p,r.trade_id]);
  }
  tape=tape.slice(-4000);
 };
}
function draw(ms){
 requestAnimationFrame(draw);if(ms-lastDraw<32||document.hidden)return;lastDraw=ms;
 if($('chart').hidden)return;const t=now(),a=tape.filter(x=>t-x[0]<=300),last=a.at(-1),w=canvas.clientWidth,h=canvas.clientHeight,r=devicePixelRatio||1;
 if(canvas.width!==Math.round(w*r)||canvas.height!==Math.round(h*r)){canvas.width=Math.round(w*r);canvas.height=Math.round(h*r)}
 ctx.setTransform(r,0,0,r,0,0);ctx.clearRect(0,0,w,h);
 $('market').textContent=last?'Kraken · '+dur(Math.max(0,t-last[0]))+' ago':'Waiting for Kraken';
 if(!last){$('price').textContent='SOL / USD';return}
 $('price').textContent='SOL / USD  '+money(last[1]);
 let lo=Infinity,hi=-Infinity;
 for(const v of a){lo=Math.min(lo,v[1],v[2]);hi=Math.max(hi,v[1],v[2])}
 low=Math.min(lo,(low??lo)*.95+lo*.05);high=Math.max(hi,(high??hi)*.95+hi*.05);
 const y=p=>h/2-((p-(low+high)/2)/Math.max(.02,high-low))*(h-26);
 for(let i=1;i<=2;i++){
  ctx.beginPath();ctx.strokeStyle=i===1?'#79e4c5':'#adbbef';ctx.lineWidth=i===1?2:1.4;
  let prev;
  for(const v of a){
   const x=(1-(t-v[0])/300)*(w-6);
   if(!prev||v[0]-prev[0]>30||v[3]!==prev[3]+1)ctx.moveTo(x,y(v[i]));else ctx.lineTo(x,y(v[i]));
   prev=v;
  }
  ctx.stroke();
 }
 ctx.fillStyle='#79e4c5';ctx.beginPath();ctx.arc((1-(t-last[0])/300)*(w-6),y(last[1]),3,0,Math.PI*2);ctx.fill();
}
connectFeed();requestAnimationFrame(draw);
