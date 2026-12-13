from study15 import path,sim,M,pd,np
x=pd.read_csv('trades12.csv').query("venue=='US' and code=='W05' and threshold in (500,1000)")
out=[]
for (b,d),df in x.groupby(['threshold','delay']):
 for key in ['fixed','atr']:
  end=0
  for r in df.sort_values('entry').itertuples():
   if r.entry<=end:continue
   y,st=path(r)
   s=.005 if key=='fixed' else st[key]
   m,ret,why=sim(y,s,.02,240)
   assert ret is not None
   end=r.entry+m*M
   out.append([b,d,key,pd.Timestamp(r.entry,unit='ms'),r.asset,s,why,*[min(600,5/(s+1.003*f))*(ret-f*(1+ret/2)) for f in [.001,.0025]]])
z=pd.DataFrame(out,columns='threshold extra_minutes rule utc asset stop reason net stress'.split())
z.round(6).to_csv('delay15.csv',index=False)
z['noJune']=z.net*(z.utc.dt.month!=6)
print(z.groupby(['threshold','extra_minutes','rule']).agg(n=('net','size'),net=('net','sum'),payoff=('net',lambda x:-x[x>0].mean()/x[x<0].mean()),stress=('stress','sum'),noJune=('noJune','sum')).round(3))
