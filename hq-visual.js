// V9 presentation preferences and keyboard interactions; no business record mutations.
let v9Theme='light';
try{if(localStorage.getItem('voruen-hq-appearance-v9')==='dark')v9Theme='dark'}catch{}
function v9ApplyTheme(){
 const shell=$('.shell');if(!shell)return;shell.dataset.v9Theme=v9Theme;
 const toggle=shell.querySelector('[data-action="v9-theme"]');if(toggle){const dark=v9Theme==='dark';toggle.setAttribute('aria-pressed',String(dark));toggle.setAttribute('aria-label',dark?'Switch to light mode':'Switch to dark mode');toggle.title=dark?'Switch to light mode':'Switch to dark mode';}
}
function v9ToggleTheme(){v9Theme=v9Theme==='dark'?'light':'dark';try{localStorage.setItem('voruen-hq-appearance-v9',v9Theme)}catch{}v9ApplyTheme()}
function v9BindSearch(modal,input){
 const results=()=>Array.from(modal.querySelectorAll('.v7-search-result'));
 const move=(step)=>{const rows=results();if(!rows.length)return;const current=rows.indexOf(document.activeElement);rows[current===-1?(step>0?0:rows.length-1):(current+step+rows.length)%rows.length].focus()};
 const handler=e=>{if(!modal.querySelector('.v7-search'))return;
 if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();move(e.key==='ArrowDown'?1:-1)}
 else if(e.key==='Enter'&&e.target===input){const first=results()[0];if(first){e.preventDefault();first.click()}}};
 modal.onkeydown=handler;
}
document.addEventListener('click',e=>{
 const button=e.target.closest('button[data-action]');if(!button||!session||busy||$('.shell').hidden)return;
 if(button.dataset.action==='v9-theme')v9ToggleTheme();
 if(button.dataset.action==='v9-switch'){const switcher=$('#hq-switch');if(switcher)switcher.click()}
});

function v9HighlightCompany(key){for(const row of document.querySelectorAll('.shell [data-v9-company]')){if(row.dataset.v9Company===key)row.dataset.v9Selected='true';else delete row.dataset.v9Selected}}
function v9ClearCompany(){for(const row of document.querySelectorAll('.shell [data-v9-selected]'))delete row.dataset.v9Selected}
document.addEventListener('close',e=>{if(e.target.id==='modal'&&(!e.target.open||!e.target.querySelector('.v7-profile')))v9ClearCompany()},true);
document.addEventListener('click',e=>{if(e.target.closest('#modal button[data-action]')&&!$('#modal').querySelector('.v7-profile'))v9ClearCompany()});
