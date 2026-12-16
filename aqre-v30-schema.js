'use strict';
/* AQRE V3 supervisor aggregate contract. Never retain prompts, paths, diagnostics prose or code. */
(function(root){
 const obj=x=>x&&typeof x==='object'&&!Array.isArray(x)?x:{};
 const num=x=>typeof x==='number'&&Number.isFinite(x)&&x>=0&&x<=1e12?x:null;
 const count=x=>Number.isSafeInteger(x)&&x>=0&&x<=1e12?x:null;
 const bool=x=>typeof x==='boolean'?x:null;
 const ts=x=>typeof x==='string'&&x.length<=40&&/^\d{4}-\d\d-\d\dT/.test(x)&&/(?:Z|[+-]\d\d:\d\d)$/i.test(x)&&Number.isFinite(Date.parse(x))?new Date(x).toISOString():null;
 const epoch=x=>num(x)!==null&&x<=4102444800?x:null;
 const select=(x,allowed)=>allowed.includes(x)?x:null;
 const numbers=(x,keys,fn=count)=>Object.fromEntries(keys.map(k=>[k,fn(obj(x)[k])]));
 const counterMap=(x,keys)=>Object.fromEntries(keys.map(k=>[k,x&&typeof x==='object'&&!Array.isArray(x)&&!Object.hasOwn(x,k)?0:count(obj(x)[k])]));
 const research=['productive_or_within_interval','active','governance_wait','research_heartbeat_stale','ledger_unavailable','waiting_for_data','missing_history','transport_timeout','transport_truncation','transport_other','worker_failures','method_exhausted','unexplained_no_progress'];
 const collection=['healthy','collection_partial','collection_heartbeat_stale','governance_wait'];
 const incidentKeys=[...research.filter(x=>!['productive_or_within_interval','active','governance_wait','waiting_for_data'].includes(x)),...collection.filter(x=>!['healthy','governance_wait'].includes(x))];
 const streamKeys=['SOL:1m','SOL:5m','BTC:1m','BTC:5m','ETH:1m','ETH:5m','SOL:depth'];
 const streamState=['existing_collector_fresh','fallback_collected','fallback_fresh','stale','deferred','unknown'];
 const taskKeys=['research','collect'];
 const profileKeys=['baseline','longer_timeout','longer_output'];
 const eventKeys=['incident_open','incident_cleared','sandbox_failed','repair_deployed','repair_verified','repair_rolled_back','restart_requested','restart_dispatched','restart_not_dispatched','restart_unverified','restart_verified_progress','restart_verified_heartbeat','heartbeat_restored_after_request','diagnostic_attempt','diagnostic_result'];
 const diagStates=['advice','busy_or_unavailable','unavailable'];
 const statuses=['reasoning','running','completed','deferred','waiting_for_data','blocked','awaiting_distinct_method_or_data','worker_deferred','unknown'];
 const errorKeys=['timeout','truncation','locked','busy','refused','data_window','duplicate','unknown_reference','invalid_response','other'];
 function normalize(raw,now=Date.now()){
  const x=obj(raw),stamp=ts(x.generated_at);
  if(x.version!=='3.0.0'||!stamp||Date.parse(stamp)>now+120000||x.paper_only!==true||x.live_trading!==false||x.paid_api!==false||!x.health||!x.productivity)throw Error('Not a valid V3.0 supervisor paper-research report.');
  const h=obj(x.health),e=obj(h.evidence),c=obj(h.collection_health),p=obj(x.productivity),pol=obj(x.policy),pend=obj(pol.pending),tasks=obj(x.task_scheduler),diag=obj(x.last_diagnostic);
  const streams=Object.fromEntries(streamKeys.map(k=>{const a=obj(obj(c.streams)[k]);return [k,{status:select(a.status,streamState),fresh:bool(a.fresh),latest_age_seconds:num(a.latest_age_seconds)}]}));
  const actual=Object.values(streams).filter(z=>z.fresh===true).length,known=Object.values(streams).every(z=>z.fresh!==null);
  const incidents=Object.fromEntries(incidentKeys.filter(k=>epoch(obj(x.open_incidents)[k])!==null).map(k=>[k,epoch(x.open_incidents[k])]));
  const events=(Array.isArray(x.recent_engineering_events)?x.recent_engineering_events:[]).slice(-20).flatMap(y=>{y=obj(y);return eventKeys.includes(y.action)&&epoch(y.at)!==null?[{at:y.at,action:y.action,incident:select(y.incident,incidentKeys),profile:select(y.profile,profileKeys),task:select(y.task,taskKeys),state:select(y.state,diagStates)}]:[]});
  const trend=(Array.isArray(x.trend)?x.trend:[]).slice(-48).flatMap(y=>{y=obj(y);return epoch(y.at)!==null?[{at:y.at,completed:count(y.completed),completed_24h:count(y.completed_24h),fresh_streams:count(y.fresh_streams),research:select(y.research,research)}]:[]}).sort((a,b)=>a.at-b.at);
  return {version:'3.0.0',generated_at:stamp,paper_only:true,live_trading:false,paid_api:false,
   note:select(x.note,['observed','reviewed repair path evaluated','engineering advisory evaluated','guarded or busy; next tick','operator stop respected; no recovery or inference','task bridge or engine identity unavailable; observe only']),
   health:{research:select(h.research,research),collection:select(h.collection,collection),
    evidence:{ready_data:Array.isArray(e.ready_data)?[...new Set(e.ready_data.filter(v=>['candles','depth'].includes(v)))]:[],
     eligible_reviewed_candidates:count(e.eligible_reviewed_candidates),historical_records:count(e.historical_records),archive_metric_matches:count(e.archive_metric_matches),history_refs_in_context:count(e.history_refs_in_context),research_report_age_seconds:num(e.research_report_age_seconds),last_progress_age_seconds:num(e.last_progress_age_seconds),research_status:select(e.research_status,statuses),research_blocker_category:select(e.research_blocker_category,errorKeys)},
    collection_health:{fresh_streams:known?actual:count(c.fresh_streams),expected_streams:c.expected_streams===7?7:null,heartbeat_age_seconds:num(c.heartbeat_age_seconds),streams}},
   productivity:{available:bool(p.available),counts:numbers(p.counts,['queued','running','completed','failed']),last_completed_at:ts(p.last_completed_at),...numbers(p,['completed_24h','distinct_concepts_24h_sample','concept_sample_count','positive_160bps_24h_sample','strong_development_screens_24h_sample','accepted_reviews_24h_sample','worker_failures_2h','qualified_strategies']),event_sample_truncated:bool(p.event_sample_truncated),actions_24h:counterMap(p.actions_24h,['model_attempt','model_review','model_transport_error','model_rejected','model_busy','reviewed_adapter','worker_deferred','completed','admitted','orphan_recovered','model_prompt_deferred']),error_categories_24h:counterMap(p.error_categories_24h,errorKeys)},
   task_scheduler:Object.fromEntries(taskKeys.map(k=>{const t=obj(tasks[k]);return [k,{state:select(t.state,['Ready','Running','Disabled','Unavailable','Queued','Unknown']),last_result:count(t.last_result),last_run:ts(t.last_run),next_run:ts(t.next_run),verified_identity:bool(t.verified_identity)}]})),
   policy:{effective:select(pol.effective,profileKeys),configured:select(pol.configured,profileKeys),verified:select(pol.verified,profileKeys),pending:pol.pending&&profileKeys.includes(pend.profile)?{profile:pend.profile,previous:select(pend.previous,profileKeys),started:epoch(pend.started),deadline:epoch(pend.deadline),incident:select(pend.incident,incidentKeys)}:null},
   engineering_totals:counterMap(x.engineering_totals,eventKeys),open_incidents:incidents,last_diagnostic:x.last_diagnostic?{at:epoch(diag.at),incident:select(diag.incident,incidentKeys),state:select(diag.state,diagStates)}:null,recent_engineering_events:events,trend};
 }
 const schema={normalize,streamKeys,incidentKeys,eventKeys};
 root.AQRE30Schema=schema;
 if(typeof module!=='undefined'&&module.exports)module.exports=schema;
})(globalThis);
