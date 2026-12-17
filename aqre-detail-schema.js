'use strict';
(function(root){
 const number=(x,min=0,max=1e12)=>typeof x==='number'&&Number.isFinite(x)&&x>=min&&x<=max?x:null;
 const int=x=>Number.isSafeInteger(x)&&x>=0&&x<=1e10?x:null;
 const stamp=x=>typeof x==='string'&&x.length<=40&&/^\d{4}-\d\d-\d\dT/.test(x)&&/(?:Z|[+-]\d\d:\d\d)$/i.test(x)&&Number.isFinite(Date.parse(x))?new Date(x).toISOString():null;
 const obj=x=>x&&typeof x==='object'&&!Array.isArray(x)?x:{};
 const costKeys=['25','80','160','200'],features=['return','volatility','efficiency','range_pressure','imbalance','depletion','spread'];
 const ref=x=>typeof x==='string'&&/^(?:H\d{1,8}|[a-f0-9]{12,64}|EXT-T[1-5]-\d{1,5})$/i.test(x)?x:null;
 function normalize(raw,now=Date.now()){
  const x=obj(raw),at=stamp(x.generated_at);
  if(x.schema!=='aqre-hq-detail-1'||x.paper_only!==true||x.live_trading!==false||x.engine!=='2.8.5'||!at||Date.parse(at)>now+120000||!Array.isArray(x.trials)||x.trials.length>100)throw Error('Invalid detail report');
  const seen=new Set(),trials=[];
  for(const item of x.trials){
   const t=obj(item),id=typeof t.id==='string'&&/^[a-f0-9]{64}$/.test(t.id)?t.id:null,finished=stamp(t.finished);
   if(!id||seen.has(id)||!finished||Date.parse(finished)>Date.parse(at)+120000||!['candles','depth'].includes(t.data)||![-1,1].includes(t.side)||![5,15,30,60].includes(t.horizon)||![50,100].includes(t.stop_bps))continue;
   seen.add(id);const costs={};
   for(const k of costKeys){const c=obj(obj(t.costs)[k]);if(!Object.keys(c).length)continue;costs[k]={trades:int(c.trades),unknown_paths:int(c.unknown_paths),net_sum_bps:number(c.net_sum_bps,-1e12),win_rate:number(c.win_rate,0,1),realized_rr:number(c.realized_rr),profit_factor:number(c.profit_factor),trades_per_calendar_day:number(c.trades_per_calendar_day),max_additive_drawdown_bps:number(c.max_additive_drawdown_bps)};}
   trials.push({source:["model_selected","reviewed_fallback"].includes(t.source)?t.source:null,id,finished,duration_seconds:number(t.duration_seconds,0,604800),data:t.data,side:t.side,horizon:t.horizon,stop_bps:t.stop_bps,features:Array.isArray(t.features)?[...new Set(t.features.filter(v=>features.includes(v)))].sort():[],refs:Array.isArray(t.refs)?[...new Set(t.refs.map(ref).filter(Boolean))].slice(0,12):[],window_start:number(t.window_start,0,4102444800),window_end:number(t.window_end,0,4102444800),observations:int(t.observations),costs});
  }
  trials.sort((a,b)=>Date.parse(b.finished)-Date.parse(a.finished));
  const u=obj(x.inference),inference={sample_count:int(u.sample_count),prompt_tokens:int(u.prompt_tokens),generated_tokens:int(u.generated_tokens),elapsed_seconds:number(u.elapsed_seconds),timed_calls:int(u.timed_calls),event_limit:int(u.event_limit),sample_truncated:typeof u.sample_truncated==='boolean'?u.sample_truncated:null};
  const z=obj(x.v4),valid=t=>stamp(t)&&Date.parse(t)<=now+120000?stamp(t):null;
  const pick=(v,list)=>list.includes(v)?v:null;
  const names=['breakout','failed_break','mean_reclaim','trend_pullback','wick_rejection','acceleration'];
  const v4=z.release==='4.0.0'?{release:'4.0.0',at:valid(z.at),elapsed:number(z.elapsed),done:int(z.done),screens:int(z.screens),remaining:int(z.remaining),attempted:typeof z.attempted==='boolean'?z.attempted:null,
    state:pick(z.state,['completed','deferred','no eligible candle window','snapshot changed','waiting for a new eligible closed day']),
    recovery:pick(z.recovery,['verified','awaiting_new_trial']),
    families:Array.isArray(z.families)?names.flatMap(name=>{const f=z.families.find(y=>y?.name===name);return f&&int(f.count)!=null&&int(f.positive)!=null&&f.positive<=f.count?[{name,count:f.count,positive:f.positive,last:valid(f.last)}]:[]}):null}:null;
  return {v4,schema:'aqre-hq-detail-1',engine:'2.8.5',paper_only:true,live_trading:false,generated_at:at,ledger_completed:int(x.ledger_completed),sample_limit:100,trials,inference};
 }
 const api={normalize,costKeys};root.AQREDetailSchema=api;if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(globalThis);
