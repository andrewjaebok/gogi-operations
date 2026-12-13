// V7.2 focused workflows and timestamp compatibility.
let uxBatchOpen=false,uxRecipeThenBatch=false,uxCrmAdvanced=false,uxBoardLimits={},uxSavingError=false;
const uxProductTabs=['Overview','Laboratory','Partners','Tasks','Files','Decisions'];
const uxStage=b=>b.stage==='Marinating'&&b.marinateEnd&&!b.dryStart?'Ready to dry':b.stage||'Planned';
const uxStageColor=s=>({'Planned':0,'Marinating':1,'Ready to dry':2,'Drying':2,'Tasting':3,'Reviewed':4}[s]??0);
const uxCanComplete=t=>!t.done&&t.owner!=='AI team'&&t.type==='Task'&&approvalState(t)==='Not requested';
const uxTimeKeys=['marinateStart','marinateEnd','marinateTarget','dryStart','dryEnd','dryTarget'];
// Keep legacy local fields for existing records. Store absolute instants alongside new/edited times.
function uxLocalEpoch(value,zone){
 if(!value)return NaN;if(/(?:Z|[+-]\d{2}:\d{2})$/i.test(value))return Date.parse(value);
 if(!zone)return Date.parse(value);
 const m=String(value).match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2}))?$/);if(!m)return NaN;
 const desired=Date.UTC(+m[1],+m[2]-1,+m[3],+m[4],+m[5],+(m[6]||0));
 try{const fmt=new Intl.DateTimeFormat('en-GB',{timeZone:zone,year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23'});const parts=t=>Object.fromEntries(fmt.formatToParts(t).map(p=>[p.type,p.value]));const wall=t=>{const p=parts(t);return Date.UTC(+p.year,+p.month-1,+p.day,+p.hour,+p.minute,+p.second)};let guess=desired;for(let i=0;i<4;i++){const delta=desired-wall(guess);if(!delta)break;guess+=delta}if(wall(guess)!==desired)return NaN;return guess}catch{return NaN}
}
function uxEpoch(b,key){const absolute=b[key+'Utc'];return absolute&&Number.isFinite(Date.parse(absolute))?Date.parse(absolute):uxLocalEpoch(b[key],b[key+'Zone']||b.timeZone)}
function uxWriteTime(patch,key,epoch){const d=new Date(epoch);if(!Number.isFinite(d.getTime()))return;patch[key]=localLabTime(d);patch[key+'Utc']=d.toISOString();patch[key+'Zone']=Intl.DateTimeFormat().resolvedOptions().timeZone}
function uxTimeLabel(b,key){const n=uxEpoch(b,key);return Number.isFinite(n)?esc(new Date(n).toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'})):'Not recorded'}
function uxDuration(b,start,end,planned){const a=uxEpoch(b,start),z=uxEpoch(b,end),hours=(z-a)/3600000;return Number.isFinite(hours)&&hours>=0?hours.toFixed(1)+' h actual':labNum(planned)!==null?Number(planned)+' h planned':'Not recorded'}
function uxTargetEpoch(b){const s=uxStage(b);if(!['Marinating','Drying'].includes(s))return NaN;const prefix=s==='Marinating'?'marinate':'dry';const start=uxEpoch(b,prefix+'Start'),target=uxEpoch(b,prefix+'Target'),hours=labNum(b[prefix+'Hours']);return Number.isFinite(target)?target:Number.isFinite(start)&&hours>0?start+hours*3600000:NaN}
function uxCountdownTarget(b){const n=uxTargetEpoch(b);return Number.isFinite(n)?new Date(n).toISOString():null}
function uxTimeWarning(b){return uxTimeKeys.some(k=>b[k]&&!b[k+'Utc']&&!b[k+'Zone']&&!b.timeZone)?'<p class="small muted">Older timestamps have no saved timezone. Displayed using this device’s timezone; verify them before relying on elapsed time.</p>':''}
function uxNormalizeManualTimes(old,v){
 for(const key of uxTimeKeys){if(!(key in v))continue;if(v[key]===(old[key]||''))continue;if(!v[key]){v[key+'Utc']='';v[key+'Zone']='';continue}const n=uxLocalEpoch(v[key],old[key+'Zone']||old.timeZone||Intl.DateTimeFormat().resolvedOptions().timeZone);if(!Number.isFinite(n))throw Error('Invalid local time for '+key+'.');v[key+'Utc']=new Date(n).toISOString();v[key+'Zone']=old[key+'Zone']||old.timeZone||Intl.DateTimeFormat().resolvedOptions().timeZone}
 const merged={...old,...v};for(const [start,end] of [['marinateStart','marinateEnd'],['dryStart','dryEnd'],['marinateStart','marinateTarget'],['dryStart','dryTarget'],['marinateEnd','dryStart']]){const a=uxEpoch(merged,start),b=uxEpoch(merged,end);if(Number.isFinite(a)&&Number.isFinite(b)&&b<a)throw Error('End times must follow start times, and drying must follow marination.')}
 if(v.stage==='Marinating'&&merged.marinateEnd&&!merged.dryStart)v.stage='Ready to dry';
}
function uxQuickPatch(b,action,now,extras={}){
 const n=typeof now==='number'?now:uxLocalEpoch(now);if(!Number.isFinite(n))return null;const p={},s=uxStage(b),after=k=>!b[k]||n>=uxEpoch(b,k);
 if(['Tasting','Reviewed'].includes(s))return null;
 if(action==='lab-start-marination'&&!b.marinateStart&&!b.marinateEnd&&!b.dryStart&&!b.dryEnd){p.stage='Marinating';uxWriteTime(p,'marinateStart',n);if(labNum(b.marinateHours)>0)uxWriteTime(p,'marinateTarget',n+Number(b.marinateHours)*3600000)}
 else if(action==='lab-finish-marination'&&b.marinateStart&&!b.marinateEnd&&!b.dryStart&&after('marinateStart')){p.stage='Ready to dry';uxWriteTime(p,'marinateEnd',n)}
 else if(action==='lab-start-drying'&&!b.dryStart&&!b.dryEnd&&(!b.marinateStart||b.marinateEnd)&&after('marinateEnd')){p.stage='Drying';uxWriteTime(p,'dryStart',n);if(labNum(b.dryHours)>0)uxWriteTime(p,'dryTarget',n+Number(b.dryHours)*3600000);if(labNum(extras.dryTemp)!==null)p.dryTemp=extras.dryTemp}
 else if(action==='lab-finish-drying'&&b.dryStart&&!b.dryEnd&&after('dryStart')){p.stage='Tasting';uxWriteTime(p,'dryEnd',n);if(labNum(extras.finishedGrams)!==null)p.finishedGrams=extras.finishedGrams}
 else return null;
 // Store legacy timezone only on new records; never reinterpret previous local timestamps.
 if(!b.timeZone&&!uxTimeKeys.some(k=>b[k]))p.timeZone=Intl.DateTimeFormat().resolvedOptions().timeZone;return p;
}
function uxOpenBatch(b){if(!b)return;selectedProject=b.projectId;v7ProductId=b.projectId;v7ProductTab='Laboratory';labTab='Lab Board';labSelected=b.id;uxBatchOpen=true;page='Projects';render();window.scrollTo(0,0)}
function uxNewExperiment(b={},recipeId=''){
 const pid=b.projectId||selectedProject,recipes=projectRecipes(pid);if(!recipes.length){uxRecipeThenBatch=true;labTab='Recipes';uxBatchOpen=false;render();recipeEditor();return}
 labForm('Create experiment','<p class="small muted">Plan your test now. Record actual times, measurements and photos as you work.</p>'+
 labBlock('Recipe & preparation',field('Experiment name','title',labDefaultName())+projectOptions('recipeId',recipes,recipeId||recipes[0].id,'Recipe version')+field('Beef cut','cut',b.cut||'')+labField('Raw meat weight (g)','rawGrams',b.rawGrams,'number','min="0.01" step="any"')+labField('Slice thickness (mm)','thicknessMm',b.thicknessMm,'number','min="0.01" step="any"')+'<div class="full biz-scale" id="ux-scaled-plan"></div>'+area('Hypothesis / preparation notes','ingredients',''))+
 labBlock('Planned marination',labField('Duration (hours)','marinateHours',b.marinateHours,'number','min="0" step="any"'),'lab-blue')+
 labBlock('Planned dehydration',labField('Duration (hours)','dryHours',b.dryHours,'number','min="0" step="any"')+labField('Temperature (°F)','plannedDryTemp',b.plannedDryTemp,'number','min="0" step="any"'),'lab-amber')+
 '<p class="small muted">These are experimental inputs, not validated food-safety settings.</p>',
 v=>{const recipe=recipes.find(r=>r.id===v.recipeId);if(!recipe)throw Error('Choose a recipe.');if(!v.title.trim())throw Error('Enter an experiment name.');const snap={title:recipe.title,version:recipe.version,referenceGrams:recipe.referenceGrams,ingredients:labIngredientRows(recipe)};return ()=>{uxBatchOpen=true;labTab='Lab Board';saveLabBatch({}, {...v,title:v.title.trim(),projectId:pid,stage:'Planned',recipeName:recipe.title,recipeSnapshot:snap,scaledIngredientPlan:labScaledIngredients(snap,v.rawGrams),steps:standardSteps.map(label=>({label,done:false}))},'Experiment created')}},
 form=>{const update=()=>{const recipe=recipes.find(r=>r.id===form.querySelector('[name=recipeId]').value);form.querySelector('#ux-scaled-plan').innerHTML=labScaledView(recipe?{referenceGrams:recipe.referenceGrams,ingredients:labIngredientRows(recipe)}:null,form.querySelector('[name=rawGrams]').value)};form.addEventListener('input',update);update()});
}
function uxExperimentScreen(b){
 const details=(title,content)=>'<details class="ux-detail"><summary>'+esc(title)+'</summary><div>'+content+'</div></details>';
 const tasters=labTasters(b),score=labBatchScore(b);
 return '<section class="panel ux-experiment"><div class="ux-back">'+btn('‹ All experiments','ux-all-experiments')+'<span class="small muted">'+esc(b.recipeName||'Recipe not linked')+'</span></div><h2>'+esc(b.title)+'</h2>'+v7ExperimentMode(b)+uxTimeWarning(b)+
 '<div class="lab-metrics ux-measurements">'+labMetric('Meat / thickness',labLabel(b.cut)+' · '+labLabel(b.thicknessMm,'—')+' mm')+labMetric('Raw weight',labLabel(b.rawGrams,'—')+' g')+labMetric('Marination',uxDuration(b,'marinateStart','marinateEnd',b.marinateHours))+labMetric('Drying',uxDuration(b,'dryStart','dryEnd',b.dryHours))+labMetric('Drying temperature',b.dryTemp?labLabel(b.dryTemp)+'°F actual':b.plannedDryTemp?labLabel(b.plannedDryTemp)+'°F planned':'Not recorded')+labMetric('Yield',labFmt(labYield(b),'%'))+'</div>'+
 details('Recipe & ingredients',labIngredientTable(b.recipeSnapshot?.ingredients||[])+labScaledView(b.recipeSnapshot,b.rawGrams)+'<p class="biz-wrap">'+esc(b.ingredients||'')+'</p>')+
 details('Process history & checklist','<div class="lab-metrics">'+uxTimeKeys.map(k=>labMetric(({marinateStart:'Marination started',marinateEnd:'Marination ended',marinateTarget:'Marination target',dryStart:'Drying started',dryEnd:'Drying ended',dryTarget:'Drying target'})[k],uxTimeLabel(b,k))).join('')+'</div>'+ (Array.isArray(b.steps)?'<ul class="lab-check-summary">'+b.steps.map(s=>'<li>'+(s.done?'✓ ':'○ ')+esc(s.label)+'</li>').join('')+'</ul>':'')+'<p class="biz-wrap">'+esc(b.drying||'')+'</p>'+labAction('Edit checklist / timestamps','batch-edit',b))+
 details('Observations & photos', '<div class="lab-photo-grid">'+labPhotoView(b,'before')+labPhotoView(b,'after')+'</div>'+v7ObservationRows(b)+labAction('Record observation / photo','v7-observation',b))+
 details('Tasting & results · '+tasters.length, '<p>Weighted score: '+labFmt(score,'/100')+'</p>'+labBars(b)+'<p class="biz-wrap">'+esc(b.body||'No final result yet.')+'</p>'+labAction('View evaluations','lab-evaluate-batch',b))+
 details('Record settings & export',labAction('Edit full record','batch-edit',b)+labAction('Export experiment','lab-export',b)+'<p class="small muted">For corrections to saved values, use Edit full record. Revisions are retained.</p>')+'</section>';
}
function uxCrmBoard(all){return '<div class="board ux-crm-board">'+statuses.map(st=>{const group=all.filter(r=>r.status===st),limit=uxBoardLimits[st]||12;return '<section class="board-col '+stageTone(st)+'"><div class="board-head">'+status(st)+'<span aria-label="Total matching companies">'+group.length+'</span></div>'+group.slice(0,limit).map(s=>'<article class="board-card"><strong>'+esc(s.name)+'</strong><p class="small muted">'+esc(s.category)+'</p><p>'+priorityMark(s)+'</p><p>'+esc(s.nextQuestion||s.capability||'Next step not set')+'</p>'+crmAction(s,'View company')+'</article>').join('')+(group.length>limit?btn('Show more ('+(group.length-limit)+')','ux-crm-more','data-id="'+esc(st)+'"'):'')+'</section>'}).join('')+'</div>'}
function uxResourceEditor(r={}){
 const types=['Sample','Quote','File','Decision','Note'];const initial=types.includes(r.itemType)?r.itemType:'File';
 const m=$('#modal');const fields=type=>{const common=field('Title','title',r.title)+projectOptions('projectId',projectsList(),r.projectId||(page==='Projects'?selectedProject:page==='Reports'&&libraryProject!=='All'&&libraryProject!=='General'?libraryProject:''),'Related product')+relationshipSelect(r.relationshipKey);return common+(type==='Sample'?field('Sample version / identifier','version',r.version)+area('Sample specifications','specs',r.specs)+field('File or photo URL','url',r.url,'url')+area('Sample results / notes','body',r.body):type==='Quote'?field('Quote reference','version',r.version)+area('Quote terms, quantities and pricing','specs',r.specs)+field('Quote document URL','url',r.url,'url')+area('Notes','body',r.body):type==='File'?field('File URL','url',r.url,'url')+field('Version / reference','version',r.version)+area('Description','body',r.body):area(type==='Decision'?'Decision and rationale':'Note','body',r.body))};
 projectForm('Save product record',select('Record type','itemType',types,initial)+'<div class="full formgrid" id="ux-resource-fields">'+fields(initial)+'</div>',v=>storeProductRecord('resource',r,v));
 const el=m.querySelector('[name=itemType]');el.onchange=()=>{const form=m.querySelector('form'),old=Object.fromEntries(new FormData(form));Object.assign(r={...r},old);m.querySelector('#ux-resource-fields').innerHTML=fields(el.value)};
}
document.addEventListener('click',e=>{const el=e.target.closest('button[data-action]');if(!el||!session||busy||$('.shell').hidden)return;const a=el.dataset.action;
 if(a==='close'){uxRecipeThenBatch=false}else if(a==='ux-all-experiments'){uxBatchOpen=false;labSelected='';labTab='Lab Board';render();window.scrollTo(0,0)}
 else if(a==='ux-crm-more'){const st=el.dataset.id;uxBoardLimits[st]=(uxBoardLimits[st]||12)+12;updateSupplierRows()}
 else if(a==='ux-crm-clear'){v7CrmView='All';relationshipCategory='All';priorityFilter='All';filter='All';query='';v7CrmPage=0;uxBoardLimits={};render()}
 else if(a==='ux-task-complete'){const t=db.tasks.find(x=>x.id===el.dataset.id);if(t&&uxCanComplete(t)){t.done=true;commit('Completed: '+t.title)}}
});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&$('#modal').open)uxRecipeThenBatch=false});
document.addEventListener('change',e=>{if(!session||busy||$('.shell').hidden)return;if(e.target.id==='ux-crm-category'){relationshipCategory=e.target.value;if(['Food manufacturers','Apparel'].includes(v7CrmView))v7CrmView='All';v7CrmPage=0;uxBoardLimits={};render()}});
