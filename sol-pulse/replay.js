'use strict';
const levels=[5,10,20,25,50,100,200,300,400], strategies=['Momentum','Reclaim','Range fade','Pullback'], exits=['60s','120s','Volatility','Trailing','Half off','Thesis','Adaptive'];
function unit(bp,L){
 if(bp<=-(10000/L-3)+1e-9)return -1;
 if(bp<=0)return L*(bp-1)/1e4;
 const d=Math.max(0,bp/1e4-.00002),a=Math.min(30,.9*L*d*d/(d+1983979/7259685000));
 return a-[[0,3,.03],[3,5,.04],[5,7,.05],[7,30,.06]].reduce((v,[l,h,r])=>v+Math.max(0,Math.min(a,h)-l)*r,0)-L/1e4;
}
function price(q,N,buy,extra){
 let x=q[buy?2:1],depth=x*q[buy?4:3],slip=Math.min(30,.5*Math.sqrt(Math.max(0,N/Math.max(1,depth)-1)));
 return x*(1+(buy?1:-1)*(slip+extra)/1e4)
}
function replay(e,L,delay,policy,reverse,pull,extra,m,cal=null){
 const path=e.path,d=e.d*(reverse?-1:1),p=e.p,vol=Math.max(2,Math.min(14,e.x.range*.55)),move=(a,b)=>(a/b-1)*10000;
 let start=pull?path.find(q=>q[0]<=1e4&&d*move((q[1]+q[2])/2,p)<=-pull)?.[0]:0;
 if(start==null)return null;
 let a=path.findIndex(q=>q[0]>=start+delay*1000);
 if(a<0)return null;
 const u=path[a],entry=price(u,L*m,d>0,extra)+d*(cal?Math.max(0,cal[0]):0);
 let peak=0,low=0,saved=0,left=1,due=0,why='timer',part=0,trace=[];
 for(let i=a;i<path.length;i++){
  const q=path[i],age=(q[0]-u[0])/1000,px=price(q,L*m*left,d<0,extra)-d*(cal?Math.max(0,cal[1]):0),bp=d*move(px,entry),ret=unit(bp,L),net=m*(saved+left*ret);
  peak=Math.max(peak,net);low=Math.min(low,net);trace.push([q[0]/1000,net]);
  if(ret===-1)why='liquidation';
  else if(due&&q[0]>=due){}
  else if(age>=122||(policy===0&&age>=62))why='timer';
  else {
   if(part&&q[0]>=part&&left===1){saved=ret*.5;left=.5}
   if(age>=5&&!due&&policy>=2){
    if(policy===4&&bp>=vol&&!part)part=q[0]+2000;
    if(bp<=-vol)why='stop';
    else if([2,6].includes(policy)&&bp>=vol*1.7)why='target';
    else if([3,4,6].includes(policy)&&peak>=m*.03&&net<=peak*.6)why='trail';
    else if([5,6].includes(policy)&&age>=10&&d*move((q[1]+q[2])/2,p)<-vol*.4)why='thesis';
    else continue;
    due=q[0]+2000;
   }
   continue;
  }
  return {net,peak,low,why,entry,exit:px,lag:u[0]/1000,end:q[0]/1000,partial:left<1,trace,bp,d,m,e};
 }
 return null
}
function portfolio(events,o){
 let cash=o.balance,paid=0,open=[],done=[],curve=[[0,cash]],skips=0,missed=0,dd=0,top=cash,ruin=false,trough=cash,recovered=false;
 function settle(time){
  open.sort((a,b)=>a.e.t+a.end-b.e.t-b.end);
  while(open.length&&open[0].e.t+open[0].end<=time){
   let r=open.shift();done.push(r);let out=o.withdraw?Math.max(0,r.net):0;paid+=out;cash+=r.m+r.net-out;
   let equity=cash+open.reduce((a,b)=>a+b.m,0),total=equity+paid;
   if(total<top)recovered=false;else if(dd>0)recovered=true;
   top=Math.max(top,total);dd=Math.max(dd,top-total);trough=Math.min(trough,equity);curve.push([done.length,total]);
   if(equity<.01)ruin=true
  }
 }
 for(let e of events){
  if(o.family!==-1&&e.f!==o.family)continue;
  settle(e.t);
  let equity=cash+open.reduce((a,b)=>a+b.m,0);
  let m=o.mode==='pct'?equity*o.pct/100:o.mode==='risk'?o.amount/Math.abs(unit(-10,o.L)):o.amount;
  if(m<.01||cash+1e-9<m){skips++;continue}
  let r=replay(e,o.L,o.delay,o.policy,o.reverse,o.pull,o.extra,m,o.cal);
  if(!r){missed++;continue}
  cash-=m;open.push(r)
 }
 settle(Infinity);
 return {done,curve,skips,missed,dd,cash,paid,net:cash+paid-o.balance,trough,ruin,recovered}
}
function breakEven(L,q,m,extra,cal){
 let lo=0,hi=200;
 const enter=price(q,L*m,true,extra)+(cal?Math.max(0,cal[0]):0);
 for(let i=0;i<40;i++){
  let b=(lo+hi)/2,z=q.slice();z[1]*=1+b/1e4;z[2]*=1+b/1e4;
  if(unit(((price(z,L*m,false,extra)-(cal?Math.max(0,cal[1]):0))/enter-1)*1e4,L)>0)hi=b;else lo=b
 }
 return hi>=199.99?'>200':hi.toFixed(2)
}
