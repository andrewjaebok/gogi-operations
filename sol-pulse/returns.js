'use strict';
function netPct(value,base=10,kind='margin'){
 if(!Number.isFinite(value)||!Number.isFinite(base)||base<=0)return '—';
 const pct=value/base*100;
 if(!Number.isFinite(pct))return '—';
 const sign=pct<0?'−':pct>0?'+':'';
 const digits=pct!==0&&Math.abs(pct)<.005?'&lt;0.01':Math.abs(pct).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
 const hint=kind==='balance'?'Net divided by starting balance':kind==='total'?'Net divided by total margin on these trades':'Net divided by one trade’s margin. Cumulative for multiple fills.';
 return '<span style="white-space:nowrap;font-variant-numeric:tabular-nums;color:'+(pct<0?'#ff9990':pct>0?'#6ce4c2':'inherit')+'" title="'+hint+'">'+sign+digits+'%</span>';
}
