'use strict';
const levels104=Array.from({length:10},(_,i)=>100*(1+i));
const keys104=["D447", "D400", "D546", "D434", "D458", "D818", "D435", "D547", "D459", "D420", "D452", "D392", "TG-R30", "D269", "D440", "TE-R30", "D332", "D814", "TF-R30", "D811", "D456", "D438", "D890", "TE-R19", "D549", "D551", "TG-R29", "TF-R19", "TE-R29", "D499", "TF-R29", "D718", "TG-R15", "TE-R15", "D415", "D393", "TF-R15", "TE-R13", "D231", "D029", "D612", "P7874", "D388", "D376", "D380", "D448", "P5112", "D455", "D810", "D646", "D453", "TG-R21", "TE-R21", "D439", "D532", "D446", "D449", "TF-R21", "D320", "D804", "D534", "D443", "TE-R28", "D451", "TG-R20", "TE-R20", "TF-R28", "D256", "D540", "D406", "TF-R20", "TE-R06", "D845", "TF-R06", "D689", "D429", "D550", "D536", "TG-R33", "D244", "D489", "D171", "D490", "D360", "D364", "D430", "D385", "D445", "D533", "D425", "D267", "TG-R12", "TE-R12", "D261", "TE-R01", "TF-R12", "D436", "D273", "TF-R01", "D262"];
let data104=null,meta104=null,issue104='',busy104=false,seen104=0,phase104='Validation',group104='All',sort104='Net',lev104=300;
function ready104(){
 return !!data104&&(!d||Math.abs(meta104.origin90-d.health.since)<.001)&&(!source91||Math.abs(meta104.origin-source91.health.since)<.001)&&(!meta10||Math.abs(meta104.parentCut-meta10.cut)<.001)
}
function status104(){
 if(!data104)return issue104||'Waiting for 10.4 on the paired workstation. Existing labs continue independently.';
 if(!ready104())return 'Source histories differ. Results hidden until the sources match.';
 const age=Math.max(0,Math.floor((Date.now()-seen104)/1000));
 const lag=Math.max(0,(d?.health?.valid||0)-meta104.paths);
 const stale=[seen&&Date.now()-Date.parse(seen)>150000?'9.0':'',seen10&&Date.now()-seen10>150000?'10.0':''].filter(Boolean);
 return issue104+(age>120?'Stale · ':'')+'Synced '+age+'s ago · '+Math.floor(meta104.uptime/60)+' min uptime · '+meta104.paths+' paths · '+meta104.matched+' C03 longs · '+lag+' paths behind · '+meta104.newGaps+' path gaps and '+meta104.gaps91+' batch gaps since start'+(stale.length?' · Check stale feeds '+stale.join(', '):'')
}
async function refresh104(host){
 if(busy104||!host.lab104)return;
 busy104=true;
 try{
  const known=meta104?meta104.origin+'/'+meta104.revision:'',p=await host.lab104(known),m=p?.data;
  if(!m){data104=meta104=null;issue104='';return}
  if(m.version!=='10.4'||m.rules!==100||!Number.isInteger(m.revision)||!Number.isFinite(m.cut)||!Number.isFinite(Date.parse(p.seen))||JSON.stringify(m.levels)!==JSON.stringify(levels104)||!/^[a-f0-9]{64}$/.test(m.signature))throw Error();
  if(m.blob){
   const reader=new Blob([Uint8Array.from(atob(m.blob),x=>x.charCodeAt(0))]).stream().pipeThrough(new DecompressionStream('gzip')).getReader();
   let bytes=0,chunks=[];
   while(true){const r=await reader.read();if(r.done)break;bytes+=r.value.length;if(bytes>5000000){await reader.cancel();throw Error()}chunks.push(r.value)}
   const s=JSON.parse(await new Blob(chunks).text());
   if(s.fields.join(' ')!=='signals missing skip missed n w net stress severe dd top3 bust actual stressTop severeTop margin')throw Error();
   for(const phase of ['History','Validation'])for(const l of levels104){
    const rows=s.books[phase][l];
    if(Object.keys(rows).length!==100)throw Error();
    for(const k of keys104){
     const a=rows[k];if(!Array.isArray(s.catalog[k])||s.catalog[k].length!==2||!s.catalog[k].every(x=>typeof x==="string")||a.length!==s.fields.length||!a.every(Number.isFinite))throw Error();
     const r=Object.fromEntries(s.fields.map((f,i)=>[f,a[i]]));
     if(r.signals!==r.n+r.skip+r.missing+r.missed||r.w>r.n||r.bust>r.n||r.n<0)throw Error();
     rows[k]=r
    }
   }
   for(const l of levels104)for(const k of keys104)if(s.books.History[l][k].signals+s.books.Validation[l][k].signals!==(k.startsWith('T')?m.matched:m.paths))throw Error();
   data104=s
  }else if(known!==m.origin+'/'+m.revision||!data104||m.signature!==meta104.signature||m.cut!==meta104.cut)throw Error();
  meta104={...m,blob:undefined};seen104=Date.parse(p.seen);issue104=''
 }catch{issue104='10.4 refresh failed. '}
 finally{busy104=false;if(!busy&&[0,2,12,15].includes(tab))render()}
}
function menu104(key,values,value){
 return '<nav style="margin:10px 0">'+values.map(([id,label])=>'<button type="button" data-lab104="'+key+'" data-value="'+esc(id)+'" class="'+(id===value?'on':'')+'" aria-pressed="'+(id===value)+'">'+esc(label)+'</button>').join('')+'</nav>'
}
function phaseMenu104(){return menu104('phase',[['Validation','Independent validation'],['History','Historical replay']],phase104)}
function hit104(l){return ready104()&&levels104.includes(+l)?Object.values(data104.books[phase104][l]).filter(pass101).length:0}
function overview104(){
 return '<section><strong>10.4　 /　 FORWARD VALIDATION</strong>'+title('100 accounts · 1,000 comparisons')+'<p id="health104">'+esc(status104())+'</p><button class="on" data-tab="15">Open 10.4 validation</button></section>'
}
function lab104(winner=false){
 const l=winner?Number(selected92):lev104;
 if(winner&&(!ready104()||!levels104.includes(l)))return '';
 let out=title((winner?'10.4 · Winners':'10.4 · Strategy research')+' · '+l+'×')+'<p id="health104">'+esc(status104())+'</p>';
 if(!ready104())return out+note('Install 10.4 once on the paired PC. Leave 9.0, 9.1 and 10.0 running. No workstation restart is needed.');
 const s=data104,b=s.books[phase104][l],validation=phase104==='Validation';
 const pass=r=>r.n>=50&&!r.missing&&!r.missed&&r.net>0&&r.net>r.top3&&r.severe>0&&r.stress>r.stressTop&&r.severe>r.severeTop&&!r.bust;
 out+=phaseMenu104()+note(validation?'New signals only, after '+new Date(meta104.cut*1000).toISOString().slice(0,19).replace('T',' ')+' UTC. Entries already open at startup stay in history.':'Historical replay includes entries already open when 10.4 started. These trades cannot validate the rules.');
 let keys=keys104.filter(k=>group104==='All'||(group104==='paths'?!k.startsWith('T'):group104==='C03'?k.startsWith('T'):k.startsWith(group104)));
 const complete=k=>!(k.startsWith('T')?meta104.gaps91:meta104.newGaps);
 const rows=keys.map(k=>b[k]);
 out+=cards(['With fills',rows.filter(r=>r.n).length+' / '+keys.length],['Positive net',rows.filter(r=>r.net>0).length],['Positive less top 3',rows.filter(r=>r.net>r.top3+1e-7).length],[validation?'Passed screen':'History only',validation?keys.filter(k=>complete(k)&&pass(b[k])).length:'—']);
 out+=menu104('lev',levels104.map(x=>[x,x+'×']),l)+menu104('group',[['All','All 100'],['paths','Price paths · 72'],['C03','C03 · 28'],['TE','TE'],['TF','TF'],['TG','TG']],group104);
  out+=menu104('sort',['Net','Less top 3','Toughest','Fills','ID'].map(x=>[x,x]),sort104);
  out+=note('Paper results settle after the source closes. Strategies share signals. Dollar previews scale linearly.');
  out+=note('Screen requires 50 fresh fills, complete outcomes and no recorded feed gaps, no liquidations and positive net after removing the three biggest wins at base, +1 and +3 bp per side. Passing is a research signal only.');
 const score=r=>winner||sort104==='Net'?r.net:sort104==='Less top 3'?r.net-r.top3:sort104==='Toughest'?r.severe-r.severeTop:sort104==='Fills'?r.n:0;
 keys.sort((a,z)=>(winner||sort104!=='ID'?Number(!!b[z].n)-Number(!!b[a].n):0)||score(b[z])-score(b[a])||a.localeCompare(z));
 if(!rows.some(r=>r.n))out+=note(validation?'Waiting for the first qualifying trade to close. Historical trades stay separate.':'No earlier fills available.');
 else if(!keys.length)out+=note('No matching winners in this period at this leverage.');
 if(keys.length)out+=table('ID|Net|Net %|Fills|Win %|Screen|Less top 3|+1 bp|+3 bp|+1 less 3|+3 less 3|Family|Liq.|Avg ×|Drawdown|Skipped|Missing|Rule',keys.map(k=>{
  const r=b[k],m=v=>r.n?money10(v):'—';
  return ['V104-'+k,m(r.net),r.n?netPct(r.net):'—',r.n,rate(r.w,r.n),!validation?'Replay':!complete(k)||r.missing+r.missed?'Incomplete':r.n<50?r.n+' / 50':pass(r)?'Passed':'Below criteria',m(r.net-r.top3),m(r.stress),m(r.severe),m(r.stress-r.stressTop),m(r.severe-r.severeTop),esc(s.catalog[k][0]),r.bust,r.n?num(r.actual/r.n,1):'—',m(r.dd),r.skip,r.missing+r.missed,esc(s.catalog[k][1])]
 }));
 return out+note('Path accounts reserve one position through the scheduled exit. C03 accounts use proportional 10.0 paper fills. Each leverage is simulated separately.')
}
document.addEventListener('click',e=>{
 const {lab104:key,value}=e.target.dataset;
 if(!key)return;
 if(key==='phase')phase104=value;
 if(key==='lev')lev104=Number(value);
 if(key==='group')group104=value;
 if(key==='sort')sort104=value;
 render()
});
