'use strict';
let snapshot10=null,meta10=null,seen10=0,issue10='',period10='History',family10='All',panel10='Accounts',level10=100;
const parents10=['C03','C14','E07','H18'];
let fetching10=false;
async function refreshShadows(host){
 if(fetching10||!host.lab10)return;
 fetching10=true;
 try{
  const [z]=await Promise.allSettled([host.lab10(known10())]);
  await receive10(z);
  if(!busy&&(tab===2||tab===10||tab===11||tab===12||tab===0))render()
 }catch{issue10='Shadow refresh failed. '}finally{fetching10=false}
}
function known10(){return meta10?meta10.origin+'/'+meta10.revision:''}
async function receive10(z){
 try{
  if(z.status!=='fulfilled')throw Error();
  const packet=z.value,m=packet?.data;
  if(!m){snapshot10=meta10=null;issue10='';return}
  if(m.version!=='10.0'||m.rules!==60||!Number.isInteger(m.revision)||JSON.stringify(m.levels)!==JSON.stringify(all93)||!Number.isFinite(Date.parse(packet.seen)))throw Error();
  if(m.blob){
   const bytes=Uint8Array.from(atob(m.blob),c=>c.charCodeAt(0));
   const rd=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip')).getReader();
   let n=0,chunks=[];
   while(true){let r=await rd.read();if(r.done)break;n+=r.value.length;if(n>10000000){await rd.cancel();throw Error()}chunks.push(r.value)}
   const s=JSON.parse(await new Blob(chunks).text());
   if(s.names.length!==15||s.exits.length!==15||!s.fields.includes('top3'))throw Error();
   function row(a){
    if(!Array.isArray(a)||a.length!==s.fields.length||!a.every(Number.isFinite))throw Error();
    const r=Object.fromEntries(s.fields.map((f,i)=>[f,a[i]]));
    if(r.n+r.skip+r.missing+r.missed!==r.signals||r.w>r.n)throw Error();
    return r
   }
   for(const phase of ['History','Forward'])for(const l of all93){
    const b=s.books[phase][l];
    if(Object.keys(b.accounts).length!==60)throw Error();
    for(const p of parents10){
     s.names.forEach((_,i)=>{let id=p+'-'+String(i+1).padStart(2,'0');b.accounts[id]=row(b.accounts[id])});
     b.exits[p]=b.exits[p].map(row)
    }
    for(const k of [...parents10,'C08'])b.rejected[k]=row(b.rejected[k]);
    b.raw=row(b.raw);b.guard=row(b.guard)
   }
   snapshot10=s
  }else if(known10()!==m.origin+'/'+m.revision)throw Error();
  meta10={...m,blob:undefined};seen10=Date.parse(packet.seen);issue10=''
 }catch{issue10='Shadow refresh failed. '}
}
function status10(){
 if(!meta10)return issue10+'Waiting for 10.0 on the paired workstation. Keep 9.1 running.';
 let age=Math.max(0,Math.floor((Date.now()-seen10)/1000)),lag=Math.max(meta10.behind,(source91?.health.resolved||0)-meta10.revision);
 return issue10+(age>120?'Stale · ':'')+'Synced '+age+'s ago · '+meta10.revision+' setups · '+lag+' behind · '+meta10.matched+' control fills matched · Volume '+meta10.volume+' · Uptime '+Math.floor(meta10.uptime/60)+' min'
}
function ready10(){return snapshot10&&(!source91||Math.abs(source91.health.since-meta10.origin)<.001)}
function stage10(k,r,L){
 if(!r.n)return 'No fills';
 if(r.net<=0)return 'Below target';
 if(r.n<10)return 'Emerging';
 if(r.n<30)return 'Promising';
 if(r.stress<=0||r.net<=r.top3)return 'Fragile';
 const f=snapshot10.books.Forward[L].accounts[k],h=snapshot10.books.History[L].accounts[k];
 return f.n>=100&&f.stress>0&&f.net>f.top3&&h.net>0?'Validation candidate':'Developing'
}
function money10(n){return color(n*window.sizePreview.amount/10)}
function picks10(key,options,sel){return '<nav style="margin:10px 0">'+options.map(v=>'<button data-shadow="'+key+'" data-value="'+v+'" aria-pressed="'+(v===sel)+'" class="'+(v===sel?'on':'')+'">'+v+(key==='level'?'×':'')+'</button>').join('')+'</nav>'}
function list10(l,winners){
 const b=snapshot10.books[period10][l],a=Object.entries(b.accounts).filter(([k,r])=>winners?pass101(r):family10==='All'||k.startsWith(family10));
 if(winners)a.sort((a,b)=>b[1].net-a[1].net);
 return table('Account|Test|Stage|Net|Net %|Δ vs 01|Fills|Win %|Profit factor|Drawdown|Less best|Less top 3|+1 bp|+3 bp|Long|Short|Best|Worst|Liquidations|Avg ×|Signals|Unavailable|Skipped|Missed',a.map(([k,r])=>{
  const ctrl=b.accounts[k.slice(0,3)+'-01'],m=x=>r.n?money10(x):'—';
  return [k,esc(snapshot10.names[+k.slice(-2)-1]),stage10(k,r,l),m(r.net),r.n?netPct(r.net):'—',r.missing?'—':m(r.net-ctrl.net),r.n,num(100*r.w/r.n,1),r.loss?num(r.gains/r.loss):r.gains?'No losses':'—',m(r.dd),m(r.net-r.best),m(r.net-r.top3),m(r.stress),m(r.severe),m(r.long),m(r.short),m(r.best),m(r.worst),r.bust,num(r.actual/r.n,1),r.signals,r.missing,r.skip,r.missed]
 }))
}
function winner10(){
 if(!ready10())return '';
 return '<section>'+title('Shadow winners · '+selected92+'×')+picks10('period',['History','Forward'],period10)+note('Positive paper net. Emerging <10 fills · Promising 10–29 · Developing 30+ with positive stress and net excluding three best wins. Validation candidates require 100+ forward fills passing both checks and positive history.')+list10(selected92,true)+note(status10())+'<button data-tab="10">Open shadow lab</button></section>'
}
function lab10(){
 let html='<strong>10.0　 /　 PAPER RESEARCH</strong>'+title('Shadow lab')+'<p id="health10">'+esc(status10())+'</p>';
 if(!ready10())return html+note(snapshot10?'History mismatch. Check station pairing.':'60 accounts · 15 leverage settings · 900 comparisons. The original accounts continue independently.');
 const s=snapshot10,L=level10,b=s.books[period10][L],rows=Object.values(b.accounts),a=rows.filter(r=>r.n),p=family10==='All'?parents10:[family10];
 html+=picks10('period',['History','Forward'],period10)+note('Forward starts '+new Date(meta10.cut*1000).toISOString().slice(0,19).replace('T',' ')+' UTC. History uses earlier signals. Overlapping experiments share trades.')+
 cards(['Accounts with fills',a.length+' / 60'],['Positive net',a.filter(r=>r.net>0).length],['Positive after removing top 3',a.filter(r=>r.net>r.top3).length],['Positive at +1 bp per side',a.filter(r=>r.stress>0).length])+
 picks10('level',all93,L)+note('Selected '+L+'× · '+usd(window.sizePreview.amount)+' preview. Account 14 treats leverage as a ceiling. All other fills use the selected leverage.')+
 picks10('panel',['Accounts','Compare','Rejected','Exits','Protection','Signals'],panel10);
 if(['Accounts','Exits','Compare'].includes(panel10))html+=picks10('family',['All',...parents10],family10);
 if(panel10==='Accounts')return html+note('01 repeats the parent. Δ includes skipped trades at zero and is hidden if inputs were unavailable. 03 and 06 need 11 minutes of live trades before a signal. Unavailable is never counted as a rejection.')+list10(L,false);
 if(panel10==='Compare')return noteMatrix10(html,b);
 function vals(r){return [r.n,r.w,r.n?money10(r.net):'—',r.n?netPct(r.net):'—',r.bust,money10(r.dd),r.n?money10(r.mfe/r.n):'—',r.n?money10(r.mae/r.n):'—']}
 const cols='|Fills|Wins|Net|Net %|Liquidations|DD|Mean peak|Mean low';
 if(panel10==='Rejected')return html+note('Baseline 2-second entry on filtered setups. C08 also includes missed retests. Counterfactual only.')+table('Parent'+cols,Object.entries(b.rejected).map(([k,r])=>[k,...vals(r)]));
 if(panel10==='Exits')return html+note('Same accepted parent entries. Timers include a modeled two-second exit delay.')+table('Parent|Exit'+cols,p.flatMap(k=>b.exits[k].map((r,i)=>[k,esc(s.exits[i]),...vals(r)])));
 if(panel10==='Protection')return html+note('One control per setup. Guard allows one open position, pauses five minutes after two losses and halts after $20 realized daily loss at the $10 baseline. UTC reset. Skipped '+b.guard.skip+'.')+table('Basket'+cols,[['Unprotected',...vals(b.raw)],['Guarded',...vals(b.guard)]]);
 return html+note('Last 20 accepted setups across both periods. Net is for the first listed parent. Full snapshots are in the local export.')+table('Setup|UTC|Parents|Side|Regime|RSI|Relative volume|Net|Net %',s.recent.filter(r=>r[3]===period10).reverse().map(([j,t,d,h,keys,reg,v,r,n])=>[j,new Date(t*1000).toISOString().slice(5,19),esc(keys.join(', ')),d>0?'Long':'Short',esc(reg),num(r,1),num(v),n[all93.indexOf(L)]===null?'Missed':money10(n[all93.indexOf(L)]),netPct(n[all93.indexOf(L)])]))
}
document.addEventListener('click',e=>{
 const {shadow,value}=e.target.dataset;if(!shadow)return;
 if(shadow==='level')level10=+value;
 if(shadow==='period')period10=value;
 if(shadow==='family')family10=value;
 if(shadow==='panel')panel10=value;
 render()
})

function noteMatrix10(html,b){
 const keys=Object.keys(b.accounts).filter(k=>family10==='All'||k.startsWith(family10));
 return html+note('Net across leverage settings. A dash means no completed fills. Account 14 caps leverage automatically.')+table('Account|'+all93.map(l=>l+'×|Net %').join('|'),keys.map(k=>[k,...all93.flatMap(l=>{const r=snapshot10.books[period10][l].accounts[k];return r.n?[money10(r.net),netPct(r.net)]:['—','—']})]))
}

