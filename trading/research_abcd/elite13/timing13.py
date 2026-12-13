import pandas as pd, numpy as np,json
a=pd.concat([pd.read_csv(f+'12.csv') for f in ['early','main']]).query("code=='W05'").sort_values('signal')
M=60000
out=[]
for delay in [0,1,2,3,4,5,10]:
 for threshold in [500,1000]:
  end=0
  for r in a[a.threshold==threshold].itertuples():
   entry=(r.signal//M+2+delay)*M
   if entry<=end or (entry+240*M)//86400000!=r.signal//86400000:continue
   b=pd.DataFrame(json.load(open('us12/'+str(r.first_ms)+'.json'))).set_index(0)
   b=b[b[8]>0]
   if entry not in b.index:continue
   p=float(b.at[entry,1])
   v=b.loc[entry:entry+245*M,[1,2,3]].astype(float)/p-1
   for t,(o,h,l) in zip(v.index,v.to_numpy()):
    if t>=entry+240*M:ret=o;break
    if o>=.02:ret=.02;break
    if l<=-.005:ret=min(o,-.005);break
    if h>=.02:ret=.02;break
   else:continue
   end=t;out.append([threshold,delay,entry,ret])
x=pd.DataFrame(out,columns='level delay t ret'.split())
x['net']=600*(x.ret-.001*(1+x.ret/2))
g=x.groupby(['level','delay']).net.agg(['size','sum',lambda x:sum(x>0)/len(x),lambda x:-x[x>0].mean()/x[x<0].mean()])
g.columns=['n','net','win','payoff']
print(g.round(3));g.to_csv('timing13.csv')
