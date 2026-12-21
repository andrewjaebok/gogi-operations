'use strict';
const groups102={A:'Exit timing',B:'Sweep quality',C:'Risk caps',D:'Entry timing',E:'Profit protection'};
const keys102=Object.keys(groups102).flatMap(g=>Array.from({length:20},(_,i)=>g+String(i+1).padStart(2,'0')));
let data102=null,meta102=null,issue102='',busy102=false,seen102=0,phase102='Validation',group102='All',sort102='Net',lev102=400;
function ready102(){
 return !!data102&&(!source91||Math.abs(meta102.origin-source91.health.since)<.001)&&(!meta10||Math.abs(meta102.parentCut-meta10.cut)<.001)
}
function status102(){
 if(!data102)return issue102||'Waiting for 10.2 on the paired workstation. Existing labs continue independently.';
 if(!ready102())return 'Source histories differ. Results hidden until the sources match.';
 const age=Math.max(0,Math.floor((Date.now()-seen102)/1000)),lag=Math.max(0,(meta10?.revision||0)-meta102.revision,(source91?.health.resolved||0)-meta102.revision);
 return issue102+(age>120?'Stale · ':'')+'Last sync '+age+'s ago · '+meta102.matched+' C03 longs · '+lag+' setups behind · '+Math.floor(meta102.uptime/60)+' min uptime · 45 controls checked'+(typeof seen10!=='undefined'&&seen10&&Date.now()-seen10>120000?' · 10.0 feed stale':'')
}
async function refresh102(host){
 if(busy102||!host.lab102)return;
 busy102=true;
 try{
  const known=meta102?meta102.origin+'/'+meta102.revision:'',p=await host.lab102(known),m=p?.data;
  if(!m){data102=meta102=null;issue102='';return}
  if(m.version!=='10.2'||m.rules!==100||!Number.isInteger(m.revision)||!Number.isFinite(m.cut)||!Number.isFinite(Date.parse(p.seen))||JSON.stringify(m.levels)!==JSON.stringify(all93)||!/^[a-f0-9]{64}$/.test(m.signature))throw Error();
  if(m.blob){
   const reader=new Blob([Uint8Array.from(atob(m.blob),x=>x.charCodeAt(0))]).stream().pipeThrough(new DecompressionStream('gzip')).getReader();
   let bytes=0,chunks=[];
   while(true){const r=await reader.read();if(r.done)break;bytes+=r.value.length;if(bytes>5000000){await reader.cancel();throw Error()}chunks.push(r.value)}
   const s=JSON.parse(await new Blob(chunks).text());
   if(s.fields.join(' ')!=='signals missing skip missed n w net stress severe dd top3 bust actual parent parentN sweeps')throw Error();
   for(const phase of ['History','Validation'])for(const l of all93){
    const rows=s.books[phase][l];
    if(Object.keys(rows).length!==100)throw Error();
    for(const k of keys102){
     const a=rows[k];if(!s.catalog[k]||a.length!==s.fields.length||!a.every(Number.isFinite))throw Error();
     const r=Object.fromEntries(s.fields.map((f,i)=>[f,a[i]]));
     if(r.signals!==r.n+r.skip+r.missing+r.missed||r.w>r.n||r.sweeps>r.n||r.parentN+r.missing!==r.signals)throw Error();
     rows[k]=r
    }
   }
   data102=s
  }else if(known!==m.origin+'/'+m.revision||!data102||m.signature!==meta102.signature||m.cut!==meta102.cut)throw Error();
  meta102={...m,blob:undefined};seen102=Date.parse(p.seen);issue102=''
 }catch{issue102='10.2 refresh failed. '}
 finally{busy102=false;if(!busy&&[0,2,12,13].includes(tab))render()}
}
function menu102(key,values,value){
 return '<nav style="margin:10px 0">'+values.map(([id,label])=>'<button type="button" data-lab102="'+key+'" data-value="'+esc(id)+'" class="'+(id===value?'on':'')+'" aria-pressed="'+(id===value)+'">'+esc(label)+'</button>').join('')+'</nav>'
}
function phaseMenu102(){return menu102('phase',[['Validation','Independent validation'],['History','Historical replay']],phase102)}
function hit102(l){return ready102()?Object.values(data102.books[phase102][l]).filter(pass101).length:0}
function overview102(){
 return '<section><strong>10.2　 /　 C03 RESEARCH</strong>'+title('100 variants · 1,500 comparisons')+'<p id="health102">'+esc(status102())+'</p><button class="on" data-tab="13">Open 10.2 research</button></section>'
}
function lab102(winner=false){
 const l=winner?selected92:lev102;
 let out=title((winner?'10.2 · C03 winners':'10.2 · C03 research')+' · '+l+'×')+'<p id="health102">'+esc(status102())+'</p>';
 if(!ready102())return out;
 const s=data102,b=s.books[phase102][l],validation=phase102==='Validation';
 out+=phaseMenu102()+note(validation?'Only new signals after '+new Date(meta102.cut*1000).toISOString().slice(0,19).replace('T',' ')+' UTC and after event '+meta102.watermark+'. History is excluded.':'Historical replay · includes signals already open at installation. These results were available for rule design.');
 let keys=keys102.filter(k=>winner?pass101(b[k]):group102==='All'||k.startsWith(group102));
 if(!winner){
  const rows=keys.map(k=>b[k]),n=rows.filter(r=>r.n>0).length;
  out+=cards(['C03 long signals',b.A01.signals],['With fills',n+' / '+keys.length],['Positive net',rows.filter(r=>r.net>0).length],['30+ fills',rows.filter(r=>r.n>=30).length]);
  out+=menu102('lev',all93.map(x=>[x,x+'×']),l)+menu102('group',[['All','All 100'],...Object.entries(groups102).map(([k,v])=>[k,k+' · '+v])],group102);
  out+=note('A01 uses 120s after a sweep and 30s otherwise. B01 tracks the original 60s sweep and B02 tests 120s. D uses a 60s exit. C caps leverage. Each row shares the same C03 signal pool.');
  out+=menu102('sort',['Net','Less top 3','+1 bp','Fills','ID'].map(x=>[x,x]),sort102);
 }
 const score=r=>winner||sort102==='Net'?r.net:sort102==='Less top 3'?r.net-r.top3:sort102==='+1 bp'?r.stress:sort102==='Fills'?r.n:0;
 keys.sort((a,z)=>(winner||sort102!=='ID'?Number(!!b[z].n)-Number(!!b[a].n):0)||score(b[z])-score(b[a])||a.localeCompare(z));
 if(!b.A01.signals)out+=note(validation?'Waiting for the first new C03 long to close. No historical trades will appear here.':'No historical C03 longs available.');
 out+=table('ID|Net|Net %|Fills|Win %|Rule|Sweep fills|Other fills|Less top 3|+1 bp|+3 bp|Δ vs C03 long|Drawdown|Liq.|Avg ×|Skipped|Missing|Missed',keys.map(k=>{
  const r=b[k],m=v=>r.n?money10(v):'—';
  return ['V102-'+k,m(r.net),r.n?netPct(r.net):'—',r.n,rate(r.w,r.n),esc(s.catalog[k][1]),r.sweeps,r.n-r.sweeps,m(r.net-r.top3),m(r.stress),m(r.severe),r.parentN?money10(r.net-r.parent):'—',m(r.dd),r.bust,r.n?num(r.actual/r.n,1):'—',r.skip,r.missing,r.missed]
 }));
 return out+note('Δ uses the 60s long-only control at the requested leverage. Skips count as zero, unavailable inputs are excluded. Dollar previews scale $10 fills. Shared signals and 30 fills do not establish profitability.')+(winner?'<button data-tab="13">See all 10.2 results</button>':'')
}
document.addEventListener('click',e=>{
 const {lab102:key,value}=e.target.dataset;
 if(!key)return;
 if(key==='phase')phase102=value;
 if(key==='lev')lev102=Number(value);
 if(key==='group')group102=value;
 if(key==='sort')sort102=value;
 render()
});
