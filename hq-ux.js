// VORUEN business workspace UX. Presentation only: existing storage, approval
// handlers, scheduler configuration, and workspace access remain unchanged.
(() => {
  const original={render, parent:v8Parent, product:v7ProductWorkspace, profile:v7Profile,
    openRecord:openWorkspaceRecord, homeEvents, resourceRows, reportCards, taskRows};
  const b=(label,action,key='',primary=false,extra='')=>v8Button(label,action,key,primary,extra);
  const button=(label,action,key='',extra='')=>btn(esc(label),action,'type="button" data-id="'+esc(key)+'" '+extra);
  const heading=(title,desc='',action='',label='',key='')=>'<header class="ux10-heading"><div><h1>'+esc(title)+'</h1>'+(desc?'<p class="muted">'+esc(desc)+'</p>':'')+'</div>'+(action?b(label,action,key,true):'')+'</header>';
  const sec=(title,content,actions='')=>'<section class="panel ux10-panel"><div class="ux10-sectionhead"><h2>'+esc(title)+'</h2>'+actions+'</div>'+content+'</section>';
  const collapse=(title,content)=>'<details class="panel ux10-disclosure"><summary>'+esc(title)+'</summary><div>'+content+'</div></details>';
  const no=(text)=>'<p class="ux10-empty muted">'+esc(text)+'</p>';
  const clip=(value,max=130)=>esc(String(value||'').length>max?String(value).slice(0,max-1)+'…':value||'');
  const navItem=(text,action,id='',active=false,tab='')=>button(text,action,id,'aria-pressed="'+active+'"'+(tab?' data-tab="'+esc(tab)+'"':''));
  const navMore=(items,active=false)=>'<details class="ux10-navmore"><summary'+(active?' class="ux10-current"':'')+'>More <span aria-hidden="true">▾</span></summary><div>'+items.join('')+'</div></details>';
  const nav=(label,items,more='')=>'<nav class="ux10-sectionnav" aria-label="'+esc(label)+'">'+items.join('')+more+'</nav>';
  const selectField=(label,id,rows,current)=>'<div class="field ux10-select"><label for="'+id+'">'+esc(label)+'</label><select id="'+id+'">'+rows.map(item=>{const [v,n]=Array.isArray(item)?item:[item,item];return '<option value="'+esc(v)+'" '+(String(current)===String(v)?'selected':'')+'>'+esc(n)+'</option>'}).join('')+'</select></div>';
  const link=(label,url)=>'<a class="ux10-link" target="_blank" rel="noopener noreferrer" href="'+esc(url)+'">'+esc(label)+'</a>';
  const metric=(name,value,detail,action,id='',ico='')=>'<button type="button" class="ux10-metric" data-action="'+esc(action)+'" data-id="'+esc(id)+'"><span class="ux10-metric-label">'+(ico?icon(ico):'')+esc(name)+'</span><strong>'+esc(value)+'</strong><small>'+esc(detail)+'</small></button>';
  const sortDue=(a,c)=>String(a.followup||a.due||'9999').localeCompare(String(c.followup||c.due||'9999'));
  let libraryMode='Reports', libraryQuery='', activityQuery='', activityLimit=25, inboxMode='Approvals', tasksQuery='', taskLimit=25, reportLimit=20, supplierProfileKey='';
  let lastPage='';
  const foodProject=()=>window.VoruenFoodUi?.currentProject()||v7CurrentFood();
  homeEvents=function(){return original.homeEvents().map(event=>event.kind==='suppliers'?{...event,action:'ux10-supplier-record'}:event.kind==='reports'&&event.action==='go-Reports'?{...event,action:'v7-open-report'}:event);};
  const apparelProject=()=>v8Products('Apparel').find(p=>p.id===selectedProject)||v8Products('Apparel')[0];
  const currentFoodResults=()=>v81FoodBatches().flatMap(batch=>(window.VoruenFoodUi?.samples(batch)||[]).map(sample=>({batch,sample,scores:window.VoruenFoodUi?.scores(sample)}))).filter(x=>x.scores).sort((a,c)=>(Date.parse(c.sample.created||c.batch.created)||0)-(Date.parse(a.sample.created||a.batch.created)||0));
  const foodResultsLink=(p,batch='',sample='')=>[p?.id||'',batch,sample].map(encodeURIComponent).join('|');

  function foodNav(p,active=''){
    if(!p)return '';
    return nav('Food development',[
      navItem('Testing','fd-tab',p.id,active==='Testing','Testing'),
      navItem('Results','fd-tab',p.id,active==='Results','Results'),
      navItem('Recipes','fd-tab',p.id,active==='Recipes','Recipes'),
      navItem('Suppliers','fd-tab',p.id,active==='Suppliers','Suppliers')
    ],navMore([
      ...[['Product plan','Overview'],['Linked partners','Partners'],['Tasks','Tasks'],['Samples & files','Files'],['Notes & decisions','Decisions']].map(([label,tab])=>navItem(label,'fd-more',p.id,false,tab)),
      b('Packaging partners','v8-companies','Packaging'), b('Market research','go-Intelligence'),b('+ Add food product','v8-add-product','Food')
    ],active==='More'));
  }
  function apparelNav(p,active='Products'){
    return nav('Apparel development',[
      navItem('Products','go-Apparel','',active==='Products'),
      navItem('Manufacturers','v8-companies','Apparel',active==='Manufacturers'),
      ...(p?[navItem('Samples & files','v8-files',p.id,active==='Samples')]:[])
    ],p?navMore([navItem('Product plan','ux10-open-product',p.id,false,'Overview'),navItem('Linked partners','ux10-open-product',p.id,false,'Partners'),
      navItem('Tasks','ux10-open-product',p.id,false,'Tasks'),navItem('Notes & decisions','ux10-open-product',p.id,false,'Decisions')],active==='More'):'');
  }
  function businessNav(active){
    return nav('Business operations',[
      navItem('Tasks','go-Tasks','',active==='Tasks'),
      navItem('Approvals','go-Inbox','',active==='Inbox'),
      navItem('Suppliers','go-Suppliers','',active==='Suppliers'),
      navItem('Library','go-Reports','',active==='Reports')
    ],navMore([b('Business overview','go-Business'),b('Communications','go-Communications'),b('All products','go-Projects'),b('Activity log','go-Activity')],['Communications','Projects','Activity'].includes(active)));
  }
  function agentNav(active){return nav('AI team',[navItem('Work overview','go-Agent','',active==='Agent'),navItem('Activity log','go-Activity','',active==='Activity')]);}

  // HOME: founder actions first, details and evidence below.
  function attention(){
    const groups=v7TaskGroups(db.tasks), dec=openDecisions(), companies=crmRecords().filter(due).sort(sortDue),
      mine=[...groups.overdue,...groups.today], tests=bizActiveBatches().filter(x=>['Ready to dry','Tasting'].includes(uxStage(x))||(Number.isFinite(uxTargetEpoch(x))&&uxTargetEpoch(x)<=Date.now()));
    const rows=[
      ...dec.map(t=>({title:t.title,detail:'Approval required',action:'edit-task',key:t.id,ico:'Inbox'})),
      ...tests.map(x=>({title:x.title,detail:v7LabPrimary(x)[0],action:'workspace-open',key:x.id,ico:'Projects'})),
      ...companies.map(s=>({title:s.name,detail:'Follow-up due · '+date(s.followup),action:'biz-profile',key:relationshipKey(s),ico:'Communications'})),
      ...mine.map(t=>({title:t.title,detail:t.due?'Task · '+date(t.due):'Task pinned today',action:'edit-task',key:t.id,ico:'Tasks'}))
    ];
    return sec('Needs attention',rows.length?'<div class="ux10-rows">'+rows.slice(0,5).map(x=>'<div class="ux10-row"><span class="ux10-rowicon">'+icon(x.ico)+'</span><div class="ux10-copy"><strong>'+esc(x.title)+'</strong><small>'+esc(x.detail)+'</small></div>'+b('Review',x.action,x.key)+'</div>').join('')+'</div><div class="ux10-foot">'+b('Approvals & follow-ups ('+(dec.length+companies.length)+')','go-Inbox')+b('My tasks ('+mine.length+')','go-Tasks')+'</div>':no('Nothing due or waiting for your attention.'),'<span class="ux10-count">'+rows.length+'</span>');
  }
  function updates(){
    const list=whatsNew().replace('Other updates','What’s new').replace('Full history','History').replace('Clear all (','Clear (');
    return '<section class="panel ux10-panel ux10-update-panel">'+list+'</section>';
  }
  function productCard(p){
    const st=v8ProductState(p), next=st.next, isfood=st.food;
    const summary=isfood?(st.active.length?st.active.length+' active test'+(st.active.length===1?'':'s'):st.planned.length?st.planned.length+' planned test'+(st.planned.length===1?'':'s'):'No active test')+' · '+st.recipes.length+' recipes':st.samples.length+' saved samples · '+st.links.length+' linked partners';
    return '<article class="panel ux10-product"><div class="ux10-producthead"><span class="ux10-product-icon">'+icon(isfood?'Food':'Apparel')+'</span><div class="ux10-copy"><small>'+esc(p.category)+'</small><h3>'+esc(p.title)+'</h3></div></div><p class="small muted">'+esc(summary)+'</p>'+
      '<div class="ux10-product-next"><span class="ux10-label">Next step</span><strong>'+esc(next.label)+'</strong><p>'+clip(next.desc,120)+'</p>'+(p.blocker?'<p class="ux10-blocker">Blocker: '+clip(p.blocker,120)+'</p>':'')+'</div>'+
      '<div class="ux10-actions">'+b(next.action==='workspace-open'?'Open test':next.label,next.action,next.id,true)+(isfood?b('Results','ux10-food-results',foodResultsLink(p)):b('Product plan','ux10-open-product',p.id,false,'data-tab="Overview"'))+'</div></article>';
  }
  function labCard(){
    const rows=currentFoodResults(),latest=rows[0], best=rows.reduce((a,x)=>!a||Number(x.scores.overallEnjoyment)>Number(a.scores.overallEnjoyment)?x:a,null);
    const categories=[['crunch','Crunch'],['brittleness','Brittleness'],['chewiness','Chewiness'],['stickiness','Stickiness'],['beefFlavor','Beef flavor'],['overallEnjoyment','Overall enjoyment']];
    const p=latest?projectsList().find(x=>x.id===latest.batch.projectId):foodProject();
    if(!latest) return sec('Latest sample evaluation',no('No six-category evaluations recorded yet.')+(v91Scored().length?collapse('Earlier weighted evaluations',v91LabCard()):''),p?b('View results','ux10-food-results',foodResultsLink(p)):'');
    return '<article class="panel ux10-panel ux10-labcard"><div class="ux10-sectionhead"><div><h2>Latest sample evaluation</h2><p class="small muted">'+esc(latest.batch.title) +' · '+esc(window.VoruenFoodUi.label(latest.sample))+'</p></div>'+b('View results','ux10-food-results',foodResultsLink(p,latest.batch.id,latest.sample.id))+'</div>'+
      '<div class="ux10-labgrid"><div class="ux10-labscore"><small>Overall enjoyment</small><strong>'+Number(latest.scores.overallEnjoyment)+'<span>/10</span></strong><p class="small muted">Best recorded enjoyment: '+Number(best.scores.overallEnjoyment)+'/10</p><p class="small muted">'+rows.length+' evaluated sample'+(rows.length===1?'':'s')+'</p></div><div class="ux10-scorebars">'+categories.map(([k,n])=>'<div><span>'+esc(n)+'</span><div class="ux10-bar"><i style="width:'+Number(latest.scores[k])*10+'%"></i></div><strong>'+Number(latest.scores[k])+'/10</strong></div>').join('')+'</div></div>'+
      (latest.sample.body?'<p class="ux10-result-note">'+clip(latest.sample.body,240)+'</p>':'')+
      (v91Scored().length?collapse('Earlier weighted evaluations',v91LabCard()):'')+'</article>';
  }
  function home(){
    const products=projectsList(), pref=businessPref(), m=v81Metrics(), active=v81FoodBatches().filter(x=>['Marinating','Ready to dry','Drying','Tasting'].includes(uxStage(x))), food=foodProject();
    const focus=products.find(p=>p.id===pref?.focusId), ordered=focus?[focus,...products.filter(p=>p.id!==focus.id)]:products;
    return '<div class="ux10-page ux10-home">'+heading('VORUEN HQ',date(today()))+
      (pref?.objective?'<div class="ux10-focus"><div><small>Current focus</small><strong>'+esc(pref.objective)+'</strong></div>'+b('Edit focus','biz-focus')+'</div>':'')+
      '<div class="ux10-metrics">'+metric('Co-packers',m.food.length,m.food.filter(s=>s.status!=='Not qualified').length+' open prospects','v81-stat','copackers','Suppliers')+metric('Qualified / sampling',m.qualified.length,'Saved supplier stages','v81-stat','qualified','Suppliers')+metric('Follow-ups due',m.followups.length,m.followups.filter(s=>s.followup<today()).length+' overdue','v81-stat','followups','Communications')+metric('Food tests',active.length+' active',m.completed.length+' reviewed',food?'v8-lab':'go-Food',food?.id||'','Food')+'</div>'+
      '<div class="ux10-home-grid">'+updates()+attention()+'</div>'+
      '<section class="ux10-section"><div class="ux10-sectionhead"><h2>Products</h2>'+b('+ Add product','product-new')+'</div><div class="ux10-product-grid">'+ordered.map(productCard).join('')+'</div></section>'+
      '<section class="ux10-section"><div class="ux10-sectionhead"><h2>Progress</h2>'+b('AI team','go-Agent')+'</div><div class="ux10-chart-grid">'+v91PipelineCard()+v91ActivityCard()+labCard()+'</div></section>'+
      collapse('Founder briefing · discovery, outreach & research',v8Briefing())+'</div>';
  }
  // SUPPLIERS: one search and view control; secondary filters tucked away.
  const savedViews=['All','Follow-ups due','Qualified / sampling','Quote not recorded','Shortlisted'];
  const supplierBase=()=>crmRecords().filter(s=>relationshipCategory==='All'||s.category===relationshipCategory);
  function supplierRowsNew(){
    const all=filteredSuppliers(),size=20,pagesCount=Math.max(1,Math.ceil(all.length/size));
    v7CrmPage=Math.max(0,Math.min(v7CrmPage,pagesCount-1));
    const rows=all.slice(v7CrmPage*size,(v7CrmPage+1)*size);
    if(!all.length)return no('No matching suppliers. Try removing filters or changing your search.')+b('Clear filters','ux10-reset-filters');
    if(boardMode)return uxCrmBoard(all);
    const pager=pagesCount>1?'<div class="v7-pager ux10-pager">'+button('Previous','v7-crm-prev','',' '+(!v7CrmPage?'disabled':''))+'<span>'+ (v7CrmPage*size+1)+'–'+Math.min((v7CrmPage+1)*size,all.length)+' of '+all.length+'</span>'+button('Next','v7-crm-next','',' '+(v7CrmPage>=pagesCount-1?'disabled':''))+'</div>':'';
    return '<div class="ux10-supplier-list">'+rows.map(s=>'<article class="ux10-supplier-row" data-v9-company="'+esc(relationshipKey(s))+'"><div class="ux10-company">'+avatar(s)+'<div class="ux10-copy"><strong>'+esc(s.name)+'</strong><small>'+esc(s.category)+' · '+clip(reach(s),80)+'</small><span class="ux10-company-state">'+status(s.status)+' '+(s.priority&&s.priority!=='Unassigned'?priorityMark(s):'')+'</span></div></div><div class="ux10-supplier-next"><small>Next action</small><p>'+clip(s.nextQuestion||s.capability||'Not recorded',145)+'</p></div><div class="ux10-supplier-quote"><small>Quote / MOQ</small><p>'+clip(s.moq||s.pilotMoq||'Not recorded',80)+'</p></div><div class="ux10-supplier-due"><small>Follow-up</small><p class="'+(due(s)?'danger':'')+'">'+(s.followup?esc(date(s.followup)):'Not set')+'</p></div>'+crmAction(s,'Open')+'</article>').join('')+'</div>'+pager;
  }
  supplierRows=supplierRowsNew;
  updateSupplierRows=function(){const el=$('#supplier-rows');if(el)el.innerHTML=supplierRowsNew();const count=$('#supplier-count');if(count)count.textContent=filteredSuppliers().length+' of '+supplierBase().length+' suppliers';};
  function supplierPage(){
    const scope=relationshipCategory, base=supplierBase(), isfood=scope==='Food', isapparel=scope==='Apparel';
    const active=filter!=='All'||priorityFilter!=='All';
    const newBtn=isfood?b('+ Add co-packer','new-supplier','',true):isapparel?b('+ Add manufacturer','v8-add-partner','Apparel',true):scope==='All'||scope==='Referrals'?b('+ Food supplier','new-supplier','',true)+b('+ Other partner','partner-new'):b('+ Add partner','v8-add-partner',scope,true);
    const views=[...new Set([...savedViews,v7CrmView])];
    const controls='<div class="ux10-crm-controls"><div class="field ux10-search"><label for="search">Search companies</label><input id="search" type="search" value="'+esc(query)+'" placeholder="Name, capability, contact…"></div>'+selectField('View','ux10-supplier-view',views,v7CrmView)+selectField('Category','ux-crm-category',partnerCategories,scope)+'</div>'+
      '<div class="ux10-crm-row"><span id="supplier-count" role="status" class="small muted">'+filteredSuppliers().length+' of '+base.length+' suppliers</span><div class="ux10-actions">'+tabs(['List','Board'],boardMode?'Board':'List','supplier-mode')+button('Reset filters','ux10-reset-filters')+'</div></div>'+
      '<details id="ux-crm-advanced" '+(active?'open':'')+'><summary>Advanced filters'+(active?' · active':'')+'</summary><div class="ux10-filter-grid">'+selectField('Priority','priority-filter',['All','A','B','C','Unassigned'],priorityFilter)+selectField('Stage / follow-up','filter',['All','Due',...buckets.map(([n])=>n),'Qualified / sampling',...statuses],filter)+'</div></details>';
    return '<div class="ux10-page">'+heading(isfood?'Food suppliers':isapparel?'Apparel manufacturers':v8Label(scope),base.length+' saved relationships · '+base.filter(due).length+' follow-ups due')+
      (isfood?foodNav(foodProject(),'Suppliers'):isapparel?apparelNav(apparelProject(),'Manufacturers'):businessNav('Suppliers'))+
      '<section class="panel ux10-panel"><div class="ux10-sectionhead"><h2>Directory</h2><div class="ux10-actions">'+newBtn+'</div></div>'+controls+'<div id="supplier-rows">'+supplierRowsNew()+'</div></section>'+
      collapse('Pipeline & follow-up analytics','<div class="visual-grid">'+pipelineDonut(manufacturers())+followupChart(base)+'</div>'+readiness(manufacturers()))+'</div>';
  }

  // TASKS: compact primary views; approval and assignment still require existing confirmation.
  const taskViews=['Open','Today','Overdue','Upcoming','Backlog','Decisions','Approved','Declined','Completed','All'];
  function taskMatch(t,g){
    return taskFilter==='Today'?g.today.includes(t):taskFilter==='Overdue'?g.overdue.includes(t):taskFilter==='Upcoming'?g.upcoming.includes(t):taskFilter==='Backlog'?g.backlog.includes(t):taskFilter==='All'||(taskFilter==='Completed'?t.done:taskFilter==='Decisions'?approvalState(t)==='Pending'&&!t.done:taskFilter==='Approved'?approvalState(t)==='Approved'&&!t.done:taskFilter==='Declined'?approvalState(t)==='Declined':!t.done&&approvalState(t)!=='Declined'&&approvalState(t)!=='Pending');
  }
  function taskRowsNew(ts){
    return ts.length?'<div class="ux10-tasklist">'+[...ts].sort((a,c)=>Number(a.done)-Number(c.done)||Number(approvalState(c)==='Pending')-Number(approvalState(a)==='Pending')||sortDue(a,c)).map(t=>'<article class="ux10-taskrow">'+(t.type==='Task'&&approvalState(t)==='Not requested'?'<input type="checkbox" aria-label="'+(t.done?'Reopen ':'Mark complete: ')+esc(t.title)+'" data-check="'+esc(t.id)+'" '+(t.done?'checked':'')+'> ':'<span class="ux10-task-icon">'+icon(t.type==='Decision'?'Inbox':'Tasks')+'</span>')+
    '<div class="ux10-copy"><strong class="'+(t.done?'done':'')+'">'+esc(t.title)+'</strong><div class="ux10-task-meta">'+approvalPill(t)+(t.owner&&t.owner!=='Unassigned'?'<small>'+esc(t.owner)+'</small>':'')+(t.due?'<small class="'+(!t.done&&t.due<today()?'danger':'')+'">Due '+esc(date(t.due))+'</small>':'')+(t.relationshipKey?'<small>'+esc(findRelationship(t.relationshipKey)?.name||'Unlinked company')+'</small>':'')+'</div>'+(t.notes?'<details class="ux10-tasknotes"><summary>Notes</summary><p>'+esc(t.notes)+'</p></details>':'')+'</div><div class="ux10-taskbuttons">'+b('Review','edit-task',t.id)+(!t.done&&approvalState(t)==='Approved'?b('Mark finished','finish-task',t.id):'')+(!t.done&&t.owner!=='AI team'&&['Not requested','Approved'].includes(approvalState(t))?'<details class="ux10-navmore"><summary aria-label="More task actions">•••</summary><div>'+b(t.focusDate===today()?'Unpin today':'Pin today','v7-pin-task',t.id)+'</div></details>':'')+'</div></article>').join('')+'</div>':no('No tasks in this view.');
  }
  taskRows=taskRowsNew;
  function filteredTasks(){let q=tasksQuery.trim().toLowerCase(),g=v7TaskGroups(db.tasks);return db.tasks.filter(t=>taskMatch(t,g)).filter(t=>!q||[t.title,t.notes,t.owner].join(' ').toLowerCase().includes(q)).sort((a,c)=>Number(a.done)-Number(c.done)||Number(approvalState(c)==='Pending')-Number(approvalState(a)==='Pending')||sortDue(a,c));}
  function taskContent(){const ts=filteredTasks();return '<p class="small muted">'+ts.length+' '+(ts.length===1?'task':'tasks')+'</p>'+taskRowsNew(ts.slice(0,taskLimit))+(ts.length>taskLimit?b('Show more tasks','ux10-more-tasks'):'');}
  function tasksPage(){return '<div class="ux10-page">'+heading('Tasks','','new-task','+ Add task')+businessNav('Tasks')+
    '<section class="panel ux10-panel"><div class="ux10-crm-controls"><div class="field ux10-search"><label for="ux10-task-search">Search tasks</label><input id="ux10-task-search" type="search" placeholder="Search tasks…" value="'+esc(tasksQuery)+'"></div>'+selectField('View','ux10-task-view',taskViews,taskFilter)+'</div><div class="ux10-quickfilters">'+['Open','Today','Decisions','Completed'].map(x=>navItem(x,'task-filter',x,taskFilter===x)).join('')+'</div><div id="ux10-task-results">'+taskContent()+'</div></section></div>';}

  function inboxPage(){
    const dec=openDecisions(), followups=crmRecords().filter(due).sort(sortDue);
    const body=inboxMode==='Approvals'?(dec.length?dec.map(itemTask).join(''):no('No approvals waiting for you.')):(followups.length?followups.map(itemSupplier).join(''):no('No follow-ups due.'));
    return '<div class="ux10-page">'+heading('Approvals & follow-ups')+businessNav('Inbox')+'<section class="panel ux10-panel"><div class="ux10-quickfilters">'+navItem('Approvals ('+dec.length+')','ux10-inbox-tab','Approvals',inboxMode==='Approvals')+navItem('Follow-ups ('+followups.length+')','ux10-inbox-tab','Follow-ups',inboxMode==='Follow-ups')+'</div>'+body+'</section>'+
      collapse('Approval & outreach policy','<p>Routine verified, nonconfidential messages and eligible follow-ups may be handled by the AI team (up to 25 combined per Pacific business day). Approving an internal task does not send an email or mark it completed. Confidential disclosures, purchases, commitments, agreements and meeting confirmations require specific founder approval. NDAs and contracts remain deferred.</p>')+'</div>';
  }

  // LIBRARY: report browsing is the default; files and brand assets have their own views.
  function resourceRowsNew(rows){return rows.length?'<div class="ux10-rows">'+rows.map(r=>'<article class="ux10-row ux10-resource"><span class="ux10-rowicon">'+icon('Reports')+'</span><div class="ux10-copy"><strong>'+esc(r.title)+'</strong><small>'+esc([r.itemType,r.version,r.specs,r.relationshipKey?findRelationship(r.relationshipKey)?.name:''].filter(Boolean).join(' · '))+'</small>'+(r.body?'<details><summary>Notes</summary><p class="biz-wrap">'+esc(r.body)+'</p></details>':'')+(safeUrl(r.url)?link('Open file',safeUrl(r.url)):'')+'</div>'+b('Edit','resource-edit',r.id)+'</article>').join('')+'</div>':no('No items saved in this view.');}
  resourceRows=resourceRowsNew;
  function reportCardsNew(rs){return rs.length?'<div class="ux10-rows">'+rs.map(r=>'<article class="ux10-row"><span class="ux10-rowicon">'+icon('Reports')+'</span><div class="ux10-copy"><strong>'+esc(r.title)+'</strong><small>'+esc(stamp(r.created))+' · '+(marketReport(r)?'Market research':'Operations')+'</small></div>'+b('Read','v7-open-report',r.id)+'<details class="ux10-navmore"><summary aria-label="Report actions">•••</summary><div>'+b('Download','download-report',r.id)+button('Delete','delete-report',r.id,'class="danger"')+'</div></details></article>').join('')+'</div>':no('No saved reports match this view.');}
  reportCards=reportCardsNew;
  function reportContent(){const q=libraryQuery.trim().toLowerCase(),rs=ordinaryReports().filter(r=>(reportFilter==='All'||(reportFilter==='Market'?marketReport(r):!marketReport(r)))&&(!q||[r.title,r.body].join(' ').toLowerCase().includes(q)));return '<p class="small muted">'+rs.length+' saved reports</p>'+reportCardsNew(rs.slice(0,reportLimit))+(rs.length>reportLimit?b('Show more reports','ux10-more-reports'):'');}
  function libraryPage(){
    const modes=['Reports','Product files','Brand assets'];
    let body='';
    if(libraryMode==='Reports')body='<div class="ux10-crm-controls"><div class="field ux10-search"><label for="ux10-library-search">Search reports</label><input id="ux10-library-search" type="search" placeholder="Search reports…" value="'+esc(libraryQuery)+'"></div></div><div class="ux10-crm-row">'+tabs(['All','Operations','Market'],reportFilter,'report-filter')+b('+ Create report','new-report','',true)+'</div><div id="ux10-report-results">'+reportContent()+'</div>';
    if(libraryMode==='Product files'){const resources=productRecords('resource').filter(r=>(libraryProject==='All'||(libraryProject==='General'?!r.projectId:r.projectId===libraryProject))&&(bizResourceType==='All'||r.itemType===bizResourceType));body='<div class="ux10-filter-grid">'+selectField('Project','library-project',[['All','All projects'],['General','General / unassigned'],...projectsList().map(p=>[p.id,p.title])],libraryProject)+selectField('Item type','biz-library-type',['All','Sample','Quote','File','Decision','Note'],bizResourceType)+'</div><div class="ux10-sectionhead"><p class="small muted">'+resources.length+' items</p>'+b('+ Add item','resource-new','',true)+'</div>'+resourceRowsNew(resources);}
    if(libraryMode==='Brand assets')body='<div class="ux10-brandasset"><img src="assets/voruen-logo.svg" alt="VORUEN logo"><div><strong>VORUEN brand logo</strong><p class="small muted">SVG vector asset</p><a class="ux10-link" href="assets/voruen-logo.svg" download>Download logo</a></div></div>';
    return '<div class="ux10-page">'+heading('Library','Research, product files and brand assets')+businessNav('Reports')+'<section class="panel ux10-panel"><div class="ux10-quickfilters">'+modes.map(x=>navItem(x,'ux10-library-tab',x,x===libraryMode)).join('')+'</div>'+body+'</section></div>';
  }
  function communicationsPage(){
    const pending=crmRecords().filter(due).sort(sortDue), events=v91Events().filter(e=>e.kind==='sent'), ts=openTasks().filter(emailTask);
    return '<div class="ux10-page">'+heading('Communications','Recorded supplier messages and follow-ups')+businessNav('Communications')+
      '<div class="ux10-crm-row ux10-callout"><div><strong>Gmail is the live inbox.</strong><p class="small muted">HQ shows recorded evidence and follow-up dates, not a live message count.</p></div><div class="ux10-actions">'+link('Open Gmail','https://mail.google.com/mail/#inbox')+link('Drafts','https://mail.google.com/mail/#drafts')+'</div></div>'+
      '<div class="ux10-two">'+sec('Follow-ups due ('+pending.length+')',pending.length?pending.slice(0,8).map(itemSupplier).join(''):no('No follow-ups due.'),b('All follow-ups','ux10-followups'))+
      sec('Latest recorded outbound',events.length?'<div class="ux10-rows">'+events.slice(0,8).map(e=>'<div class="ux10-row"><div class="ux10-copy"><strong>'+esc(e.name)+'</strong><small>'+esc(e.detail)+' · '+esc(v8Date(e.at))+'</small></div>'+b('View',e.action,e.record)+'</div>').join('')+'</div>':no('No dated outbound message evidence saved.'),b('All recent evidence','v8-evidence','sent'))+'</div>'+
      sec('Email-related tasks ('+ts.length+')',ts.length?taskRowsNew(ts.slice(0,8)):no('No open email-related tasks.'),b('All tasks','go-Tasks'))+
      sec('Contacts',no('Find contact information and communication history in each supplier profile.'),b('Supplier directory','go-Suppliers'))+
      collapse('Outreach policy','<p>Routine verified introductions, nonconfidential replies and eligible follow-ups may be sent automatically (25 combined per Pacific business day). Confidential disclosures, purchases, agreements, commitments, and meeting confirmations require specific founder approval. Review exceptions in Gmail.</p>')+'</div>';
  }
  function businessPage(){
    const dest=[['Tasks','Tasks',openTasks().length+' open tasks','Tasks'],['Approvals & follow-ups','Inbox',openDecisions().length+' approvals · '+crmRecords().filter(due).length+' follow-ups due','Inbox'],['Suppliers & partners','Suppliers',crmRecords().length+' saved relationships','Suppliers'],['Library','Reports',ordinaryReports().length+' reports · '+productRecords('resource').length+' product items','Reports'],['Communications','Communications','Recorded messages and follow-ups','Communications'],['All products','Projects',projectsList().length+' product projects','Projects'],['Activity log','Activity','Recorded workspace history','Activity']];
    return '<div class="ux10-page">'+heading('Business','')+businessNav('Business')+'<div class="ux10-directory">'+dest.map(([name,key,d,ico])=>'<button class="panel ux10-directoryitem" data-action="go-'+key+'"><span class="ux10-rowicon">'+icon(ico)+'</span><div><strong>'+esc(name)+'</strong><small>'+esc(d)+'</small></div><span aria-hidden="true">›</span></button>').join('')+'</div>'+sec('Business focus',no(businessPref()?.objective||'No current focus set.'),b('Edit focus','biz-focus'))+'</div>';
  }
  function apparelPage(){
    const ps=v8Products('Apparel'), companies=v8Companies('Apparel');
    return '<div class="ux10-page">'+heading('Apparel development',ps.length+' products · '+companies.length+' manufacturing partners','v8-add-product','+ Add product','Apparel')+apparelNav(apparelProject())+
      '<div class="ux10-product-grid">'+ps.map(p=>{const st=v8ProductState(p);return '<article class="panel ux10-product"><div class="ux10-producthead"><span class="ux10-product-icon">'+icon('Apparel')+'</span><div class="ux10-copy"><h3>'+esc(p.title)+'</h3><small>'+esc(p.developmentStage&&p.developmentStage!=='Not set'?p.developmentStage:'Stage not recorded')+'</small></div></div><p class="small muted">'+st.samples.length+' samples · '+st.links.length+' linked partners</p><div class="ux10-product-next"><span class="ux10-label">Next milestone</span><strong>'+esc(p.milestone||'Set a milestone')+'</strong>'+(p.blocker?'<p class="ux10-blocker">'+esc(p.blocker)+'</p>':'')+'</div><div class="ux10-actions">'+b('Product plan','ux10-open-product',p.id,true,'data-tab="Overview"')+b('Samples & files','v8-files',p.id)+'</div></article>'}).join('')+'</div>'+
      sec('Manufacturers',companies.length?'<div class="ux10-rows">'+[...companies].sort((a,c)=>Number(due(c))-Number(due(a))||sortDue(a,c)).slice(0,4).map(s=>'<article class="ux10-row"><div class="ux10-copy"><strong>'+esc(s.name)+'</strong><small>'+esc(s.status)+' · '+clip(s.nextQuestion||s.capability||'Next action not recorded',100)+'</small></div>'+crmAction(s,'Open')+'</article>').join('')+'</div>':no('No apparel manufacturers recorded yet.'),b('View all','v8-companies','Apparel'))+'</div>';
  }
  function agentPage(){
    const ev=recordedAgentResults(),queued=openTasks().filter(t=>approvalState(t)==='Approved'), latest=v8Latest(ordinaryReports())[0];
    return '<div class="ux10-page">'+heading('AI team','Saved evidence and approved work')+agentNav('Agent')+
      '<div class="ux10-metrics ux10-agentmetrics">'+metric('Verified today',ev.verified.length,'Saved verification evidence','v8-evidence','verified','Suppliers')+metric('Recorded outreach today',ev.sentToday.length,'Saved message IDs','v8-evidence','sent','Communications')+metric('Approved work',queued.length,'Pending completion','ux10-task-view-open','Approved','Tasks')+metric('Saved reply IDs',ev.replies,'Distinct IDs · all time','v8-evidence','replies','Inbox')+'</div>'+
      discoveryTargets()+
      '<section class="panel ux10-panel"><div class="ux10-sectionhead"><div><h2>Workflow responsibilities</h2><p class="small muted">Reference roles. Check ChatGPT Tasks for live schedules, runs and status.</p></div>'+link('Open ChatGPT Tasks','https://chatgpt.com/tasks')+'</div><div class="ux10-agent-grid">'+flows.map((w,i)=>'<article class="ux10-agentcard"><div class="ux10-rowicon">'+icon(w.ico)+'</div><h3>'+esc(w.name)+'</h3><p>'+esc(w.desc)+'</p><details><summary>Responsibilities</summary><ul>'+responsibilities[i].map(d=>'<li>'+esc(d)+'</li>').join('')+'</ul></details></article>').join('')+'</div></section>'+
      '<div class="ux10-two">'+sec('Approved work ('+queued.length+')',queued.length?taskRowsNew(queued.slice(0,5)):no('No approved work pending.'),b('View all','ux10-task-view-open','Approved'))+
      sec('Latest saved report',latest?'<p>'+esc(latest.title)+'</p><p class="small muted">'+esc(stamp(latest.created))+'</p>'+b('Read report','v7-open-report',latest.id):no('No saved reports yet.'),b('Library','go-Reports'))+'</div>'+
      collapse('Detailed outreach evidence',bizAIResults(true))+sec('Recent activity',activityRows(6),b('Full log','go-Activity'))+
      collapse('Permissions & safeguards','<ul><li>Allowed: research, draft and save verified records; eligible introductions, nonconfidential replies and follow-ups (25 combined per Pacific business day); request nonbinding quotes, pilot information and meeting availability.</li><li>Deferred: NDAs and contracts.</li><li>Specific founder approval: referral outreach and stale reintroductions; purchases, commitments, agreements, confidential recipes or processes, and meeting confirmations.</li><li>Founder: sample evaluation and supplier selection.</li></ul>')+'</div>';
  }
  function activityContent(){
    const q=activityQuery.trim().toLowerCase(), all=db.activity.filter(a=>!q||String(a.text||'').toLowerCase().includes(q));
    return '<p class="small muted">'+all.length+' saved activity entries</p>'+ (all.length?all.slice(0,activityLimit).map(a=>'<div class="ux10-row"><span class="activity-icon '+activityTone(a.text)[0]+'">'+icon(activityTone(a.text)[1])+'</span><div class="ux10-copy"><strong>'+esc(a.text)+'</strong><small>'+esc(stamp(a.created))+(a.actor==='founder_ui'?' · Founder interface':a.messageId?' · Saved message evidence':' · Source not labeled')+'</small></div></div>').join(''):no('No matching activity.'))+(all.length>activityLimit?b('Show more activity','ux10-more-activity'):'');
  }
  function activityPage(){return '<div class="ux10-page">'+heading('Activity log','Recorded changes')+agentNav('Activity')+'<section class="panel ux10-panel"><div class="field ux10-search"><label for="ux10-activity-search">Search activity</label><input type="search" id="ux10-activity-search" placeholder="Search activity…" value="'+esc(activityQuery)+'"></div><div id="ux10-activity-results">'+activityContent()+'</div></section></div>';}

  Object.assign(pages,{Overview:home,Apparel:apparelPage,Business:businessPage,Suppliers:supplierPage,Tasks:tasksPage,Inbox:inboxPage,Communications:communicationsPage,Reports:libraryPage,Agent:agentPage,Activity:activityPage});
  v8Parent=function(){return page==='Inbox'?'Business':original.parent();};
  v7ProductWorkspace=function(p){
    let html=original.product(p);
    // Food laboratory already owns its four tabs. Other product screens retain
    // every existing section, with consistent context links instead of duplicate nav.
    if(p.category==='Food'&&v7ProductTab==='Laboratory')return html;
    let context=p.category==='Food'?foodNav(p,'More'):p.category==='Apparel'?apparelNav(p,v7ProductTab==='Files'?'Samples':'More'):'';
    if(!context)return html;
    return '<div class="ux10-page ux10-productlegacy">'+html.replace(/<div class="v7-breadcrumb">[\s\S]*?<\/div>/,'').replace(/<nav class="v7-product-tabs"[^>]*>[\s\S]*?<\/nav>/,context)+'</div>';
  };
  // Open the actual record from updates, rather than routing new sample/photo
  // events to a comparison screen.
  openWorkspaceRecord=function(r){
    if(r&&['labObservation','labPhoto','batchRevision','tastingRevision'].includes(r.workspaceType)){const batch=productRecords('batch').find(x=>x.id===r.batchId);if(batch){if($('#modal').open)$('#modal').close();uxOpenBatch(batch);return;}}
    if(r?.workspaceType==='tasting'&&window.VoruenFoodUi){window.VoruenFoodUi.openResults(r.projectId,r.batchId,r.id);return;}
    return original.openRecord(r);
  };
  // Make company records scan-friendly while preserving full edit form, notes,
  // evidence and actions in the existing side sheet.
  v7Profile=function(s){original.profile(s);if(!s)return;supplierProfileKey=relationshipKey(s);const m=$('#modal');const sections=m.querySelectorAll('.v7-profile-section');if(sections[0]&&bizEvents(s).length<=3)sections[0].open=true;};
  // Context-aware labels and no duplicate global back/activity navigation.
  render=function(){
    const cameFrom=lastPage;
    if(page!==lastPage){if(page==='Tasks'){tasksQuery='';taskLimit=25;}if(page==='Reports'){libraryQuery='';reportLimit=20;if(reportFilter==='Market')libraryMode='Reports';} if(page==='Activity'){activityQuery='';activityLimit=25;} if(page==='Inbox'&&cameFrom!=='Inbox')inboxMode='Approvals';lastPage=page;}
    const existingView=$('#view'), priorRoute=existingView?.dataset.ux10Route;
    const expanded=new Set([...existingView?.querySelectorAll('details.ux10-disclosure[open],details.fd-details[open]')||[]].map(d=>d.querySelector('summary')?.textContent));
    original.render();
    if(!session||$('.shell').hidden)return;
    const toolsEl=$('#view .workspace-tools');if(toolsEl)toolsEl.remove();
    const title=$('#view h1')?.textContent;
    if(title&&$('#breadcrumb'))$('#breadcrumb').textContent=title;
    const view=$('#view');
    if(view){
      if(priorRoute===location.hash)for(const d of view.querySelectorAll('details.ux10-disclosure,details.fd-details'))if(expanded.has(d.querySelector('summary')?.textContent))d.open=true;
      view.dataset.ux10Route=location.hash;
    }
    if(page==='Projects'&&!selectedProject&&view&&!view.querySelector('.ux10-sectionnav'))view.insertAdjacentHTML('afterbegin',businessNav('Projects'));
    if(page==='Projects'&&selectedProject&&v7ProductTab==='Laboratory'&&view?.querySelector('.fd-header')){
      const label=labTab==='Recipes'?'Food / Recipes':labTab==='Evaluation'?'Food / Results':labTab==='History'?'Food / Compare':'Food / Testing';
      $('#breadcrumb').textContent=label;
    }
  };
  // Keep navigation and filtering local to UI state. No new mutations, permissions,
  // external messages, or automations.
  document.addEventListener('click',e=>{
    const el=e.target.closest('button[data-action]');if(!el||!session||busy||$('.shell').hidden)return;
    const a=el.dataset.action,k=el.dataset.id;
    if(['go-Reports','go-Intelligence'].includes(a)){libraryMode='Reports';libraryQuery='';reportLimit=20;}
    if(a==='task-filter'){taskLimit=25;}if(a==='report-filter'){reportLimit=20;}
  },true);
  document.addEventListener('click',e=>{
    const el=e.target.closest('button[data-action]');if(!el||!session||busy||$('.shell').hidden)return;
    const a=el.dataset.action,k=el.dataset.id;
    if(a==='ux10-food-results'){const [pid,batch,sample]=String(k||'').split('|').map(decodeURIComponent);if(pid)window.VoruenFoodUi?.openResults(pid,batch,sample);}
    else if(a==='ux10-supplier-record'){const s=findRelationship('supplier:'+k);if(s)v7Profile(s);}
    else if(a==='ux10-open-product')v7OpenProduct(k,el.dataset.tab||'Overview');
    else if(a==='ux10-reset-filters'){query='';filter='All';priorityFilter='All';v7CrmView='All';leadFilter='All';v7CrmPage=0;uxBoardLimits={};render();}
    else if(a==='ux10-task-view-open'){page='Tasks';taskFilter=taskViews.includes(k)?k:'Open';tasksQuery='';taskLimit=25;render();window.scrollTo(0,0);}
    else if(a==='ux10-more-tasks'){taskLimit+=25;const el=$('#ux10-task-results');if(el)el.innerHTML=taskContent();}
    else if(a==='ux10-inbox-tab'){inboxMode=k;render();}
    else if(a==='ux10-library-tab'){libraryMode=k;render();}
    else if(a==='ux10-more-reports'){reportLimit+=20;const el=$('#ux10-report-results');if(el)el.innerHTML=reportContent();}
    else if(a==='ux10-followups'){v8OpenCompanies('All','Follow-ups due');}
    else if(a==='ux10-more-activity'){activityLimit+=25;const el=$('#ux10-activity-results');if(el)el.innerHTML=activityContent();}
  });
  document.addEventListener('change',e=>{
    if(!session||busy||$('.shell').hidden)return;const el=e.target;
    if(el.id==='ux10-supplier-view'){v7CrmView=savedViews.includes(el.value)?el.value:'All';v7CrmPage=0;uxBoardLimits={};filter='All';priorityFilter='All';render();}
    else if(el.id==='ux10-task-view'){taskFilter=taskViews.includes(el.value)?el.value:'Open';taskLimit=25;render();}
  });
  document.addEventListener('input',e=>{
    if(!session||busy||$('.shell').hidden)return;const el=e.target;
    if(el.id==='ux10-task-search'){tasksQuery=el.value;taskLimit=25;const x=$('#ux10-task-results');if(x)x.innerHTML=taskContent();}
    else if(el.id==='ux10-library-search'){libraryQuery=el.value;reportLimit=20;const x=$('#ux10-report-results');if(x)x.innerHTML=reportContent();}
    else if(el.id==='ux10-activity-search'){activityQuery=el.value;activityLimit=25;const x=$('#ux10-activity-results');if(x)x.innerHTML=activityContent();}
  });
})();
