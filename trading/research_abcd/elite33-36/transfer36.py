from study36 import *
from phase18 import score
from fast36 import asset_events
import json
parts=[]
for k,b in bars.items():
 # own-asset trigger, retain other two markets for breadth
 peers=[z for z in ['BTC','ETH','SOL'] if z!=k][:2]
 # asset_events ranks by volume, so only use own-asset tape for fills
 p=asset_events({'BTC':b},A,Z)
 t=p.entry-2*B
 p['breadth']=t.map(sum((bars[z].c>bars[z].c.shift()).astype(int) for z in [k]+peers))
 p['coin']=k
 p['turnover']=p.entry.map(b.usd)
 p['liq']=t.map(b.usd.rolling(6).sum())
 p['flow']=t.map((2*b.buy-b.usd).rolling(6).sum())>0
 score(p,json.load(open('model18.json')))
 parts.append(p[p.liq>=30000])
x=pd.concat(parts,ignore_index=True).sort_values(['entry','prob','liq'],ascending=[True,False,False])
rows=[]
for rule in ['all','flow']:
 for cap in [2,5]:
  busy=day=-1;sel=[]
  for z in x.itertuples():
   if z.entry//D!=day:day=z.entry//D;n=0
   if n>=cap or z.entry<=busy or z.prob<(.45 if n else .35) or (rule=='flow' and not z.flow):continue
   sel.append(z.Index);n+=1;busy=z.exit
  y=x.loc[sel]
  for name,s,e in [('early',A,V),('later',ts('2026-07-01'),N),('Nov',N,Z)]:
   g,a=calc(y,s,e);rows.append([rule,cap,name,*a])
z=pd.DataFrame(rows,columns=['rule','cap','window']+cols)
print(z.round(2).to_string(index=False))
z.round(6).to_csv('transferResults.csv',index=False)
