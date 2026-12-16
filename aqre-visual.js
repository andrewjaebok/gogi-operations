'use strict';
/* Read-only HQ visual analytics. Source scopes remain independent; no model or trading control. */
const AQREVisual=(()=>{
 const E=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const F=x=>typeof x==='number'&&Number.isFinite(x), n=(x,d=0)=>F(x)?x.toLocaleString(undefined,{maximumFractionDigits:d}):'—', pct=x=>F(x)?n(x*100,1)+'%':'—';
 const when=x=>x&&Number.isFinite(Date.parse(x))?new Date(x).toLocaleString():'Not reported';
 const dur=x=>!F(x)?'—':x>=3600?n(x/3600,1)+'h':x>=60?n(x/60,1)+'m':n(x)+'s';
 const title=x=>typeof x==='string'?x.replaceAll('_',' '):'Not reported';
 const ranges={'1h':'1 hour','6h':'6 hours','24h':'24 hours','7d':'7 days','lifetime':'Lifetime'};
 const spans={'1h':3600000,'6h':21600000,'24h':86400000,'7d':604800000,'lifetime':Infinity};
 const panel=(heading,sub,body)=>'<section class="aq-panel aq30-panel aqviz-panel"><div class="aq30-panel-heading"><div><h2>'+E(heading)+'</h2><p>'+E(sub)+'</p></div></div>'+body+'</section>';
 const grid=(...panels)=>'<div class="aqviz-grid">'+panels.join('')+'</div>';
 const empty=(msg)=>'<div class="aqviz-empty">'+E(msg)+'</div>';
 const note=x=>'<p class="aqviz-note">'+E(x)+'</p>';
 const kpi=(name,value,desc)=>'<div class="aqviz-kpi"><span>'+E(name)+'</span><strong>'+E(value)+'</strong><small>'+E(desc)+'</small></div>';
 const kpis=(...a)=>'<div class="aqviz-kpis">'+a.join('')+'</div>';
 const link=(page,label)=>'<button type="button" class="aq30-link" data-aqre="'+E(page)+'">'+E(label)+' ›</button>';
 const badge=(l,kind='neutral')=>'<span class="aq30-status '+kind+'"><i></i>'+E(l)+'</span>';
 const table=(headers,body)=>body.length?'<div class="aqviz-table"><table><thead><tr>'+headers.map(h=>'<th>'+E(h)+'</th>').join('')+'</tr></thead><tbody>'+body.map(row=>'<tr>'+row.map(v=>'<td>'+E(v)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>':empty('No synchronized rows.');
 let root=null,owner=null,generation=0,render=null,timer=null,busy=false,range='6h',series=[],seriesRange=null,historyError=false,detail=null,detailError=false,checked=null,cost='160',sideFilter='all',outcome='all',sort='recent',selectedTrial=null;
 const isActive=()=>root?.classList.contains('aqre-active')&&!!session&&session.user?.id===owner;
 const s=()=>typeof AQREV30!=='undefined'?AQREV30.snapshot():null;
 const rep=()=>s()?.report;
 const legacy=()=>typeof AQREV10!=='undefined'?AQREV10.operationalContext():{};
 const currentDetail=()=>isActive()?detail:null;
 const safeRender=()=>{if(isActive()&&!['INPUT','SELECT','TEXTAREA'].includes(document.activeElement?.tagName)&&!window.getSelection()?.toString()&&!root.querySelector('details[open]'))render?.()};
 async function load(force=false){
  if(!isActive()||busy||(!force&&document.hidden))return;busy=true;const g=generation,requested=range;
  try{
   const jwt=await token();
   const results=await Promise.allSettled([
    request('/rest/v1/rpc/aqre_hq_series','POST',{p_range:requested},jwt),
    request('/rest/v1/aqre_v28_detail?select=source_at,received_at,data&worker_id=eq.AQRE-LOCAL-01&limit=1','GET',undefined,jwt)
   ]);
   if(g!==generation||!isActive())return;
   if(requested===range){
    const h=results[0];if(h.status==='fulfilled'&&Array.isArray(h.value)){series=h.value.filter(v=>v?.metrics&&Number.isFinite(Date.parse(v.source_at))).map(v=>({at:Date.parse(v.source_at),m:v.metrics})).sort((a,b)=>a.at-b.at);seriesRange=requested;historyError=false;}else{historyError=true;}
   }
   const d=results[1];if(d.status==='fulfilled'&&Array.isArray(d.value)){try{detail=d.value[0]?.data?{report:AQREDetailSchema.normalize(d.value[0].data),received:d.value[0].received_at}:null;detailError=false;}catch{detailError=true;}}else detailError=true;
   checked=Date.now();
  }catch{if(g===generation){historyError=true;detailError=true;}}
  finally{if(g===generation)busy=false;}
  if(g===generation&&isActive()){safeRender();if(requested!==range)load(true);}
 }
 function start(el,cb){stop();root=el;render=cb;owner=session?.user?.id;load();timer=setInterval(load,60000);}
 function stop(){clearInterval(timer);timer=null;generation++;root=null;owner=null;render=null;busy=false;range='6h';cost='160';sideFilter='all';outcome='all';sort='recent';selectedTrial=null;series=[];seriesRange=null;historyError=false;detail=null;detailError=false;checked=null;}
 function click(e){
  const b=e.target.closest('[data-aqviz]');if(!b||!isActive())return false;const a=b.dataset.aqviz;
  let focus=a;
  if(a.startsWith('range:')&&Object.hasOwn(ranges,a.slice(6))){range=a.slice(6);render?.();load(true);}
  else if(a.startsWith('cost:')&&AQREDetailSchema.costKeys.includes(a.slice(5))){cost=a.slice(5);render?.();}
  else if(a.startsWith('side:')&&['all','long','short'].includes(a.slice(5))){sideFilter=a.slice(5);selectedTrial=null;render?.();}
  else if(a.startsWith('outcome:')&&['all','positive','nonpositive','unknown'].includes(a.slice(8))){outcome=a.slice(8);selectedTrial=null;render?.();}
  else if(a.startsWith('sort:')&&['recent','net','rr','pf'].includes(a.slice(5))){sort=a.slice(5);render?.();}
  else if(a.startsWith('trial:')&&/^[a-f0-9]{64}$/.test(a.slice(6))&&currentDetail()?.report.trials.some(t=>t.id===a.slice(6))){selectedTrial=a.slice(6);render?.();root.querySelector('#aqviz-trial-inspector')?.focus();return true;}
  else if(a==='close-trial'){focus='trial:'+selectedTrial;selectedTrial=null;render?.();}
  else if(a==='reset-filters'){sideFilter='all';outcome='all';sort='recent';selectedTrial=null;render?.();}
  else if(a==='refresh'){load(true);return true;}
  if(/^[a-z0-9:-]+$/.test(focus))root.querySelector('[data-aqviz="'+focus+'"]')?.focus({preventScroll:true});
  return true;
 }
 const rangeBar=()=>'<div class="aqviz-range" aria-label="Chart time range">'+Object.entries(ranges).map(([k,v])=>'<button type="button" data-aqviz="range:'+k+'" aria-pressed="'+(range===k)+'">'+E(v)+'</button>').join('')+'</div>';
 const costBar=()=>'<div class="aqviz-range" aria-label="Illustrative transaction costs">'+AQREDetailSchema.costKeys.map(v=>'<button type="button" data-aqviz="cost:'+v+'" aria-pressed="'+(cost===v)+'">'+E(v)+' bps</button>').join('')+'</div>';
 function currentMetrics(r){
  if(!r)return {};const p=r.productivity,h=r.health,e=h.evidence,t=r.engineering_totals;
  return {completed:p.counts.completed,completed_24h:p.completed_24h,concepts:p.distinct_concepts_24h_sample,accepted:p.accepted_reviews_24h_sample,attempts:p.actions_24h.model_attempt,transport_errors:p.actions_24h.model_transport_error,positive:p.positive_160bps_24h_sample,strong:p.strong_development_screens_24h_sample,qualified:p.qualified_strategies,fresh_streams:h.collection_health.fresh_streams,expected_streams:h.collection_health.expected_streams,research:h.research,stage:e.research_status,collection:h.collection,archive_records:e.historical_records,archive_matches:e.archive_metric_matches,history_refs:e.history_refs_in_context,last_progress_age:e.last_progress_age_seconds,candidates:e.eligible_reviewed_candidates,open_incidents:Object.keys(r.open_incidents).length,repair_verified:t.repair_verified,repair_deployed:t.repair_deployed};
 }
 function points(){
  const r=rep(),snap=s(),map=new Map(),cut=Date.now()-spans[range];
  if(snap?.mode!=='manual'&&seriesRange===range)for(const v of series)if(v.at>=cut)map.set(Math.round(v.at/1000),v);
  if(r){for(const v of r.trend){const at=Math.round(v.at*1000);if(at>=cut&&!map.has(Math.round(at/1000)))map.set(Math.round(at/1000),{at,m:v});}const at=Date.parse(r.generated_at);if(at>=cut)map.set(Math.round(at/1000),{at,m:currentMetrics(r)});}
  return [...map.values()].sort((a,b)=>a.at-b.at);
 }
 const C=['var(--aq-mint)','var(--aq-blue)','var(--aq-amber)','#a78bfa'];
 function bars(values,{percent=false,max=null}={}){
  const good=values.filter(v=>F(v[1]));if(!good.length)return empty('No values reported.');
  const cap=max??Math.max(1,...good.map(v=>v[1]));return '<div class="aqviz-bars">'+values.map(([name,value,tone])=>'<div class="aqviz-bar-row"><div><span>'+E(name)+'</span><strong>'+E(F(value)?percent?n(value,1)+'%':n(value):'—')+'</strong></div><div class="aqviz-bar-track">'+(F(value)?'<div class="aqviz-bar-fill '+(tone==='warn'?'warn':tone==='bad'?'bad':tone==='blue'?'blue':'')+'" style="width:'+Math.max(0,Math.min(100,value/cap*100)).toFixed(2)+'%"></div>':'')+'</div></div>').join('')+'</div>';
 }
 function timeline(defs,{max=null,axis='',data=points(),desc=''}={}){
  const valid=data.filter(v=>defs.some(d=>F(v.m[d.key])));if(!valid.length)return empty('No measured observations in this time range.');
  const W=640,H=202,L=49,R=18,T=18,B=35,minT=valid[0].at,maxT=valid.at(-1).at,hi=max??Math.max(1,...valid.flatMap(v=>defs.map(d=>F(v.m[d.key])?v.m[d.key]:0))),top=Math.max(1,hi),x=t=>L+(W-L-R)*((maxT===minT)?0.5:(t-minT)/(maxT-minT)),y=v=>T+(H-T-B)*(1-v/top);
  const ticks=[0,top/2,top].map(v=>'<line x1="'+L+'" x2="'+(W-R)+'" y1="'+y(v)+'" y2="'+y(v)+'" stroke="var(--aq-border)" stroke-dasharray="4 4"/><text x="'+(L-6)+'" y="'+(y(v)+4)+'" text-anchor="end">'+E(n(v,1))+'</text>').join('');
  const seriesSvg=defs.map((d,i)=>{
   let segments=[],part=[];for(const v of data){const value=v.m[d.key];if(F(value)&&value>=0&&value<=top){const gap=range==='lifetime'?172800000:range==='7d'?5400000:900000;if(part.length&&v.at-part.at(-1)[2]>gap){segments.push(part);part=[];}part.push([x(v.at),y(value),v.at,value]);}else if(part.length){segments.push(part);part=[];}}if(part.length)segments.push(part);
   return segments.map(seg=>'<polyline points="'+seg.map(p=>p[0].toFixed(2)+','+p[1].toFixed(2)).join(' ')+'" stroke="'+C[i%4]+'" fill="none" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>'+seg.map(p=>'<circle cx="'+p[0].toFixed(2)+'" cy="'+p[1].toFixed(2)+'" r="'+(seg.length>60?1.5:3)+'" fill="'+C[i%4]+'"><title>'+E(when(new Date(p[2]).toISOString())+' · '+d.label+': '+n(p[3],1))+'</title></circle>').join('')).join('');
  }).join('');
  const stamp=t=>new Date(t).toLocaleString([],range==='1h'||range==='6h'?{hour:'numeric',minute:'2-digit'}:{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'});
  return '<div class="aqviz-legend">'+defs.map((d,i)=>'<span><i style="background:'+C[i%4]+'"></i>'+E(d.label)+'</span>').join('')+'</div><svg class="aqviz-chart" viewBox="0 0 '+W+' '+H+'" role="img" aria-label="'+E(defs.map(d=>d.label).join(', ')+' over '+ranges[range])+'">'+ticks+seriesSvg+'<text x="'+L+'" y="'+(H-7)+'">'+E(stamp(minT))+'</text>'+(maxT!==minT?'<text x="'+(W-R)+'" y="'+(H-7)+'" text-anchor="end">'+E(stamp(maxT))+'</text>':'')+'</svg>'+note(valid.length+' actual observation'+(valid.length===1?'':'s')+' · '+(desc||'No missing values are estimated.')+(axis?' · '+axis:''));
 }
 function timePanel(){
  const p=points(),r=rep();let signal=historyError?'History query unavailable; showing report trend where present.':seriesRange!==range?'Loading selected history…':s()?.mode==='manual'?'Manual report only; cloud history is not merged.':'History uses observed source times; longer ranges are sampled.';
  return panel('Research throughput','V2.8.5 cumulative completed trials and rolling 24-hour distinct concepts',rangeBar()+timeline([{key:'completed',label:'Completed trials (lifetime)'},{key:'concepts',label:'Distinct concepts (24h sample)'}])+note(signal)+(p.length?note('Displayed coverage: '+when(new Date(p[0].at).toISOString())+' – '+when(new Date(p.at(-1).at).toISOString())):'')+(r?note('Latest engine state: '+title(r.health.evidence.research_status)):''));
 }
 function aiPanel(r,full=false){
  if(!r)return panel('Local AI effectiveness','V2.8.5 Qwen activity',empty('Awaiting supervisor telemetry.'));
  const p=r.productivity,a=p.actions_24h,errors=p.error_categories_24h;
  const b=bars([['Model attempts',a.model_attempt,'blue'],['Model reviews',a.model_review],['Accepted reviews',p.accepted_reviews_24h_sample],['Transport errors',a.model_transport_error,'bad'],['Model rejections',a.model_rejected,'warn'],['Deterministic fallback',a.reviewed_adapter,'warn']]);
  const x=legacy().operation?.ai_runtime,dt=currentDetail()?.report,u=dt?.inference;
  return panel('Qwen effectiveness','Rolling 24-hour event sample; categories may overlap',b+note(p.event_sample_truncated?'Latest 1,000 events; sample truncated.':'Counts are reported event categories, not an attempt success-rate denominator.')+
    (full?'<div class="aqviz-divider"></div>'+kpis(kpi('Ollama',title(x?.ollama_status),'Legacy AI monitor · '+when(x?.observed_at)),kpi('Model',x?.model||'—','Legacy runtime observation'),kpi('Inference',title(x?.inference_status),'Legacy runtime, not current V2.8 job'))+
    '<h3 class="aqviz-subhead">V2.8.5 inference usage</h3>'+(u?kpis(kpi('Timed responses',n(u.timed_calls),'Bounded event sample'),kpi('Prompt tokens',n(u.prompt_tokens),'Reported usage'),kpi('Generated tokens',n(u.generated_tokens),'Reported usage'),kpi('Mean response time',u.timed_calls>0?dur(u.elapsed_seconds/u.timed_calls):'—','Successful/rejected responses with timings'))+note('Detail observed '+when(dt.generated_at)+'; '+n(u.sample_count)+' responses found in up to '+n(u.event_limit)+' recent events'+(u.sample_truncated?' (sample capped).':'.')):empty('V2.8.5 token and inference duration details await the optional detail sync.'))+
    '<h3 class="aqviz-subhead">Classified failures</h3>'+bars(Object.entries(errors||{}).filter(([,v])=>F(v)&&v>0).map(([k,v])=>[title(k),v,'warn'])):''));
 }
 function qualityPanel(r){
  if(!r)return panel('Strategy discovery','Development sample',empty('Awaiting supervisor telemetry.'));
  const p=r.productivity;return panel('Strategy discovery','Separate measures: completed sample, concepts, and qualification',bars([['Completed-trial sample',p.concept_sample_count,'blue'],['Distinct concepts',p.distinct_concepts_24h_sample,'blue'],['Positive net at 160 bps',p.positive_160bps_24h_sample],['Strong development screens',p.strong_development_screens_24h_sample],['Independently qualified',p.qualified_strategies]])+note('160 bps is an illustrative cost scenario, not a verified live fee. Development results do not establish profitability.')+'<div class="aqviz-links">'+link('strategy-insights','Explore strategy results')+'</div>');
 }
 function memoryPanel(r){
  if(!r)return panel('Historical evidence','Archive and current context',empty('Awaiting supervisor telemetry.'));
  const e=r.health.evidence;
  return panel('Historical evidence','Stored records, matched metrics and references are different measures', '<div class="aqviz-memory">'+kpi('Historical records',n(e.historical_records),'Preserved archive')+'<span class="aqviz-arrow" aria-hidden="true">↓</span>'+kpi('Matched metric records',n(e.archive_metric_matches),'Interpretable matching outcomes')+'<span class="aqviz-arrow" aria-hidden="true">↓</span>'+kpi('References in current context',n(e.history_refs_in_context),'Reported retrieval; not unique lifetime coverage')+'</div>'+note('No inference that all archived records have been used or validated.'));
 }
 function engineeringPanel(r){
  if(!r)return panel('Autonomous engineering','Supervisor recovery',empty('Awaiting supervisor telemetry.'));
  const t=r.engineering_totals,open=Object.keys(r.open_incidents);
  return panel('Autonomous engineering','Persisted supervisor actions',bars([['Incidents opened',t.incident_open,'warn'],['Diagnostics attempted',t.diagnostic_attempt,'blue'],['Repair deployments',t.repair_deployed,'blue'],['Verified repairs',t.repair_verified],['Incidents cleared',t.incident_cleared],['Repairs rolled back',t.repair_rolled_back,'bad']])+note(open.length?'Open: '+open.map(title).join(', '):'No open incident reported.')+note('Latest diagnostic: '+title(r.last_diagnostic?.state)+' · policy: '+title(r.policy.effective))+'<div class="aqviz-links">'+link('supervisor','Recovery details')+'</div>');
 }
 function coveragePanel(){
  const l=legacy(),a=Array.isArray(l.summary?.native_coverage)?l.summary.native_coverage:[];const values=a.filter(v=>['SOL','ETH','BTC'].includes(v.asset)&&[1,5].includes(v.interval)&&F(v.observed_fraction)).sort((x,y)=>x.asset.localeCompare(y.asset)||x.interval-y.interval);
  return panel('Historical candle coverage','Legacy Kraken-native store · observed fraction of stored time span',bars(values.map(v=>[v.asset+' · '+v.interval+'m',v.observed_fraction*100,v.observed_fraction<.95?'warn':'']),{percent:true,max:100})+(values.length?note('Stored native candles (all listed feeds): '+n(values.reduce((sum,v)=>sum+(F(v.stored_rows)?v.stored_rows:0),0))+' · market snapshots and V2.8 fallback bars are not included.'): '')+note('Source: '+when(l.summary?.generated_at||l.summary?.captured_at)));
 }
 function dataPanel(r){
  if(!r)return panel('Live data health','V3 supervisor freshness',empty('Awaiting supervisor telemetry.'));
  const c=r.health.collection_health,t=r.health.evidence;
  const cells=(a,k)=>{const v=a[k];return v?.fresh===true?'Fresh':v?.fresh===false?'Not fresh':'Unknown'};
  const fresh=(st)=>badge(st,st==='Fresh'?'good':st==='Not fresh'?'warn':'neutral');
  const a=c.streams,body=['BTC','ETH','SOL'].map(v=>'<tr><th>'+v+'</th><td>'+fresh(cells(a,v+':1m'))+'</td><td>'+fresh(cells(a,v+':5m'))+'</td></tr>').join('')+'<tr><th>SOL depth</th><td colspan="2">'+fresh(cells(a,'SOL:depth'))+'</td></tr>';
  return panel('Live market streams',n(c.fresh_streams)+' of '+n(c.expected_streams)+' fresh at observation','<div class="aqviz-table"><table><thead><tr><th>Market</th><th>1 min</th><th>5 min</th></tr></thead><tbody>'+body+'</tbody></table></div>'+note('Research-ready data: '+(t.ready_data.join(', ')||'none reported')+'. Fresh collection is not the same as an eligible closed development window.'));
 }
 function familyPanel(){
  const d=legacy(),a=Array.isArray(d.recentJobs)?d.recentJobs:[],counts=new Map();for(const v of a){const x=v?.spec?.family;if(typeof x==='string'&&x.length<100&&v.status==='completed')counts.set(x,(counts.get(x)||0)+1);}
  const top=[...counts].sort((a,b)=>b[1]-a[1]),head=top.slice(0,8).map(([v,c])=>[title(v),c,'blue']);if(top.length>8)head.push(['Other families',top.slice(8).reduce((s,x)=>s+x[1],0),'blue']);
  return panel('Research evolution by family','Legacy synchronized experiment sample, completed rows only',bars(head)+note(n(a.length)+' currently loaded legacy experiment records · '+n(counts.size)+' completed families represented. Not a combined lifetime count.'));
 }
 function failurePanel(){
  const d=legacy(),a=Array.isArray(d.recentJobs)?d.recentJobs:[],counts=new Map();let failed=0,reported=0;
  for(const v of a){if(v?.status!=='completed'||!Array.isArray(v.failed_gates))continue;reported++;const g=[...new Set(v.failed_gates.filter(x=>typeof x==='string'&&x.length>0&&x.length<=100))];if(g.length)failed++;for(const x of g)counts.set(x,(counts.get(x)||0)+1);}
  const top=[...counts].sort((a,b)=>b[1]-a[1]).slice(0,8).map(([g,c])=>[title(g),c,'warn']);
  return panel('Why historical candidates did not pass','Legacy completed experiment records · most frequent reported failed gates',bars(top)+note(reported?n(failed)+' of '+n(reported)+' completed records with gate information reported at least one failed gate. One experiment can fail several gates. These are not V2.8.5 trial failures.':'No completed legacy gate records in the current sample.'));
 }
 function sourcePanel(){
  const snap=s(),r=snap?.report,d=currentDetail(),leg=legacy();
  const feed=(name,at,received,minutes,unavailable,mode)=>{const age=Date.parse(at),fresh=Number.isFinite(age)&&Date.now()-age<=minutes*60000;return '<div class="aqviz-feed"><div><strong>'+E(name)+'</strong>'+badge(unavailable?'Query unavailable':!Number.isFinite(age)?'Not connected':mode==='manual'?'Manual snapshot':fresh?'Recent':'Stale',unavailable||!fresh?'warn':mode==='manual'?'neutral':'good')+'</div><small>Source: '+E(when(at))+'</small><small>Received: '+E(when(received))+'</small></div>';};
  return panel('HQ data connections','Separate telemetry sources; a missing feed is not proof of a stopped engine',feed('V3 supervisor',r?.generated_at,snap?.received,15,false,snap?.mode)+feed('V2.8.5 detailed trials',d?.report.generated_at,d?.received,20,detailError)+feed('Legacy workstation',leg.resourceAt,leg.resourceReceived,15,!!leg.queryError)+note('Last detail/history status check: '+(checked?when(new Date(checked).toISOString()):'Pending')+'. Recent thresholds: 15 min for supervisor and legacy; 20 min for optional detail.')+'<div class="aqviz-links"><button type="button" class="aq30-link" data-aqviz="refresh">Refresh analytics feeds</button></div>');
 }
 const filterBar=(name,group,active,opts)=>'<div class="aqviz-filter"><span>'+E(name)+'</span><div class="aqviz-range" aria-label="'+E(name)+'">'+opts.map(([k,v])=>'<button type="button" data-aqviz="'+group+':'+k+'" aria-pressed="'+(active===k)+'">'+E(v)+'</button>').join('')+'</div></div>';
 function trialInspector(t){
  if(!t)return '';
  const dates=x=>F(x)?when(new Date(x*1000).toISOString()):'Not reported';
  return '<section class="aqviz-inspector" tabindex="-1" id="aqviz-trial-inspector" aria-label="Selected trial details"><div class="aqviz-inspector-head"><div><h3>Trial '+E(t.id.slice(0,10))+'</h3><p>'+E(t.features.map(title).join(' + ')||title(t.data))+' · '+(t.side===1?'Long':'Short')+'</p></div><button type="button" class="aq30-link" data-aqviz="close-trial">Close details</button></div>'+kpis(kpi('Horizon',n(t.horizon)+'m','Recorded development rule'),kpi('Stop',n(t.stop_bps)+' bps','Modeled risk parameter'),kpi('Observations',n(t.observations),'Recorded window'),kpi('Worker elapsed',dur(t.duration_seconds),'Trial timing'))+table(['Evidence field','Recorded value'],[['Trial identifier',t.id],['Data source',title(t.data)],['Window start',dates(t.window_start)],['Window end',dates(t.window_end)],['Finished',when(t.finished)],['Evidence references',t.refs.join(', ')||'None reported']])+table(['Illustrative cost','Net bps','R:R','PF','Win rate','Trades','Unknown paths'],AQREDetailSchema.costKeys.map(k=>[k+' bps',n(t.costs[k]?.net_sum_bps,1),n(t.costs[k]?.realized_rr,2),n(t.costs[k]?.profit_factor,2),pct(t.costs[k]?.win_rate),n(t.costs[k]?.trades),n(t.costs[k]?.unknown_paths)]))+note('Recorded development evidence. Net and ratios with unknown paths must not be treated as complete. No independently verified or live trading results.')+'</section>';
 }
 function trialList(a){
  let rows=a.map(t=>({...t,m:t.costs[cost]})).filter(t=>sideFilter==='all'||(sideFilter==='long'?t.side===1:t.side===-1));
  const known=t=>F(t.m?.net_sum_bps)&&t.m?.unknown_paths===0;
  rows=rows.filter(t=>outcome==='all'||(outcome==='unknown'?!known(t):known(t)&&(outcome==='positive'?t.m.net_sum_bps>0:t.m.net_sum_bps<=0)));
  const key={net:'net_sum_bps',rr:'realized_rr',pf:'profit_factor'}[sort];
  if(key)rows.sort((a,b)=>{const av=known(a)&&F(a.m?.[key]),bv=known(b)&&F(b.m?.[key]);return av&&bv?b.m[key]-a.m[key]:av?-1:bv?1:Date.parse(b.finished)-Date.parse(a.finished);});
  const controls='<div class="aqviz-filters">'+filterBar('Direction','side',sideFilter,[['all','All'],['long','Long'],['short','Short']])+filterBar('Net outcome','outcome',outcome,[['all','All'],['positive','Positive'],['nonpositive','Nonpositive'],['unknown','Incomplete']])+filterBar('Sort by','sort',sort,[['recent','Recent'],['net','Net'],['rr','R:R'],['pf','Profit factor']])+'</div><div class="aqviz-filter-summary"><span>'+E(n(rows.length)+' of '+n(a.length)+' sampled trials · '+cost+' bps cost scenario')+'</span><button type="button" class="aq30-link" data-aqviz="reset-filters">Reset filters</button></div>';
  const selected=rows.find(t=>t.id===selectedTrial);
  const head=['Trial / concept','Direction','Net bps','R:R','PF','Trades','Unknown paths','Evidence status','Finished'].map(x=>'<th>'+E(x)+'</th>').join('');
  const body=rows.map(t=>'<tr'+(t.id===selectedTrial?' class="aqviz-selected"':'')+'><td><button type="button" class="aqviz-trial-link" data-aqviz="trial:'+E(t.id)+'" aria-expanded="'+(t.id===selectedTrial)+'">'+E(t.id.slice(0,10))+'<small>'+E(t.features.map(title).join(' + ')||t.data)+'</small></button></td>'+[t.side===1?'Long':'Short',n(t.m?.net_sum_bps,1),n(t.m?.realized_rr,2),n(t.m?.profit_factor,2),n(t.m?.trades),n(t.m?.unknown_paths),known(t)?'Known paths':'Incomplete',when(t.finished)].map(v=>'<td>'+E(v)+'</td>').join('')+'</tr>').join('');
  return controls+trialInspector(selected)+(rows.length?'<div class="aqviz-table"><table><thead><tr>'+head+'</tr></thead><tbody>'+body+'</tbody></table></div>':empty('No sampled trials match these filters. Choose All or reset filters.'))+note('Select a trial to inspect its evidence, window, stop, and all reported cost scenarios. Filters apply to the table, not the charts above. Incomplete outcomes are not ranked as known-path results.');
 }
 function detailCaption(){
  const d=currentDetail(),t=d?.report;if(!t)return '<div class="aqviz-empty">'+E(detailError?'Detail query unavailable; existing V3 research continues.':'Individual V2.8.5 backtest metrics have not been synchronized. Install the optional HQ detail bridge to populate these charts.')+'</div>';
  return '<div class="aqviz-source">'+badge(Date.now()-Date.parse(t.generated_at)>20*60000?'Stale detail snapshot':'Recent detail snapshot',Date.now()-Date.parse(t.generated_at)>20*60000?'warn':'good')+'<span>'+E(when(t.generated_at)+' · '+n(t.trials.length)+' of '+n(t.ledger_completed)+' completed trials · latest 100 maximum')+'</span></div>';
 }
 function detailResults(){
  const d=currentDetail()?.report;if(!d)return panel('Detailed strategy results','V2.8.5 research ledger · optional detail feed',detailCaption());
  const a=d.trials,rows=a.flatMap(t=>t.costs[cost]?[{...t,m:t.costs[cost]}]:[]);
  const positives=AQREDetailSchema.costKeys.map(k=>{const evaluated=a.filter(t=>F(t.costs[k]?.net_sum_bps)&&t.costs[k]?.unknown_paths===0);const pos=evaluated.filter(t=>t.costs[k].net_sum_bps>0).length;return [k+' bps',evaluated.length?pos:null,''];});
  const evaluated=AQREDetailSchema.costKeys.map(k=>[k+' bps',a.filter(t=>F(t.costs[k]?.net_sum_bps)&&t.costs[k]?.unknown_paths===0).length]);
  
  const scored=rows.filter(t=>F(t.m.net_sum_bps)&&F(t.m.realized_rr)&&t.m.unknown_paths===0);
  const scatter=()=>{
   if(!scored.length)return empty('No trials with both finite realized reward-to-risk and known-path net results at this cost.');
   const W=600,H=250,L=60,R=18,T=16,B=45,min=Math.min(0,...scored.map(t=>t.m.net_sum_bps)),max=Math.max(0,...scored.map(t=>t.m.net_sum_bps)),lo=min===max?min-1:min,hi=min===max?max+1:max,sup=Math.max(2,...scored.map(t=>t.m.realized_rr)),x=v=>L+(W-L-R)*(v/sup),y=v=>T+(H-T-B)*(hi-v)/(hi-lo);
   const dots=scored.map(t=>'<circle cx="'+x(t.m.realized_rr)+'" cy="'+y(t.m.net_sum_bps)+'" r="5" fill="'+(t.m.net_sum_bps>0&&t.m.realized_rr>=2?'var(--aq-mint)':'var(--aq-blue)')+'" opacity=".85"><title>'+E(t.id.slice(0,10)+' · R:R '+n(t.m.realized_rr,2)+' · net '+n(t.m.net_sum_bps,1)+' bps')+'</title></circle>').join('');
   return '<svg class="aqviz-chart" viewBox="0 0 '+W+' '+H+'" role="img" aria-label="Development net sum basis points vs realized reward-to-risk"><line x1="'+L+'" x2="'+(W-R)+'" y1="'+y(0)+'" y2="'+y(0)+'" stroke="var(--aq-amber)" stroke-dasharray="4 4"/><line x1="'+x(2)+'" x2="'+x(2)+'" y1="'+T+'" y2="'+(H-B)+'" stroke="var(--aq-border)" stroke-dasharray="4 4"/>'+[lo,0,hi].filter((v,i,a)=>a.indexOf(v)===i).map(v=>'<text x="'+(L-7)+'" y="'+(y(v)+4)+'" text-anchor="end">'+E(n(v,1))+'</text>').join('')+dots+'<text x="'+L+'" y="'+(H-B+15)+'">0</text><text x="'+x(2)+'" y="'+(H-B+15)+'" text-anchor="middle">2</text><text x="'+(W-R)+'" y="'+(H-B+15)+'" text-anchor="end">'+E(n(sup,1))+'</text><text x="'+(W/2)+'" y="'+(H-7)+'" text-anchor="middle">Realized reward-to-risk</text></svg>'+note('Net sum (bps) on vertical axis · '+scored.length+' known-path trials with finite R:R · dashed lines mark zero net and 2:1 R:R.');
  };
  return panel('Detailed strategy results','V2.8.5 · latest 100 completed development trials; no independent qualification',detailCaption()+costBar()+grid(panel('Cost sensitivity','Number of known-path trials with positive simulated net results',bars(positives)+note('Known-path trials evaluated: '+evaluated.map(([k,v])=>k+': '+n(v)).join(' · '))),panel('Net outcome vs reward-to-risk',cost+' bps illustrative costs',scatter()))+
  '<h3 class="aqviz-subhead">Recorded trial results · '+E(cost)+' bps</h3>'+trialList(a)+note('No equity curve: independent overlapping development trials are not a single tradable portfolio. Shorts, fees, execution and protected out-of-sample results are not independently verified.'));
 }
 function efficiencyPanel(r){
  const p=points().filter(v=>F(v.m.completed)),first=p[0],last=p.at(-1),elapsed=first&&last?(last.at-first.at)/3600000:0,delta=first&&last?last.m.completed-first.m.completed:null,valid=elapsed>0&&delta>=0;
  const t=currentDetail()?.report,a=t?.trials||[],times=a.map(v=>v.duration_seconds).filter(F);
  return panel('Research efficiency','Observed completions and worker elapsed timing',kpis(kpi('Trials per hour',valid?n(delta/elapsed,2):'—','Selected observed window'),kpi('Mean trial elapsed',times.length?dur(times.reduce((a,b)=>a+b,0)/times.length):'—','Recent detail sample; not CPU time'),kpi('Time since progress',dur(r?.health.evidence.last_progress_age_seconds),'At supervisor observation'))+note('Inference, queue and backtest durations are not an exact partition of wall time. The recorded trial interval is shown separately from timed model responses.'));
 }
 function insights(){const r=rep();return grid(qualityPanel(r),efficiencyPanel(r))+detailResults()+grid(familyPanel(),failurePanel());}
 function ai(){const r=rep();return aiPanel(r,true)+panel('AI activity over time','Rolling 24-hour reported counts, not cumulative totals',rangeBar()+timeline([{key:'attempts',label:'Model attempts'},{key:'accepted',label:'Accepted reviews'},{key:'transport_errors',label:'Transport errors'}])+note(historyError?'History query unavailable.':'Longer range points are sampled.'));}
 function memory(){const r=rep();const d=currentDetail()?.report;return memoryPanel(r)+panel('Evidence references over time','Reported historical references in research context',rangeBar()+timeline([{key:'history_refs',label:'Context references'}]))+(d?panel('Trial evidence links','Sanitized archive/reference identifiers from the recent detail sample',table(['Trial','Features','Historical / other references'],d.trials.map(t=>[t.id.slice(0,10),t.features.map(title).join(' + ')||t.data,t.refs.join(', ')||'—']))):panel('Trial evidence links','Individual trial references',detailCaption()))+familyPanel();}
 function engineering(){const r=rep();return engineeringPanel(r)+panel('Incident and repair trend','Open incidents and cumulative verified repairs',rangeBar()+timeline([{key:'open_incidents',label:'Open incidents'},{key:'repair_deployed',label:'Deployed repairs'},{key:'repair_verified',label:'Verified repairs'}]));}
 function data(){const r=rep();return sourcePanel()+grid(dataPanel(r),coveragePanel())+panel('Live freshness trend','Streams fresh at each supervisor observation',rangeBar()+timeline([{key:'fresh_streams',label:'Fresh streams'}],{max:7,desc:'Seven monitored streams; missing periods are not estimated.'}))+efficiencyPanel(r);}
 function overview(){const r=rep();return '<div class="aqviz-overview">'+timePanel()+grid(qualityPanel(r),aiPanel(r))+grid(engineeringPanel(r),memoryPanel(r))+grid(dataPanel(r),efficiencyPanel(r))+'</div>';}
 return {start,stop,load,click,overview,insights,ai,memory,engineering,data};
})();
