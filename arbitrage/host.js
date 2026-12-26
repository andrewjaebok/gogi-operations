/* A signed-in workspace view. The iframe gets sanitized paper summaries only. */
(()=>{
'use strict';
const picker=document.getElementById('hq-choice'),button=document.getElementById('arb-mac-link');
if(!picker||!button)return;
const initial=new URL(location.href);
let legacy=initial.searchParams.get('edition')==='10'||/^#mac=[0-9a-f]{64}$/.test(initial.hash);
const pairing=initial.hash.match(/^#(mac11|mac)=([0-9a-f]{64})$/);
let digest=initial.searchParams.get('arbitrage')==='open'&&pairing?pairing[2]:'';
if(digest)legacy=pairing[1]==='mac';
if(digest){initial.hash='';history.replaceState(history.state,'',initial)}
let waiting=initial.searchParams.get('arbitrage')==='open',frame=null,owner=null,epoch=0;
const dialog=document.createElement('dialog');
dialog.id='arbitrage-mac-hq';
dialog.setAttribute('aria-label','Arbitrage HQ');
dialog.style.cssText='background:#0d1117;color:#ebf1f5;width:100%;height:100%;height:100dvh;max-height:100dvh;max-width:100vw;border:0;padding:0;margin:0;overscroll-behavior:contain';
document.body.appendChild(dialog);
function eligible(){return Boolean(typeof session!=='undefined'&&session?.user?.id&&!picker.hidden)}
function close(){
  ++epoch;owner=null;digest='';waiting=false;
  if(dialog.open)dialog.close();
  dialog.replaceChildren();frame=null;
  const u=new URL(location.href);
  if(u.searchParams.get('arbitrage')==='open'){u.searchParams.delete('arbitrage');u.searchParams.delete('edition');legacy=false;history.replaceState(history.state,'',u)}
}
function guard(t){
 if(!eligible()||!dialog.open||!frame||owner!==session.user.id||t!==epoch)throw new Error('Inactive HQ session');
}
async function call(verb,body,short=false){
 const ticket=epoch;guard(ticket);
 const auth=await token();guard(ticket);
 const fields=short?'id,device_hash,received_at':'id,device_hash,received_at,snapshot';
 const data=await request('/rest/v1/'+(legacy?'arbitrage_hq_mac_v1':'arbitrage_hq_mac_v11')+'?id=eq.1&select='+fields,verb,body,auth);
 guard(ticket);
 return data
}
async function read(known){
 const ticket=epoch;
 let rows=await call('GET',undefined,Boolean(known));guard(ticket);
 if(!rows?.length)return {denied:true};
 if(known&&rows[0].received_at&&known===rows[0].received_at&&!digest)return {same:true};
 if(known){rows=await call('GET');guard(ticket)}
 const x=rows[0];
 if(!x)return {denied:true};
 if(x.device_hash===digest)digest='';
 return {paired:!!x.device_hash,when:x.received_at,summary:x.snapshot,
         code:digest?digest.slice(0,8).toUpperCase():'',id:x.device_hash?.slice(0,8).toUpperCase()||''};
}
async function pair(){
 const ticket=epoch;guard(ticket);
 if(!digest||!confirm('Connect only if Terminal shows '+digest.slice(0,8).toUpperCase()+'. Connecting replaces the previous summary source for this HQ. The local ledger stays on the Mac.'))return false;
 await call('PATCH',{device_hash:digest},true);guard(ticket);
 const r=await call('GET',undefined,true);guard(ticket);
 if(!r?.length||r[0].device_hash!==digest)throw new Error('Pairing could not be verified.');
 digest='';return true;
}
async function unlink(){
 if(!confirm('Disconnect this Mac and remove the remote summary? The local scanner and paper history will continue.'))return false;
 const ticket=epoch;
 await call('PATCH',{device_hash:null},true);guard(ticket);
 const r=await call('GET',undefined,true);guard(ticket);
 if(!r?.length||r[0].device_hash!==null)throw new Error('Disconnect could not be verified.');
 digest='';return true
}
function launch(){
 if(!eligible()||dialog.open)return;
 waiting=false;owner=session.user.id;++epoch;
 frame=document.createElement('iframe');frame.title='Arbitrage HQ · Paper monitor';
 frame.style.cssText='display:block;width:100%;height:100%;border:0';frame.referrerPolicy='no-referrer';
 frame.src=legacy?'arbitrage/index.html?v=m101':'arbitrage/v11/index.html?v=1103';dialog.replaceChildren(frame);dialog.showModal();
 const u=new URL(location.href);u.searchParams.set('arbitrage','open');history.replaceState(history.state,'',u)
}
function check(){
 if(dialog.open&&(!eligible()||owner!==session.user.id)){close();return}
 if(waiting&&eligible())launch()
}
window.arbitrageWorkspace=Object.freeze({read,pair,unlink,close,switchVersion(){const next=!legacy;close();legacy=next;launch()}});
dialog.addEventListener('cancel',e=>{e.preventDefault();close()});
button.addEventListener('click',e=>{if(!e.metaKey&&!e.ctrlKey&&!e.shiftKey&&eligible()){e.preventDefault();launch()}});
new MutationObserver(check).observe(picker,{attributes:true,attributeFilter:['hidden']});
window.addEventListener('pagehide',()=>{if(dialog.open){dialog.replaceChildren();frame=null;dialog.close();waiting=true;owner=null;++epoch}});
window.addEventListener('pageshow',check);
setInterval(check,2500);check()
})();
