// Product records share the authenticated workspace transaction and backup format.
const starterProjects = [
 {id:'jerky-development',title:'Beef jerky chips',category:'Food'},
 {id:'apparel-development',title:'Run hat',category:'Apparel'}
];
const testStages = ['Planned','Marinating','Drying','Tasting','Reviewed'];
let selectedProject = '';
const productRecords = type => db.reports.filter(r=>r.workspaceType===type);
const ordinaryReports = () => db.reports.filter(r=>!r.workspaceType);
function projectsList(){
 const stored=productRecords('product');
 return [...stored,...starterProjects.filter(p=>!stored.some(r=>r.id===p.id))];
}
function recordButton(label,action,r){
 return btn(esc(label),action,'data-id="'+esc(r.id)+'"');
}
function projectOptions(name,rows,value,label){
 return '<div class="field"><label for="select-'+name+'">'+label+'</label><select id="select-'+name+'" name="'+name+'"><option value="">None</option>'+
 rows.map(r=>'<option value="'+esc(r.id)+'" '+(r.id===value?'selected':'')+'>'+esc(r.title||r.name)+'</option>').join('')+'</select></div>';
}
function projectForm(title,fields,save){
 const modal=$('#modal');
 modal.innerHTML='<form class="dialog-body"><h2 id="dialog-title">'+esc(title)+'</h2><div class="formgrid">'+fields+'</div><div class="dialog-actions"><button type="button" data-action="close">Cancel</button><button class="primary">Save</button></div></form>';
 if(!modal.open)modal.showModal();
 modal.querySelector('form').onsubmit=e=>{
  e.preventDefault();
  if(!session||busy)return;
  const values=Object.fromEntries(new FormData(e.target));
  if(['title','name'].some(key=>key in values&&!values[key].trim())){toast('Enter a name.');return}
  modal.close();save(values);
 };
}
function storeProductRecord(type,old,values){
 const record={body:'',created:new Date().toISOString(),...old,...values,id:old?.id||id(),workspaceType:type};
 const pos=db.reports.findIndex(r=>r.id===record.id);
 if(pos<0)db.reports.unshift(record);else db.reports[pos]=record;
 return commit('Saved '+type+' · '+record.title);
}
function productEditor(p={}){
 projectForm('Product project',field('Product name','title',p.title)+select('Category','category',['Food','Apparel','Other'],p.category)+
 field('Next milestone','milestone',p.milestone)+field('Target date','targetDate',p.targetDate,'date')+field('Owner','owner',p.owner)+
 area('Blocker or decision','blocker',p.blocker)+projectOptions('supplierId',db.suppliers,p.supplierId,'Co-packer or existing supplier')+
 projectOptions('partnerId',productRecords('partner'),p.partnerId,'Apparel or other production partner'),
 v=>storeProductRecord('product',p,v));
}
function partnerEditor(p={}){
 projectForm('Relationship profile',field('Company / partner','title',p.title)+select('Category','category',['Apparel','Packaging','Creator','Other'],p.category||'Apparel')+select('Stage','status',statuses,p.status||'Identified')+select('Priority','priority',['Unassigned','A','B','C'],p.priority||'Unassigned')+field('Contact person','contact',p.contact)+field('Email','email',p.email,'email')+gmailHistory(p.email)+field('Phone','phone',p.phone)+field('Website','website',p.website,'url')+field('Capabilities','capabilities',p.capabilities)+field('MOQ / quote','quote',p.quote)+field('Last contact','lastContact',p.lastContact,'date')+field('Next follow-up','followup',p.followup,'date')+area('Next action','nextQuestion',p.nextQuestion)+area('Communication history / notes','body',p.body),v=>storeProductRecord('partner',p,v));
}
const projectRecipes=pid=>productRecords('recipe').filter(r=>r.projectId===pid);
function parseIngredients(text){return String(text||'').split('\n').map(line=>line.trim()).filter(Boolean).map(line=>{const [name,quantity='',unit='']=line.split('|').map(v=>v.trim());return {name,quantity,unit}})}
function recipeEditor(){
 const prior=projectRecipes(selectedProject);const next=prior.length+1;
 projectForm('New recipe version',field('Recipe name','title','Recipe V'+next)+area('Ingredients (one per line: ingredient | quantity | unit)','ingredients','')+area('Hypothesis / change from previous version','body',''),v=>storeProductRecord('recipe',null,{...v,version:next,ingredientItems:parseIngredients(v.ingredients),projectId:selectedProject}));
}
function recipePanel(pid){const recipes=projectRecipes(pid);return '<section class="panel">'+panelHead('Recipe versions','recipe-new','New version')+(recipes.length?recipes.map(r=>'<div class="recipe-row"><div><h3>'+esc(r.title)+' · V'+esc(r.version||'')+'</h3><p class="small muted">'+esc(r.body||'')+'</p><details><summary>Ingredients</summary><p style="white-space:pre-wrap">'+esc(r.ingredients||'')+'</p></details></div></div>').join(''):'<p class="muted">Save a recipe before testing. Each version remains available for comparison.</p>')+'</section>'}
function batchCompare(batches){return '<section class="panel">'+panelHead('Compare test batches')+(batches.length?'<div class="batch-compare"><table><thead><tr><th>Batch / recipe</th><th>Drying</th><th>Yield</th><th>Flavor / crunch</th><th>Result</th></tr></thead><tbody>'+batches.map(b=>{const tasters=productRecords('tasting').filter(t=>t.batchId===b.id),avg=k=>{const v=tasters.map(t=>Number(t[k])).filter(n=>n>=1&&n<=5);return v.length?(v.reduce((a,x)=>a+x,0)/v.length).toFixed(1):'—'};const dry=(Date.parse(b.dryEnd)-Date.parse(b.dryStart))/3600000;const y=Number(b.rawGrams)>0&&Number(b.finishedGrams)>0?(Number(b.finishedGrams)/Number(b.rawGrams)*100).toFixed(1)+'%':'—';return '<tr><td>'+recordButton(b.title,'batch-edit',b)+'<p>'+esc(b.recipeName||'Unlinked recipe')+'</p></td><td>'+esc(b.dryTemp||'—')+(Number.isFinite(dry)&&dry>=0?' · '+dry.toFixed(1)+' h':'')+'</td><td>'+y+'</td><td>'+avg('taste')+' / '+avg('crunch')+' ('+tasters.length+')</td><td>'+esc(b.body||'Pending')+'</td></tr>'}).join('')+'</tbody></table></div>':'<p class="muted">Record batches to compare measurements and tasting scores.</p>')+'</section>'}

function batchEditor(b={}){
 projectForm('Jerky test batch',field('Batch name','title',b.title)+select('Test stage','stage',testStages,b.stage)+
 projectOptions('recipeId',projectRecipes(b.projectId||selectedProject),b.recipeId,'Recipe version')+area('Ingredients / deviations (ingredient | quantity | unit)','ingredients',b.ingredients)+field('Beef cut and weight','cut',b.cut)+field('Slice thickness','thickness',b.thickness)+
 field('Marination started','marinateStart',b.marinateStart,'datetime-local')+field('Marination ended','marinateEnd',b.marinateEnd,'datetime-local')+
 field('Drying started','dryStart',b.dryStart,'datetime-local')+field('Target drying end','dryTarget',b.dryTarget,'datetime-local')+field('Actual drying end','dryEnd',b.dryEnd,'datetime-local')+field('Drying temperature (°F)','dryTemp',b.dryTemp,'number')+field('Raw meat (g)','rawGrams',b.rawGrams,'number')+field('Finished weight (g)','finishedGrams',b.finishedGrams,'number')+area('Drying observations','drying',b.drying)+area('Final result and next change','body',b.body)+
 field('Batch photo URL','photo',b.photo,'url')+batchChecklist(b),v=>{
 v.steps=Array.from(document.querySelectorAll('#batch-steps li'),row=>({label:row.querySelector('label span').textContent,done:row.querySelector('input').checked}));
 if(v.marinateStart&&v.marinateEnd&&v.marinateEnd<v.marinateStart){toast('Marination end must follow the start.');batchEditor({...b,...v});return}
 if(v.dryStart&&((v.dryEnd&&v.dryEnd<v.dryStart)||(v.dryTarget&&v.dryTarget<v.dryStart))){toast('Drying end must follow start.');batchEditor({...b,...v});return}if([v.rawGrams,v.finishedGrams,v.dryTemp].some(x=>x!==''&&Number(x)<0)){toast('Measurements cannot be negative.');batchEditor({...b,...v});return}const recipe=projectRecipes(b.projectId||selectedProject).find(r=>r.id===v.recipeId);storeProductRecord('batch',b,{...v,recipeName:recipe?.title||'',recipeSnapshot:recipe?{title:recipe.title,version:recipe.version,ingredients:recipe.ingredientItems||parseIngredients(recipe.ingredients)}:null,ingredientItems:parseIngredients(v.ingredients),projectId:b.projectId||selectedProject});
 });
 enableChecklist();
}
function testerEditor(batch,r={}){
 projectForm('Taster feedback',field('Tester name','title',r.title)+field('Taste (1–5)','taste',r.taste,'number').replace('type="number"','type="number" min="1" max="5" step="1"')+
 field('Crunch (1–5)','crunch',r.crunch,'number').replace('type="number"','type="number" min="1" max="5" step="1"')+
 area('Tasting notes','body',r.body),v=>storeProductRecord('tasting',r,{...v,batchId:batch.id,projectId:batch.projectId}));
}
function batchCard(b){
 const hours=(Date.parse(b.marinateEnd)-Date.parse(b.marinateStart))/3600000;
 const duration=Number.isFinite(hours)&&hours>=0?'<p class="small muted">Marinated '+Number(hours.toFixed(1))+' hours</p>':'';
 const tasters=productRecords('tasting').filter(r=>r.batchId===b.id);
 return '<article class="batch" draggable="true" data-batch="'+esc(b.id)+'">'+
 (safeUrl(b.photo)?'<img loading="lazy" referrerpolicy="no-referrer" src="'+esc(safeUrl(b.photo))+'" alt="Batch photo">':'')+
 '<h3>'+esc(b.title)+'</h3><p class="small muted">'+esc(b.recipeName||'Recipe not linked')+'</p>'+duration+'<p>'+esc(b.body||'Result pending')+'</p>'+
 recordButton('Edit batch','batch-edit',b)+recordButton('Add taster','taster-new',b)+
 (tasters.length?'<details><summary>Tester feedback ('+tasters.length+')</summary>'+tasters.map(r=>'<p>'+recordButton(r.title,'taster-edit',r)+' · Taste '+esc(r.taste||'–')+'/5 · Crunch '+esc(r.crunch||'–')+'/5<br>'+esc(r.body)+'</p>').join('')+'</details>':'')+'</article>';
}
function productWorkspace(){
 const p=projectsList().find(r=>r.id===selectedProject);
 if(!p)return head('Projects','Product development, samples and production milestones.','product-new','Add product')+
 '<div class="product-list">'+projectsList().map(r=>'<section class="panel project-card" data-category="'+esc(r.category)+'"><small>'+esc(r.category)+'</small><h2>'+esc(r.title)+'</h2><p>'+esc(r.milestone||'Set the next milestone')+'</p>'+recordButton('Open project','product-open',r)+'</section>').join('')+'</div>';
 const partner=productRecords('partner').find(r=>r.id===p.partnerId), supplier=db.suppliers.find(s=>s.id===p.supplierId);
 const tasks=db.tasks.filter(t=>t.projectId===p.id),batches=productRecords('batch').filter(b=>b.projectId===p.id);
 return btn('All projects','projects-all')+head(esc(p.title),esc(p.category),'product-edit','Project settings')+
 '<section class="panel">'+panelHead('Next milestone')+'<h3>'+esc(p.milestone||'No milestone set')+'</h3><p>'+esc([p.owner,p.targetDate,p.blocker].filter(Boolean).join(' · '))+'</p>'+
 (supplier?recordButton(supplier.name,'edit-supplier',supplier):'')+(partner?recordButton(partner.title,'partner-edit',partner):'')+'</section>'+
 '<section class="panel">'+panelHead('Project tasks','new-task','Add task')+taskRows(tasks)+'</section>'+
 (p.category==='Food'||batches.length?recipePanel(p.id)+'<section>'+panelHead('Jerky test board','batch-new','Add batch')+'<p class="small muted">Drag a batch to its next stage, or choose its stage in Edit batch.</p><div class="test-board">'+testStages.map(stage=>'<section class="test-stage" data-stage="'+stage+'"><h3>'+stage+'</h3>'+batches.filter(b=>b.stage===stage).map(batchCard).join('')+'</section>').join('')+'</div></section>'+batchCompare(batches):'')+
 '<section class="panel">'+panelHead('Samples, files and decisions','resource-new','Add item')+resourceRows(productRecords('resource').filter(r=>r.projectId===p.id))+'</section>';
}
function resourceRows(rows){
 return rows.map(r=>'<div class="item"><div><h3>'+esc(r.title)+'</h3><small>'+esc([r.itemType,r.version,r.specs].filter(Boolean).join(' · '))+'</small><p>'+esc(r.body)+'</p>'+(safeUrl(r.url)?'<a target="_blank" rel="noopener noreferrer" href="'+esc(safeUrl(r.url))+'">Open file</a>':'')+'</div>'+recordButton('Edit','resource-edit',r)+'</div>').join('')||'<p class="small muted">No items saved.</p>';
}
function resourceEditor(r={}){
 projectForm('Workspace item',field('Item name','title',r.title)+projectOptions('projectId',projectsList(),r.projectId||(page==='Projects'?selectedProject:page==='Reports'&&libraryProject!=='All'&&libraryProject!=='General'?libraryProject:''),'Product project')+
 select('Item type','itemType',['Sample','File','Decision'],r.itemType)+field('Sample version or style','version',r.version)+field('Size, fabric and colorway','specs',r.specs)+field('File or photo URL','url',r.url,'url')+area('Sample specifications, decision or notes','body',r.body),v=>storeProductRecord('resource',r,v));
}
function dailyEvidence(which){
 const groups={
  verified:db.suppliers.filter(s=>recordedToday(s.discoveryVerifiedAt)).map(s=>recordButton(s.name,'edit-supplier',s)),
  completed:db.tasks.filter(t=>t.done&&recordedToday(recordTimes.get('tasks|'+t.id))).map(t=>recordButton(t.title,'edit-task',t)),
  saved:ordinaryReports().filter(r=>recordedToday(r.created)).map(r=>reportCards([r])),
  product:db.reports.filter(r=>r.workspaceType&&recordedToday(recordTimes.get('reports|'+r.id))).map(r=>recordButton(r.title,'workspace-open',r))
 };
 const m=$('#modal');
 m.innerHTML='<div class="dialog-body"><h2 id="dialog-title">Today’s records</h2>'+groups[which].join(' ')+btn('Close','close')+'</div>';m.showModal();
}
function openWorkspaceRecord(r){
 if(!r)return;
 if($('#modal').open)$('#modal').close();
 if(r.workspaceType==='partner'){partnerEditor(r);return}
 if(r.workspaceType==='resource'){resourceEditor(r);return}
 selectedProject=r.workspaceType==='product'?r.id:r.projectId;page='Projects';render();
 if(r.workspaceType==='batch')batchEditor(r);
 if(r.workspaceType==='tasting'){const b=db.reports.find(x=>x.id===r.batchId);if(b)testerEditor(b,r)}
}
document.addEventListener('click',e=>{
 const b=e.target.closest('button[data-action]');if(!b||busy||!session)return;
 const a=b.dataset.action,r=db.reports.find(x=>x.id===b.dataset.id);
 if(a==='project-list'||a==='projects-all'){selectedProject='';page='Projects';render()}
 if(a==='product-open'){selectedProject=b.dataset.id;page='Projects';render();window.scrollTo(0,0)}
 if(a==='product-new')productEditor();
 if(a==='recipe-new')recipeEditor();
 if(a==='product-edit')productEditor(projectsList().find(p=>p.id===selectedProject));
 if(a==='batch-new'||a==='batch-edit')batchEditor(r);
 if(a==='partner-new'||a==='partner-edit')partnerEditor(r);
 if(a==='resource-new'||a==='resource-edit')resourceEditor(r);
 if(a==='taster-new'&&r)testerEditor(r);
 if(a==='taster-edit'&&r)testerEditor(db.reports.find(x=>x.id===r.batchId),r);
 if(a==='workspace-open')openWorkspaceRecord(r);
 if(a.startsWith('evidence-'))dailyEvidence(a.slice(9));
});
document.addEventListener('dragstart',e=>{const card=e.target.closest('[data-batch]');if(card)e.dataTransfer.setData('application/x-voruen-batch',card.dataset.batch)});
document.addEventListener('dragover',e=>{if(e.target.closest('[data-stage]')&&e.dataTransfer.types.includes('application/x-voruen-batch'))e.preventDefault()});
document.addEventListener('drop',e=>{
 const stage=e.target.closest('[data-stage]')?.dataset.stage;
 if(!testStages.includes(stage)||!session||busy)return;
 const b=productRecords('batch').find(r=>r.id===e.dataTransfer.getData('application/x-voruen-batch')&&r.projectId===selectedProject);
 if(b&&b.stage!==stage){e.preventDefault();storeProductRecord('batch',b,{stage})}
});

const standardSteps=['Measure ingredients','Start marination','Finish marination','Record drying observations','Collect tester feedback','Record final result'];
function batchChecklist(batch){
 const steps=Array.isArray(batch.steps)?batch.steps:standardSteps.map(label=>({label,done:false}));
 return '<fieldset class="field full"><legend>Batch checklist</legend><ol id="batch-steps">'+steps.map(step=>checkRow(step.label,step.done)).join('')+'</ol><div><input id="step-label" maxlength="160" aria-label="New checklist step"><button type="button" data-step-command="add">Add step</button></div></fieldset>';
}
function checkRow(label,done){
 return '<li draggable="true"><label><input type="checkbox" '+(done?'checked':'')+'> <span>'+esc(label)+'</span></label><button type="button" data-step-command="up" aria-label="Move step up">↑</button><button type="button" data-step-command="down" aria-label="Move step down">↓</button></li>';
}
function enableChecklist(){
 const list=$('#batch-steps');
 let dragged=null;
 list.ondragstart=e=>{dragged=e.target.closest('li');e.dataTransfer.setData('text/plain','checklist');e.stopPropagation()};
 list.ondragover=e=>{if(dragged)e.preventDefault()};
 list.ondrop=e=>{
  const target=e.target.closest('li');
  if(dragged&&target&&target!==dragged){
   e.preventDefault();
   const box=target.getBoundingClientRect();
   list.insertBefore(dragged,e.clientY<box.top+box.height/2?target:target.nextSibling);
  }
 };
 list.ondragend=()=>{dragged=null};
 list.closest('fieldset').onclick=e=>{
  const button=e.target.closest('[data-step-command]');
  if(!button)return;
  const command=button.dataset.stepCommand, row=button.closest('li');
  if(command==='add'){
   const input=$('#step-label');
   if(input.value.trim()){list.insertAdjacentHTML('beforeend',checkRow(input.value.trim(),false));input.value=''}
  }else if(command==='up'&&row.previousElementSibling)list.insertBefore(row,row.previousElementSibling);
  else if(command==='down'&&row.nextElementSibling)list.insertBefore(row.nextElementSibling,row);
 };
}
