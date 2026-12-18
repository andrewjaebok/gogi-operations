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
 let root=null,owner=null,generation=0,render=null,timer=null,busy=false,range='6h',series=[],seriesRange=null,historyError=false,detail=null,detailError=false,checked=null,cost='160',sideFilter='all',outcome='all',sort='recent',selectedTrial=null,localTrace=null,traceError='';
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
 function stop(){clearInterval(timer);timer=null;generation++;root=null;owner=null;render=null;busy=false;range='6h';cost='160';sideFilter='all';outcome='all';sort='recent';selectedTrial=null;series=[];seriesRange=null;historyError=false;detail=null;detailError=false;checked=null;localTrace=null;traceError='';}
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
  else if(a==='clear-trace'){localTrace=null;traceError='';render?.();return true;}
  if(/^[a-z0-9:-]+$/.test(focus))root.querySelector('[data-aqviz="'+focus+'"]')?.focus({preventScroll:true});
  return true;
 }
 function change(e){
  if(e.target.id!=='aqviz-trace-file'||!isActive())return false;
  const f=e.target.files?.[0],g=generation;if(!f)return true;
  (async()=>{try{
   if(f.size>2*1024*1024)throw Error('File exceeds 2 MB.');
   const raw=JSON.parse(await f.text()),x=raw?.research||raw;
   if(!['3.1.0','4.0.0'].includes(x?.release)||x.version!=='2.8.5'||!Array.isArray(x.recent_events)||!Number.isFinite(Date.parse(x.generated_at)))throw Error('Select the V3.1 or V4.0 scheduler_v28_latest.json research report.');
   const events=x.recent_events.slice(0,30).flatMap(v=>{
    const d=v?.decision;
    if(!['model_review','reviewed_adapter'].includes(v?.action)||!d||!['model_selected','reviewed_fallback'].includes(d.source)||typeof d.hypothesis!=='string'||typeof d.rationale!=='string')return [];
    return [{source:d.source,choice:typeof d.choice==='string'?d.choice.slice(0,24):'',hypothesis:d.hypothesis.slice(0,200),rationale:d.rationale.slice(0,300),path:typeof d.research_path==='string'?d.research_path.slice(0,24):''}];
   }).slice(0,10);
   if(g!==generation||!isActive())return;localTrace={at:x.generated_at,events};traceError='';
  }catch(ex){if(g!==generation||!isActive())return;traceError=String(ex?.message||'Unable to read report.').slice(0,180);}
  if(g===generation&&isActive())render?.();})();
  return true;
 }
 function tracePanel(){
  const list=localTrace?.events||[];
  return panel('Local Qwen decision trace','Optional research report · only this browser session',
   '<div class="aq30-tools"><label class="aq30-file">Import local research report<input id="aqviz-trace-file" type="file" accept=".json,application/json" aria-label="Import scheduler research report"></label>'+(localTrace?'<button type="button" data-aqviz="clear-trace">Clear report</button>':'')+'</div>'+
   (traceError?'<p role="alert" class="aq30-error">'+E(traceError)+'</p>':'')+
   (localTrace?note('Local snapshot: '+when(localTrace.at)):'')+
   (list.length?'<div class="aq-decision-list">'+list.map(v=>'<article><div>'+badge(v.source==='model_selected'?'Qwen selected':'Reviewed fallback',v.source==='model_selected'?'good':'warn')+'<small>'+E([v.path,v.choice].filter(Boolean).join(' · '))+'</small></div><strong>'+E(v.hypothesis)+'</strong><p>'+E(v.rationale)+'</p></article>').join('')+'</div>':empty(localTrace?'No supported decision events in this report.':'Select the workstation results file scheduler_v28_latest.json to see the exact recent hypothesis labels and recorded rationale.'))+
   note('Only bounded decision fields are held in this browser session. The file is not uploaded, logged or written to HQ. The automatic sync does not include exact hypothesis rationales.'));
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
  return panel('Research throughput','Cumulative completed trials in the current ledger',rangeBar()+timeline([{key:'completed',label:'Completed trials (lifetime)'}])+note(signal)+(r?note(n(r.productivity.distinct_concepts_24h_sample)+' distinct concepts in the rolling 24-hour completed-trial sample.'): '')+(p.length?note('Displayed coverage: '+when(new Date(p[0].at).toISOString())+' – '+when(new Date(p.at(-1).at).toISOString())):'')+(r?note('Latest engine state: '+title(r.health.evidence.research_status)):''));
 }
 function aiPanel(r,full=false){
  if(!r)return panel('Local AI effectiveness','V2.8.5 Qwen activity',empty('Awaiting supervisor telemetry.'));
  const p=r.productivity,a=p.actions_24h,errors=p.error_categories_24h;
  const b=bars([['Model attempts',a.model_attempt,'blue'],['Model reviews',a.model_review],['Accepted reviews',p.accepted_reviews_24h_sample],['Transport errors',a.model_transport_error,'bad'],['Model rejections',a.model_rejected,'warn'],['Deterministic fallback',a.reviewed_adapter,'warn']]);
  const dt=currentDetail()?.report,u=dt?.inference;
  return panel('Qwen effectiveness','Rolling 24-hour event sample; categories may overlap',b+note(p.event_sample_truncated?'Latest 1,000 events; sample truncated.':'Counts are reported event categories, not an attempt success-rate denominator.')+
    (full?'<div class="aqviz-divider"></div>'+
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
  const a=currentDetail()?.report.trials||[],counts=new Map();
  for(const t of a){const key=t.features.map(title).join(' + ')||title(t.data);counts.set(key,(counts.get(key)||0)+1);}
  const rows=[...counts].sort((a,b)=>b[1]-a[1]),top=rows.slice(0,8).map(([k,v])=>[k,v,'blue']);if(rows.length>8)top.push(['Other feature combinations',rows.slice(8).reduce((sum,v)=>sum+v[1],0),'blue']);
  return panel('Research coverage','Feature combinations in the synchronized completed trial sample',bars(top)+(a.length?note(n(a.length)+' completed records · '+n(counts.size)+' reported feature combinations. This is not a structural novelty count.'):note('Awaiting completed trial details.')));
 }
 function failurePanel(){
  const a=currentDetail()?.report.trials||[],m=a.map(t=>t.costs['160']).filter(Boolean);
  if(!m.length)return panel('Development outcomes','Illustrative 160 bps transaction cost',empty('Awaiting trial metrics.'));
  const bins=[['Unknown path / incomplete coverage',m.filter(v=>F(v.unknown_paths)&&v.unknown_paths>0).length,'warn'],['Known paths, no observed trades',m.filter(v=>v.unknown_paths===0&&v.trades===0).length,'warn'],['Known paths, trades, non-positive net',m.filter(v=>v.unknown_paths===0&&v.trades>0&&F(v.net_sum_bps)&&v.net_sum_bps<=0).length,'bad'],['Known paths, trades, positive net',m.filter(v=>v.unknown_paths===0&&v.trades>0&&F(v.net_sum_bps)&&v.net_sum_bps>0).length]];
  const unknown=m.length-bins.reduce((sum,v)=>sum+v[1],0);if(unknown>0)bins.push(['Insufficient metrics',unknown,'warn']);
  return panel('Development outcomes','Completed trials classified by 160 bps illustrative cost scenario',bars(bins,{max:m.length})+note('Disjoint groups among '+n(m.length)+' rows with this cost scenario. Positive simulated net does not imply independent qualification.'));
 }
 function sourcePanel(){
  const snap=s(),r=snap?.report,d=currentDetail();
  const feed=(name,at,received,minutes,unavailable,mode)=>{const age=Date.parse(at),fresh=Number.isFinite(age)&&Date.now()-age<=minutes*60000;return '<div class="aqviz-feed"><div><strong>'+E(name)+'</strong>'+badge(unavailable?'Query unavailable':!Number.isFinite(age)?'Not connected':mode==='manual'?'Manual snapshot':fresh?'Recent':'Stale',unavailable||!fresh?'warn':mode==='manual'?'neutral':'good')+'</div><small>Source: '+E(when(at))+'</small><small>Received: '+E(when(received))+'</small></div>';};
  return panel('HQ data connections','Separate telemetry sources; a missing feed is not proof of a stopped engine',feed('V3 supervisor',r?.generated_at,snap?.received,15,!!snap?.queryError,snap?.mode)+feed('V2.8.5 detailed trials',d?.report.generated_at,d?.received,20,detailError)+note('Last detail/history status check: '+(checked?when(new Date(checked).toISOString()):'Pending')+'. Recent thresholds: 15 min for supervisor; 20 min for trial details.')+'<div class="aqviz-links"><button type="button" class="aq30-link" data-aqviz="refresh">Refresh analytics feeds</button></div>');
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
 function phase(r){
  if(!r)return {name:'Waiting for telemetry',tone:'neutral',description:'No current research report has been synchronized.',step:null};
  const h=r.health,e=h.evidence,k=e.research_status;
  const stale=Date.now()-Date.parse(r.generated_at)>720000;
  if(stale)return {name:'Report is stale',tone:'warn',description:'The last snapshot is more than 12 minutes old. Current activity is unknown.',step:null};
  if(h.research==='governance_wait')return {name:'Paused by governance',tone:'warn',description:'Research is waiting for an approved operating condition.',step:null};
  if(h.research==='research_heartbeat_stale'||h.research==='ledger_unavailable')return {name:'Research telemetry unavailable',tone:'bad',description:'The supervisor cannot reliably confirm current research.',step:null};
  if(k==='awaiting_distinct_method_or_data'||h.research==='method_exhausted')return {name:'Awaiting a new research direction',tone:'warn',description:e.eligible_reviewed_candidates===0?'Reviewed candidates are exhausted. The engine is waiting for a distinct hypothesis or eligible evidence.':'No admissible distinct method or data is reported.',step:null};
  if(k==='reasoning')return {name:'Qwen reviewing evidence',tone:'good',description:e.eligible_reviewed_candidates===0?'Evaluating a novel hypothesis beyond the reviewed library. No accepted proposal is confirmed yet.':'Reviewing eligible candidates and historical evidence for the next experiment.',step:0};
  if(k==='running')return {name:'Backtest in progress',tone:'good',description:'The research worker reports a running trial. Exact active parameters are not included in HQ telemetry.',step:2};
  if(k==='completed')return {name:'Cycle completed · awaiting next run',tone:'good',description:'A backtest finished. The next scheduled research cycle can start independently.',step:3};
  if(k==='waiting_for_data')return {name:'Waiting for eligible data',tone:'warn',description:'Fresh collection does not guarantee a closed, eligible research window.',step:null};
  if(['blocked','deferred','worker_deferred'].includes(k)||['transport_timeout','transport_truncation','transport_other','worker_failures','unexplained_no_progress'].includes(h.research))return {name:'Research delayed',tone:'warn',description:'Reported blocker: '+title(e.research_blocker_category||h.research)+'.',step:null};
  return {name:'Research phase not reported',tone:'neutral',description:'Check the next supervisor observation for a confirmed phase.',step:null};
 }
 const steps=['Qwen review','Novelty & data gates','Backtest','Save evidence'];
 function cycleGraphic(r){
  const x=phase(r);
  return '<ol class="aq-now-steps" aria-label="Research cycle">'+steps.map((label,i)=>'<li class="'+(i===x.step?'is-current':'')+'"><span class="aq-now-stepdot" aria-hidden="true"></span><span>'+E(label)+'</span>'+(i===x.step?'<small>Reported phase</small>':'')+'</li>').join('')+'</ol>';
 }
 function headline(r){
  const x=phase(r),snap=s(),p=r?.productivity,h=r?.health,t=r?.task_scheduler;
  const available=p?.available===true;
  const freshness=h?.collection_health;
  return '<section class="aq-panel aq-live-hero"><div class="aq-live-top"><div><div class="aq-live-eyebrow">Research status</div><h2>'+E(x.name)+'</h2><p>'+E(x.description)+'</p></div><div class="aq-live-stamp">'+badge(!r?'Awaiting data':snap?.mode==='manual'?'Manual snapshot':snap?.queryError?'Sync query failed':Date.now()-Date.parse(r.generated_at)>720000?'Stale snapshot':'Recent snapshot',!r||Date.now()-Date.parse(r.generated_at)>720000||snap?.mode==='manual'||snap?.queryError?'warn':'good')+'<small>'+E(r?when(r.generated_at):'Checking connection')+'</small><button type="button" data-aq30-action="refresh" class="aq-live-refresh">Refresh status</button></div></div>'+cycleGraphic(r)+
   '<div class="aq-live-kpis">'+kpi('Completed trials',available?n(p.counts.completed):'—','Current trial ledger')+kpi('Qwen accepted reviews',available?n(p.accepted_reviews_24h_sample):'—','24-hour sample')+kpi('Reviewed candidates',n(h?.evidence.eligible_reviewed_candidates),'Eligible at observation')+kpi('Fresh market feeds',freshness?n(freshness.fresh_streams)+' / '+n(freshness.expected_streams):'—','At supervisor observation')+kpi('Qualified strategies',available?n(p.qualified_strategies):'—','Independent validation')+'</div>'+
   '<div class="aq-live-bottom"><span>Last completion <strong>'+E(when(p?.last_completed_at))+'</strong></span><span>Next scheduled research <strong>'+E(when(t?.research.next_run))+'</strong></span></div></section>';
 }
 function stateStrip(r){
  const data=(r?.trend||[]).slice(-48);if(!data.length)return empty('Awaiting supervisor observations.');
  const kind=v=>v.research==='active'?'active':v.research==='productive_or_within_interval'?'idle':v.research?'blocked':'missing';
  return '<div class="aq-health-legend"><span><i class="active"></i>Active</span><span><i class="idle"></i>Within interval</span><span><i class="blocked"></i>Other / waiting</span></div><div class="aq-health-strip" aria-label="Research state at last '+data.length+' supervisor observations">'+data.map(v=>'<i class="'+kind(v)+'" role="img" aria-label="'+E(when(new Date(v.at*1000).toISOString())+' · '+title(v.research))+'" title="'+E(when(new Date(v.at*1000).toISOString())+' · '+title(v.research))+'"></i>').join('')+'</div><div class="aq-health-strip-label"><span>'+E(when(new Date(data[0].at*1000).toISOString()))+'</span><span>'+E(when(new Date(data.at(-1).at*1000).toISOString()))+'</span></div>'+note('Discrete supervisor observations, not continuous inference uptime.');
 }
 function qwenNow(r,showLink=true){
  const x=phase(r),e=r?.health.evidence,u=currentDetail()?.report.inference;
  return panel('Qwen research director','Reported current phase and inference usage','<div class="aq-current-model"><div class="aq-model-symbol" aria-hidden="true"><span></span><span></span><span></span><span></span></div><div><strong>Qwen · local research model</strong>'+badge(x.name,x.tone)+'</div></div>'+note(x.description)+
   '<div class="aq-model-usage">'+kpi('Timed responses',n(u?.timed_calls),'Recent event sample')+kpi('Mean response',u?.timed_calls>0&&F(u.elapsed_seconds)?dur(u.elapsed_seconds/u.timed_calls):'—','Reported inference time')+kpi('Prompt tokens',n(u?.prompt_tokens),'Recent responses')+kpi('Generated tokens',n(u?.generated_tokens),'Recent responses')+'</div>'+
   note('Context: '+n(e?.history_refs_in_context)+' historical references · '+n(e?.eligible_reviewed_candidates)+' eligible reviewed candidates.')+(u?note('Usage observed '+when(currentDetail()?.report.generated_at)+(u.sample_truncated?' · sample capped.':'.')):'')+
   (showLink?'<div class="aqviz-links">'+link('ai','View Qwen activity')+'</div>':''));
 }
 function qwenCounts(r){
  if(!r)return panel('AI review outcomes','Rolling 24-hour reported event counts',empty('Awaiting supervisor telemetry.'));
  const p=r.productivity,a=p.actions_24h;
  return panel('AI review outcomes','Rolling 24-hour event sample',bars([['Model attempts',a.model_attempt,'blue'],['Accepted reviews',p.accepted_reviews_24h_sample],['Rejected proposals',a.model_rejected,'warn'],['Transport errors',a.model_transport_error,'bad'],['Reviewed fallback',a.reviewed_adapter,'warn']])+note('Events may overlap. Accepted decisions do not necessarily correspond to completed backtests.'+(p.event_sample_truncated?' Event sample is capped.':'')));
 }
 function recentWork(limit=5){
  const d=currentDetail()?.report,a=d?.trials||[];
  if(!a.length)return panel('Latest completed research','Reported trial records',detailCaption()+empty('Awaiting completed trial details.'));
  const rows=a.slice(0,limit).map(t=>{const c=t.costs['160'],known=c?.unknown_paths===0,net=c?.net_sum_bps,good=known&&c?.trades>0&&F(net)&&net>0;
   const state=!c?'No cost result':!F(c.unknown_paths)?'Coverage unknown':!known?'Unknown paths':c.trades===0?'No trades':F(net)?good?'Positive net':'Non-positive net':'No net metric';
   return '<div class="aq-work-row"><div class="aq-work-icon '+(t.side===1?'long':'short')+'" aria-hidden="true">'+(t.side===1?'L':'S')+'</div><div class="aq-work-main"><strong>'+E(t.features.map(title).join(' + ')||title(t.data))+'</strong><small>'+E((t.side===1?'Long':'Short')+' · '+t.horizon+' min · '+title(t.data)+' · '+n(t.observations)+' observations')+'</small><small>'+E(when(t.finished))+'</small></div><div class="aq-work-result">'+badge(state,good?'good':state==='Non-positive net'?'warn':'neutral')+'<strong>'+E(F(net)?n(net,1)+' bps':'—')+'</strong></div></div>';}).join('');
  return panel('Latest completed research','Actual trial records · illustrative 160 bps costs',detailCaption()+'<div class="aq-work-list">'+rows+'</div>'+note('The current sync provides trial features and outcomes, not Qwen’s exact hypothesis text, rationale or per-trial selection source. No attribution is assumed.')+'<div class="aqviz-links">'+link('strategy-insights','Open trial explorer')+'</div>');
 }
 function recoveryGraphic(r,showLink=true){
  if(!r)return panel('Supervisor recovery','Reported incident history',empty('Awaiting supervisor telemetry.'));
  const t=r.engineering_totals,open=Object.keys(r.open_incidents).length,opened=t.incident_open,cleared=t.incident_cleared;
  const share=F(opened)&&opened>0&&F(cleared)?Math.min(100,cleared/opened*100):null;
  const ring=share===null?'': '<div class="aq-recovery-ring" style="--share:'+share.toFixed(2)+'%" role="img" aria-label="'+E(n(cleared)+' clear events of '+n(opened)+' open events')+'"><div><strong>'+E(n(cleared)+' / '+n(opened))+'</strong><small>Cleared / opened</small></div></div>';
  return panel('Supervisor recovery','Incident events, not strategy qualification','<div class="aq-recovery-split">'+(ring||empty('No measured incident ratio.'))+'<div class="aq-recovery-info">'+kpi('Open incident types',n(open),'At this observation')+kpi('Verified profile repairs',n(t.repair_verified),'Reported repair verification')+'</div></div>'+note('Incident clearance does not establish that a software repair was independently verified.')+
   (open?'<div class="aq-open-alert">'+E(Object.keys(r.open_incidents).map(title).join(' · '))+'</div>':'<div class="aq-clear-alert">No open supervisor incident reported</div>')+(showLink?'<div class="aqviz-links">'+link('supervisor','Supervisor details')+'</div>':''));
 }
 function eventTimeline(r){
  const a=(r?.recent_engineering_events||[]).slice().reverse();if(!a.length)return panel('Recovery history','Latest reported engineering events',empty('No engineering events reported.'));
  const names={incident_open:'Incident opened',incident_cleared:'Incident cleared',diagnostic_attempt:'Diagnostic attempted',diagnostic_result:'Diagnostic result',repair_verified:'Repair verified',repair_deployed:'Repair deployed',repair_rolled_back:'Repair rolled back'};
  return panel('Recovery history','Latest reported engineering events','<ol class="aq-event-timeline">'+a.map(v=>'<li class="'+(v.action==='incident_cleared'||v.action==='repair_verified'?'resolved':v.action==='incident_open'||v.action==='repair_rolled_back'?'warning':'')+'"><i></i><div><strong>'+E(names[v.action]||title(v.action))+'</strong><span>'+E([v.incident&&title(v.incident),v.profile&&title(v.profile),v.state&&title(v.state)].filter(Boolean).join(' · ')||'Supervisor event')+'</span></div><time>'+E(when(new Date(v.at*1000).toISOString()))+'</time></li>').join('')+'</ol>');
 }
 function candidateTrend(r){
  const e=r?.health.evidence;
  return panel('Reviewed candidate availability','Reported eligible inventory, not queued work',rangeBar()+timeline([{key:'candidates',label:'Eligible reviewed candidates'}])+note(e?.eligible_reviewed_candidates===0?'The reviewed library is exhausted at the latest observation. New hypotheses or eligible evidence are required.':'Candidate counts change with eligibility and research progress.'));
 }
 function research(){if(v55()){const v=v55();return summary55(v)+queues55(v)+pace55(v)+log55(v);}const r=rep();if(v5())return home5()+batches5(v5());return headline(r)+grid(pace(),batchCard())+timePanel()+grid(candidateTrend(r),panel('Research operating history','Latest supervisor observations',stateStrip(r)))+recentWork(8)+grid(familyPanel(),failurePanel());}
 const v4data=()=>currentDetail()?.report?.v4;
 function batchCard(full=false){
  const z=v4data(),d=currentDetail()?.report;
  const heading=full?'Latest batch':'V4.0 laboratory';
  if(!z)return panel(heading,'Waiting for V4.0 detail sync',note('Primary research is shown separately. Install the V4 HQ sync after the first V4 research run to see batch and screen results.')+(full?'':link('lab','Open research lab')));
  const stale=!z.at||Date.now()-Date.parse(z.at)>25*60000;
  const info=badge(!z.at?'Awaiting first batch':stale?'Last known batch':'Recent batch',stale?'warn':'good')+' '+badge(z.state||'Screen status unavailable',z.state==='completed'?'good':'neutral');
  return panel(heading,'Batch ended '+when(z.at)+' · Detail report '+when(d.generated_at),info+
  '<div class="aq4-measures">'+[['Primary trials',n(z.done)],['Independent screens',n(z.screens)],['Elapsed',dur(z.elapsed)],['Qwen attempted',z.attempted==null?'—':z.attempted?'Yes':'No']].map(([l,v])=>'<div><small>'+E(l)+'</small><strong>'+E(v)+'</strong></div>').join('')+'</div>'+
  (F(z.remaining)?note(n(z.remaining)+' screens remaining in this window.'): '')+
  (full?note('Screens are exploratory and counted separately from completed trials.'):link('lab','Explore all six families')));
 }
 function pace(){
  const d=currentDetail()?.report;
  const end=Date.parse(d?.generated_at),hour=3600000,ts=(d?.trials||[]).map(t=>Date.parse(t.finished));
  const bins=Array.from({length:12},(_,i)=>{const a=end-(12-i)*hour;return {at:a,v:ts.filter(t=>t>a&&t<=a+hour).length}});
  const max=Math.max(1,...bins.map(x=>x.v));
  const clock=t=>new Date(t).toLocaleTimeString([],{hour:'numeric',minute:'2-digit'});
  const p=rep()?.productivity,num=p?.available?p.completed_24h:null;
  return panel('Research pace','Primary completions per hour · 12 hours ending at the detail report',
  !d?empty('Waiting for trial details.'):
  '<div class="aq4-hours">'+bins.map(x=>{const missing=d.ledger_completed>ts.length&&(!ts.length||Math.min(...ts)>x.at);return '<div title="'+E(clock(x.at)+' – '+clock(x.at+hour))+'"><b>'+E(missing?'—':x.v)+'</b><i style="height:'+(missing?0:100*x.v/max)+'%"></i></div>'}).join('')+'</div><div class="aq4-axis"><span>'+E(clock(end-12*hour))+'</span><span>'+E(clock(end))+'</span></div>'+
  note('— means incomplete coverage. Based on the latest '+n(ts.length)+' trial records.')+
  (F(num)?'<div class="aq4-target"><strong>'+n(num)+' / 450</strong> primary trials in 24h<progress max="450" value="'+Math.min(450,num)+'"></progress></div>'+note('Experimental 10× target against 45/day. Volume alone does not establish quality.'):''));
 }
 function attribution(){
  const d=currentDetail()?.report;
  if(!d)return panel('Who selected the trial?','Completed trial sample',empty('Waiting for detail sync.'));
  const rows=d.trials,selected=rows.filter(t=>t.source==='model_selected').length,auto=rows.filter(t=>t.source==='reviewed_fallback').length;
  return panel('Who selected the trial?','Last '+n(rows.length)+' completed trials',bars([['Qwen selected',selected],['Automated fallback',auto,'blue'],['Source unavailable',rows.length-selected-auto,'warn']])+note('Older sync reports omit attribution. Exact rationale stays on the workstation.'));
 }
 function lab(){if(v55()){const v=v55();return outcomes55(v)+leaders55(v)+paper55(v)+(v5()?"<details><summary>Earlier V5.0 and V4 research</summary>"+home5()+batches5(v5())+batchCard(true)+"</details>":"");}
  const z=v4data(),names={breakout:'Breakout',failed_break:'Failed breakout',mean_reclaim:'Mean reclaim',trend_pullback:'Trend pullback',wick_rejection:'Wick rejection',acceleration:'Acceleration'};
  const rows=Object.entries(names).map(([key,name])=>[name,z?.families?.find(f=>f.name===key)]);
  const cap=Math.max(1,...rows.map(([,f])=>f?.count||0));
  return batchCard(true)+panel('Signal families','All recorded screens · illustrative 160 bps costs',
  (z?.families?note('Green shows positive net results with no unknown paths. Blue shows other screens. Bar lengths share one scale.'):empty('No screen ledger synchronized. Family counts will appear after the first lab upload.'))+
  '<div class="aq4-families">'+rows.map(([name,f])=>'<article><strong>'+E(name)+'</strong><div class="aq4-track"><i style="width:'+100*(f?.positive||0)/cap+'%"></i><i style="width:'+100*((f?.count||0)-(f?.positive||0))/cap+'%"></i></div><span>'+E(f?n(f.positive)+' positive / '+n(f.count)+' screened':z?.families?'No screens recorded':'Awaiting data')+'</span><small>'+E(f?'Latest '+when(f.last):'')+'</small></article>').join('')+'</div>')+grid(pace(),attribution());
 }
 function recovery4(){
  const z=v4data();return panel('Method recovery','Latest synchronized recovery record',badge(z?.recovery==='verified'?'Recovery verified':z?.recovery==='awaiting_new_trial'?'Waiting for a new trial':'No recovery record',z?.recovery==='verified'?'good':'neutral')+note('A new primary trial with evidence is required. Model activity and separate screens do not clear an exhaustion incident.'));
 }

 function insights(){if(v55()){const v=v55();return leaders55(v)+paper55(v)+outcomes55(v);}const r=rep();if(v5())return ranks5(v5())+home5();return grid(qualityPanel(r),efficiencyPanel(r))+detailResults()+grid(familyPanel(),failurePanel());}
 function ai(){if(v55()){const v=v55();return advice55(v,true)+log55(v);}const r=rep();if(v5())return q5(v5())+panel('Advice history','V5 · last eight requests',table(['Time','Result','Family'],v5().advice.map(([t,s,f])=>[when(t),title(s),f?title(f):'—'])))+batches5(v5());return grid(qwenNow(r,false),attribution())+grid(qwenCounts(r),panel('AI activity over time','Rolling 24-hour reported counts',rangeBar()+timeline([{key:'attempts',label:'Attempts'},{key:'accepted',label:'Accepted reviews'},{key:'transport_errors',label:'Transport errors'}])+note(historyError?'History query unavailable.':'Longer range observations are sampled.')))+recentWork(8)+tracePanel()+panel('Classified AI and research errors','Reported rolling 24-hour error categories',r?bars(Object.entries(r.productivity.error_categories_24h||{}).filter(([,v])=>F(v)&&v>0).map(([k,v])=>[title(k),v,'warn'])):empty('Awaiting telemetry.'));}
 function memory(){const r=rep();const d=currentDetail()?.report;return memoryPanel(r)+panel('Evidence references over time','Reported historical references in research context',rangeBar()+timeline([{key:'history_refs',label:'Context references'}]))+(d?panel('Trial evidence links','Sanitized archive/reference identifiers from the recent detail sample',table(['Trial','Features','Historical / other references'],d.trials.map(t=>[t.id.slice(0,10),t.features.map(title).join(' + ')||t.data,t.refs.join(', ')||'—']))):panel('Trial evidence links','Individual trial references',detailCaption()))+familyPanel();}
 function engineering(){if(v55()){const v=v55();return summary55(v)+queues55(v)+paper55(v);}const r=rep();return (v5()?home5()+note('The following supervisor records cover earlier engines.'):'')+recovery4()+grid(recoveryGraphic(r,false),panel('Supervisor operating history','Research heartbeat and state',stateStrip(r)))+panel('Incident and repair trend','Open incidents and cumulative verified profile repairs',rangeBar()+timeline([{key:'open_incidents',label:'Open incidents'},{key:'repair_deployed',label:'Deployed repairs'},{key:'repair_verified',label:'Verified profile repairs'}]))+grid(eventTimeline(r),engineeringPanel(r));}
 function data(){const r=rep();return sourcePanel()+grid(dataPanel(r),efficiencyPanel(r))+panel('Workstation resources','CPU, RAM and disk telemetry','<div class="aqviz-links">'+link('compute','Open compute monitor')+'</div>')+panel('Live freshness trend','Streams fresh at each supervisor observation',rangeBar()+timeline([{key:'fresh_streams',label:'Fresh streams'}],{max:7,desc:'Seven monitored streams; missing periods are not estimated.'}));}
 const v55=()=>currentDetail()?.report?.v55;
 const sum55=a=>a.reduce((x,y)=>x+y,0);
 function summary55(v){
  const h=v.history,r=h[0],delayed=Date.now()-Date.parse(v.updated)>16*60000;
  const stuck=r&&Date.now()-Date.parse(r[0])>20*60000,limit=v.state==='refill_limited';
  const problem=v.state==='error'||v.state==='deferred';
  const state=delayed?'Sync delayed':problem?title(v.state):stuck?'No recent cycle':limit?'Partial refill':v.state==='screened'?'Cycle saved':title(v.state);
  const header=badge(state,delayed||stuck||problem||limit?'warn':'good')+' '+badge('SOL · Paper research');
  const msg=delayed?'Check the HQ detail sync and local V5.5 report.':problem?(v.reason?title(v.reason):'Run Status_V55.ps1 for the local error.'):stuck?'Check the scheduled worker. Its last saved cycle is over 20 minutes old.':limit?'The latest cycle had fewer than 2,500 usable rules. Refill resumes automatically.':'';
  if(!r)return panel('V5.5 Continuous','Workstation update '+when(v.updated),header+note(msg||'Waiting for the first completed cycle.'));
  const recent=h.filter(x=>Date.now()-Date.parse(x[0])<=3600000);
  return panel('V5.5 Continuous','Cycle '+n(r[1])+' saved '+when(r[0])+' · HQ received '+when(currentDetail()?.received),header+(msg?note(msg):'')+
    kpis(kpi('Assessed',n(r[3]),n(r[2])+' in last cycle'),kpi('Ready',n(sum55(v.ready)),v.ready.filter(x=>x>0).length+' of 6 queues populated'),kpi('Last hour',delayed?'—':n(sum55(recent.map(x=>x[2]))),delayed?'Awaiting sync':'Through latest sync'),kpi('Candidates',n(v.counts[6]),'Development only'))+
    note('Last cycle · Long and short · '+r[6]+' min · '+n(r[4])+' worker slots · '+n(r[5],1)+' s · '+n(v.mib,1)+' MiB ledger'));
 }
 function queues55(v){
  const h=v.history,r=h[0];
  return grid(panel('Proposal reserve','Ready after screening · target 1,250 per queue',bars(v.ready.map((count,i)=>[(i%2?'Short':'Long')+' · '+[15,30,60][i>>1]+' min',count,i%2?'blue':'good']),{max:Math.max(1250,...v.ready)})+note('The worker rotates through three holding periods. Both directions refill before screening.')),
   panel('Latest refill',r?'Cycle '+r[1]+' · '+r[6]+' minute rules':'No completed cycle',r?bars([['Drawn',r[8],'blue'],['Too few trades',r[9],'warn'],['Repeated entries',r[10],'warn'],['Added to queue',r[11]],['Assessed',r[2],'blue']])+note('Assessments draw on the reserve as well as newly added rules.')+link('research','Inspect cycles'):empty('Waiting for V5.5.')));
 }
 function pace55(v){
  const h=v.history.slice(0,24).reverse(),max=Math.max(2500,...h.flatMap(r=>[r[2],r[11]]));
  return panel('Research throughput','Last '+h.length+' completed cycles · oldest first',h.length?'<div style="display:flex;gap:4px;height:104px;align-items:end;border-bottom:1px solid var(--aq-border)">'+h.map(r=>'<span style="display:flex;flex:1;height:100%;align-items:end;gap:1px;max-width:44px" title="'+E(when(r[0])+' · '+n(r[2])+' assessed · '+n(r[11])+' added')+'"><i style="width:55%;background:var(--aq-mint);height:'+100*r[2]/max+'%"></i><i style="width:40%;background:var(--aq-blue);height:'+Math.min(100,100*r[11]/max)+'%"></i></span>').join('')+'</div>'+note('Green · assessed   /   Blue · added   ·   Scale 0–'+n(max)+' per cycle'):empty('No completed cycles.'));
 }
 function advice55(v,full=false){
  const a=v.advice[0],focus=v.history[0]?.[7];
  return panel('Qwen · V5.5','Local research adviser',badge(v.disabled?'Disabled':a?title(a[1]):'No recorded advice',!v.disabled&&a?.[1]==='accepted'?'good':'neutral')+
    note('Latest suggestion · '+(a?.[2]?title(a[2]):'None')+' · '+when(a?.[0]))+
    note('Last cycle focus · '+(focus?title(focus):'Independent generation')+'. The worker can screen without Qwen.')+
    (full?table(['Requested','Result','Family'],v.advice.map(a=>[when(a[0]),title(a[1]),a[2]?title(a[2]):'—'])):link('ai','Inspect advice')));
 }
 function outcomes55(v){
  const labels=['Nonpositive at 25 and 160 bps','Cost or target sensitive','Below two trades per day','Payoff below 2','Profit factor below 1.3','Unstable or incomplete','Development candidate'];
  return grid(panel('Screening outcomes','All cycles · first failed check',bars(v.counts.map((c,i)=>[labels[i],c,i===6?'good':'warn']).filter(x=>x[1]))+link('strategy-insights','Review leaders')),
   panel('Research methods','Assessed rules by method',bars(v.methods.map((c,i)=>[['Alternative triggers','Signal agreement','Sequential setup','Historical context'][i],c,'blue']))+note('Volume measures activity. No strategy is approved for live trading.')));
 }
 function paper55(v){
  return panel('Forward observations','Frozen six-hour blocks · 160 bps scenario', (v.forward_error?badge('Forward check blocked','warn'):'')+
   table(['Type','Frozen','Processed','Skipped','Trades','Sum bps'],v.paper.map(([f,p,s,t,b],i)=>[i?'Candidate':'Control',n(f),n(p),n(s),n(t),t?n(b,1):'—']))+
   note('Controls can be losing rules. Blocks may overlap across rules. Summed basis points are not portfolio returns.'));
 }
 function log55(v){return panel('Cycle history','Up to 288 saved cycles · most recent first',table(['Cycle','Saved','Minutes','Workers','Seconds','Drawn','Sparse','Duplicate','Added','Assessed','Focus'],v.history.map(r=>[n(r[1]),when(r[0]),r[6],n(r[4]),n(r[5],1),...r.slice(8).map(x=>n(x)),n(r[2]),r[7]?title(r[7]):'—'])));}
 function leaders55(v){return panel('V5.5 research leaders','Top retained examples by weakest third · Q1 2026 · 160 bps scenario',table(['Direction','Trades','Mean bps','Realized R/R','Profit factor','Win rate','Trades/day','Screen'],v.top.map(([l,t,m,r,p,w,a,s])=>[lane5(l),n(t),n(m,2),n(r,2),n(p,2),pct(w),n(a,2),title(s)]))+note('These historical results can be negative. They are selected from reused development data.'));}
 const v5=()=>currentDetail()?.report?.v5;
 const lane5=l=>l?(l.startsWith('-')?'Short':'Long')+' · '+l.split('/')[1]+' min':'—';
 function q5(v){
  const q=v.advice[0],f=v.history.at(-1)?.[3];
  return panel('Qwen · V5','Local adviser · up to one request per hour',
   (q?badge(title(q[1]),q[1]==='accepted'?'good':'neutral')+note(when(q[0])+(q[2]?' · Suggested '+title(q[2]):'')):empty('No advice recorded yet.'))+
   note(f?'Last batch prioritized '+title(f)+' for part of its search.':'Last batch had no recorded family preference.')+
   note('Qwen suggests a family. The numerical engine builds and evaluates the rules independently.')+link('ai','View advice history'));
 }
 function ranks5(v){
  return panel('Exploratory results','Highest mean return at 160 bps round-trip cost · SOL · Q1 2026',
   table(['Direction','Trades','Mean bps','Win rate','Realized R/R','Profit factor','Trades/day'],v.top.map(([l,t,m,r,p,w,a])=>[lane5(l),n(t),n(m,2),pct(w),n(r,2),n(p,2),n(a,2)]))+
   note('Ranked on reused development data. Even the highest result may be negative. Independent validation is still required.'));
 }
 function home5(){
  const v=v5();
  if(!v)return panel('V5 Discovery','SOL · Paper research',empty(detailError?'HQ could not read the latest detail report.':'Waiting for the V5 workstation sync. Run Install_HQ50.ps1 on the research PC.')+note('Earlier research is available in the research lab.'));
  const h=v.history,b=h.length,last=h.at(-1),r=v.reasons,all=Object.values(r).reduce((a,c)=>a+c,0),a=all-r.sparse;
  const stale=Date.now()-Date.parse(v.updated)>12*60000,held=['error','deferred'].includes(v.state),closed=b===120;
  const delayed=!closed&&last&&Date.now()-Date.parse(last[0])>18*60000;
  const status=stale?'Last known · delayed update':held?title(v.state):delayed?'No recent batch':closed?'Historical search complete':({screened:'Batch saved',screening:'Screening',checking:'Checking data',advisory_after_commit:'Batch saved · checking Qwen'})[v.state]||'Awaiting status';
  const estimate=last&&!closed&&!stale&&!held&&!delayed?when(new Date(Date.parse(last[0])+(120-b)*300000).toISOString()):null;
  const head=panel('V5 Discovery · SOL','Paper research · Workstation update '+when(v.updated),
    badge(status,stale||held||delayed?'warn':'good')+' '+badge('Last batch · '+lane5(last?.[1]))+
    note(stale?'Check the local V5 status and HQ detail sync before assuming research stopped.':held?'Workstation reported '+(v.reason?title(v.reason):'a pause or error. Run Status_V50.ps1 for details.'):closed?'Future paper observations use closed six-hour blocks. Historical screening has ended.':delayed?'The heartbeat is newer than the last saved batch. Check the local status.':estimate?'Estimated search finish '+estimate+' at one batch every five minutes.':'Waiting for the first saved batch.')+
    bars([['Development batches · '+pct(b/120)+' of 120',b]],{max:120})+
    kpis(kpi('Proposals',n(b*500),n(b*500-all)+' duplicates'),kpi('Assessed',n(a),'At least 30 trades'),kpi('Candidates',n(r.development_candidate),'Development only'),kpi('Paper observations',n(v.blocks),n(v.skips)+' skipped rule blocks'))+
    note('Last saved '+when(last?.[0])+' · '+(v.shadow?title(v.shadow):'Forward status unavailable')));
  const recent=h.slice(-24),peak=Math.max(1,...recent.map(x=>x[2]));
  const trend=panel('Screening pace','New assessments per batch · latest '+recent.length,
   recent.length?'<div style="display:flex;gap:4px;height:110px;align-items:end;border-bottom:1px solid #87999766">'+recent.map(([t,l,c])=>'<div role="img" aria-label="'+E(when(t)+' '+lane5(l)+' '+n(c))+'" title="'+E(when(t)+' · '+lane5(l)+' · '+n(c))+'" style="width:4%;max-width:28px;height:'+Math.max(1,c/peak*100)+'%;background:'+(l.startsWith('-')?'#658bdd':'#279882')+';border-radius:4px 4px 0 0"></div>').join('')+'</div>'+note('Green · Long   /   Blue · Short    ·    Peak '+n(peak)+'    ·    Latest '+n(last[2]))+link('research','See batch history'):empty('No saved batches yet.'));
  const labels={sparse:'Fewer than 30 trades',negative_at_low_cost:'Nonpositive at 25 and 160 bps',cost_or_target_sensitive:'Cost or target sensitive',too_infrequent:'Below two trades per day',payoff:'Reward / risk below 2',profit_factor:'Profit factor below 1.3',unstable_or_incomplete:'Unstable or incomplete'};
  return head+grid(trend,q5(v))+grid(panel('Screening funnel','One count per unique rule',bars([['Unique rules',all],['Assessed',a,'blue'],['Development candidates',r.development_candidate]],{max:Math.max(1,all)})+note('V5 cannot qualify a strategy for live trading.')+link('strategy-insights','Explore results')),
    panel('Why rules dropped out','First failed check per rule',bars(Object.entries(labels).filter(([k])=>r[k]).sort(([k],[j])=>r[j]-r[k]).map(([k,label])=>[label,r[k],'warn']))));
 }
 function batches5(v){
  return panel('V5 batch history','Newest first · local time',table(['Saved','Direction','Assessed','Qwen focus'],v.history.slice().reverse().map(([t,l,c,f])=>[when(t),lane5(l),n(c),f?title(f):'—'])));
 }
 function overview(resources=''){if(v55()){const v=v55();return '<div class="aqviz-overview">'+summary55(v)+resources+queues55(v)+grid(pace55(v),advice55(v))+outcomes55(v)+paper55(v)+'</div>';}const r=rep();return '<div class="aqviz-overview">'+resources+note('V5.5 feed pending. Install HQ55 sync on the workstation. Earlier V5.0 results follow.')+home5()+(v5()?grid(dataPanel(r),efficiencyPanel(r))+'</div>':headline(r)+grid(batchCard(),pace())+grid(timePanel(),qwenNow(r))+grid(qwenCounts(r),candidateTrend(r))+grid(recoveryGraphic(r),panel('Research operating history','Most recent supervisor snapshots',stateStrip(r)))+recentWork(4)+grid(qualityPanel(r),dataPanel(r))+'</div>');}

 return {start,stop,load,click,change,overview,lab,insights,ai,memory,engineering,data,research};
})();
