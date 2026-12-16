// Food testing workspace: one experiment and one sample evaluation at a time.
// Uses existing authenticated report records and preserves legacy scoring/revisions.
(() => {
  const originalDivision = v8DivisionPage, originalProduct = v7ProductWorkspace, originalOpen = v7OpenProduct,
        originalWorkspace = labWorkspace, originalPrimary = v7LabPrimary, originalReview = v7Review,
        originalTester = labTesterEditor;
  const criteria = [
    ['crunch','Crunch','Soft','Very crunchy'],
    ['brittleness','Brittleness','Flexible','Snaps easily'],
    ['chewiness','Chewiness','None','Very chewy'],
    ['stickiness','Stickiness','None','Very sticky'],
    ['beefFlavor','Beef flavor','Weak','Strong'],
    ['overallEnjoyment','Overall enjoyment','Poor','Excellent']
  ];
  let hubProject='', selectedSample='', compareLeft='', compareRight='';
  const button=(label,action,key='',primary=false)=>v8Button(label,action,key,primary);
  const batchesFor=p=>v8Latest(productRecords('batch').filter(b=>b.projectId===p.id));
  const isFood=p=>p?.category==='Food';
  const byBatch=id=>productRecords('batch').find(b=>b.id===id);
  // Older founder evaluations were stored directly on the batch, not as tasting reports.
  // Adapt them for display only: never move, duplicate or modify the saved records.
  const embeddedSamples=b=>Object.entries(b).flatMap(([key,value])=>{
    if(!/^evaluation(?:\d+(?:[._]\d+)?h)?$/i.test(key)||!value||typeof value!=='object'||Array.isArray(value))return [];
    const hours=value.hours??value.sampleHours??(key.match(/(\d+(?:[._]\d+)?)h$/i)?.[1]?.replace('_','.' )??null);
    const r={id:'embedded:'+b.id+':'+key,batchId:b.id,projectId:b.projectId,
      title:value.title||'Sample evaluation',sampleHours:hours,sampleScores:value.sampleScores||value.sensory||value,
      body:value.notes??value.body??value.observations??'',created:value.created||value.recordedAt||'',embeddedKey:key};
    return scores(r)?[r]:[];
  });
  const sampleTimestamp=(r,b)=>Date.parse(r.created||b.created)||0;
  const sampleDate=r=>r.created&&Number.isFinite(Date.parse(r.created))?stamp(r.created):'Saved in experiment';
  const samples=b=>[...labTasters(b),...embeddedSamples(b)].sort((a,c)=>sampleTimestamp(c,b)-sampleTimestamp(a,b));
  const scores=r=>{
    const s=r?.sampleScores || r?.sensory;
    if(!s) return null;
    return criteria.every(([k])=>labNum(s[k])!==null && Number(s[k])>=1 && Number(s[k])<=10) ? s : null;
  };
  const label=r=>r.sampleHours!==undefined && r.sampleHours!==null && r.sampleHours!=='' && labNum(r.sampleHours)!==null
    ? Number(r.sampleHours)+'-hour sample' : r.title||'Sample evaluation';
  const number=(n,s='')=>labNum(n)===null?'Not recorded':esc(n)+s;
  const context=b=>[b.recipeName||b.recipeSnapshot?.title||'Recipe not linked',
    uxDuration(b,'marinateStart','marinateEnd',b.marinateHours),
    b.dryTemp?b.dryTemp+'°F actual':b.plannedDryTemp?b.plannedDryTemp+'°F target':''].filter(Boolean).map(esc).join(' · ');
  const detail=(title,content)=>'<details class="fd-details"><summary>'+esc(title)+'</summary><div>'+content+'</div></details>';
  const metadata=b=>'<div class="fd-metrics">'+[
    ['Raw weight',number(b.rawGrams,' g')],['Marination',uxDuration(b,'marinateStart','marinateEnd',b.marinateHours)],
    ['Drying',uxDuration(b,'dryStart','dryEnd',b.dryHours)],['Temperature',b.dryTemp?number(b.dryTemp,'°F actual'):number(b.plannedDryTemp,'°F target')],
    ['Finished weight',number(b.finishedGrams,' g')],['Yield',labFmt(labYield(b),'%')]
  ].map(([k,v])=>'<div><small>'+esc(k)+'</small><strong>'+v+'</strong></div>').join('')+'</div>';
  function top(p,tab='Testing'){
    const products=v7FoodProjects();
    return '<header class="fd-header"><div><h1>Food development</h1><p class="muted">'+esc(p.title)+'</p></div>'+button('+ New experiment','v7-experiment-product',p.id,true)+'</header>'+
      (products.length>1?'<div class="field"><label for="fd-product">Product</label><select id="fd-product">'+products.map(x=>'<option value="'+esc(x.id)+'" '+(x.id===p.id?'selected':'')+'>'+esc(x.title)+'</option>').join('')+'</select></div>':'')+
      '<nav class="fd-tabs" aria-label="Food sections">'+
      ['Testing','Results','Recipes','Suppliers'].map(t=>btn(t,'fd-tab','type="button" data-id="'+esc(p.id)+'" data-tab="'+t+'" aria-pressed="'+(t===tab)+'"')).join('')+
      '<details class="fd-more"><summary>More</summary><div>'+['Overview','Tasks','Files','Decisions','Partners'].map(t=>button(t==='Files'?'Samples & files':t==='Partners'?'Linked partners':t,'fd-more',p.id,false).replace('data-action="fd-more"','data-action="fd-more" data-tab="'+t+'"')).join('')+button('Packaging partners','v8-companies','Packaging')+button('Market research','go-Intelligence')+button('+ Add food product','v8-add-product','Food')+'</div></details></nav>';
  }
  function row(b){
    const ss=samples(b), latest=ss[0], s=scores(latest);
    const complete=b.stage==='Reviewed', action=complete?'View results':v7LabPrimary(b)[0];
    return '<article class="fd-test-row"><div><div class="fd-stage">'+esc(uxStage(b))+'</div><h3>'+esc(b.title)+'</h3><p class="small muted">'+context(b)+'</p><p class="small muted">'+ss.length+' evaluation'+(ss.length===1?'':'s')+(s?' · Latest enjoyment '+Number(s.overallEnjoyment)+'/10':'')+'</p></div>'+button(action,'fd-open',b.id,!complete)+'</article>';
  }
  function listing(p){
    const bs=batchesFor(p), active=bs.filter(b=>b.stage!=='Reviewed'), done=bs.filter(b=>b.stage==='Reviewed');
    return '<div class="fd-list"><section class="panel fd-panel"><div class="fd-section-head"><h2>Current tests</h2>'+button('Compare','fd-compare',p.id)+'</div>'+
    (active.length?active.map(row).join(''):'<p class="muted">No active experiments.</p>'+button('+ New experiment','v7-experiment-product',p.id,true))+'</section>'+
    '<section class="panel fd-panel"><h2>Past tests <small>'+done.length+'</small></h2>'+(done.length?done.map(row).join(''):'<p class="muted">Completed experiments will appear here.</p>')+'</section></div>';
  }
  function scorecard(r,b){
    const s=scores(r), old=labScore(r), rows=s?criteria.map(([k,name])=>[name,Number(s[k])]):old!==null?labCriteria.map(([k,name])=>[name,Number(r.sensory[k])]):[];
    return '<article class="fd-scorecard"><div class="fd-section-head"><div><h3>'+esc(label(r))+'</h3><p class="small muted">'+esc(sampleDate(r))+(s?'':old!==null?' · Legacy weighted evaluation':' · Earlier evaluation')+'</p></div>'+(r.embeddedKey?'':button('Edit','fd-edit-sample',r.id))+'</div>'+
      (rows.length?rows.map(([name,n])=>'<div class="fd-score"><div><span>'+esc(name)+'</span><strong>'+n+'/10</strong></div><div class="fd-track"><span style="width:'+n*10+'%"></span></div></div>').join(''):'<p class="small muted">'+(labNum(r.taste)!==null?'Taste '+esc(r.taste)+'/5 · ':'')+(labNum(r.crunch)!==null?'Crunch '+esc(r.crunch)+'/5':'No numeric ratings recorded')+'</p>')+
      (old!==null&&!s?'<p class="small muted">Original weighted score: '+labFmt(old,'/100')+'</p>':'')+
      '<div class="fd-observations"><h4>Observations</h4><p>'+esc(r.body||'No observations recorded.')+'</p></div></article>';
  }
  function experiment(b){
    const p=projectsList().find(p=>p.id===b.projectId), ss=samples(b), r=ss.find(x=>x.id===selectedSample)||ss[0];
    const primary=v7LabPrimary(b), target=v7CountdownTarget(b), revs=db.reports.filter(r=>['batchRevision','tastingRevision'].includes(r.workspaceType)&&r.batchId===b.id&&r.projectId===b.projectId);
    const stage=uxStage(b);
    return '<section class="panel fd-panel fd-experiment"><div class="fd-section-head"><div>'+button('‹ All tests','ux-all-experiments')+'<h2>'+esc(b.title)+'</h2><p class="small muted">'+context(b)+'</p></div>'+button('Compare','fd-compare',p.id)+'</div>'+
      '<div class="fd-next"><div><span class="fd-stage">'+esc(stage)+'</span>'+(target?'<strong class="fd-timer" data-v7-countdown="'+esc(target)+'">'+esc(v7CountdownText(target))+'</strong><p class="small muted">Planned target · '+esc(bizStamp(target))+'</p>':'<strong>'+esc(primary[0])+'</strong>')+'</div>'+button(primary[0],primary[1],b.id,true)+'</div>'+
      uxTimeWarning(b)+metadata(b)+(!b.marinateStart&&!b.marinateEnd&&!b.dryStart&&!b.dryEnd&&!['Reviewed','Tasting'].includes(b.stage)?'<div>'+button('Skip marination · start drying','lab-start-drying',b.id)+'</div>':'')+
      '<section class="fd-results"><div class="fd-section-head"><h3>Sample evaluations</h3>'+button('+ Record evaluation','fd-add-sample',b.id,true)+'</div>'+
      (ss.length?(ss.length>1?'<div class="field"><label for="fd-sample">View sample</label><select id="fd-sample">'+ss.map(x=>'<option value="'+esc(x.id)+'" '+(x.id===r.id?'selected':'')+'>'+esc(label(x)+' · '+sampleDate(x))+'</option>').join('')+'</select></div>':'')+scorecard(r,b):'<p class="muted">No evaluations recorded. Add a sample whenever you evaluate one, including during a drying test.</p>')+
      (b.body?'<div class="fd-observations"><h4>'+esc(b.stage==='Reviewed'?'Experiment conclusion':'Experiment notes')+'</h4><p>'+esc(b.body)+'</p></div>':'')+'</section>'+
      detail('Recipe & ingredients',labIngredientTable(b.recipeSnapshot?.ingredients||[])+labScaledView(b.recipeSnapshot,b.rawGrams)+'<p class="biz-wrap">'+esc(b.ingredients||'')+'</p>')+
      detail('Process log & photos','<div class="lab-metrics">'+uxTimeKeys.map(k=>labMetric(({marinateStart:'Marination started',marinateEnd:'Marination ended',marinateTarget:'Marination target',dryStart:'Drying started',dryEnd:'Drying ended',dryTarget:'Drying target'})[k],uxTimeLabel(b,k))).join('')+'</div><p class="biz-wrap">'+esc(b.drying||'')+'</p><div class="lab-photo-grid">'+labPhotoView(b,'before')+labPhotoView(b,'after')+'</div>'+v7ObservationRows(b)+button('Record observation / photo','v7-observation',b.id)+(Array.isArray(b.steps)?'<ul class="lab-check-summary">'+b.steps.map(s=>'<li>'+(s.done?'✓ ':'○ ')+esc(s.label)+'</li>').join('')+'</ul>':''))+
      detail('Experiment settings & history',button('Edit full record','batch-edit',b.id)+button('Export experiment','lab-export',b.id)+(revs.length?revs.map(x=>'<details class="fd-details"><summary>'+esc((x.reason||'Revision')+' · '+stamp(x.created))+'</summary><pre>'+esc(JSON.stringify(x.snapshot,null,2))+'</pre></details>').join(''):'<p class="small muted">No revisions recorded.</p>')+
      '<p class="small muted">Timers and sensory ratings are records, not food-safety validation.</p>')+'</section>';
  }
  function sampleEditor(b,r={}){
    const returnToResults=labTab==='Evaluation';
    const s=scores(r); if(r.id&&!s){originalTester(b,r);return;}
    const initial=labNum(r.sampleHours)!==null?r.sampleHours:'';
    labForm(r.id?'Edit sample evaluation':'Record sample evaluation',
      '<p class="small muted">'+esc(b.title)+' · '+context(b)+'</p>'+
      '<div class="field"><label for="fd-hours">Drying time of this sample (hours, optional)</label><input id="fd-hours" name="sampleHours" type="number" min="0" step="any" value="'+esc(initial)+'" placeholder="e.g. 12"></div>'+
      '<div class="fd-slider-group">'+criteria.map(([k,name,min,max])=>'<div class="fd-input-score"><div><label for="fd-'+k+'">'+esc(name)+'</label><output id="fd-out-'+k+'">'+(s?Number(s[k]):5)+'/10</output></div><input id="fd-'+k+'" name="'+k+'" type="range" min="1" max="10" step="1" value="'+(s?Number(s[k]):5)+'"><div class="fd-anchors"><span>'+esc(min)+'</span><span>'+esc(max)+'</span></div></div>').join('')+'</div>'+
      area('Additional observations','body',r.body||'')+'<label class="lab-confirm"><input type="checkbox" name="confirmed" required '+(r.id?'checked':'')+'> I have checked all six ratings.</label>',
      v=>{const hrs=v.sampleHours.trim()===''?null:Number(v.sampleHours), sampleScores=Object.fromEntries(criteria.map(([k])=>[k,Number(v[k])]));
        if(hrs!==null&&(!Number.isFinite(hrs)||hrs<0))throw Error('Enter a valid sample time.');
        if(v.confirmed!=='on'||!scores({sampleScores}))throw Error('Confirm all ratings.');
        return ()=>{if(r.id)labRevision('tastingRevision',r,'Sample evaluation revised');const rec=labPut('tasting',r,{title:r.title||'Sample evaluation',batchId:b.id,projectId:b.projectId,sampleHours:hrs,sampleScores,body:v.body,scoringVersion:r.scoringVersion||2});selectedSample=rec.id;labTab=returnToResults?'Evaluation':'Lab Board';labSelected=b.id;uxBatchOpen=!returnToResults;return commit('Saved sample evaluation · '+b.title);};
      },form=>{const submit=form.querySelector('[type=submit]');submit.textContent='Save evaluation';for(const [k] of criteria){const el=form.querySelector('[name='+k+']');el.addEventListener('input',()=>form.querySelector('#fd-out-'+k).textContent=el.value+'/10')}});
  }
  function results(p){
    const entries=batchesFor(p).flatMap(b=>samples(b).map(r=>({b,r})))
      .sort((a,c)=>sampleTimestamp(c.r,c.b)-sampleTimestamp(a.r,a.b));
    const current=entries.find(x=>x.r.id===selectedSample&&(!labSelected||x.b.id===labSelected))||entries.find(x=>x.b.id===labSelected)||entries[0];
    const header='<div class="fd-section-head"><h2>Results</h2>'+button('Compare','fd-compare',p.id)+'</div>';
    if(!current)return '<section class="panel fd-panel">'+header+'<p class="muted">No sample evaluations yet. Open an experiment to record your first result.</p><div>'+button('Go to testing','fd-tab',p.id,true).replace('data-action="fd-tab"','data-action="fd-tab" data-tab="Testing"')+'</div></section>';
    const {b,r}=current;
    return '<section class="panel fd-panel">'+header+
      (entries.length>1?'<div class="field"><label for="fd-result">Choose evaluation</label><select id="fd-result">'+entries.map(x=>'<option value="'+esc(x.r.id)+'" data-batch="'+esc(x.b.id)+'" '+(x.r.id===r.id?'selected':'')+'>'+esc(x.b.title+' · '+label(x.r)+' · '+sampleDate(x.r))+'</option>').join('')+'</select></div>':'')+
      '<div class="fd-section-head"><div><h3>'+esc(b.title)+'</h3><p class="small muted">'+context(b)+'</p></div>'+button('Open experiment','fd-open',b.id)+'</div>'+
      scorecard(r,b)+
      (r.embeddedKey?'<p class="small muted">Original saved evaluation. No result has been changed or copied.</p>':'')+
      '<div class="fd-section-head"><span class="small muted">'+entries.length+' saved evaluation'+(entries.length===1?'':'s')+'</span>'+button('+ Record evaluation','fd-add-sample',b.id)+'</div></section>';
  }
  function compare(p){
    const entries=batchesFor(p).flatMap(b=>{const ss=samples(b);return ss.length?ss.map(r=>({b,r,key:'r:'+r.id})): [{b,r:null,key:'b:'+b.id}]});
    const a=entries.find(e=>e.key===compareLeft), b=entries.find(e=>e.key===compareRight);
    const picker=(id,value,title)=>'<div class="field"><label for="'+id+'">'+title+'</label><select id="'+id+'"><option value="">Choose test or sample</option>'+entries.map(x=>'<option value="'+esc(x.key)+'" '+(x.key===value?'selected':'')+'>'+esc(x.b.title+(x.r?' · '+label(x.r)+' · '+sampleDate(x.r):' · No evaluation'))+'</option>').join('')+'</select></div>';
    const rows=[['Recipe',x=>x.b.recipeName||'—'],['Meat cut',x=>x.b.cut||'—'],['Raw grams',x=>x.b.rawGrams||'—'],['Marination',x=>uxDuration(x.b,'marinateStart','marinateEnd',x.b.marinateHours)],['Sample hours',x=>x.r?.sampleHours??'—'],['Drying',x=>uxDuration(x.b,'dryStart','dryEnd',x.b.dryHours)],['Temperature (°F)',x=>x.b.dryTemp||x.b.plannedDryTemp||'—'],...criteria.map(([k,n])=>[n,x=>scores(x.r)?.[k]??(k==='crunch'&&labScore(x.r)!==null?x.r.sensory.crunch:'—')]),['Observations',x=>x.r?.body||'—']];
    return '<section class="panel fd-panel"><div class="fd-section-head"><h2>Compare tests</h2>'+button('‹ Back to tests','ux-all-experiments')+'</div><p class="small muted">Choose two saved tests or samples. Nothing is compared until you select both.</p><div class="fd-compare-select">'+picker('fd-left',compareLeft,'First test / sample')+picker('fd-right',compareRight,'Second test / sample')+'</div>'+
      (a&&b&&a.key!==b.key?'<div class="table-wrap"><table><thead><tr><th>Measure</th><th>'+esc(a.b.title+(a.r?' · '+label(a.r):''))+'</th><th>'+esc(b.b.title+(b.r?' · '+label(b.r):''))+'</th></tr></thead><tbody>'+rows.map(([n,f])=>'<tr><th>'+esc(n)+'</th><td>'+esc(f(a))+'</td><td>'+esc(f(b))+'</td></tr>').join('')+'</tbody></table></div>':a&&b?'<p>Choose two different records.</p>':'')+'</section>';
  }
  v8DivisionPage=function(category){
    if(category!=='Food')return originalDivision(category);
    const p=v7FoodProjects().find(x=>x.id===hubProject)||v7CurrentFood();
    if(!p)return originalDivision(category);
    return '<div class="fd-workspace">'+top(p)+listing(p)+'</div>';
  };
  v7OpenProduct=function(pid,tab,batchId=''){
    const p=projectsList().find(x=>x.id===pid);
    return originalOpen(pid,tab||(isFood(p)?'Laboratory':'Overview'),batchId);
  };
  v7ProductWorkspace=function(p){
    if(!isFood(p)||v7ProductTab!=='Laboratory')return originalProduct(p);
    return '<div class="fd-workspace">'+top(p,labTab==='Recipes'?'Recipes':labTab==='Evaluation'?'Results':'Testing')+labWorkspace(p,batchesFor(p))+'</div>';
  };
  labWorkspace=function(p,bs){
    if(!isFood(p))return originalWorkspace(p,bs);
    if(labTab==='Recipes')return '<section class="panel fd-panel">'+recipePanel(p.id)+'</section>';
    if(labTab==='History')return compare(p);
    if(labTab==='Evaluation')return results(p);
    const b=bs.find(x=>x.id===labSelected);
    return b&&uxBatchOpen?experiment(b):listing(p);
  };
  v7LabPrimary=function(b){
    if(b.stage!=='Reviewed'&&(b.stage==='Tasting'||b.dryEnd))return samples(b).some(r=>scores(r)||labScore(r)!==null)?['Review experiment','v7-review-batch']:['Record evaluation','fd-add-sample'];
    return originalPrimary(b);
  };
  v7Review=function(b){
    if(!isFood(projectsList().find(p=>p.id===b.projectId)))return originalReview(b);
    labForm('Review experiment',area('Conclusion & next change','body',b.body||''),v=>{if(!v.body.trim())throw Error('Record your conclusion or next change.');return ()=>saveLabBatch(b,{body:v.body,stage:'Reviewed',reviewedAt:new Date().toISOString()},'Experiment reviewed')});
  };
  labTesterEditor=function(b,r={}){if(!b||!isFood(projectsList().find(p=>p.id===b.projectId)))return originalTester(b,r);sampleEditor(b,r)};
  document.addEventListener('click',e=>{
    const el=e.target.closest('button[data-action]');if(!el||!session||busy||$('.shell').hidden)return;
    const a=el.dataset.action,k=el.dataset.id;
    if(a==='fd-tab'){hubProject=k;if(el.dataset.tab==='Suppliers')v8OpenCompanies('Food');else {if(el.dataset.tab==='Results')selectedSample='';v8OpenLab(k,el.dataset.tab==='Recipes'?'Recipes':el.dataset.tab==='Results'?'Evaluation':'Lab Board')}}
    else if(a==='fd-more')v7OpenProduct(k,el.dataset.tab);
    else if(a==='fd-open'){selectedSample='';const b=byBatch(k);if(b)uxOpenBatch(b)}
    else if(a==='fd-compare'){compareLeft='';compareRight='';v8OpenLab(k,'History')}
    else if(a==='fd-add-sample'){const b=byBatch(k);if(b)sampleEditor(b)}
    else if(a==='fd-edit-sample'){const r=productRecords('tasting').find(x=>x.id===k);const b=r&&byBatch(r.batchId);if(b)sampleEditor(b,r)}
  });
  document.addEventListener('change',e=>{
    if(!session||busy||$('.shell').hidden)return;
    const el=e.target;
    if(el.id==='fd-product'){hubProject=el.value;selectedSample='';v8OpenLab(el.value,labTab==='Recipes'?'Recipes':labTab==='Evaluation'?'Evaluation':'Lab Board')}
    else if(el.id==='fd-sample'){selectedSample=el.value;render()}
    else if(el.id==='fd-result'){selectedSample=el.value;labSelected=el.selectedOptions[0]?.dataset.batch||'';uxBatchOpen=false;render()}
    else if(el.id==='fd-left'){compareLeft=el.value;render()}
    else if(el.id==='fd-right'){compareRight=el.value;render()}
  });
  // Read-only UI adapter for the business dashboard and shared navigation.
  // Rendering uses the same evaluator as the Results screen.
  window.VoruenFoodUi=Object.freeze({
    samples,scores,label,sampleDate,
    currentProject:()=>v7FoodProjects().find(x=>x.id===hubProject)||v7CurrentFood(),
    openResults:(pid,batchId='',sampleId='')=>{
      if(!v7FoodProjects().some(p=>p.id===pid))return;
      if($('#modal').open)$('#modal').close();
      hubProject=pid;selectedSample=sampleId;selectedProject=pid;v7ProductId=pid;
      v7ProductTab='Laboratory';labTab='Evaluation';labSelected=batchId;uxBatchOpen=false;page='Projects';
      render();window.scrollTo(0,0);
    }
  });
})();

