"use strict";
// Read-only comparison of frozen forecasts. No interval, storage or order API.
const shadow57 = (() => {
  let data=null, failed=false, busy=false, tried=-Infinity, epoch=0;
  const valid=x=>Number.isFinite(x)&&x>=0&&x<=1;
  function estimate(row){
    const [,, ,v3,,v5,n,,,,,,error,base,checks]=row;
    if(!valid(v3)||!valid(v5)||!(n>=50))return null;
    // Only information saved at prediction time. No future settlement inputs.
    let w=.25;
    if(valid(error)&&valid(base)&&checks>=50)
      w=Math.max(.15,Math.min(.65,.35+10*(base-error)));
    return {p:w*v3+(1-w)*v5,w};
  }
  function compare(rows,start){
    const byTime=new Map(rows.map(x=>[x[0]+"-"+x[1],x]));
    const latest=rows.at(-1)?.[0];
    if(!Number.isFinite(latest))return null;
    const sides=[1,2].map(code=>{
      const history=rows.filter(x=>x[1]===code);
      const last=history.at(-1);
      if(last?.[0]!==latest)throw Error('Incomplete snapshot');
      let until=0,prev=0,n=0,hits=0,entries=0,wins=0;
      const losses=[0,0,0],reg=[0,0,0];let same=0;
      for(const x of history){
        const [t,,market,v3,eligible,v5,,safe,cut,accepted,out,end]=x;
        if(!(t>prev))throw Error('Invalid chronology');
        prev=t;
        const mix=estimate(x);
        if(t<start||t<=until||!mix)continue;
        if(!Number.isFinite(end)||end<t)break;
        until=end;
        if(out!=='win'&&out!=='loss')continue;
        const y=+(out==='win');
        n++;hits+=y;
        if(market===last[2])same++;
        [v3,v5,mix.p].forEach((p,i)=>{
          const loss=(p-y)**2;
          losses[i]+=loss;if(market===last[2])reg[i]+=loss;
        });
        if(byTime.get(t+"-"+(3-code))?.[4]===false&&eligible===true&&accepted===true&&safe>=.8&&valid(cut)&&mix.p>=cut){
          entries++;wins+=y;
        }
      }
      return {last,mix:estimate(last),n,hits,entries,wins,same,reg,losses};
    });
    return {latest,sides};
  }
  function reset(){epoch++;data=null;failed=false;tried=-Infinity}
  function refresh(read,round,start){
    if(!read||busy||!Number.isFinite(round)||(!failed&&data?.latest===round)||performance.now()-tried<15000)return;
    const id=epoch;busy=true;tried=performance.now();
    Promise.resolve().then(read).then(rows=>{
      if(id!==epoch)return;
      data=compare(rows,start);failed=!data;
    }).catch(()=>{if(id===epoch){data=null;failed=true}}).finally(()=>{busy=false});
  }
  return {compare,refresh,reset,get state(){return {data,failed}}};
})();
