'use strict';
(function(root){
 const number=(x,min=0,max=1e12)=>typeof x==='number'&&Number.isFinite(x)&&x>=min&&x<=max?x:null;
 const int=x=>Number.isSafeInteger(x)&&x>=0&&x<=1e10?x:null;
 const stamp=x=>typeof x==='string'&&x.length<=40&&/^\d{4}-\d\d-\d\dT/.test(x)&&/(?:Z|[+-]\d\d:\d\d)$/i.test(x)&&Number.isFinite(Date.parse(x))?new Date(x).toISOString():null;
 const obj=x=>x&&typeof x==='object'&&!Array.isArray(x)?x:{};
 const costKeys=['25','80','160','200'],features=['return','volatility','efficiency','range_pressure','imbalance','depletion','spread'];
 const ref=x=>typeof x==='string'&&/^(?:H\d{1,8}|[a-f0-9]{12,64}|EXT-T[1-5]-\d{1,5})$/i.test(x)?x:null;
 function continuous(raw,now){
  const x=obj(raw);if(x.version!==55)return null;
  const check=(v,set)=>set.split(' ').includes(v)?v:null,at=t=>stamp(t)&&Date.parse(t)<=now+120000?stamp(t):null;
  const family=f=>check(f,'impulse efficiency acceleration range_position breakout body wick expansion shock persistence mean_distance');
  const valid=a=>Array.isArray(a)&&a.every(i=>int(i)!==null);
  const list=(v,max)=>Array.isArray(v)?v.slice(0,max).filter(Array.isArray):[];
  if(!at(x.updated)||!valid(x.ready)||x.ready.length!==6||!valid(x.counts)||x.counts.length!==7||!valid(x.methods)||x.methods.length!==4)return null;
  const history=list(x.history,288).map(r=>[at(r[0]),int(r[1]),int(r[2]),int(r[3]),int(r[4]),number(r[5]),int(r[6]),family(r[7]),int(r[8]),int(r[9]),int(r[10]),int(r[11])]);
  if(history.some(r=>!r[0]||![15,30,60].includes(r[6])||!valid(r.slice(1,5))||!valid(r.slice(8))||r[8]!==r[9]+r[10]+r[11]))return null;
  if(x.counts.reduce((a,b)=>a+b,0)!==(history[0]?.[3]??0))return null;
  return {version:55,updated:at(x.updated),history,ready:x.ready,counts:x.counts,methods:x.methods,mib:number(x.mib),
   state:check(x.state,'refill_limited loading refilling screened advisory_after_commit deferred error'),
   reason:check(x.reason,'resource_reserve operator_stop profile_disallows_work legacy_queue_active legacy_director_active_or_unknown Q1_changed_review_required insufficient_Q1_coverage'),
   disabled:x.disabled===true,forward_error:x.forward_error===true,
   paper:list(x.paper,2).map(a=>[int(a[0]),int(a[1]),int(a[2]),int(a[3]),number(a[4],-1e12)]),
   advice:list(x.advice,12).map(a=>[at(a[0]),check(a[1],'accepted attempted invalid busy unavailable'),family(a[2])]),
   top:list(x.top,8).map(a=>[check(a[0],'1/15 -1/15 1/30 -1/30 1/60 -1/60'),int(a[1]),number(a[2],-1e9),number(a[3]),number(a[4]),number(a[5],0,1),number(a[6]),check(a[7],'negative_at_low_cost cost_or_target_sensitive too_infrequent payoff profit_factor unstable_or_incomplete development_candidate')])};
 }
 function five(raw,now=Date.now()){
  const v=obj(raw), ok=t=>stamp(t)&&Date.parse(t)<=now+120000?stamp(t):null;
  if(v.version!==5||!ok(v.updated)||!Array.isArray(v.history)||v.history.length>120)return null;
  const val=(x,s)=>s.split(' ').includes(x)?x:null;
  const lane=x=>val(x,'1/15 -1/15 1/30 -1/30 1/60 -1/60');
  const fam=x=>val(x,'impulse efficiency acceleration range_position breakout body wick expansion shock persistence mean_distance');
  const rows=(x,n)=>Array.isArray(x)?x.slice(0,n).filter(Array.isArray):[];
  const history=rows(v.history,120).map(a=>[ok(a[0]),lane(a[1]),int(a[2]),fam(a[3])]);
  if(history.some(a=>!a[0]||!a[1]||a[2]==null||a[2]>500))return null;
  const reasons={};
  for(const k of 'negative_at_low_cost sparse cost_or_target_sensitive too_infrequent payoff profit_factor unstable_or_incomplete development_candidate'.split(' '))reasons[k]=int(obj(v.reasons)[k])??0;
  const total=Object.values(reasons).reduce((a,b)=>a+b,0);
  if(total>500*history.length||total-reasons.sparse!==history.reduce((a,b)=>a+b[2],0))return null;
  return {version:5,updated:ok(v.updated),state:val(v.state,'screened checking screening advisory_after_commit deferred error development_budget_complete'),
    reason:val(v.reason,'operator_stop resource_reserve profile_disallows_work legacy_queue_active legacy_director_active_or_unknown research_lock_or_access Q1_data_changed_review_required insufficient_Q1_coverage'),
    shadow:val(v.shadow,'no_development_candidates waiting_next_closed_block paper_block_recorded skipped_reserved skipped_missing_bars'),
    history,reasons,blocks:int(v.blocks),skips:int(v.skips),
    advice:rows(v.advice,8).map(a=>[ok(a[0]),val(a[1],'accepted invalid busy attempted unavailable'),fam(a[2])]),
    top:rows(v.top,5).map(a=>[lane(a[0]),int(a[1]),number(a[2],-1e9),number(a[3]),number(a[4]),number(a[5],0,1),number(a[6])])};
 }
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
  return {v55:continuous(x.v55,now),v5:five(x.v5,now),v4,schema:'aqre-hq-detail-1',engine:'2.8.5',paper_only:true,live_trading:false,generated_at:at,ledger_completed:int(x.ledger_completed),sample_limit:100,trials,inference};
 }
 const api={normalize,costKeys,five};root.AQREDetailSchema=api;if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(globalThis);
