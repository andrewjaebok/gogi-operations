// VORUEN R&D laboratory. Records use the existing authenticated workspace API.
let labTab='Lab Board',labSelected='',labCompareA='',labCompareB='';
const labTabs=['Recipes','Lab Board','Evaluation','History'];
const labCriteria=[['crunch','Crunch',30],['flavor','Flavor',25],['texture','Texture / mouthfeel',15],['aftertaste','Aftertaste',10],['appearance','Appearance',10],['consistency','Consistency',10]];
const projectRecipes=pid=>productRecords('recipe').filter(r=>r.projectId===pid);
const labBatches=()=>productRecords('batch').filter(r=>r.projectId===selectedProject);
const labTasters=b=>productRecords('tasting').filter(r=>r.batchId===b.id&&r.projectId===b.projectId);
const labNum=v=>v!==''&&v!==null&&v!==undefined&&Number.isFinite(Number(v))?Number(v):null;
const labHours=(a,b)=>{const n=(Date.parse(b)-Date.parse(a))/3600000;return Number.isFinite(n)&&n>=0?n:null};
const labDuration=(a,b,planned)=>{const n=labHours(a,b);return n!==null?n.toFixed(1)+' h actual':labNum(planned)!==null?Number(planned)+' h planned':'Not recorded'};
const labYield=b=>labNum(b.rawGrams)>0&&labNum(b.finishedGrams)!==null&&Number(b.finishedGrams)>=0?Number(b.finishedGrams)/Number(b.rawGrams)*100:null;
const labScore=r=>{if(!r||!r.sensory||!labCriteria.every(([k])=>labNum(r.sensory[k])!==null&&Number(r.sensory[k])>=0&&Number(r.sensory[k])<=10))return null;return labCriteria.reduce((sum,[k,,w])=>sum+Number(r.sensory[k])*w/10,0)};
const labAverage=values=>{const valid=values.filter(x=>x!==null&&Number.isFinite(x));return valid.length?valid.reduce((a,b)=>a+b,0)/valid.length:null};
const labBatchScore=b=>labAverage(labTasters(b).map(labScore));
const labFmt=(v,suffix='')=>v===null||v===undefined?'—':Number(v).toFixed(1)+suffix;
const labLabel=(v,fallback='Not recorded')=>esc(v===null||v===undefined||v===''?fallback:v);
const labField=(label,name,value='',type='number',extra='')=>'<div class="field"><label for="lab-'+name+'">'+esc(label)+'</label><input id="lab-'+name+'" name="'+name+'" type="'+type+'" value="'+esc(value??'')+'" '+extra+'></div>';
const labBlock=(title,content,cls='')=>'<section class="lab-block '+cls+'"><h3>'+esc(title)+'</h3><div class="lab-fields">'+content+'</div></section>';
const labAction=(label,action,record,extra='')=>btn(esc(label),action,'data-id="'+esc(record?.id||'')+'" '+extra);
function labPut(type,old,values){
 const record={body:'',created:new Date().toISOString(),...old,...values,id:old?.id||id(),workspaceType:type};
 const pos=db.reports.findIndex(r=>r.id===record.id);if(pos<0)db.reports.unshift(record);else db.reports[pos]=record;return record;
}
function labRevision(type,old,reason){
 if(!old?.id)return;
 labPut(type,null,{title:old.title,projectId:old.projectId,batchId:type==='batchRevision'?old.id:old.batchId,recordId:old.id,reason,snapshot:copy(old),body:reason});
}
function saveLabBatch(old,values,reason='Experiment updated',attachments=[]){
 if(old?.id)labRevision('batchRevision',old,reason);
 const record=labPut('batch',old,values);
 for(const attachment of attachments){const photo=labPut('labPhoto',null,{title:record.title+' · '+attachment.slot,projectId:record.projectId,batchId:record.id,slot:attachment.slot,imageData:attachment.data});record[attachment.slot+'PhotoId']=photo.id}
 labSelected=record.id;return commit(reason+' · '+record.title);
}
function labForm(title,body,save,setup){
 const m=$('#modal');m.innerHTML='<form class="dialog-body lab-form"><h2 id="dialog-title">'+esc(title)+'</h2>'+body+'<p class="lab-error" role="alert"></p><div class="dialog-actions"><button type="button" data-action="close">Cancel</button><button class="primary" type="submit">Save</button></div></form>';if(!m.open)m.showModal();
 const form=m.querySelector('form');if(setup)setup(form);
 form.onsubmit=async e=>{e.preventDefault();if(!session||busy||form.dataset.saving)return;const submit=form.querySelector('[type=submit]');form.dataset.saving='1';submit.disabled=true;try{
  const data=Object.fromEntries(new FormData(form));const action=await save(data,form);
  if(typeof action!=='function')throw Error('Nothing saved');if(!session||busy||!m.open)throw Error('Workspace changed. Reopen the form.');m.close();action();
 }catch(err){form.querySelector('.lab-error').textContent=err.message||String(err)}finally{delete form.dataset.saving;submit.disabled=false}};
}
function labIngredientRows(r){
 if(Array.isArray(r?.ingredientItems)&&r.ingredientItems.length)return r.ingredientItems;
 return String(r?.ingredients||'').split('\n').map(x=>x.trim()).filter(Boolean).map(x=>{const [name,quantity='',unit='']=x.split('|').map(y=>y.trim());return {name,quantity,unit}});
}
function labIngredientRow(item={}){
 return '<div class="lab-ingredient"><input aria-label="Ingredient" placeholder="Ingredient" data-ing="name" value="'+esc(item.name||'')+'"><input aria-label="Quantity" placeholder="Qty" data-ing="quantity" value="'+esc(item.quantity||'')+'"><input aria-label="Unit" placeholder="Unit" data-ing="unit" value="'+esc(item.unit||'')+'"><button type="button" data-lab-remove aria-label="Remove ingredient">×</button></div>';
}
function recipeEditor(parent){
 const pid=selectedProject,recipes=projectRecipes(pid),next=Math.max(0,...recipes.map(r=>Number(r.version)||0))+1;
 const list=parent?labIngredientRows(parent):[];
 labForm(parent?'Duplicate recipe · new version':'New recipe version',
 '<p class="muted small">Saved recipe versions are immutable. Duplicate a version to make a change.</p>'+
 labBlock('Formulation',field('Recipe name','title',parent?parent.title+' · revision':'Recipe V'+next)+labField('Reference meat weight (g)','referenceGrams',parent?.referenceGrams,'number','min="0.01" step="any"')+
 '<div class="full"><label>Ingredients</label><div id="lab-ingredients">'+(list.length?list:[{}]).map(labIngredientRow).join('')+'</div><button type="button" id="lab-add-ingredient">+ Add ingredient</button></div>'+
 area('Hypothesis / reason for this version','body','')),
 (v,form)=>{if(!v.title.trim())throw Error('Enter a recipe name.');const items=[...form.querySelectorAll('.lab-ingredient')].map(row=>Object.fromEntries([...row.querySelectorAll('[data-ing]')].map(el=>[el.dataset.ing,el.value.trim()]))).filter(x=>x.name||x.quantity||x.unit);
 if(!items.length||items.some(x=>!x.name||!x.quantity||!x.unit))throw Error('Enter an ingredient, quantity and unit for every row.');
 return ()=>{labTab='Recipes';storeProductRecord('recipe',null,{...v,title:v.title.trim(),version:next,parentRecipeId:parent?.id||'',ingredientItems:items,ingredients:items.map(x=>[x.name,x.quantity,x.unit].join(' | ')).join('\n'),projectId:pid})}},
 form=>{form.querySelector('#lab-add-ingredient').onclick=()=>form.querySelector('#lab-ingredients').insertAdjacentHTML('beforeend',labIngredientRow());form.addEventListener('click',e=>{if(e.target.closest('[data-lab-remove]'))e.target.closest('.lab-ingredient').remove()})});
}
function recipePanel(pid){
 const recipes=projectRecipes(pid).slice().sort((a,b)=>(Number(b.version)||0)-(Number(a.version)||0));
 return '<section class="lab-section">'+panelHead('Recipe library','recipe-new','+ New recipe')+'<p class="small muted">Create reusable formulations. A new version never replaces a previous recipe.</p>'+
 (recipes.length?'<div class="lab-recipe-grid">'+recipes.map(r=>'<article class="lab-recipe"><div class="lab-kicker">Version '+labLabel(r.version)+' · '+labBatches().filter(b=>b.recipeId===r.id).length+' experiments</div><h3>'+esc(r.title)+'</h3><p class="small muted">'+esc(r.body||'No hypothesis recorded')+'</p><p class="small">Reference meat: '+labLabel(r.referenceGrams,'Not recorded')+(r.referenceGrams?' g':'')+'</p><details><summary>View ingredients</summary>'+labIngredientTable(labIngredientRows(r))+'</details>'+labAction('Duplicate recipe','recipe-duplicate',r)+'</article>').join('')+'</div>':'<div class="lab-empty">No recipes yet. Add your baseline formulation to begin.</div>')+'</section>';
}
function labIngredientTable(items){return items.length?'<div class="table-wrap"><table class="lab-ingredient-table"><thead><tr><th>Ingredient</th><th>Quantity</th><th>Unit</th></tr></thead><tbody>'+items.map(x=>'<tr><td>'+labLabel(x.name)+'</td><td>'+labLabel(x.quantity)+'</td><td>'+labLabel(x.unit)+'</td></tr>').join('')+'</tbody></table></div>':'<p class="muted small">No ingredients recorded.</p>'}
function labPhotoData(value){return typeof value==='string'&&value.length<=185000&&/^data:image\/jpeg;base64,[A-Za-z0-9+/]+={0,2}$/.test(value)?value:''}
function labPhoto(b,slot){return productRecords('labPhoto').find(r=>r.id===b[slot+'PhotoId']&&r.batchId===b.id&&r.projectId===b.projectId)}
function labPhotoView(b,slot){const r=labPhoto(b,slot),src=labPhotoData(r?.imageData);return src?'<figure class="lab-photo"><img loading="lazy" src="'+esc(src)+'" alt="'+esc(slot)+' batch photo"><figcaption>'+esc(slot)+'</figcaption></figure>':''}
async function labCompressPhoto(file){
 if(!file||!file.size)return null;if(!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size>15*1024*1024)throw Error('Choose a JPG, PNG or WebP image under 15 MB.');
 const img=new Image(),url=URL.createObjectURL(file);try{await new Promise((ok,bad)=>{img.onload=ok;img.onerror=()=>bad(Error('Cannot read photo.'));img.src=url});
 const canvas=document.createElement('canvas');const ratio=Math.min(1,1000/Math.max(img.width,img.height));canvas.width=Math.max(1,Math.round(img.width*ratio));canvas.height=Math.max(1,Math.round(img.height*ratio));const ctx=canvas.getContext('2d');ctx.fillStyle='#fff';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(img,0,0,canvas.width,canvas.height);
 for(const q of [.78,.6,.42,.25]){const data=canvas.toDataURL('image/jpeg',q);if(labPhotoData(data))return data}throw Error('Photo is too detailed. Crop it or choose a smaller image.');
 }finally{URL.revokeObjectURL(url)}
}
function labDefaultName(){const max=Math.max(0,...labBatches().map(b=>Number((b.title||'').match(/^Experiment\s+(\d+)/i)?.[1])||0));return 'Experiment '+String(max+1).padStart(3,'0')}
function labBatchEditor(b={},recipeId=''){
 const pid=b.projectId||selectedProject;const recipes=projectRecipes(pid);const newBatch=!b.id;
 labForm(newBatch?'Create experiment':'Edit experiment · '+b.title,
 labBlock('Experiment',field('Experiment name','title',b.title||labDefaultName())+select('Stage','stage',testStages,b.stage||'Planned')+
 projectOptions('recipeId',recipes,b.recipeId||recipeId,'Recipe version')+field('Beef cut','cut',b.cut)+labField('Slice thickness (mm)','thicknessMm',b.thicknessMm,'number','min="0" step="any"')+
 labField('Raw meat (g)','rawGrams',b.rawGrams,'number','min="0" step="any"')+area('Recipe deviations / preparation notes','ingredients',b.ingredients)+
 (b.thickness&&!b.thicknessMm?'<p class="small muted full">Previous thickness note: '+esc(b.thickness)+'</p>':''))+
 labBlock('Marination',labField('Planned duration (hours)','marinateHours',b.marinateHours,'number','min="0" step="any"')+labField('Actual start','marinateStart',b.marinateStart,'datetime-local')+labField('Actual end','marinateEnd',b.marinateEnd,'datetime-local')+'<div class="lab-estimate full" id="lab-marinate-estimate"></div>','lab-blue')+
 labBlock('Dehydration',labField('Planned duration (hours)','dryHours',b.dryHours,'number','min="0" step="any"')+labField('Planned temperature (°F)','plannedDryTemp',b.plannedDryTemp,'number','min="0" step="any"')+labField('Actual temperature (°F)','dryTemp',b.dryTemp,'number','min="0" step="any"')+labField('Actual start','dryStart',b.dryStart,'datetime-local')+labField('Target end (optional)','dryTarget',b.dryTarget,'datetime-local')+labField('Actual end','dryEnd',b.dryEnd,'datetime-local')+area('Drying observations','drying',b.drying)+'<div class="lab-estimate full" id="lab-dry-estimate"></div>','lab-amber')+
 labBlock('Results & documentation',labField('Finished weight (g)','finishedGrams',b.finishedGrams,'number','min="0" step="any"')+'<div class="lab-estimate" id="lab-yield-estimate"></div>'+area('Final result / next change','body',b.body)+
 '<div class="field"><label for="lab-before-file">Before photo (optional)</label><input id="lab-before-file" type="file" accept="image/jpeg,image/png,image/webp">'+(b.beforePhotoId?'<p class="small muted">Existing photo retained unless replaced.</p>':'')+'</div><div class="field"><label for="lab-after-file">After photo (optional)</label><input id="lab-after-file" type="file" accept="image/jpeg,image/png,image/webp">'+(b.afterPhotoId?'<p class="small muted">Existing photo retained unless replaced.</p>':'')+'</div><p class="small muted full">Photos are compressed and stored in your protected workspace records, not published as public URLs.</p>'+batchChecklist(b))+
 '<p class="small muted">Experimental settings are documentation only. Sensory results do not establish food safety or shelf stability.</p>',
 async(v,form)=>{if(!v.title.trim())throw Error('Enter an experiment name.');if(!testStages.includes(v.stage))throw Error('Choose a valid stage.');
 for(const [start,end] of [['marinateStart','marinateEnd'],['dryStart','dryEnd'],['dryStart','dryTarget']])if(v[start]&&v[end]&&Date.parse(v[end])<Date.parse(v[start]))throw Error('End times must follow start times.');
 if(v.recipeId&&!recipes.some(r=>r.id===v.recipeId))throw Error('Select an existing recipe.');
 if(newBatch&&!v.recipeId)throw Error('Select a recipe version first. Create one in Recipes if needed.');
 if(b.recipeId&&v.recipeId!==b.recipeId)throw Error('An experiment keeps its original recipe. Create a new experiment for a different recipe.');
 const recipe=recipes.find(r=>r.id===v.recipeId);
 v.recipeName=b.recipeName||recipe?.title||'';v.recipeSnapshot=b.recipeSnapshot||(recipe?{title:recipe.title,version:recipe.version,referenceGrams:recipe.referenceGrams,ingredients:labIngredientRows(recipe)}:null);
 v.projectId=pid;v.title=v.title.trim();v.steps=[...form.querySelectorAll('#batch-steps li')].map(row=>({label:row.querySelector('label span').textContent,done:row.querySelector('input').checked}));
 const attachments=[];for(const slot of ['before','after']){const data=await labCompressPhoto(form.querySelector('#lab-'+slot+'-file').files[0]);if(data)attachments.push({slot,data})}
 return ()=>{labTab='Lab Board';saveLabBatch(b,v,newBatch?'Experiment created':'Experiment updated',attachments)}},
 form=>{enableChecklist();const update=()=>{const get=k=>form.querySelector('[name='+k+']')?.value;const m=labNum(get('marinateHours')),d=labNum(get('dryHours')),raw=labNum(get('rawGrams')),fin=labNum(get('finishedGrams'));
 form.querySelector('#lab-marinate-estimate').textContent='Actual duration: '+labDuration(get('marinateStart'),get('marinateEnd'),m);
 form.querySelector('#lab-dry-estimate').textContent='Actual duration: '+labDuration(get('dryStart'),get('dryEnd'),d)+(m!==null&&d!==null?' · Combined planned time '+(m+d)+' h':'');
 form.querySelector('#lab-yield-estimate').textContent='Yield: '+(raw>0&&fin!==null?labFmt(fin/raw*100,'%'):'Pending')};
 if(b.recipeId){const el=form.querySelector('[name=recipeId]');el.addEventListener('change',()=>{el.value=b.recipeId})}form.addEventListener('input',update);update()});
}
function labBatchCard(b){const score=labBatchScore(b);return '<article class="lab-batch-card '+(b.id===labSelected?'selected':'')+'" draggable="true" data-batch="'+esc(b.id)+'"><button type="button" class="lab-batch-select" data-action="lab-select" data-id="'+esc(b.id)+'" aria-pressed="'+(b.id===labSelected)+'"><strong>'+esc(b.title)+'</strong><span>'+labLabel(b.recipeName,'Recipe not linked')+'</span><span>'+labDuration(b.marinateStart,b.marinateEnd,b.marinateHours)+' · '+labDuration(b.dryStart,b.dryEnd,b.dryHours)+'</span><span>'+labLabel(b.dryTemp||b.plannedDryTemp,'—')+((b.dryTemp||b.plannedDryTemp)?'°F':'')+(score===null?'':' · '+labFmt(score,'/100'))+'</span></button></article>'}
function labMetric(label,value){return '<div><span class="lab-kicker">'+esc(label)+'</span><strong>'+value+'</strong></div>'}
function labBars(b){
 const tasters=labTasters(b).filter(r=>labScore(r)!==null);
 if(!tasters.length)return '<p class="muted small">No complete weighted evaluations yet.</p>';
 return labCriteria.map(([k,label])=>{const n=labAverage(tasters.map(r=>Number(r.sensory[k])));return '<div class="lab-bar"><span>'+esc(label)+'</span><div class="lab-track"><div style="width:'+n*10+'%"></div></div><strong>'+labFmt(n,'/10')+'</strong></div>'}).join('');
}
function labBatchDetail(b){
 const tasters=labTasters(b),score=labBatchScore(b);return '<section class="lab-detail"><div class="panel-title"><div><div class="lab-kicker">Selected experiment</div><h2>'+esc(b.title)+'</h2></div>'+labAction('Edit experiment','batch-edit',b)+'</div><div class="lab-metrics">'+
 labMetric('Recipe',labLabel(b.recipeName))+labMetric('Meat cut',labLabel(b.cut))+labMetric('Slice thickness',b.thicknessMm!==''&&labNum(b.thicknessMm)!==null?labLabel(b.thicknessMm)+' mm':labLabel(b.thickness))+labMetric('Marination',labDuration(b.marinateStart,b.marinateEnd,b.marinateHours))+labMetric('Drying duration',labDuration(b.dryStart,b.dryEnd,b.dryHours))+labMetric('Drying temperature',b.dryTemp?labLabel(b.dryTemp)+'°F actual':b.plannedDryTemp?labLabel(b.plannedDryTemp)+'°F planned':'Not recorded')+labMetric('Raw / finished weight',labLabel(b.rawGrams,'—')+' / '+labLabel(b.finishedGrams,'—')+' g')+labMetric('Yield',labFmt(labYield(b),'%'))+'</div>'+
 '<div class="lab-actions"><label for="lab-stage-select">Stage</label><select id="lab-stage-select" data-id="'+esc(b.id)+'">'+testStages.map(s=>'<option '+(s===b.stage?'selected':'')+'>'+s+'</option>').join('')+'</select>'+labAction('Evaluate','lab-evaluate-batch',b)+labAction('Export record','lab-export',b)+'</div>'+
 '<details><summary>Recipe snapshot & process record</summary>'+labIngredientTable(b.recipeSnapshot?.ingredients||[])+
 '<div class="lab-metrics">'+labMetric('Marination start',labLabel(b.marinateStart))+labMetric('Marination end',labLabel(b.marinateEnd))+labMetric('Drying start',labLabel(b.dryStart))+labMetric('Drying end',labLabel(b.dryEnd))+labMetric('Drying target',labLabel(b.dryTarget))+'</div><p class="lab-notes">'+labLabel(b.ingredients||b.drying,'No process observations')+'</p></details>'+
 '<div class="lab-photo-grid">'+labPhotoView(b,'before')+labPhotoView(b,'after')+'</div><h3>Result & next change</h3><p class="lab-notes">'+labLabel(b.body,'Not recorded')+'</p><hr><div class="panel-title"><h3>Tester feedback · '+tasters.length+'</h3><strong>'+labFmt(score,'/100')+'</strong></div>'+labBars(b)+'</section>';
}
function labBoard(batches,b){return '<section class="lab-section">'+panelHead('Jerky testing laboratory','batch-new','+ New experiment')+'<p class="small muted">Drag cards between stages or select a stage in the batch detail.</p><div class="lab-board">'+testStages.map((s,i)=>'<section class="lab-stage lab-stage-'+i+'" data-stage="'+s+'"><div class="lab-stage-head"><strong>'+s+'</strong><span>'+batches.filter(b=>b.stage===s).length+'</span></div>'+batches.filter(b=>b.stage===s).map(labBatchCard).join('')+(batches.some(b=>b.stage===s)?'':'<p class="small lab-stage-empty">No experiments</p>')+'</section>').join('')+'</div>'+(b?labBatchDetail(b):'<div class="lab-empty">Choose an experiment or create your first test batch.</div>')+'</section>'}
function labTesterEditor(b,r={}){
 if(!b)return;const existing=r.sensory&&labScore(r)!==null;
 labForm(existing?'Revise evaluation':'New R&D evaluation',
 '<p class="small muted">'+esc(b.title)+' · '+labLabel(b.recipeName)+'</p>'+field('Tester name','title',r.title)+
 '<div class="lab-score-head"><strong id="lab-score-total">0 / 100</strong><span class="small muted">Weighted sensory score</span><div class="lab-track"><div id="lab-score-fill" style="width:0%"></div></div></div>'+
 labCriteria.map(([k,label,w])=>'<div class="lab-slider"><label for="lab-score-'+k+'"><strong>'+esc(label)+'</strong> <span class="small muted">('+w+'%)</span><output id="lab-output-'+k+'">0/10</output></label><input id="lab-score-'+k+'" type="range" name="'+k+'" min="0" max="10" step="1" value="'+(existing?Number(r.sensory[k]):0)+'"></div>').join('')+
 area('Experiment observations','body',r.body)+'<label class="lab-confirm"><input type="checkbox" name="confirmed" required '+(existing?'checked':'')+'> I have assessed all six criteria, including any scores of zero.</label>'+
 (r.id&&!existing?'<p class="small muted">The original 1–5 taste/crunch scores will be retained as legacy feedback.</p>':''),
 v=>{if(!v.title.trim()||v.confirmed!=='on')throw Error('Enter the tester name and confirm all six criteria.');const sensory=Object.fromEntries(labCriteria.map(([k])=>[k,Number(v[k])]));if(labScore({sensory})===null)throw Error('Invalid scores.');
 return ()=>{if(r.id)labRevision('tastingRevision',r,'Evaluation revised');labPut('tasting',r,{title:v.title.trim(),body:v.body,batchId:b.id,projectId:b.projectId,sensory,scoringVersion:1,weightedScore:labScore({sensory})});labTab='Evaluation';labSelected=b.id;commit('Saved sensory evaluation · '+b.title)}},
 form=>{const update=()=>{const sensory=Object.fromEntries(labCriteria.map(([k])=>{const n=Number(form.querySelector('[name='+k+']').value);form.querySelector('#lab-output-'+k).textContent=n+'/10';return [k,n]}));const total=labScore({sensory});form.querySelector('#lab-score-total').textContent=labFmt(total,' / 100');form.querySelector('#lab-score-fill').style.width=total+'%'};form.addEventListener('input',update);update()});
}
function labBatchSelect(id,selected,batches,label){return '<div class="field"><label for="'+id+'">'+esc(label)+'</label><select id="'+id+'"><option value="">Choose experiment</option>'+batches.map(b=>'<option value="'+esc(b.id)+'" '+(b.id===selected?'selected':'')+'>'+esc(b.title)+'</option>').join('')+'</select></div>'}
function labEvaluation(batches,b){const tasters=b?labTasters(b):[];return '<section class="lab-section"><div class="panel-title"><h2>VORUEN R&amp;D Evaluation</h2>'+(b?labAction('+ Add tester','taster-new',b,'class="primary"'):'')+'</div>'+labBatchSelect('lab-eval-select',b?.id,batches,'Experiment')+(b?'<div class="lab-score-head"><strong>'+labFmt(labBatchScore(b),' / 100')+'</strong><span class="small muted">Average weighted score · '+tasters.filter(r=>labScore(r)!==null).length+' complete evaluations</span><div class="lab-track"><div style="width:'+(labBatchScore(b)||0)+'%"></div></div></div>'+labBars(b)+'<hr><h3>Individual tester evaluations</h3>'+(tasters.length?tasters.map(r=>'<article class="lab-taster"><div><strong>'+esc(r.title)+'</strong><p class="small muted">'+(labScore(r)===null?'Legacy feedback · taste '+labLabel(r.taste,'—')+'/5 · crunch '+labLabel(r.crunch,'—')+'/5':labFmt(labScore(r),'/100'))+'</p><p class="lab-notes">'+esc(r.body||'')+'</p></div>'+labAction('Open evaluation','taster-edit',r)+'</article>').join(''):'<p class="muted small">No tester feedback yet.</p>')+'<p class="small muted">Sensory scores do not verify product safety or shelf stability.</p>':'<div class="lab-empty">Create an experiment before evaluating it.</div>')+'</section>'}
function labCompareTable(batches){return '<div class="batch-compare"><table><thead><tr><th>Experiment / recipe</th><th>Marination</th><th>Drying</th><th>Temperature</th><th>Yield</th><th>Score</th><th>Result</th></tr></thead><tbody>'+batches.map(b=>'<tr><td>'+labAction(b.title,'lab-select',b)+'<p class="small muted">'+labLabel(b.recipeName)+'</p></td><td>'+labDuration(b.marinateStart,b.marinateEnd,b.marinateHours)+'</td><td>'+labDuration(b.dryStart,b.dryEnd,b.dryHours)+'</td><td>'+labLabel(b.dryTemp||b.plannedDryTemp,'—')+'</td><td>'+labFmt(labYield(b),'%')+'</td><td>'+labFmt(labBatchScore(b),'/100')+'</td><td>'+labLabel(b.body,'Pending')+'</td></tr>').join('')+'</tbody></table></div>'}
function labComparison(a,b){if(!a||!b||a.id===b.id)return '<p class="muted small">Select two different experiments.</p>';const rows=[['Recipe',x=>labLabel(x.recipeName)],['Meat cut',x=>labLabel(x.cut)],['Thickness (mm)',x=>labLabel(x.thicknessMm||x.thickness)],['Marination',x=>labDuration(x.marinateStart,x.marinateEnd,x.marinateHours)],['Drying',x=>labDuration(x.dryStart,x.dryEnd,x.dryHours)],['Temperature (°F)',x=>labLabel(x.dryTemp||x.plannedDryTemp)],['Yield',x=>labFmt(labYield(x),'%')],['Weighted score',x=>labFmt(labBatchScore(x),'/100')],...labCriteria.map(([k,l])=>[l,x=>labFmt(labAverage(labTasters(x).filter(t=>labScore(t)!==null).map(t=>Number(t.sensory[k]))),'/10')]),['Result',x=>labLabel(x.body)]];return '<div class="table-wrap"><table><thead><tr><th>Variable</th><th>'+esc(a.title)+'</th><th>'+esc(b.title)+'</th></tr></thead><tbody>'+rows.map(([l,f])=>'<tr><th>'+esc(l)+'</th><td>'+f(a)+'</td><td>'+f(b)+'</td></tr>').join('')+'</tbody></table></div><div class="lab-two"><div>'+labIngredientTable(a.recipeSnapshot?.ingredients||[])+'</div><div>'+labIngredientTable(b.recipeSnapshot?.ingredients||[])+'</div></div>'}
function labTrend(batches){
 const data=batches.slice().sort((a,b)=>String(a.created).localeCompare(String(b.created))).map(b=>({b,score:labBatchScore(b),crunch:labAverage(labTasters(b).filter(t=>labScore(t)!==null).map(t=>Number(t.sensory.crunch)))})).filter(x=>x.score!==null);
 if(!data.length)return '<p class="muted small">Complete evaluations to see experiment trends.</p>';
 const pts=(key,mult)=>data.map((x,i)=>(40+(data.length===1?270:i*540/(data.length-1)))+','+(180-x[key]*mult*1.5)).join(' ');
 return '<svg class="lab-trend" role="img" aria-label="Weighted score and crunch trend" viewBox="0 0 620 210"><g stroke="#deddd5" fill="none">'+[0,25,50,75,100].map(n=>'<path d="M40 '+(180-n*1.5)+' H580"/>').join('')+'</g><g font-size="11" fill="#565b56">'+[0,25,50,75,100].map(n=>'<text x="4" y="'+(184-n*1.5)+'">'+n+'</text>').join('')+'</g><polyline fill="none" stroke="#185740" stroke-width="3" points="'+pts('score',1)+'"/><polyline fill="none" stroke="#284f83" stroke-width="2" stroke-dasharray="5 4" points="'+pts('crunch',10)+'"/>'+data.map((x,i)=>{const cx=40+(data.length===1?270:i*540/(data.length-1));return '<circle cx="'+cx+'" cy="'+(180-x.score*1.5)+'" r="4" fill="#185740"><title>'+esc(x.b.title)+' · '+labFmt(x.score)+'</title></circle><circle cx="'+cx+'" cy="'+(180-x.crunch*15)+'" r="3" fill="#284f83"/>'}).join('')+'</svg><div class="lab-legend"><span>● Overall score</span><span>● Crunch ×10</span></div>';
}
function labHistory(batches,b){
 const revisions=b?db.reports.filter(r=>['batchRevision','tastingRevision'].includes(r.workspaceType)&&r.batchId===b.id):[];
 return '<section class="lab-section"><h2>Experiment history</h2><p class="small muted">Compare real saved results. No demonstration data is included.</p>'+labTrend(batches)+labCompareTable(batches)+'<hr><h3>Side-by-side comparison</h3><div class="lab-two">'+labBatchSelect('lab-compare-a',labCompareA,batches,'Experiment A')+labBatchSelect('lab-compare-b',labCompareB,batches,'Experiment B')+'</div>'+labComparison(batches.find(x=>x.id===labCompareA),batches.find(x=>x.id===labCompareB))+'<hr><h3>Revision log</h3>'+labBatchSelect('lab-history-select',b?.id,batches,'Experiment')+(b?'<div class="lab-actions">'+labAction('Export full experiment history','lab-export',b)+'</div>':'')+(revisions.length?revisions.map(r=>'<details class="lab-revision"><summary>'+esc(r.reason||r.body)+' · '+esc(stamp(r.created))+'</summary><pre>'+esc(JSON.stringify(r.snapshot,null,2))+'</pre></details>').join(''):'<p class="muted small">No previous revisions for this experiment.</p>')+'</section>';
}
function labWorkspace(p,batches){const b=batches.find(b=>b.id===labSelected)||batches[0];labSelected=b?.id||'';return '<section class="panel lab-workspace"><div class="lab-kicker">Research &amp; Development</div><h2>Jerky R&amp;D laboratory</h2><div class="lab-tabs" role="group" aria-label="R&D views">'+labTabs.map((t,i)=>btn(t,'lab-tab','class="lab-tab lab-tab-'+i+'" data-id="'+t+'" aria-pressed="'+(labTab===t)+'"')).join('')+'</div>'+({Recipes:()=>recipePanel(p.id),'Lab Board':()=>labBoard(batches,b),Evaluation:()=>labEvaluation(batches,b),History:()=>labHistory(batches,b)}[labTab]||(()=>labBoard(batches,b)))()+'</section>'}
function labExport(b){const related=db.reports.filter(r=>r.batchId===b.id&&r.projectId===b.projectId);download('voruen-experiment-'+b.id+'.json',JSON.stringify({experiment:b,recipe:projectRecipes(b.projectId).find(r=>r.id===b.recipeId)||b.recipeSnapshot,related,weightedScore:labBatchScore(b)},null,2),'application/json')}
document.addEventListener('click',e=>{const el=e.target.closest('button[data-action]');if(!el||!session||busy)return;const a=el.dataset.action,r=db.reports.find(x=>x.id===el.dataset.id);if(a==='lab-tab'){if(labTabs.includes(el.dataset.id)){labTab=el.dataset.id;render()}}else if(a==='lab-select'||a==='lab-evaluate-batch'){if(r?.workspaceType==='batch'&&r.projectId===selectedProject){labSelected=r.id;labTab=a==='lab-select'?'Lab Board':'Evaluation';render()}}else if(a==='recipe-new')recipeEditor();else if(a==='recipe-duplicate'&&r?.workspaceType==='recipe')recipeEditor(r);else if(a==='batch-new')labBatchEditor();else if(a==='batch-edit'&&r?.workspaceType==='batch')labBatchEditor(r);else if(a==='taster-new'&&r?.workspaceType==='batch')labTesterEditor(r);else if(a==='taster-edit'&&r?.workspaceType==='tasting'){const b=db.reports.find(x=>x.id===r.batchId&&x.workspaceType==='batch');if(b)labTesterEditor(b,r)}else if(a==='lab-export'&&r?.workspaceType==='batch')labExport(r)});
document.addEventListener('change',e=>{if(!session||busy)return;const el=e.target;if(el.id==='lab-stage-select'){const b=labBatches().find(b=>b.id===el.dataset.id);if(b&&testStages.includes(el.value)&&b.stage!==el.value)saveLabBatch(b,{stage:el.value},'Stage moved to '+el.value)}else if(el.id==='lab-eval-select'||el.id==='lab-history-select'){labSelected=el.value;render()}else if(el.id==='lab-compare-a'){labCompareA=el.value;render()}else if(el.id==='lab-compare-b'){labCompareB=el.value;render()}});
