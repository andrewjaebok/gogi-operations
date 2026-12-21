'use strict';
const keys105=["TG-R30", "TG-R21", "X626", "X621", "X622", "X576", "X651", "X606", "X561", "X431", "X531", "X486", "X441", "X516", "X471", "X386", "X341", "X296", "X371", "X326", "X281", "X351", "X306", "X506", "X461", "X416", "X251", "X206", "X161", "X236", "X191", "X146", "X261", "X216", "X171", "X641", "X596", "X551"],levels105=[100,200,300,400],profiles105=['100','200','300','400','Tiered','Defensive','Range cap','Cap300'],filters105=['Off','Thin','Thin or low volume','Fallback only','Confirmed'],phases105=['History','Validation','Continuation'];
let data105=null,meta105=null,issue105='',busy105=false,seen105=0,phase105='Validation',lev105='Cap300',filter105='Off',sort105='Net',group105='All';
function ready105(){return !!data105&&(!source91||Math.abs(meta105.origin-source91.health.since)<.001)&&(!meta10||Math.abs(meta105.parentCut-meta10.cut)<.001)}
function status105(){
 if(!data105)return issue105||'Waiting for 10.5 on the paired PC. Earlier labs run independently.';
 if(!ready105())return 'Source history changed. Results hidden until the sources match.';
 const m=meta105,age=Math.max(0,Math.floor((Date.now()-seen105)/1000));
 return issue105+(age>120?'Stale · ':'')+'Last sync '+age+'s ago · '+Math.floor(m.uptime/60)+' min uptime · '+m.restarts+' restarts · '+m.matched+' C03 longs · '+m.gaps+' validation gaps · '+m.afterGaps+' later gaps · '+m.mismatch+' replay differences out of 304'+(!seen10||Date.now()-seen10>150000?' · Check 10.0 feed':'')
}
async function refresh105(host){
 if(busy105||!host.lab105)return;
 busy105=true;
 try{
  const known=meta105?meta105.origin+'/'+meta105.revision:'',p=await host.lab105(known),m=p?.data;
  if(!m){data105=meta105=null;issue105='';return}
  if(m.version!=='10.5'||m.rules!==38||m.comparisons!==1520||m.cut!==1797874800||m.watermark!==1730||!Number.isInteger(m.revision)||!Number.isFinite(m.cut)||!Number.isFinite(Date.parse(p.seen))||JSON.stringify(m.levels)!==JSON.stringify(levels105)||!/^[a-f0-9]{64}$/.test(m.signature))throw Error();
  if(m.blob){
   const reader=new Blob([Uint8Array.from(atob(m.blob),x=>x.charCodeAt(0))]).stream().pipeThrough(new DecompressionStream('gzip')).getReader();
   let bytes=0,chunks=[];
   while(true){const r=await reader.read();if(r.done)break;bytes+=r.value.length;if(bytes>5000000){await reader.cancel();throw Error()}chunks.push(r.value)}
   const s=JSON.parse(await new Blob(chunks).text());
   if(s.fields.join(' ')!=='signals n w skip missing missed net top3 stress stressTop severe severeTop bust dd actual rejected margin')throw Error();
   if(m.counts.Validation>200||phases105.reduce((a,h)=>a+m.counts[h],0)!==m.matched)throw Error();
   for(const h of phases105)for(const l of profiles105)for(const f of filters105){
    const rows=s.books[h][l][f];
    if(Object.keys(rows).length!==38)throw Error();
    for(const k of keys105){
     const a=rows[k];if(a.length!==s.fields.length||!a.every(Number.isFinite)||s.catalog[k].length!==5)throw Error();
     const r=Object.fromEntries(s.fields.map((x,i)=>[x,a[i]]));
     if(r.signals!==m.counts[h]||r.signals!==r.n+r.skip+r.missing+r.missed+r.rejected||r.w>r.n||r.bust>r.n||r.n<0)throw Error();
     rows[k]=r
    }
   }
   data105=s
  }else if(known!==m.origin+'/'+m.revision||!data105||m.signature!==meta105.signature||m.cut!==meta105.cut)throw Error();
  meta105={...m,blob:undefined};seen105=Date.parse(p.seen);issue105=''
 }catch{issue105='10.5 refresh failed. '}
 finally{busy105=false;if(!busy&&[0,2,12,16].includes(tab))render()}
}
function menu105(key,values,value){
 return '<nav style="margin:10px 0">'+values.map(([id,label])=>'<button type="button" data-lab105="'+key+'" data-value="'+esc(id)+'" class="'+(id===value?'on':'')+'" aria-pressed="'+(id===value)+'">'+esc(label)+'</button>').join('')+'</nav>'
}
function filterLabel105(f){return ['Original rules','Reject Thin','Reject Thin or low volume','Reject Thin on fallback','Confirmed only'][filters105.indexOf(f)]}
function phaseMenu105(){
 return menu105('phase',[['Validation','Independent validation'],['History','Historical replay'],['Continuation','After validation']],phase105)
}
function overview105(){
 return '<section><strong>10.5　 /　 PAPER VALIDATION</strong>'+title('38 accounts · 1,520 comparisons')+'<p id="health105">'+esc(status105())+'</p><button class="on" data-tab="16">Open 10.5'+(ready105()?' · '+meta105.counts.Validation+' / 200 signals':'')+'</button></section>'
}
function lab105(){
 let out=title('10.5 · Reversal research')+'<p id="health105">'+esc(status105())+'</p>';
 if(!ready105())return out+note('Install 10.5 once on the paired Windows PC. Leave 9.1 and 10.0 running. No restart required.');
 const m=meta105,s=data105,b=s.books[phase105][lev105][filter105],keys=keys105.filter((k,i)=>group105==='All'||(group105==='Five'?i<5:i>=5));
 const cash=(r,n)=>r.n?money10(n):'—';
 const score=r=>sort105==='Net'?r.net:sort105==='Less top 3'?r.net-r.top3:sort105==='+1 bp less 3'?r.stress-r.stressTop:sort105==='+3 bp less 3'?r.severe-r.severeTop:sort105==='Fills'?r.n:0;
 if(sort105!=='Roster')keys.sort((a,c)=>Number(!!b[c].n)-Number(!!b[a].n)||score(b[c])-score(b[a])||a.localeCompare(c));
 out+=cards(['Paper accounts','38'],['Comparisons','1,520'],['Fresh C03 longs',m.counts.Validation+' / 200'],['Primary test',esc(m.primary)]);
 out+=title('TG-R30 · Independent validation')+table('Exposure|Fills|Wins|Net|Net %|Less top 3|+1 bp less 3|+3 bp less 3|Liquidations',['400','Cap300'].map(p=>{
  const r=s.books.Validation[p].Off['TG-R30'];
  return [p==='400'?'Fixed 400×':'300× range cap',r.n,r.w,cash(r,r.net),r.n?netPct(r.net):'—',cash(r,r.net-r.top3),cash(r,r.stress-r.stressTop),cash(r,r.severe-r.severeTop),r.bust]
 }));
 out+=note('This comparison stays fixed. The first 200 eligible C03 long signals from Dec 21, 2026 at 09:40 Pacific count, including skipped signals. At least 50 fills per arm are required. Later trades continue separately.');
 if(m.mismatch||m.gaps)out+=note('Review source gaps or replay differences before interpreting the results. Validation is blocked.');
 out+=title('Explore all strategies')+phaseMenu105();
 out+=menu105('level',profiles105.map(p=>[p,Number(p)?p+'×':p==='Cap300'?'300× range cap':p==='Range cap'?'200× range cap':p]),lev105);
 const exposure={Tiered:'400 / 300 / 200 / 100',Defensive:'300 / 200 / 100 / 100','Range cap':'400 / 400 / 200 / 100',Cap300:'400 / 400 / 300 / 100'}[lev105];
 out+=note(exposure?'Leverage for leader, support, unconfirmed range and fallback entries respectively · '+exposure+'×':'Fixed at '+lev105+'× for every filled entry.');
 out+=menu105('filter',filters105.map(f=>[f,filterLabel105(f)]),filter105);
 out+=menu105('group',[['All','All 38'],['Five','Original 5'],['New','Additional 33']],group105);
 out+=menu105('sort',['Roster','Net','Less top 3','+1 bp less 3','+3 bp less 3','Fills'].map(x=>[x,x]),sort105);
 out+=note(phase105+' · '+m.counts[phase105]+' opportunities · '+keys.filter(k=>b[k].n).length+' accounts with fills · '+keys.filter(k=>b[k].net>b[k].top3+.00001).length+' positive without top three wins. Shared trades overlap.');
 if(filter105==='Thin or low volume')out+=note('Volume below 25% of the prior ten-minute average is rejected. Unknown inputs are counted separately.');
 out+=table('Strategy|Fills|Wins|Win %|Net|Net %|Less top 3|+1 bp less 3|+3 bp less 3|Liq.|Drawdown|Avg ×|Skipped|Rejected|Unknown|Deep|Leader|Support|Range size|Fallback',keys.map(k=>{
  const r=b[k],v=s.catalog[k];
  return [esc(k),r.n,r.w,rate(r.w,r.n),cash(r,r.net),r.n?netPct(r.net):'—',cash(r,r.net-r.top3),cash(r,r.stress-r.stressTop),cash(r,r.severe-r.severeTop),r.bust,cash(r,r.dd),r.n?num(r.actual/r.n,1)+'×':'—',r.skip,r.rejected,r.missing+r.missed,...v.slice(0,4).map(x=>num(x*100,0)+'%'),v[4]==='skip'?'Skip':'15s half']
 }));
 return out+note('Deep, Leader and Support show the percentage held to 120 seconds. The rest exits at 60 seconds. Each stress test removes its own three largest positive outcomes. All amounts are paper estimates.');
}
document.addEventListener('click',e=>{
 const {lab105:key,value}=e.target.dataset;if(!key)return;
 if(key==='phase')phase105=value;
 if(key==='level')lev105=value;
 if(key==='filter')filter105=value;
 if(key==='sort')sort105=value;
 if(key==='group')group105=value;
 render();
});
