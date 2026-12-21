(()=>{
 const bar=document.getElementById('sizeBar'),input=document.getElementById('amount'),hint=document.getElementById('sizeHint'),key='solPulse.paperMarginUsd';
 let amount=10,change=()=>{};
 const valid=v=>Number.isFinite(v)&&v>=.01&&v<=1e8;
 try{const last=Number(sessionStorage.getItem(key));if(valid(last))amount=last}catch{}
 function describe(mode,tab){
  const usd='$'+amount.toLocaleString('en-US',{maximumFractionDigits:2});
  document.getElementById('currentSize').textContent=' / '+usd+(mode===undefined?' projection':mode==='pct'?' preset':mode==='risk'?' risk':' margin');
  if(tab===11){hint.textContent='Variant preview · scaled from $10 paper fills. Use the leverage buttons below.';return}
  if(tab===10){hint.textContent='Shadow dollar preview based on fixed $10 fills. Larger sizes may have different costs.';return}
  if(tab===9){
   hint.textContent='A–H dollar preview · original margin $10. Changing the amount leaves the worker untouched.';
   document.getElementById('currentSize').textContent=' / '+usd+(amount===10?' recorded':' projection');return
  }
  if(tab===2){
   hint.textContent='Winners · '+usd+' per trade for A–H and 8.2. Dollar values scale from $10. Leverage applies to variants, shadows and A–H. The five 8.2 accounts stay at 100×. Edit replay controls 9.0.';
   document.getElementById('currentSize').textContent=' / '+usd+(amount===10?' recorded':' projection');
   return
  }
  hint.textContent=mode===undefined?(amount===10?'Original $10 paper results.':'Linear projection at '+usd+' per trade. Net, stress and drawdown scale from $10.')+' Recorded trades and active accounts stay at $10.':
  (mode==='pct'?'Using % of equity. Choose an amount to switch to fixed margin.':mode==='risk'?usd+' risk budget at a 10 bp adverse move. Choose an amount to switch to fixed margin.':usd+' fixed margin per replay. ')+(tab===1?' 8.2 uses the dollar amount for a linear projection.':'')+' Preview only.'
 }
 function update(v){
  if(!valid(v)){input.reportValidity();input.value=amount;return}
  amount=Math.round(v*100)/100;input.value=amount;
  try{sessionStorage.setItem(key,String(amount))}catch{}
  for(const b of bar.querySelectorAll('button'))b.setAttribute('aria-pressed',Number(b.value)===amount);
  describe();change()
 }
 for(const v of [10,20,50,100,200,500,1000]){
  const b=document.createElement('button');b.type='button';b.value=v;b.textContent='$'+v.toLocaleString('en-US');b.onclick=()=>update(v);input.parentElement.before(b)
 }
 input.onchange=()=>update(input.valueAsNumber);
 input.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();input.blur()}};
 window.sizePreview={get amount(){return amount},connect(fn){change=fn},describe};update(amount)
})();
