// V8: product-first founder workspace. Uses existing private records; no agent or schema changes.
const v8Divisions=['Food','Apparel'];
const v8Division=p=>v8Divisions.includes(p?.category)?p.category:'Business';
const v8Products=category=>projectsList().filter(p=>p.category===category);
const v8Companies=category=>crmRecords().filter(s=>s.category===category);
const v8Label=category=>category==='Food'?'Co-packers':category==='Apparel'?'Manufacturers':category==='Packaging'?'Packaging partners':'Suppliers & partners';
const v8Title=category=>category==='Food'?'Food development':category==='Apparel'?'Apparel development':'Business';
const v8Button=(label,action,id='',primary=false,extra='')=>btn(esc(label),action,'type="button" data-id="'+esc(id)+'" class="'+(primary?'primary':'v8-secondary')+'" '+extra);
const v8Short=(v,n=180)=>{const s=String(v||'');return esc(s.length>n?s.slice(0,n-1)+'…':s)};
const v8Date=v=>v&&Number.isFinite(Date.parse(v))?bizStamp(v):'Date not recorded';
const v8Latest=rows=>rows.slice().sort((a,b)=>Date.parse(b.at||b.created||0)-Date.parse(a.at||a.created||0));
function v8Parent(){
 if(page==='Projects'){const p=projectsList().find(p=>p.id===selectedProject);return v8Division(p)}
 if(page==='Suppliers')return v8Divisions.includes(relationshipCategory)?relationshipCategory:'Business';
 if(['Tasks','Reports','Communications'].includes(page))return 'Business';
 if(page==='Inbox')return 'Overview';
 if(page==='Activity')return 'Agent';
 return page;
}
function v8Navigate(dest){
 if(!Object.prototype.hasOwnProperty.call(pages,dest))return;
 if($('#modal').open)$('#modal').close();page=dest;selectedProject='';v7ProductId='';v7ProductTab='Overview';labSelected='';uxBatchOpen=false;
 if(dest==='Tasks')taskFilter='Open';if(dest==='Reports'){reportFilter='All';libraryProject='All';bizResourceType='All'}
 render();window.scrollTo(0,0);
}
function v8OpenCompanies(category='All',view='All'){
 page='Suppliers';selectedProject='';uxBatchOpen=false;v7CrmPage=0;uxBoardLimits={};v7CrmView=view;relationshipCategory=category;priorityFilter='All';leadFilter='All';filter='All';query='';boardMode=false;render();window.scrollTo(0,0);
}
function v8OpenLab(pid,tab='Lab Board'){if(!projectsList().some(p=>p.id===pid&&p.category==='Food'))return;if($('#modal').open)$('#modal').close();v7ProductId=pid;v7ProductTab='Laboratory';selectedProject=pid;page='Projects';labTab=tab;labSelected='';labCompareA='';labCompareB='';uxBatchOpen=false;render();window.scrollTo(0,0)}
function v8Evidence(){
 const now=Date.now(),since=now-7*86400000,inRange=x=>Number.isFinite(Date.parse(x))&&Date.parse(x)>=since&&Date.parse(x)<=now;
 const food=db.suppliers.filter(s=>s.leadType!=='Referral'),allVerified=food.filter(s=>s.discoveryVerifiedAt&&s.discoveryEvidence&&Number.isFinite(Date.parse(s.discoveryVerifiedAt)));
 const recentVerified=allVerified.filter(s=>inRange(s.discoveryVerifiedAt));
 const sent=recordedOutreach(),recentSent=sent.filter(x=>inRange(x.at));
 const incoming=new Map();for(const s of food)if(s.lastReplyMessageId&&!incoming.has(String(s.lastReplyMessageId)))incoming.set(String(s.lastReplyMessageId),s);
 const events=[];
 for(const s of allVerified)events.push({key:'verified:'+s.id,at:s.discoveryVerifiedAt,title:s.name+' · capability verification saved',detail:s.capability||s.discoveryEvidence,action:'biz-profile',id:'supplier:'+s.id,tag:'Discovery'});
 for(const s of db.suppliers)for(const [name,at,mid] of [['Introduction sent',s.sentAt,s.sentMessageId],['Follow-up sent',s.followupSentAt,s.followupSentMessageId],['Reply sent',s.replySentAt,s.replySentMessageId]])if(mid&&at&&Number.isFinite(Date.parse(at)))events.push({key:'message:'+mid,at,title:s.name+' · '+name,detail:s.nextQuestion||'Open the company record to review the next action.',action:'biz-profile',id:'supplier:'+s.id,tag:'Correspondence'});
 const seen=new Set(),ordered=v8Latest(events).filter(e=>{if(seen.has(e.key))return false;seen.add(e.key);return true});
 return {recentVerified,recentSent,incoming:[...incoming.values()],events:ordered,todayVerified:recentVerified.filter(s=>recordedToday(s.discoveryVerifiedAt)).length,todaySent:recentSent.filter(s=>recordedToday(s.at)).length};
}
function v8Briefing(){
 const e=v8Evidence(),todayTotal=e.todayVerified+e.todaySent,latest=e.events[0],drafts=e.incoming.filter(s=>s.replyDraftStatus&&s.replyDraftStatus!=='Sent'),newestReport=v8Latest(ordinaryReports())[0];
 const count=(v,label,caption,action,id)=>'<button type="button" class="v8-brief-stat" data-action="'+action+'" data-id="'+esc(id||'')+'"><strong>'+v+'</strong><span>'+esc(label)+'</span><small>'+esc(caption)+'</small></button>';
 return '<section class="v8-brief"><div class="v8-brief-head"><div><span class="v8-eyebrow">FOUNDER BRIEFING</span><h2>What’s happening with VORUEN</h2></div>'+v8Button('AI team results','go-Agent')+'</div><p class="v8-brief-summary">'+(todayTotal?e.todayVerified+' supplier verifications and '+e.todaySent+' outbound messages recorded today.':'No dated supplier verification or outbound message saved today.')+(latest?' Latest evidence: '+v8Short(latest.title,135)+'.':'')+'</p><div class="v8-brief-stats">'+count(e.recentVerified.length,'Supplier verifications','Last 7 days','v8-evidence','verified')+count(e.recentSent.length,'Outbound messages','Last 7 days','v8-evidence','sent')+count(e.incoming.length,'Suppliers with reply evidence','Saved records · all time','v8-evidence','replies')+'</div>'+
 (latest?'<div class="v8-brief-latest"><div><span class="v8-eyebrow">LATEST RECORDED ACTIVITY · '+v8Date(latest.at)+'</span><strong>'+esc(latest.title)+'</strong><p>'+v8Short(latest.detail)+'</p></div>'+v8Button('View company',latest.action,latest.id)+'</div>':'<p class="v8-brief-note">No dated evidence yet. Supplier discovery and communications will appear here as they are saved.</p>')+
 (e.events.length>1?'<details class="v8-brief-more"><summary>More recent supplier activity</summary>'+e.events.slice(1,5).map(x=>'<div class="v8-brief-latest"><div><span class="v8-eyebrow">'+esc(x.tag)+' · '+v8Date(x.at)+'</span><strong>'+esc(x.title)+'</strong><p>'+v8Short(x.detail)+'</p></div>'+v8Button('View company',x.action,x.id)+'</div>').join('')+'</details>':'')+(drafts.length?'<p class="v8-brief-note">'+drafts.length+' supplier reply records have a draft status other than Sent. Review the saved status before taking action.</p>':'')+
 (newestReport?'<div class="v8-brief-report"><span>Latest saved report: '+v8Short(newestReport.title,100)+'</span>'+v8Button('Read report','v7-open-report',newestReport.id)+'</div>':'')+
 '<p class="v8-brief-note">Based on saved HQ evidence, including possible manual work. Not live Gmail or scheduler totals. Reply receipt dates are unavailable. <span id="v8-brief-sync">'+esc(homeSyncText())+'</span></p></section>';
}
function v8ProductState(p){
 const food=p.category==='Food',batches=productRecords('batch').filter(b=>b.projectId===p.id),recipes=projectRecipes(p.id),active=batches.filter(b=>['Marinating','Ready to dry','Drying','Tasting'].includes(uxStage(b))),planned=batches.filter(b=>uxStage(b)==='Planned'),b=v8Latest(active.length?active:planned)[0],links=projectLinks(p).map(findRelationship).filter(Boolean),samples=productRecords('resource').filter(r=>r.projectId===p.id&&r.itemType==='Sample');
 const next=food?(b?{label:v7LabPrimary(b)[0],action:'workspace-open',id:b.id,desc:b.title+' · '+uxStage(b)+' · '+bizTarget(b)}:!recipes.length?{label:'Create first recipe',action:'v8-recipe',id:p.id,desc:'Save a formulation before creating a test.'}:{label:'Start a new test',action:'v7-experiment-product',id:p.id,desc:'Choose a saved recipe and plan your next batch.'}):{label:'Review manufacturers',action:'v8-companies',id:p.category,desc:links.length?'Review linked partners, quotes and samples.':'Browse manufacturers for this product category.'};
 return {food,batches,recipes,active,planned,links,samples,next};
}
function v8ProductCard(p){
 const s=v8ProductState(p),next=s.next;return '<article class="v8-product-card"><div class="v8-product-head"><div class="v8-product-symbol '+(s.food?'food':'apparel')+'">'+(s.food?'<svg viewBox="0 0 40 40" fill="none" aria-hidden="true"><path d="M16 7h8m-6 0v12L8 32h24L22 19V7" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/><path d="M13 27h14" stroke="currentColor" stroke-width="2"/></svg>':'<svg viewBox="0 0 40 40" fill="none" aria-hidden="true"><path d="M7 24c0-9 6-15 14-15 8 0 14 6 14 15H7zm0 0c-3 2-5 5-5 7h15l9-7M21 9v15" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>')+'</div><div><span class="v8-eyebrow">'+esc(p.category)+'</span><h3>'+esc(p.title)+'</h3><p class="small muted">'+esc(p.developmentStage&&p.developmentStage!=='Not set'?p.developmentStage:'Development stage not set')+'</p></div>'+v8Button('Open product','product-open',p.id)+'</div><div class="v8-product-next"><span class="v8-eyebrow">NEXT ACTION</span><strong>'+esc(next.label)+'</strong><p>'+esc(next.desc)+'</p>'+(p.milestone?'<p class="small muted">Milestone: '+v8Short(p.milestone)+'</p>':'')+(p.blocker?'<p class="v8-blocker">Blocker: '+v8Short(p.blocker)+'</p>':'')+'</div><div class="v8-product-actions">'+v8Button(next.action==='workspace-open'?'Continue test':next.label,next.action,next.id,true)+(s.food?v8Button('Recipes','v8-recipes',p.id)+v8Button('All tests','v8-lab',p.id)+v8Button('Co-packers','v8-companies','Food'):v8Button('Samples & files','v8-files',p.id))+'</div><div class="v8-product-meta">'+(s.food?s.recipes.length+' recipes · '+s.batches.length+' tests':s.samples.length+' saved samples')+' · '+s.links.length+' explicitly linked partners</div></article>';
}
function v8Attention(){
 const groups=v7TaskGroups(db.tasks),tasks=[...groups.overdue,...groups.today],decisions=openDecisions(),companies=crmRecords().filter(due).sort((a,b)=>String(a.followup).localeCompare(String(b.followup))),ready=bizActiveBatches().filter(b=>uxStage(b)==='Ready to dry'||uxStage(b)==='Tasting'||(Number.isFinite(uxTargetEpoch(b))&&uxTargetEpoch(b)<=Date.now()));
 const total=tasks.length+decisions.length+companies.length+ready.length;
 const line=(kind,title,detail,action,id,label)=>'<div class="v8-attention-row"><span class="v8-attention-icon">'+icon(kind)+'</span><div><strong>'+esc(title)+'</strong><p class="small muted">'+v8Short(detail)+'</p></div>'+v8Button(label,action,id)+'</div>';
 return '<section class="v8-section v8-attention"><div class="v8-section-head"><div><h2>Things that need you</h2><p class="small muted">'+(total?total+' recorded items to review':'No overdue, due-today or ready-to-review items recorded')+'</p></div>'+v8Button('All approvals & follow-ups','go-Inbox')+'</div>'+
 decisions.slice(0,3).map(t=>line('Inbox',t.title,'Approval needed','edit-task',t.id,'Review')).join('')+
 ready.slice(0,3).map(b=>line('Projects',b.title,uxStage(b)+' · '+(uxStage(b)==='Tasting'?'Record tasting results':uxStage(b)==='Ready to dry'?'Start drying when prepared':'Planned target reached; check actual batch'),'workspace-open',b.id,'Open test')).join('')+
 companies.slice(0,4).map(s=>line('Suppliers',s.name,s.nextQuestion||'Follow-up due '+date(s.followup),'biz-profile',relationshipKey(s),'Review company')).join('')+
 tasks.slice(0,4).map(t=>'<div class="v8-task">'+v7TaskLine(t)+'</div>').join('')+
 (!total?'<p class="v8-empty">You can focus on product development. Upcoming and unscheduled tasks are still available in My tasks.</p>':'')+
 '<div class="v8-attention-footer">'+v8Button('My tasks','go-Tasks')+v8Button('+ Add task','new-task')+'</div></section>';
}
function v8Home(){
 const products=projectsList(),pref=businessPref(),focus=products.find(p=>p.id===pref?.focusId),ordered=focus?[focus,...products.filter(p=>p.id!==focus.id)]:products;
 return '<header class="v8-home-header"><div><span class="v8-eyebrow">'+date(today())+'</span><h1>Your business today.</h1><p>Build your products. Move your business forward.</p></div>'+v8Button('My tasks','go-Tasks')+'</header>'+v8Briefing()+
 '<section class="v8-section"><div class="v8-section-head"><div><h2>Your products</h2><p class="small muted">'+(pref?.objective?'Current focus: '+v8Short(pref.objective):'Pick up where you left off.')+'</p></div>'+v8Button('+ Add product','product-new')+'</div><div class="v8-products">'+ordered.map(v8ProductCard).join('')+'</div></section>'+v8Attention()+
 '<details class="panel v8-update-log"><summary>Other saved updates · '+unreadHomeEvents().length+' unread</summary>'+whatsNew()+'</details>';
}
function v8DivisionPage(category){
 const food=category==='Food',products=v8Products(category),companies=v8Companies(category),dueRows=companies.filter(due).sort((a,b)=>a.followup.localeCompare(b.followup)),promising=companies.filter(s=>['Qualified','Sample stage','Responded'].includes(s.status)),ordered=[...new Map([...dueRows,...promising,...companies].map(s=>[relationshipKey(s),s])).values()].slice(0,5);
 const add=food?'new-supplier':'v8-add-partner',newProduct='v8-add-product',files=productRecords('resource').filter(r=>products.some(p=>p.id===r.projectId));
 const packaging=food?crmRecords().filter(s=>s.category==='Packaging'):[];
 return '<header class="v8-home-header"><div><span class="v8-eyebrow">VORUEN / '+category.toUpperCase()+'</span><h1>'+v8Title(category)+'</h1><p>'+(food?'Recipes, experiments, co-packers and packaging.':'Designs, manufacturers, samples and materials.')+'</p></div>'+v8Button('+ Add product',newProduct,category,true)+'</header><section class="v8-section"><div class="v8-section-head"><h2>Products you are building</h2></div><div class="v8-products">'+products.map(v8ProductCard).join('')+'</div></section>'+
 '<section class="v8-section v8-company-section"><div class="v8-section-head"><div><h2>'+v8Label(category)+'</h2><p class="small muted">'+companies.length+' category-matched companies · '+dueRows.length+' follow-ups due. Product-specific links are tracked separately.</p></div>'+v8Button('View all '+v8Label(category).toLowerCase(),'v8-companies',category,true)+'</div>'+
 (ordered.length?ordered.map(s=>'<div class="v8-company-row"><div><strong>'+esc(s.name)+'</strong><p class="small muted">'+esc(s.status)+' · '+v8Short(s.nextQuestion||s.capability||'Next action not recorded')+'</p></div>'+crmAction(s,'View company')+'</div>').join(''):'<p class="v8-empty">No '+v8Label(category).toLowerCase()+' saved in this category yet.</p>')+
 '<div class="v8-product-actions">'+v8Button(food?'+ Add co-packer':'+ Add manufacturer',add,category)+(food?v8Button('Packaging partners ('+packaging.length+')','v8-companies','Packaging'):'')+'</div></section>'+
 '<section class="v8-section"><div class="v8-section-head"><h2>'+(food?'Research, packaging & samples':'Designs, samples & materials')+'</h2></div>'+(files.length?resourceRows(v8Latest(files).slice(0,5)):'<p class="v8-empty">Save samples, files, quotes and decisions within each product.</p>')+
 '<div class="v8-product-actions">'+products.map(p=>v8Button(p.title+' files','v8-files',p.id)).join('')+(food?v8Button('Market research','go-Intelligence'):'')+'</div></section>';
}
function v8Business(){return '<header class="v8-home-header"><div><span class="v8-eyebrow">SHARED OPERATIONS</span><h1>Business</h1><p>Everything that supports your products.</p></div>'+v8Button('Edit business focus','biz-focus')+'</header><div class="v8-business-grid">'+[['My tasks','Tasks','Personal priorities and all tasks'],['All suppliers & partners','Suppliers','Shared company directory'],['Brand assets & documents','Reports','Research, notes and files'],['All products','Projects','View or add products in every category'],['Approvals & follow-ups','Inbox','Decisions needing your attention'],['Communications','Communications','Saved email-related tasks and follow-ups'],['Activity history','Activity','Full workspace record of changes']].map(([label,key,desc])=>'<button type="button" class="v8-business-link" data-action="go-'+key+'"><span>'+icon(key)+'</span><strong>'+esc(label)+'</strong><small>'+esc(desc)+'</small></button>').join('')+'</div>'}
function v8EvidenceDialog(kind){const e=v8Evidence(),m=$('#modal');let title,rows;
 if(kind==='verified'){title='Supplier verifications · last 7 days';rows=e.recentVerified.map(s=>({title:s.name,desc:v8Date(s.discoveryVerifiedAt)+' · '+(s.capability||s.discoveryEvidence||''),action:'biz-profile',id:'supplier:'+s.id}))}
 else if(kind==='sent'){title='Recorded outbound messages · last 7 days';rows=e.recentSent.map(x=>{const s=db.suppliers.find(s=>s.name===x.name);return {title:x.name,desc:x.type+' · '+v8Date(x.at),action:s?'biz-profile':'v8-close-to-activity',id:s?'supplier:'+s.id:''}})}
 else{title='Suppliers with saved reply evidence';rows=e.incoming.map(s=>({title:s.name,desc:'Receipt date not saved · '+(s.nextQuestion||s.status||''),action:'biz-profile',id:'supplier:'+s.id}))}
 m.innerHTML='<div class="dialog-body"><h2 id="dialog-title">'+esc(title)+'</h2><p class="small muted">Saved HQ evidence only. Open individual records for context.</p>'+(rows.length?rows.map(r=>'<div class="v8-company-row"><div><strong>'+esc(r.title)+'</strong><p class="small muted">'+v8Short(r.desc,300)+'</p></div>'+v8Button('View',r.action,r.id)+'</div>').join(''):'<p class="v8-empty">No matching evidence saved.</p>')+'<div class="dialog-actions">'+btn('Close','close')+'</div></div>';if(!m.open)m.showModal();
}
document.addEventListener('click',e=>{const el=e.target.closest('button[data-action]');if(!el||!session||busy||$('.shell').hidden)return;const a=el.dataset.action,k=el.dataset.id;
 if(a==='v8-companies')v8OpenCompanies(k||'All');else if(a==='v8-recipes')v8OpenLab(k,'Recipes');else if(a==='v8-lab')v8OpenLab(k);else if(a==='v8-files')v7OpenProduct(k,'Files');else if(a==='v8-recipe'){v8OpenLab(k,'Recipes');uxRecipeThenBatch=true;recipeEditor()}else if(a==='v8-evidence')v8EvidenceDialog(k);else if(a==='v8-add-product')productEditor({category:k});else if(a==='v8-add-partner')partnerEditor({category:k});else if(a==='v8-close-to-activity')v8Navigate('Activity');
});
