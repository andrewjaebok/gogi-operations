'use strict';
const levels103=Array.from({length:10},(_,i)=>100*(1+i));
const keys103=['A05.','A06.','B17.','B18.','C18.','TE','TF','TG','TH'].flatMap(k=>Array.from({length:k[0]==='T'?8:4},(_,i)=>k+(i+1)));
let data103=null,meta103=null,issue103='',busy103=false,seen103=0,phase103='Validation',group103='All',sort103='Net',lev103=300;
function ready103(){
 return !!data103&&(!source91||Math.abs(meta103.origin-source91.health.since)<.001)&&(!meta10||Math.abs(meta103.parentCut-meta10.cut)<.001)
}
function status103(){
 if(!data103)return issue103||'Waiting for 10.3 on the paired workstation. Existing labs continue independently.';
 if(!ready103())return 'Source histories differ. Results hidden until the sources match.';
 const age=Math.max(0,Math.floor((Date.now()-seen103)/1000)),lag=Math.max(0,(meta10?.revision||0)-meta103.revision,(source91?.health.resolved||0)-meta103.revision);
 return issue103+(age>120?'Stale · ':'')+'Last sync '+age+'s ago · '+meta103.matched+' C03 longs · '+lag+' setups behind · '+Math.floor(meta103.uptime/60)+' min uptime · 30 controls checked'+(typeof seen10!=='undefined'&&seen10&&Date.now()-seen10>120000?' · 10.0 feed stale':'')
}
async function refresh103(host){
 if(busy103||!host.lab103)return;
 busy103=true;
 try{
  const known=meta103?meta103.origin+'/'+meta103.revision:'',p=await host.lab103(known),m=p?.data;
  if(!m){data103=meta103=null;issue103='';return}
  if(m.version!=='10.3'||m.rules!==52||!Number.isInteger(m.revision)||!Number.isFinite(m.cut)||!Number.isFinite(Date.parse(p.seen))||JSON.stringify(m.levels)!==JSON.stringify(levels103)||!/^[a-f0-9]{64}$/.test(m.signature))throw Error();
  if(m.blob){
   const reader=new Blob([Uint8Array.from(atob(m.blob),x=>x.charCodeAt(0))]).stream().pipeThrough(new DecompressionStream('gzip')).getReader();
   let bytes=0,chunks=[];
   while(true){const r=await reader.read();if(r.done)break;bytes+=r.value.length;if(bytes>5000000){await reader.cancel();throw Error()}chunks.push(r.value)}
   const s=JSON.parse(await new Blob(chunks).text());
   if(s.fields.join(' ')!=='signals missing skip missed n w net stress severe dd top3 bust actual parent parentN sweeps stressTop severeTop margin')throw Error();
   for(const phase of ['History','Validation'])for(const l of levels103){
    const rows=s.books[phase][l];
    if(Object.keys(rows).length!==52)throw Error();
    for(const k of keys103){
     const a=rows[k];if(!Array.isArray(s.catalog[k])||s.catalog[k].length!==2||!s.catalog[k].every(x=>typeof x==="string")||a.length!==s.fields.length||!a.every(Number.isFinite))throw Error();
     const r=Object.fromEntries(s.fields.map((f,i)=>[f,a[i]]));
     if(r.signals!==r.n+r.skip+r.missing+r.missed||r.w>r.n||r.sweeps>r.n||r.parentN>r.signals||r.signals!==s.books[phase][l][keys103[0]].signals && k!==keys103[0])throw Error();
     rows[k]=r
    }
   }
   for(const l of levels103)if(s.books.History[l]['A05.1'].signals+s.books.Validation[l]['A05.1'].signals!==m.matched)throw Error();
   data103=s
  }else if(known!==m.origin+'/'+m.revision||!data103||m.signature!==meta103.signature||m.cut!==meta103.cut)throw Error();
  meta103={...m,blob:undefined};seen103=Date.parse(p.seen);issue103=''
 }catch{issue103='10.3 refresh failed. '}
 finally{busy103=false;if(!busy&&[0,2,12,14].includes(tab))render()}
}
function menu103(key,values,value){
 return '<nav style="margin:10px 0">'+values.map(([id,label])=>'<button type="button" data-lab103="'+key+'" data-value="'+esc(id)+'" class="'+(id===value?'on':'')+'" aria-pressed="'+(id===value)+'">'+esc(label)+'</button>').join('')+'</nav>'
}
function phaseMenu103(){return menu103('phase',[['Validation','Independent validation'],['History','Historical replay']],phase103)}
function hit103(l){return ready103()&&levels103.includes(+l)?Object.values(data103.books[phase103][l]).filter(pass101).length:0}
function overview103(){
 return '<section><strong>10.3　 /　 FORWARD VALIDATION</strong>'+title('52 variants · 520 comparisons')+'<p id="health103">'+esc(status103())+'</p><button class="on" data-tab="14">Open 10.3 validation</button></section>'
}
function lab103(winner=false){
 const l=winner?Number(selected92):lev103;
 if(winner&&(!ready103()||!levels103.includes(l)))return '';
 let out=title((winner?'10.3 · Winners':'10.3 · C03 validation')+' · '+l+'×')+'<p id="health103">'+esc(status103())+'</p>';
 if(!ready103())return out+note('Install 10.3 once on the paired PC. Leave 9.1 and 10.0 running. No workstation restart is needed.');
 const s=data103,b=s.books[phase103][l],validation=phase103==='Validation';
 const pass=r=>r.n>=50&&!r.missing&&!r.missed&&r.net>0&&r.net>r.top3&&r.severe>0&&r.stress>r.stressTop&&r.severe>r.severeTop&&!r.bust;
 out+=phaseMenu103()+note(validation?'New signals only, after '+new Date(meta103.cut*1000).toISOString().slice(0,19).replace('T',' ')+' UTC and event '+meta103.watermark+'.':'Historical replay includes entries already open when 10.3 started. These trades cannot validate the rules.');
 let keys=keys103.filter(k=>winner?pass101(b[k]):group103==='All'||(group103==='20'?!k.startsWith('T'):group103==='32'?k.startsWith('T'):k.startsWith(group103)));
 if(!winner){
  const rows=keys.map(k=>b[k]);
  out+=cards(['C03 longs',b['A05.1'].signals],['With fills',rows.filter(r=>r.n).length+' / '+keys.length],['Positive net',rows.filter(r=>r.net>0).length],[validation?'Passed screen':'History only',validation?rows.filter(pass).length:'—']);
  out+=menu103('lev',levels103.map(x=>[x,x+'×']),l)+menu103('group',[['All','All 52'],['20','Original extensions · 20'],['32','Split exits · 32'],...['A05','A06','B17','B18','C18','TE','TF','TG','TH'].map(k=>[k,k])],group103);
  out+=menu103('sort',['Net','Less top 3','Toughest','Fills','ID'].map(x=>[x,x]),sort103);
  out+=note('Screen requires 50 fresh fills, complete outcomes, no liquidations and positive net after removing the three biggest wins at base, +1 and +3 bp per side. Passing is a research signal only.');
 }
 const score=r=>winner||sort103==='Net'?r.net:sort103==='Less top 3'?r.net-r.top3:sort103==='Toughest'?r.severe-r.severeTop:sort103==='Fills'?r.n:0;
 keys.sort((a,z)=>(winner||sort103!=='ID'?Number(!!b[z].n)-Number(!!b[a].n):0)||score(b[z])-score(b[a])||a.localeCompare(z));
 if(!b['A05.1'].signals)out+=note(validation?'Waiting for the first new C03 long to close. Historical trades stay separate.':'No earlier C03 longs available.');
 else if(!keys.length)out+=note('No matching winners in this period at this leverage.');
 if(keys.length)out+=table('ID|Net|Net %|Fills|Win %|Screen|Less top 3|+1 bp|+3 bp|+1 less 3|+3 less 3|Control|Δ vs control|Liq.|Avg ×|Drawdown|Skipped|Missing|Rule',keys.map(k=>{
  const r=b[k],m=v=>r.n?money10(v):'—';
  return ['V103-'+k,m(r.net),r.n?netPct(r.net):'—',r.n,rate(r.w,r.n),!validation?'Replay':r.missing+r.missed?'Incomplete':r.n<50?r.n+' / 50':pass(r)?'Passed':'Below criteria',m(r.net-r.top3),m(r.stress),m(r.severe),m(r.stress-r.stressTop),m(r.severe-r.severeTop),esc(s.catalog[k][0]),r.parentN&&r.parentN===r.signals?money10(r.net-r.parent):'—',r.bust,r.n?num(r.actual/r.n,1):'—',m(r.dd),r.skip,r.missing+r.missed,esc(s.catalog[k][1])]
 }));
 return out+note('C18 applies a leverage cap. Split exits use proportional saved fills at 60 and 120 seconds. Late shares are for deep BTC/ETH confirmation, shallow confirmation and book support alone. TH uses quarter size on deep leader signals. Controls use the same opportunities, including skips. Shared trades overlap.')+(winner?'<button data-tab="14">Open all 52</button>':'')
}
document.addEventListener('click',e=>{
 const {lab103:key,value}=e.target.dataset;
 if(!key)return;
 if(key==='phase')phase103=value;
 if(key==='lev')lev103=Number(value);
 if(key==='group')group103=value;
 if(key==='sort')sort103=value;
 render()
});
