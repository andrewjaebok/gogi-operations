'use strict';
const all93=[...levels,500,600,700,800,900,1000];
let source91=null,levels92=null,last92=null,seen92=0,problem92='',selected92=100;
const key92='solPulse.replayLeverage';
function revision92(){return last92?(last92.version==='9.3'?'9.3:':'')+last92.origin+'/'+last92.revision:''}
function align92(){
 if(!levels92||!source91||Math.abs(source91.health.since-last92.origin)>.001){
  lab91=source91;selected92=100;return
 }
 lab91={...source91,...levels92[selected92]}
}
async function receive92(result){
 source91=lab91;problem92='';
 try{
  if(result.status!=='fulfilled')throw Error('Replay refresh failed');
  const packet=result.value,z=packet?.data;
  if(!z){levels92=last92=null;seen92=0;return}
  if(!['9.2','9.3'].includes(z.version)||!Number.isInteger(z.revision)||!Number.isFinite(z.origin)||z.rules!==160||JSON.stringify(z.levels)!==JSON.stringify(z.version==='9.3'?all93:levels)||!Number.isFinite(Date.parse(packet.seen)))throw Error('Invalid 9.2 snapshot');
  if(z.blob){
   const bytes=Uint8Array.from(atob(z.blob),c=>c.charCodeAt(0));
   const reader=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip')).getReader();
   let n=0,parts=[];
   while(true){let chunk=await reader.read();if(chunk.done)break;n+=chunk.value.length;if(n>5000000){await reader.cancel();throw Error('Oversize snapshot')}parts.push(chunk.value)}
   const {fields,books}=JSON.parse(await new Blob(parts).text());
   if(!['net','n','w','stress','severe','best','control','dd','rejected','bust'].every(k=>fields.includes(k)))throw Error('Missing fields');
   const fresh={};
   for(const l of z.levels){
    const b=books[l],stats={};
    if(!b||!Array.isArray(b.wins)||!Array.isArray(b.recent))throw Error('Incomplete level');
    for(const k of ids91){
     const row=b.stats[k];
     if(!Array.isArray(row)||row.length!==fields.length||!row.every(Number.isFinite))throw Error('Incomplete rule');
     stats[k]=Object.fromEntries(fields.map((field,i)=>[field,row[i]]));
     const a=stats[k];if(a.n!==a.w+a.flat+a.gave+a.cost+a.never||a.seen!==a.n+a.missing+a.filtered+a.missed)throw Error('Count mismatch')
    }
    fresh[l]={stats,recent:b.recent,wins:b.wins}
   }
   if(!levels92){try{const saved=Number(sessionStorage.getItem(key92));if(fresh[saved])selected92=saved}catch{}}
   levels92=fresh;if(!fresh[selected92])selected92=100;
  }else if(!levels92||last92.version!==z.version||last92.origin!==z.origin||last92.revision!==z.revision)throw Error('Missing snapshot');
  last92={...z,blob:undefined};seen92=Date.parse(packet.seen);
 }catch{problem92='Replay refresh failed. Check the last sync.'}
 finally{align92()}
}
function available92(){return !!(source91&&levels92&&last92&&Math.abs(source91.health.since-last92.origin)<.001)}
function progress92(){
 if(!available92())return problem92||(!levels92?'Awaiting 9.2. The original 9.1 results remain available at 100×.':'Waiting for matching 9.1 history.');
 const age=Math.floor((Date.now()-seen92)/1000),lag=Math.max(last92.behind,source91.health.resolved-last92.revision,0);
 return [problem92,age>120?'Stale snapshot':last92.version,age+'s ago',last92.version==='9.3'?'2,400 combinations':'1,440 combinations · 500–1,000× awaiting 9.3 sync',last92.revision+' shared setups',last92.matched+' matched 100× fills',lag?lag+' setups behind':'Caught up at last report'].filter(Boolean).join(' · ')
}
function label92(){
 const m=window.sizePreview.amount;
 return selected92+'× · '+usd(m)+' per trade. '+(m===10?'Modeled from recorded price paths. Approx. liquidation at '+(100/selected92-.03).toFixed(3)+'% adverse movement.':'Dollar projection from $10 fills. Larger orders can have different costs.')
}
function draw92(){
 const filters=$('labFilters');
 filters.hidden=tab!==2&&tab!==12;
 filters.innerHTML=filters.hidden?'':tab===2?range101():'<strong>LAB FILTERS</strong>'+filterBar();
 const el=$('leverage92');el.hidden=![2,9,12].includes(tab);
 if(el.hidden)return;
 const ok=available92();
 el.innerHTML=(tab===12||tab===2?'<strong>LEVERAGE</strong>':'<strong>LEVERAGE　 /　 A–H</strong>')+'<div id="buttons92">'+all93.map(l=>'<button type="button" data-lev="'+l+'" aria-pressed="'+(l===selected92)+'" class="'+(l===selected92?'on':'')+'" '+((!ok||!levels92[l])&&l!==100?'disabled':'')+'>'+l+'×'+(tab===12?'<small style="display:block;color:inherit">'+labs(l).length+' found</small>':tab===2?'<small style="display:block;color:inherit;font-weight:400">'+hits101(l)+' found</small>':'')+'</button>').join('')+'</div><p id="progress92" aria-live="polite">'+esc(progress92())+'</p>';
}
function compare92(){
 if(!available92())return '';
 const factor=window.sizePreview.amount/10,ks=groupIds(tab===2?winnerGroup:focus91);
 return '<details id="matrix92"><summary>Compare available leverages · '+(tab===2?(winnerGroup==='*'?'all batches':winnerGroup):focus91)+'</summary>'+
 note('Each cell shows net per strategy after modeled costs. A dash means no closes. Includes losing rules for comparison.')+
 table('Strategy|'+last92.levels.map(l=>l+'×|Net %').join('|'),ks.map(k=>[k+' · '+esc(catalog91[k].name),...last92.levels.flatMap(l=>{const s=levels92[l].stats[k];return s.n?[color(s.net*factor),netPct(s.net)]:['—','—']})]))+'</details>'
}
document.addEventListener('click',e=>{
 const l=Number(e.target.closest('[data-lev]')?.dataset.lev);
 if(!available92()||!all93.includes(l)||!levels92[l])return;
 selected92=l;try{sessionStorage.setItem(key92,String(l))}catch{}
 align92();render()
});

