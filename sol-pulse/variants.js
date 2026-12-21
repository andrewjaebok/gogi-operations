'use strict';
let filter101='All positive',phase101='Forward',level101=100,view101='Results',data101=null,meta101=null,issue101='',seen101=0,loading101=false;
const ids101='E07-10-1 E07-10-2 E07-10-3 C14-11-1 C14-11-2 H18-04-1 H18-04-2 C03-1 C03-2 E07-11-1 C03-07-1 C03-07-2'.split(' ');
function pass101(r,mode=filter101){
 if(!r||r.n<=0||r.net<=0)return false;
 if(mode==='Win rate 80–100%')return r.w*5>=4*r.n&&r.w<=r.n;
 if(mode==='Net 80–100%')return r.net>=8&&r.net<=10;
 return true
}
function ready101(){return !!data101&&(!source91||Math.abs(meta101.origin-source91.health.since)<.001)&&(!meta10||Math.abs(meta101.parentCut-meta10.cut)<.001)}
function status101(){
 if(!data101)return issue101+'Waiting for 10.1 on the paired PC. Leave 9.1 and 10.0 running.';
 if(!ready101())return 'Parent history mismatch. Waiting for matching data.';
 const age=Math.floor((Date.now()-seen101)/1000),lag=Math.max(0,(meta10?.revision||0)-meta101.revision,(source91?.health.resolved||0)-meta101.revision);
 return issue101+(age>120?'Stale · ':'')+'Synced '+age+'s ago · '+meta101.revision+' setups · '+lag+' behind · 90 parent comparisons checked · '+meta101.restarts+' retries'
}
async function refresh101(host){
 if(loading101||!host.lab101)return;
 loading101=true;
 try{
  const known=meta101?meta101.origin+'/'+meta101.revision:'',p=await host.lab101(known),m=p?.data;
  if(!m){meta101=data101=null;issue101='';return}
  if(m.version!=='10.1'||m.rules!==12||!Number.isInteger(m.revision)||!Number.isFinite(m.cut)||!Number.isFinite(Date.parse(p.seen))||JSON.stringify(m.levels)!==JSON.stringify(all93))throw Error();
  if(m.blob){
   const bytes=Uint8Array.from(atob(m.blob),x=>x.charCodeAt(0)),rd=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip')).getReader();
   let size=0,chunks=[];
   while(true){const r=await rd.read();if(r.done)break;size+=r.value.length;if(size>3000000){await rd.cancel();throw Error()}chunks.push(r.value)}
   const data=JSON.parse(await new Blob(chunks).text());
   for(const phase of ['History','Forward','Combined'])for(const l of all93){
    const b=data.books[phase][l];
    for(const k of ids101){
     const a=b[k];if(!data.catalog[k]||a.length!==data.fields.length||!a.every(Number.isFinite))throw Error();
     const r=Object.fromEntries(data.fields.map((f,i)=>[f,a[i]]));
     if(r.signals!==r.n+r.skip+r.missing+r.missed||r.w>r.n||r.parentN+r.missing!==r.signals||!Number.isFinite(r.net))throw Error();
     b[k]=r
    }
   }
   data101=data
  }else if(known!==m.origin+'/'+m.revision||!data101)throw Error();
  meta101={...m,blob:undefined};seen101=Date.parse(p.seen);issue101=''
 }catch{issue101='Refresh failed. '}
 finally{loading101=false;if(!busy&&(tab===2||tab===11||tab===0))render()}
}
function controls101(key,items,sel){
 return '<nav style="margin:10px 0">'+items.map(x=>'<button type="button" data-vkey="'+key+'" data-vval="'+x+'" aria-pressed="'+(sel===x)+'" class="'+(sel===x?'on':'')+'">'+x+(key==='lev'?'×':'')+'</button>').join('')+'</nav>'
}
function range101(){
 return '<div style="margin:12px 0"><strong>WINNERS　 /　 15 LEVERAGES</strong>'+controls101('range',['All positive','Win rate 80–100%','Net 80–100%'],filter101)+note('Counts include positive 10.1 variants, 10.0 shadows and A–H in their selected periods. Win rate uses closed fills. Net % uses cumulative net divided by one trade’s margin. Both ranges include 80% and 100%.')+'</div>'
}
function hits101(l){
 const a=available92()?groupIds(winnerGroup).map(k=>levels92[l]?.stats[k]).filter(r=>pass101(r)&&(filter91!=='stress'||r.net>r.best&&r.stress>0)):[];
 const b=ready10()?Object.values(snapshot10.books[period10][l].accounts).filter(r=>pass101(r)):[];
 const c=ready101()?Object.values(data101.books[phase101][l]).filter(r=>pass101(r)):[];
 return a.length+b.length+c.length
}
function lab101(winners=false){
 const L=winners?selected92:level101;
 let out=title((winners?'Variant winners':'10.1 · Variant lab')+' · '+L+'×')+'<p id="health101">'+esc(status101())+'</p>';
 if(!ready101())return out;
 const s=data101,b=s.books[phase101][L],keys=ids101.filter(k=>!winners||pass101(b[k]));
 out+=controls101('phase',['Forward','History','Combined'],phase101)+note('Forward starts '+new Date(meta101.cut*1000).toISOString().slice(0,19).replace('T',' ')+' UTC. History covers earlier signals. Combined removes the three largest wins once across both periods.');
 if(!winners){
  const a=Object.values(b);
  out+=cards(['Variants with fills',a.filter(r=>r.n).length+' / 12'],['Positive net',a.filter(r=>r.net>0).length],['Positive less top 3',a.filter(r=>r.net-r.top3>1e-7).length],['Positive at +1 bp',a.filter(r=>r.stress>0).length])+controls101('lev',all93,L)+controls101('view',['Results','Compare','Less top 3'],view101);
  if(view101!=='Results')return out+note('E07-10-3 treats the selected leverage as a ceiling. A dash means no fills.')+table('Variant|'+all93.map(l=>l+'×|Net %').join('|'),keys.map(k=>[k,...all93.flatMap(l=>{const r=s.books[phase101][l][k],v=r.net-(view101==='Results'?0:view101==='Less top 3'?r.top3:0);return r.n?[money10(v),netPct(v)]:['—','—']})]))
 }else keys.sort((a,c)=>b[c].net-b[a].net)
 out+=note('Parent net uses only signals with available inputs. Skips count as zero in Δ. A dash means no fills. E07-10-3 caps leverage. Dollar projections use $10 fills.')+
 table('Variant|Net|Net %|Fills|Win %|Parent|Parent net|Δ vs parent|Less top 3|+1 bp|+3 bp|Drawdown|Liq.|Avg ×|Signals|Skipped|Missing|Long|Short',keys.map(k=>{
  const r=b[k],m=v=>r.n?money10(v):'—';
  return [k+' · '+esc(s.catalog[k][1]),m(r.net),r.n?netPct(r.net):'—',r.n,rate(r.w,r.n),esc(s.catalog[k][0]),r.parentN?money10(r.parent):'—',r.parentN?money10(r.net-r.parent):'—',m(r.net-r.top3),m(r.stress),m(r.severe),m(r.dd),r.bust,num(r.actual/r.n,1),r.signals,r.skip+r.missed,r.missing,m(r.long),m(r.short)]
 }));
 return out+(winners?'<button data-tab="11">Open variant lab</button>':'')
}
document.addEventListener('click',e=>{
 const {vkey,vval}=e.target.dataset;if(!vkey)return;
 if(vkey==='phase')phase101=vval;
 if(vkey==='view')view101=vval;
 if(vkey==='lev')level101=+vval;
 if(vkey==='range')filter101=vval;
 render()
})
