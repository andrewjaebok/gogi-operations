'use strict';
const AQREOps=(()=>{
const E=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const F=x=>typeof x==='number'&&Number.isFinite(x),N=x=>F(x)?x.toLocaleString(undefined,{maximumFractionDigits:2}):'Unavailable',U=x=>x==null||x===''?'Unavailable':String(x),unit=(x,s)=>F(x)?N(x)+s:'Unavailable',when=x=>x&&Number.isFinite(Date.parse(x))?new Date(x).toLocaleString():'Unavailable',fresh=(x,ms)=>Number.isFinite(Date.parse(x))&&Date.now()-Date.parse(x)>=-120000&&Date.now()-Date.parse(x)<ms;
const modes=['Automatic','Light','Balanced','Performance','Collection Only','Paused'],profiles=modes.slice(1),key=()=> 'aqre-workload-draft-v1:'+session?.user?.id;
let draft=null,loadedOwner=null;
const get=()=>AQREV10.operationalContext(),obj=x=>x&&typeof x==='object'&&!Array.isArray(x)?x:{},arr=x=>Array.isArray(x)?x:[];
const rows=a=>'<div class="aq-kv">'+a.map(([k,v])=>'<div><span>'+E(k)+'</span><strong>'+E(U(v))+'</strong></div>').join('')+'</div>';
const panel=(title,sub,html,cls='')=>'<section class="aq-panel aqops-panel '+cls+'"><div class="aq-panel-head"><div><h2>'+E(title)+'</h2><p>'+E(sub)+'</p></div></div>'+html+'</section>';
const tbl=(h,a)=>a.length?'<div class="aq11-table"><table><thead><tr>'+h.map(x=>'<th>'+E(x)+'</th>').join('')+'</tr></thead><tbody>'+a.map(r=>'<tr>'+r.map(v=>'<td>'+E(U(v))+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>':'<p class="aq-note">No synchronized records available.</p>';
const link=(id,t)=>'<button type="button" class="aq-link" data-aqre="'+id+'">'+E(t)+' ›</button>';
const stateName={research_running:'Researching',researching:'Researching',collecting:'Collecting market data',idle:'Idle',awaiting_new_research_direction:'Awaiting new research direction',waiting_for_data:'Waiting for data',insufficient_data:'Waiting for data',resource_limited:'Resource-limited',paused:'Paused',collection_only:'Collection only',stopped:'Stopped',stopped_completed:'Stopped · completed',stopped_by_operator:'Stopped by operator',stopped_error:'Stopped · error',daily_budget_reached:'Legacy attempt cap reported',daily_budget_or_queue_exhausted:'Legacy cap or queue exhausted'};
const elapsed=x=>F(x)&&x>=0?Math.floor(x/3600)+'h '+Math.floor(x%3600/60)+'m '+Math.floor(x%60)+'s':'Unavailable';
function status(d){const o=d.operation||{},directorFresh=fresh(o.updated_at,480000),workerFresh=fresh(d.resourceAt,180000),basicFresh=d.basic?.enabled===true&&fresh(d.basic.captured_at||d.basic.received_at,180000)&&fresh(d.basic.received_at,180000);return {directorFresh,workerFresh,basicFresh,online:workerFresh||basicFresh,code:o.status,label:o.status?(stateName[o.status]||'Unrecognized status: '+o.status):'Unavailable'}}
function versionRows(d){const o=d.operation||{},v=obj(o.versions);return [['Scheduler core',v.scheduler_core||o.version||'Unavailable'],['Research extension',v.research_extension||'Unavailable · V1.2 owner-reported'],['Operations version',v.operations||'Unavailable · V1.0.3 owner-reported'],['Workstation HQ integration',v.hq_integration||'Unavailable · 1.2.2 owner-reported'],['HQ frontend','1.2.6']]}
function aiState(o,fresh){
 const v=String(o?.versions?.research_extension||'');
 const configured=/^2\.5\.\d+$/.test(v);
 const c=o?.research_context||{}, code=o?.status||'';
 const reasoning=configured&&fresh&&code==='researching'&&c.current_computation==='Local Qwen3 14B evidence review';
 let phase='unavailable',label='Status unavailable';
 if(configured&&fresh){
  if(reasoning){phase='reasoning';label='AI reasoning';}
  else if(code==='research_running'||(code==='researching'&&c.current_computation)){phase='quantitative';label='Research computation';}
  else if(code==='collecting'||code==='collection_only'){phase='collecting';label='Collecting market evidence';}
  else if(code==='paused'||code.startsWith('stopped')){phase='paused';label='Paused / stopped';}
  else if(code==='resource_limited'){phase='blocked';label='Resource-limited';}
  else if(code==='awaiting_new_research_direction'){
   const why=String(c.blocking_reason||'');
   if(/inference error|rejected|requires implementation review/i.test(why)){phase='blocked';label='AI review blocked / needs review';}
   else if(/backoff|headroom|available RAM|model unload|model is loaded/i.test(why)){phase='waiting';label='AI review waiting';}
   else {phase='waiting';label='Awaiting eligible research';}
  }else if(code==='waiting_for_data'||code==='insufficient_data'){phase='waiting';label='Waiting for evidence';}
  else if(code==='idle'){phase='idle';label='Idle between activities';}
  else {label='Director status not classified';}
 }
 return {configured,fresh,reasoning,phase,label,context:c};
}

// Stages describe observed activities, not an assumed linear progress sequence.
const stages=[['collection','Collect evidence'],['ai_review','AI evidence review'],['proposal_validation','Validate proposal'],['quantitative_research','Run experiments'],['results_review','Review results'],['awaiting_direction','Await direction'],['waiting_data','Wait for data'],['resource_limited','Resource-limited'],['idle','Idle'],['paused','Paused'],['stopped','Stopped'],['legacy_limit','Legacy limit']];
function directorStage(o,live){
 if(!live)return null;
 if(stages.some(([k])=>k===o.director_stage))return o.director_stage;
 const code=o.status||'',a=aiState(o,live);
 if(a.reasoning)return 'ai_review';
 if(['collecting','collection_only'].includes(code))return 'collection';
 if(['researching','research_running'].includes(code))return 'quantitative_research';
 if(code==='awaiting_new_research_direction')return 'awaiting_direction';
 if(['waiting_for_data','insufficient_data'].includes(code))return 'waiting_data';
 if(code==='resource_limited')return 'resource_limited';
 if(code==='paused')return 'paused';
 if(code.startsWith('stopped'))return 'stopped';
 if(code==='idle')return 'idle';
 if(['daily_budget_reached','daily_budget_or_queue_exhausted'].includes(code))return 'legacy_limit';
 return null;
}
function stageMap(o,live){
 const current=directorStage(o,live);
 return '<div class="aqops-stage-head"><span>DIRECTOR STAGES</span><small>'+E(current?'Highlighted: '+stages.find(x=>x[0]===current)[1]:'No current stage confirmed')+'</small></div><div class="aqops-stages" role="list" aria-label="Research director states; not a progress estimate">'+stages.map(([k,label])=>'<div role="listitem" class="aqops-stage'+(k===current?' aqops-stage-current':'')+'" '+(k===current?'aria-current="step"':'')+'><i aria-hidden="true"></i>'+E(label)+'</div>').join('')+'</div><p class="aq-note aqops-stage-note">States can repeat or be skipped. Only a current reported or mapped state is highlighted.</p>';
}
function runtimeMetrics(o,queryError){
 const a=obj(o.ai_runtime),present=a.schema_version===1&&a.provider==='ollama_local',live=present&&!queryError&&fresh(a.observed_at,180000),model=present&&typeof a.model==='string'?a.model:null;
 const token=(v)=>Number.isSafeInteger(v)&&v>=0?v:null,p=present?token(a.prompt_tokens_total):null,g=present?token(a.generated_tokens_total):null,usageSince=present&&Number.isFinite(Date.parse(a.usage_since))?a.usage_since:null,total=usageSince&&p!==null&&g!==null&&Number.isSafeInteger(p+g)?p+g:null;
 const state=(code,map)=>live?(map[code]||['Unknown','unknown']):[present?'Stale / unverified':'Not synchronized','unknown'];
 const connection=state(a.ollama_status,{reachable:['Connected','good'],unreachable:['Not reachable','bad'],unknown:['Unknown','unknown']});
 const loaded=state(a.model_status,{loaded:['Loaded','good'],not_loaded:['Not loaded','muted'],unknown:['Unknown','unknown']});
 const inference=state(a.inference_status,{running:['Running inference','good'],idle:['Idle','muted'],error:['Inference error','bad'],unknown:['Unknown','unknown']});
 const dot=(s)=>'<span class="aqops-health aqops-health-'+s[1]+'"><i aria-hidden="true"></i>'+E(s[0])+'</span>';
 const modelLabel=model||(/^(?:v)?2\.5\.\d+$/i.test(String(o.versions?.research_extension||''))?'Qwen3 14B':'Not reported');
 const tiles='<div class="aqops-ai-tiles"><div><span>QWEN MODEL</span><strong>'+E(modelLabel)+'</strong>'+dot(loaded)+dot(inference)+'</div><div><span>LOCAL RUNTIME</span><strong>Ollama</strong>'+dot(connection)+'<small>'+E(present?'Observed '+when(a.observed_at):'Health not synchronized')+'</small></div><div><span>TOTAL TRACKED TOKENS</span><strong>'+E(N(total))+'</strong><small>'+E(usageSince?'Since '+when(usageSince):'Usage history not synchronized')+'</small><small>'+E('Prompt '+N(p)+' · Generated '+N(g))+'</small></div><div><span>LOCAL TOKEN BILL</span><strong>'+E(present||modelLabel==='Qwen3 14B'?'$0.00':'Unavailable')+'</strong><small>No per-token provider charge · electricity and hardware separate</small></div></div>';
 return {tiles,p,g,total,usageSince,present,live,connection,loaded,inference,a};
}

function aiIntelligence(detail=false){
 const d=get(),o=d.operation||{},s=status(d),a=aiState(o,s.directorFresh&&!d.queryError),c=a.context;
 const present=a.configured&&a.fresh;
 const model=a.configured?'Qwen3 14B':'Not reported';
 const modelState=a.reasoning?'Evidence review reported':present?'No AI inference reported':'Status unavailable';
 const runtimeState=a.reasoning?'Local review requested':present?'Health not synchronized':'Status unavailable';
 const stamp=when(d.operationAt||o.updated_at);
 const colors={reasoning:'var(--aq-blue)',quantitative:'var(--aq-mint)',collecting:'var(--aq-blue)',waiting:'var(--aq-amber)',blocked:'var(--aq-amber)',paused:'var(--aq-muted)',idle:'var(--aq-muted)',unavailable:'var(--aq-muted)'};
 const color=colors[a.phase]||'var(--aq-muted)';
 const h='<div class="aqops-status"><div><span>AI MODEL</span><strong>'+E(model)+'</strong><small>'+E(modelState)+'</small></div><div><span>LOCAL RUNTIME</span><strong>Ollama</strong><small>'+E(runtimeState)+'</small></div></div>';
 const stage='<div class="aqops-alert" style="border-left-color:'+color+'"><strong>'+E(a.label)+'</strong><p>'+E(present?(c.current_objective||c.current_computation||c.blocking_reason||'No current AI objective synchronized.'):'Waiting for current V2.5 director telemetry.')+'</p><small>'+E(a.reasoning?'Zero queued backtests can be expected while the model reviews evidence.':present?(c.next_direction||'No next action reported.'):'Last known status is not treated as live.')+'</small></div>';
 const runtime=runtimeMetrics(o,d.queryError);const intro=runtime.tiles+stage+rows([['Director sample',stamp],['Eligible research jobs',present?N(o.retryable_remaining):'Unavailable'],['Ollama API health',runtime.connection[0]],['Local inference cost','No per-token provider charge for local Ollama inference']]);
 if(!detail)return panel('Research intelligence','Qwen and quantitative workloads · reported by workstation',intro+'<div class="aq11-actions">'+link('ai','AI intelligence')+'</div>','aqops-command');
 const cycle=[['Evidence review',a.reasoning?'Active · director reported':'Not currently reported'],['Proposal validation','Not separately synchronized'],['Quantitative execution',a.phase==='quantitative'?'Active · director reported':'Not currently reported'],['Results and feedback','AI decision history not synchronized']];
 const related=arr(d.jobs).filter(x=>x.spec?.family==='opportunity_cohort_v25').sort((x,y)=>(Date.parse(y.finished_at||y.started_at)||0)-(Date.parse(x.finished_at||x.started_at)||0));
 return panel('Local AI intelligence','Read-only operational visibility · no remote model controls',intro+rows([['Research extension',o.versions?.research_extension],['Current computation',present?c.current_computation:'Unavailable'],['Current objective',present?c.current_objective:'Unavailable'],['Blocking reason',present?c.blocking_reason:'Unavailable'],['Next direction',present?c.next_direction:'Unavailable'],['Last meaningful finding',present?c.last_meaningful_finding:'Unavailable']]))+
 panel('Research loop','Current reported activities, not estimated progress',rows(cycle))+
 panel('Inference & resource metrics','Benchmark is historical; missing live measurements are not zero',rows([['Owner benchmark · Qwen3 14B',a.configured?'5.44 tokens/sec · earlier CPU test':'Unavailable'],['System CPU (recent sample)',s.workerFresh?unit(d.resource?.cpu_percent,'%'):'Unavailable'],['AI-specific CPU / RAM','Not synchronized'],['Ollama model loading / API health',runtime.loaded[0]+' / '+runtime.connection[0]],['Current inference status',runtime.inference[0]],['Prompt / generated tokens',N(runtime.p)+' / '+N(runtime.g)],['Total tracked tokens',N(runtime.total)],['Usage tracking since',when(runtime.usageSince)],['Current inference duration','Not synchronized'],['Measured generation speed','Not synchronized'],['AI reviews / accepted / rejected','Not synchronized'],['Retry count and transport revision','Not synchronized']])+'<p class="aq-note">These measurements require an expanded, sanitized workstation telemetry contract. System CPU is not AI-only usage. Local inference does not establish total project expenditure.</p>')+
 panel('AI-directed cohort research','Loaded experiment records for opportunity_cohort_v25 only; not all AI decisions',tbl(['Asset','Experiment','Status','Outcome','Finished'],related.slice(0,20).map(x=>[x.spec?.asset,x.fingerprint?.slice(0,12),x.status,x.outcome,when(x.finished_at)])))+
 panel('AI decisions and findings','Detailed AI decision records remain local in the current integration','<p class="aq-note">Detailed AI decision history is not synchronized; cumulative usage counters are shown above when supplied. Consult the local V2.5 report for reviewed proposals, admission outcomes, and completed inference metrics. No prompt text or raw model output is uploaded by this dashboard.</p>');
}

 // Director timings are browser observations; experiments use recorded execution timestamps.
 const activityLabels={
 collection:['Collecting market data','Gather completed Kraken candles and order-book snapshots so research uses fresh market evidence.','Check data coverage and prepare the next eligible research activity.'],
 ai_review:['Reviewing research with Qwen','Analyze prior results and market evidence to identify materially different hypotheses.','Validate proposed research designs before running experiments.'],
 proposal_validation:['Validating a research proposal','Check whether the proposed design is distinct, eligible and implementable.','Admit valid experiments or return rejected proposals for revision.'],
 quantitative_research:['Running quantitative experiments','Backtest registered research designs against historical evidence and evaluate their economic viability.','Evaluate results against the research gates.'],
 results_review:['Evaluating research results','Compare measured outcomes against qualification and evidence requirements.','Use findings to inform the next research direction.'],
 awaiting_direction:['Awaiting an eligible research direction','Wait for a new evidence-backed proposal or an eligible retry.','Review evidence and retry only when eligible.'],
 waiting_data:['Waiting for sufficient market data','Allow data coverage to meet the requirements of the next experiment.','Resume eligible experiments when the data gate is satisfied.'],
 resource_limited:['Waiting for workstation resources','Protect system CPU, RAM or storage limits before launching more work.','Recheck resources before admitting work.'],
 idle:['Idle between activities','No active director computation is reported.','Wait for the next eligible activity.'],
 paused:['Research paused','Research execution is paused.','Resume only when directed.'],
 stopped:['Research stopped','The director reports that execution has stopped.','Check the reported reason before restarting.'],
 legacy_limit:['Research limit reported','The director reports a legacy attempt limit or exhausted queue.','Check the attempt policy and eligible queue.']
 };
 const activityTime=x=>{const n=Date.parse(x);return Number.isFinite(n)?n:null};
 const cleanActivity=x=>typeof x==='string'&&!/^(unavailable|not reported|none)$/i.test(x.trim())?x.trim().slice(0,500):'';
 function activityMeaning(stage,comp,blocker){
  if(stage==='awaiting_direction'&&/retry backoff|backoff/i.test(blocker||''))return ['Waiting for local AI retry','The director is in a retry cooldown before attempting another local AI review.','Retry the review when the cooldown allows.'];
  return activityLabels[stage]||['Research activity not classified','The director has not reported enough information to explain its activity.','Wait for a clearer director update.'];
 }
 const actKey=()=>session?.user?.id?'aqre-director-observations-v1:'+session.user.id:null;
 let observations=[],observationsOwner=null;
 function readObservations(){
  const k=actKey();
  if(!k){observations=[];observationsOwner=null;return []}
  if(observationsOwner!==k){observations=[];observationsOwner=k}
  try{const raw=localStorage.getItem(k);if(raw){const list=JSON.parse(raw);if(Array.isArray(list))observations=list.filter(x=>x&&F(x.first)&&F(x.last)&&x.last>=x.first&&typeof x.key==='string').slice(0,50)}}catch{}
  return observations;
 }
 function observeActivity(){
  const d=get(),o=d.operation||{},c=obj(o.research_context),stamp=activityTime(d.operationAt);
  if(!actKey()||d.queryError||!status(d).directorFresh||stamp===null||!fresh(d.operationAt,180000))return;
  const stage=directorStage(o,true),computation=cleanActivity(c.current_computation),blocker=cleanActivity(c.blocking_reason);
  if(!stage)return;
  const label=activityMeaning(stage,computation,blocker)[0],signature=JSON.stringify([stage,o.status,computation,label,stage==='collection'?String(o.cycles??''):'']);
  const history=readObservations(),last=history[0];
  if(last&&stamp<=last.last)return;
  const continuous=last&&stamp-last.last<=180000;
  if(continuous&&last.key===signature&&!last.end)last.last=stamp;
  else{if(last&&!last.end){last.end=continuous?stamp:last.last;last.gap=!continuous}history.unshift({key:signature,stage,label,computation,first:stamp,last:stamp})}
  observations=history.slice(0,50);
  try{localStorage.setItem(actKey(),JSON.stringify(observations))}catch{}
 }
 function duration(ms){
  if(!F(ms)||ms<0)return 'Not timed';
  let n=Math.floor(ms/1000);
  if(n<60)return n+'s';
  let h=Math.floor(n/3600),m=Math.floor(n%3600/60),s=n%60;
  return h?h+'h '+m+'m '+String(s).padStart(2,'0')+'s':m+'m '+String(s).padStart(2,'0')+'s';
 }
 function tickActivity(){
  const now=Date.now();
  for(const el of document.querySelectorAll('#trading.aqre-active [data-aq-activity-first]')){
   const start=Number(el.dataset.aqActivityFirst),last=Number(el.dataset.aqActivityLast);
   if(!F(start)||!F(last))continue;
   const live=now-last<180000&&now-last>=-120000;
   el.textContent=duration(live?Math.max(0,now-start):Math.max(0,last-start));
   const state=el.parentElement?.querySelector('.aqops-timer-status');
   if(state)state.textContent=live?'Observed since first report in this browser':'Last confirmed observation · telemetry stale';
   el.classList.toggle('aqops-time-stale',!live);
  }
 }
 function recentActivity(d,compact){
  const previous=readObservations().filter(x=>F(x.end)&&x.end>=x.first&&Math.abs(x.end)<=8640000000000000).slice(0,compact?4:12);
  const completed=arr(d.recentJobs||d.jobs).filter(x=>['completed','failed','interrupted'].includes(x.status)&&activityTime(x.started_at)!==null&&activityTime(x.finished_at)!==null&&activityTime(x.finished_at)>=activityTime(x.started_at)).sort((a,b)=>activityTime(b.finished_at)-activityTime(a.finished_at)).slice(0,compact?4:12);
  const items=(list,empty)=>list.length?'<div class="aqops-history-list">'+list.join('')+'</div>':'<p class="aq-note">'+E(empty)+'</p>';
  const row=(name,desc,time)=>'<div class="aqops-history-row"><div><strong>'+E(name)+'</strong><small>'+E(desc)+'</small></div><b>'+E(time)+'</b></div>';
  return '<div class="aqops-activity-history"><div><h3>Previous director activities</h3><p>Observed by this browser · not exact runtimes</p>'+items(previous.map(x=>row(x.label||'Director activity',(x.computation&&x.computation!==x.label?x.computation+' · ':'')+when(new Date(x.end).toISOString())+(x.gap?' · observation interrupted':' · state changed'),(x.end===x.first?'Single observation':'~'+duration(x.end-x.first)))),'History begins when this portal observes a director activity change.')+'</div><div><h3>Recent experiments</h3><p>Workstation-recorded start and finish times</p>'+items(completed.map(x=>row([x.spec?.asset,String(x.spec?.family||'Experiment').replace(/_/g,' ')].filter(Boolean).join(' · '),[x.status,when(x.finished_at)].join(' · '),duration(activityTime(x.finished_at)-activityTime(x.started_at)))),'No timed experiment records synchronized yet.')+'</div></div>';
 }
 function activityPanel(d,live,compact){
  const o=d.operation||{},c=obj(o.research_context),stage=directorStage(o,live),comp=cleanActivity(c.current_computation),blocker=cleanActivity(c.blocking_reason),objective=cleanActivity(c.current_objective),next=cleanActivity(c.next_direction);
  const [title,purpose,typical]=activityMeaning(stage,comp,blocker),active=['collection','ai_review','proposal_validation','quantitative_research','results_review'].includes(stage);
  const stamp=activityTime(d.operationAt),current=readObservations()[0],known=live&&current&&!current.end&&current.last===stamp&&stamp!==null&&fresh(d.operationAt,180000);
  const timer=known?'<strong class="aqops-time-value" data-aq-activity-first="'+current.first+'" data-aq-activity-last="'+current.last+'">'+E(duration(Math.max(0,Date.now()-current.first)))+'</strong><small class="aqops-timer-status">Observed since first report in this browser</small>':'<strong class="aqops-time-value">—</strong><small class="aqops-timer-status">'+E(live?'Waiting for a timed observation':'Live timer unavailable · telemetry stale or missing')+'</small>';
  const detail=live?'<div class="aqops-activity-details"><div><span>WHY THIS MATTERS</span><p>'+E(objective||purpose)+'</p></div><div><span>'+(next?'NEXT REPORTED ACTION':'TYPICAL NEXT STEP')+'</span><p>'+E(next||typical)+'</p></div>'+(blocker?'<div class="aqops-activity-blocker"><span>REPORTED BLOCKER</span><p>'+E(blocker)+'</p></div>':'')+'</div>':'<p class="aq-note">The next fresh director update will establish the current activity.</p>';
  return '<div class="aqops-activity-card"><div class="aqops-activity-head"><div><span class="aqops-activity-eyebrow">CURRENT ACTIVITY</span><h3>'+E(live?title:'Awaiting current director status')+'</h3>'+(live&&comp?'<p>'+E(comp)+'</p>':'')+'</div><div class="aqops-activity-timer"><span>'+E(active?'OBSERVED ELAPSED TIME':'TIME IN REPORTED STATE')+'</span>'+timer+'</div></div>'+detail+'</div>'+recentActivity(d,compact);
 }

function command(compact=false){const d=get(),o=d.operation||{},r=d.resource||{},s=status(d),j=arr(d.jobs),c=obj(d.counts),active=j.filter(x=>x.status==='running'),ws=arr(r.workers);

const workers=ws.map(w=>{const match=j.find(x=>x.fingerprint===w.fingerprint)||{},sp=obj(match.spec);return [w.fingerprint?.slice(0,12)||'Unavailable',sp.asset,sp.family,sp.hypothesis,elapsed(w.elapsed_seconds),unit(w.cpu_normalized_percent,'%')]});
const reported=active.filter(x=>!ws.some(w=>w.fingerprint===x.fingerprint)).map(x=>[x.fingerprint?.slice(0,12),x.spec?.asset,x.spec?.family,x.spec?.hypothesis,'Not sampled','Unavailable']);
const live=s.directorFresh&&!d.queryError;const counts=['running','queued','completed','failed','interrupted'].map(k=>'<div class="aq-metric"><div class="aq-metric-label">'+E(k)+'</div><strong>'+E(N(c[k]))+'</strong><span>Campaign count</span></div>').join('');
return panel('Research command center','Operational visibility · no estimated progress or completion time','<div class="aqops-status"><div><span>RESEARCH DIRECTOR</span><strong>'+E(live?(aiState(o,live).reasoning?'AI reasoning':s.label):'Research state unavailable / stale')+'</strong><small>'+E(s.online?'Workstation telemetry recent':'Workstation telemetry stale or unavailable')+'</small></div><div><span>ACTIVE WORKERS</span><strong>'+E(s.workerFresh?N(r.worker_count):'Unavailable')+'</strong><small>'+E(s.workerFresh?'Sampled resource telemetry':'Last sample not current')+'</small></div></div>'+stageMap(o,live)+'<div class="aq-metrics aqops-counts">'+counts+'</div>'+activityPanel(d,live,compact)+(compact? '<div class="aq11-actions">'+link('research','Full research activity')+link('settings','Workload settings')+'</div>':tbl(['Experiment','Asset','Research family','Hypothesis','Elapsed at sample','Worker CPU'],s.workerFresh?[...workers,...(s.directorFresh?reported:[])]:s.directorFresh?active.map(x=>[x.fingerprint?.slice(0,12),x.spec?.asset,x.spec?.family,x.spec?.hypothesis,'Not sampled','Unavailable']):[])+rows([['Experiment detail coverage',F(c.completed)?N(j.filter(x=>x.status==='completed').length)+' / '+N(c.completed)+' reported completed records':'Unavailable'],...(cleanActivity(o.research_context?.last_meaningful_finding)?[['Last meaningful finding',o.research_context.last_meaningful_finding]]:[]),['Research attempts today',N(o.daily_attempts)],['Attempt policy',o.attempt_policy==='unlimited_eligible'?'Unlimited eligible attempts · workstation reported':'Unlimited eligible attempts requested · not confirmed'],['Basic telemetry received',when(d.basic?.received_at)],['Detailed resource received',when(d.resourceReceived)],['Director update',when(o.updated_at)]])+ '<div class="aq11-actions">'+link('research','Experiment details')+link('settings','Workload settings')+'</div>'),'aqops-command')}
function stagnation(){const d=get(),o=d.operation||{},s=status(d),j=arr(d.jobs),r=d.resource||{},alerts=[];
if(!s.directorFresh)alerts.push(['Research status not current','The director has not reported recently.','Check the existing unattended controller and its sync log.']);
if(s.directorFresh&&o.status==='awaiting_new_research_direction'&&o.retryable_remaining===0){const a=aiState(o,s.directorFresh&&!d.queryError);alerts.push([a.configured?a.label:'Eligible queue exhausted',o.research_context?.blocking_reason||'Director reports awaiting a new research direction and zero retryable jobs.',o.research_context?.next_direction||'Review rejected mechanisms and register a materially new hypothesis.']);}
if(s.directorFresh&&o.status==='awaiting_new_research_direction'&&!aiState(o,s.directorFresh&&!d.queryError).configured)alerts.push(['No new direction running','Director awaits direction; a new registered plan is not confirmed.','Review the roadmap and supply the next evidence-backed direction.']);
if(s.online&&s.directorFresh&&s.workerFresh&&r.worker_count===0&&!['researching','research_running','collecting','paused','collection_only'].includes(o.status))alerts.push(['Connected but not actively computing research','Recent telemetry and zero sampled workers; director: '+s.label+'.','Check the director reason and research queue before changing workload settings.']);
if(s.directorFresh&&['waiting_for_data','insufficient_data'].includes(o.status))alerts.push(['Data gate blocking research',o.research_context?.blocking_reason||'Director reports waiting for data.','Collect missing data and validate coverage before retrying.']);
else if(s.directorFresh&&o.last_collection&&F(o.last_collection.ok)&&F(o.last_collection.total)&&o.last_collection.ok<o.last_collection.total)alerts.push(['Collection incomplete','Fewer successful feeds than requested; experiment eligibility not established.','Inspect missing feeds and dataset eligibility.']);
if(s.directorFresh&&o.status==='resource_limited')alerts.push(['Resource gate active',o.research_context?.blocking_reason||'Director reports a resource limitation.','Inspect RAM, disk reserve and worker utilization.']);
const gate={};for(const x of j.filter(x=>x.status==='completed'))for(const g of new Set(arr(x.failed_gates).filter(v=>typeof v==='string')))gate[g]=(gate[g]||0)+1;
const repeats=Object.entries(gate).filter(x=>x[1]>=3).sort((a,b)=>b[1]-a[1]);if(repeats.length)alerts.push(['Repeated qualification failures',repeats.slice(0,4).map(([g,n])=>g+': '+n+' experiments').join(' · ')+' (loaded completed records).','Inspect common economic gates and avoid repeating parameters without new evidence.']);
return panel('Research stagnation intelligence','Evidence-based warnings · repeated-gate threshold: 3 loaded completed experiments',alerts.length?alerts.map(a=>'<div class="aqops-alert"><strong>'+E(a[0])+'</strong><p>'+E(a[1])+'</p><small>Next: '+E(a[2])+'</small></div>').join(''):'<p class="aq-note">No supported warning detected in available records. This is not proof of progress.</p>')}
const roadmapItems=[['V1.0','Bounded research director','completed','Historical baseline; not proof of profitability'],['V1.2','Trader Intelligence','owner-reported','Owner reports installed; extension version and aggregate results pending synchronization'],['V1.3','Market Microstructure','proposed','Spread, order-book, liquidity and execution-quality research'],['V1.4','Adaptive Trade Intelligence','proposed','Context-aware entries, exits and failure protection'],['V1.5','Multi-Strategy Research','proposed','Compare research families and regime specialization'],['V1.6','Independent Validation','proposed','Protected holdouts and forward paper validation']];
function roadmap(){const d=get(),ext=d.operation?.versions?.research_extension,installed=typeof ext==='string'&&/^v?1\.2(?:\.|$)/i.test(ext)&&status(d).directorFresh;const v=roadmapItems.map(x=>x[0]==='V1.2'&&installed?[x[0],x[1],'active','Extension version confirmed by recent telemetry; not a claim of current computing']:x);const rejected=arr(d.jobs).filter(x=>x.outcome==='rejected_or_inconclusive'||x.development_pass===false);const rejectedGroups=[...new Set(rejected.map(x=>x.spec?.family).filter(Boolean))].map(f=>[f,'Rejected / inconclusive tests',N(rejected.filter(x=>x.spec?.family===f).length)]);return panel('Research roadmap','Versioned direction · proposal is not installation','<div class="aqops-roadmap">'+v.map(([ver,name,st,desc])=>'<div><span class="aqops-roadstate">'+E(st.toUpperCase())+'</span><strong>'+E(ver+' · '+name)+'</strong><p>'+E(desc)+'</p></div>').join('')+'</div>'+rows([['Rejected / inconclusive / failed development screen',rejected.length?N(rejected.length)+' loaded experiment records':'Unavailable / none indicated'],['Rejection scope','Individual experiments; not automatic rejection of entire version']])+tbl(['Research family','Observed outcome','Loaded tests'],rejectedGroups)+link('failures','Review rejected mechanisms'))}
function loadDraft(){const id=session?.user?.id;if(draft&&loadedOwner===id)return draft;loadedOwner=id;let old={},saved={};try{old=obj(JSON.parse(localStorage.getItem('aqre-ui-v11:'+id)||'{}'));saved=obj(JSON.parse(localStorage.getItem(key())||'{}'))}catch{}const def=(profile,cpu,workers,ram,pct)=>({profile,logical_cpu_limit:cpu,parallel_workers:workers,research_ram_gib:ram,cpu_target_percent:pct});const base={mode:'Automatic',timezone:'America/Los_Angeles',weekday:{start:old.officeStart||'08:00',end:old.officeEnd||'17:00',office:def('Light',4,1,8,old.officeCPU??20),after:def('Performance',12,2,20,old.afterCPU??80)},weekend:{start:'08:00',end:'17:00',office:def('Balanced',8,2,12,50),after:def('Performance',12,2,20,80)},min_system_ram_gib:8,min_free_disk_gib:25,storage:old.storage??25,daily:old.daily??0,monthly:old.monthly??0,stagnation:old.stagnation??5};draft={...base,...saved};for(const k of ['weekday','weekend'])draft[k]={...base[k],...obj(saved[k]),office:{...base[k].office,...obj(saved[k]?.office)},after:{...base[k].after,...obj(saved[k]?.after)}};if(!modes.includes(draft.mode))draft.mode='Automatic';return draft}
function config(){const p=loadDraft(),d=get(),o=d.operation||{},r=d.resource||{},ack=obj(o.workload_confirmed),has=ack.schema_version===1&&typeof ack.config_id==='string',stale=!status(d).directorFresh;const opts=(list,v)=>list.map(x=>'<option'+(x===v?' selected':'')+'>'+E(x)+'</option>').join('');const select=(k,l,list,v)=>'<label>'+E(l)+'<select data-aqops-field="'+k+'">'+opts(list,v)+'</select></label>';const input=(k,l,v,min,max,step=1)=>'<label>'+E(l)+'<input data-aqops-field="'+k+'" type="number" min="'+min+'" max="'+max+'" step="'+step+'" value="'+E(v??'')+'"></label>';const time=(k,l,v)=>'<label>'+E(l)+'<input data-aqops-field="'+k+'" type="time" value="'+E(v)+'"></label>';
function day(k,title){const x=p[k];return '<fieldset><legend>'+title+'</legend><div class="aqops-fields">'+time(k+'.start','Office hours start',x.start)+time(k+'.end','Office hours end',x.end)+['office','after'].map(t=>{const a=x[t],n=t==='office'?'Office hours':'After hours';return '<div class="aqops-profile"><h3>'+n+'</h3>'+select(k+'.'+t+'.profile','Requested profile',profiles,a.profile)+input(k+'.'+t+'.logical_cpu_limit','Logical CPU limit',a.logical_cpu_limit,1,256)+input(k+'.'+t+'.parallel_workers','Parallel worker limit',a.parallel_workers,0,64)+input(k+'.'+t+'.research_ram_gib','Research memory cap (GiB)',a.research_ram_gib,.5,1024,.5)+input(k+'.'+t+'.cpu_target_percent','CPU target (%)',a.cpu_target_percent,5,100,5)+'</div>'}).join('')+'</div></fieldset>'}
const s=status(d),sys=s.basicFresh&&(!s.workerFresh||Date.parse(d.basic.captured_at||d.basic.received_at)>Date.parse(d.resourceAt))?d.basic:s.workerFresh?r:{};
const confirmed=has?U(ack.active_profile)+(stale?' · stale':''):'Unavailable';
return panel('Operating configuration','Requested local draft · no remote execution or configuration writes',rows([['Requested mode',p.mode],['Workstation-confirmed mode',has?U(ack.mode)+(stale?' · stale':''):'Unavailable'],['Current operating profile',confirmed],['Next scheduled transition (workstation)',has?when(ack.next_transition_at):'Unavailable'],['Confirmed logical CPU / worker limit',has?N(ack.logical_cpu_limit)+' / '+N(ack.parallel_workers):'Unavailable'],['Confirmed research RAM cap',has?unit(ack.research_ram_gib,' GiB'):'Unavailable'],['Confirmed system RAM / disk reserves',has?unit(ack.min_system_ram_gib,' GiB')+' / '+unit(ack.min_free_disk_gib,' GiB'):'Unavailable'],['Confirmed configuration ID',has?ack.config_id:'Unavailable'],['Confirmed configuration applied',has?when(ack.applied_at):'Unavailable'],['Actual available RAM / disk',unit(sys.ram_available_gb,' GiB')+' / '+unit(sys.disk_free_gb,' GiB')],['Actual system CPU',unit(sys.cpu_percent,'%')],['Actual AQRE worker CPU',s.workerFresh?unit(r.total_worker_cpu_percent??r.aqre_worker_cpu_percent,'%'):'Unavailable'],['Actual worker RSS',s.workerFresh?unit(r.total_worker_rss_gib,' GiB'):'Unavailable'],['System logical CPUs',N(r.cpu_logical_cores)]])+'<form class="aq11-form" id="aq11-config"><div class="aqops-fields">'+select('mode','Requested operating mode',modes,p.mode)+'<label>Workstation time zone (IANA)<input data-aqops-field="timezone" type="text" value="'+E(p.timezone)+'" maxlength="80"></label></div><p class="aq-note">Automatic uses weekday/weekend schedules. Explicit modes override schedule profile selection; resource caps still follow the time slot. Defaults are proposals, not actual settings.</p>'+day('weekday','Weekdays')+day('weekend','Weekends')+'<fieldset><legend>Resource reserves and existing research safeguards</legend><div class="aqops-fields">'+input('min_system_ram_gib','Minimum available system RAM (GiB)',p.min_system_ram_gib,1,1024,.5)+input('min_free_disk_gib','Minimum free disk (GiB)',p.min_free_disk_gib,1,100000)+input('storage','Local storage allowance (GB)',p.storage,5,250)+input('daily','Daily API budget draft (USD)',p.daily,0,20,.5)+input('monthly','Monthly API budget draft (USD)',p.monthly,0,200,5)+input('stagnation','Review after no-progress experiments',p.stagnation,1,20)+'</div></fieldset><p class="aq-note">API budgets are drafts only; no API access is enabled. Unlimited eligible attempts requested, subject to resource and data gates. No daily attempt ceiling is proposed.</p><div class="aq11-rule">'+['Automatic recovery','Research checkpointing','Resource throttling','Safe temporary cleanup','Duplicate prevention','Budget enforcement','Protected holdout','Real-money trading disabled'].map(x=>'<div><span>'+x+'</span><strong>Required</strong></div>').join('')+'</div><div class="aq11-actions"><button type="button" data-aqre="ops-save">Save local draft</button><button type="button" data-aqre="ops-export">Export configuration draft</button></div><p id="aqops-save" role="status"></p></form>')}
function change(e){const el=e.target,k=el.dataset.aqopsField;if(!k)return false;const p=loadDraft(),path=k.split('.');let target=p;for(const part of path.slice(0,-1)){if(!Object.hasOwn(target,part))return true;target=target[part]}const last=path.at(-1);if(!Object.hasOwn(target,last))return true;target[last]=el.type==='number'?(el.value===''?null:Number(el.value)):el.value;if(k==='mode'){const row=el.closest('.aqops-panel')?.querySelector('.aq-kv>div:first-child strong');if(row)row.textContent=p.mode}return true}
function validate(p){if(!modes.includes(p.mode))return 'Invalid operating mode';try{new Intl.DateTimeFormat('en-US',{timeZone:p.timezone})}catch{return 'Enter a valid IANA time zone'};const within=(v,a,b,i=false)=>F(v)&&v>=a&&v<=b&&(!i||Number.isInteger(v));for(const d of [p.weekday,p.weekend]){if(!/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(d.start)||!/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(d.end)||d.start===d.end)return 'Office start and end must be distinct valid times';for(const a of [d.office,d.after])if(!profiles.includes(a.profile)||!within(a.logical_cpu_limit,1,256,true)||!within(a.parallel_workers,0,64,true)||!within(a.research_ram_gib,.5,1024)||!within(a.cpu_target_percent,5,100))return 'Check profile CPU, worker and memory ranges'}if(!within(p.min_system_ram_gib,1,1024)||!within(p.min_free_disk_gib,1,100000)||!within(p.storage,5,250)||!within(p.daily,0,20)||!within(p.monthly,0,200)||!within(p.stagnation,1,20,true))return 'Check reserves, budgets and review threshold';return ''}
function action(id){if(!['ops-save','ops-export'].includes(id))return false;const p=loadDraft(),err=validate(p),el=document.getElementById('aqops-save');if(err){if(el)el.textContent=err;return true}if(id==='ops-save'){try{localStorage.setItem(key(),JSON.stringify(p));if(el)el.textContent='Saved in this browser only. Workstation unchanged.'}catch{if(el)el.textContent='Local storage unavailable. Export the draft instead.'}}else{const data={...p,schema_version:1,status:'local_draft_not_applied',attempt_policy:'unlimited_eligible',live_trading:false,remote_execution:false},u=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'})),a=document.createElement('a');a.href=u;a.download='aqre-workload-draft-v1.json';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);if(el)el.textContent='Exported a local draft; not sent to workstation.'}return true}
function trader(){const d=get(),t=obj(d.summary?.trader_intelligence),valid=t.schema_version===1&&t.basis==='historical_trader_aggregate';const behavior=arr(t.behavior),performance=arr(t.asset_direction),transfer=arr(t.transfer_experiments);const body=valid?rows([['Source as of',when(t.as_of)],['Accounts analyzed',N(t.account_count)],['Observed trades',N(t.trade_count)],['Data basis','Historical trader aggregate · not strategy P&L or AQRE revenue']])+tbl(['Cohort','Trades','Median hold (min)','P90 hold (min)','Maker share (%)'],behavior.map(x=>[x.cohort,N(x.trade_count),N(x.median_hold_minutes),N(x.p90_hold_minutes),N(x.maker_share_pct)]))+tbl(['Asset','Direction','Trades','Historical net USD','Historical win rate (%)'],performance.map(x=>[x.asset,x.direction,N(x.trade_count),N(x.historical_net_usd),N(x.win_rate_pct)]))+'<h2>Transfer experiments · simulated strategy performance</h2>'+tbl(['Experiment','Asset','Direction','Outcome','Net USD (simulation)','Profit factor','Realized R:R'],transfer.map(x=>[x.experiment_id,x.asset,x.direction,x.outcome,N(x.simulated_net_usd),N(x.profit_factor),N(x.realized_rr)])):'<div class="aq11-empty"><strong>Awaiting approved V1.2 aggregate schema</strong><span>No trader aggregates synchronized. Historical trader returns, transfer simulations and actual project revenue remain separate.</span></div>';return panel('Trader intelligence','V1.2 · aggregate historical behavior only',body+'<p class="aq-note">No raw fills, wallet addresses, individual execution records or private research archives. W05 details require approved aggregate cohort data.</p>')}
function versions(){return panel('Version and synchronization status','Independent version fields · no inference from core version',rows(versionRows(get())))}
function reset(){draft=null;loadedOwner=null;observations=[];observationsOwner=null}
return {command,observeActivity,tickActivity,stagnation,roadmap,config,trader,versions,change,action,reset,status,validate,aiIntelligence};
})();