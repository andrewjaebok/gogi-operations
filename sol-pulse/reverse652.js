"use strict";
const reverse652=(()=>{
 const names={Trend:"Trend alignment",Pullback:"EMA pullback",Exhaustion:"Exhaustion",Sweep:"Sweep reclaim",Breakout:"Range break",Flow:"Order flow",Absorption:"Absorption",Lead:"Venue lead",Regime:"Regime filter",Qualified:"Combined entry",Selector:"Strategy selector",Control:"Control"};
 let snapshot=null,last=-Infinity,pending=false,failed=false,loaded=false,epoch=0;
 function reset(){snapshot=null;last=-Infinity;epoch++;loaded=failed=false}
 function refresh(){
   if(!host?.reverse652||document.hidden||pending||performance.now()-last<30000)return;
   last=performance.now();pending=true;const key=epoch;
   Promise.resolve().then(()=>host.reverse652()).then(x=>{
     if(key!==epoch)return;
     if(x&&x.data?.version!=="6.5.2")throw Error();
     snapshot=x;loaded=true;failed=false;
   }).catch(()=>{if(key===epoch)failed=true}).finally(()=>{pending=false});
 }
 function panel(){
   try{
     refresh();
     const d=snapshot?.data,age=now()-Date.parse(snapshot?.seen)/1000;
     const status=!host?.reverse652?"Refresh HQ":failed?"Report unavailable":!loaded?"Checking connection":!d?"Awaiting reverse runner":
       !(age>=-5&&age<95)?"Report stale":d.lag?"Catching up":!(now()-d.last<95)?"Waiting for prices":"Tracking pairs";
     let count=0,open=0,excluded=0;
     const rows=Object.entries(names).map(([key,name])=>{
       const [n,w,r,b,p,g,m]=d?.stats?.[key]||Array(7).fill(0);
       if(![n,w,r,b,p,g,m].every(x=>Number.isSafeInteger(x)&&x>=0)||n!==w+r+b)throw Error();
       count+=n;open+=p;excluded+=g+m;
       return [name,n,n?w+" / "+n+" · "+pc(w/n):"—",n?r+" / "+n+" · "+pc(r/n):"—",
         n?((r>w?"+":"")+fmt(100*(r-w)/n,1)+" pp"):"—",b,p,g,m];
     });
     return '<article class="lab55"><small>6.5.2 &nbsp; / &nbsp; REVERSE PAPER TEST</small><h2>'+status+'</h2>'+
       p(d?"Tracking entries since "+utc(d.start)+" UTC · Last upload "+sec(age)+" ago":"Run Install.cmd from the 6.5.2 Windows folder. Leave the original engines running.")+
       '<div class="stats">'+stat("Completed pairs",count,"Across 12 studies")+stat("Pending",open,"Waiting for both outcomes")+stat("Excluded",excluded,"Unscored or mismatched")+'</div></article>'+
       card("Original vs. reverse",table("Strategy|Pairs|Original wins|Reverse wins|Difference|Both lost|Pending|Unscored|Mismatch",rows)+
       p("Difference is reverse minus original in percentage points. Totals include overlapping signals. Each row compares only its own matched entries."))+
       grid(card("How entries match",p("Each new 6.5 entry gets an opposite side at the same simulated price and time. Both sides follow the same Kraken trades. Either side can lose before the five-second profit window opens.")),
       card("What counts",p("Only verified pairs with two settled outcomes count. Gaps, expirations, timeouts and replay mismatches stay out. Rates can differ from the full Research 6.5 history. No real orders or changes to model selection.")));
   }catch{return card("Reverse test unavailable",p("The original research runs independently."))}
 }
 return {panel,reset};
})();
