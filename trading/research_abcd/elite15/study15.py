import pandas as pd,numpy as np,json,itertools
M=60000
D=M*1440
bars={}
for c in ['BTC','ETH','SOL']:
 a=pd.concat([pd.read_csv(f+'/'+c+'.csv.gz',names='t o h l c v usd n'.split()) for f in ['us13','raw14','tail14']]).set_index('t').sort_index()
 bars[c]=a[a.n>0][['o','h','l','c']]
 assert bars[c].index.is_unique
w=pd.read_csv('trades12.csv').query("venue=='US' and delay==0 and code=='W05'")
groups={'W500':(w.query('threshold==500'),'09-01'),'W1000':(w.query('threshold==1000'),'09-01'),'lag':(pd.read_csv('US13.csv').query("rule=='lag'"),'07-01'),'expected':(pd.read_csv('extratrades14.csv').query("model=='expected'"),'10-01'),'price':(pd.concat([pd.read_csv(f+'trades14.csv') for f in ['','tail']]).query("model=='price'"),'11-18')}
def path(r):
 t=r.entry
 if hasattr(r,'first_ms'):
  b=pd.DataFrame(json.load(open('us12/'+str(r.first_ms)+'.json'))).set_index(0)
  a=b[b[8]>0][[1,2,3,4]].astype(float)
  a.columns=['o','h','l','c']
 else:a=bars[coin]
 p=a.at[t,'o']
 z=a.loc[t-30*M:t-1]/p
 u=a.loc[:t-1].tail(15)/p
 tr=pd.concat([u.h-u.l,(u.h-u.c.shift()).abs(),(u.l-u.c.shift()).abs()],axis=1).max(axis=1)
 stops={'atr':2*tr.tail(14).mean(),'vol':2*z.c.pct_change().std()*np.sqrt(len(z)),'swing':1-z.l.min()+.0005}
 stops={k:np.clip(x,.0025,.02) if np.isfinite(x) else .005 for k,x in stops.items()}
 y=a.loc[t:min(t+245*M if label.startswith('W') else (t//D+1)*D-1,(t//D+1)*D-1)]/p-1
 return [(int((i-t)//M),*v) for i,v in zip(y.index,y.values.tolist())],stops
def sim(y,s,g,h,protect=False):
 floor=-s
 for m,o,hi,lo,c in y:
  if m>=h:return m,o,'time'
  if o>=g:return m,g,'target'
  if lo<=floor:return m,min(o,floor),'stop'
  if hi>=g:return m,g,'target'
  if protect and c>=.01:floor=.001
 return 1440,None,'missing'
grid=list(itertools.product([25,50,75,100,125,150,200],[100,200,300,400,500],[15,30,60,120,240]))+[(100,250,240)]+[(x,200,240) for x in ['vol','atr','swing','protect']]
scores=[];audit=[]
for label,(df,date) in groups.items():
 cut=pd.Timestamp('2026-'+date).value//1000000
 paths=[]
 for r in df.sort_values('entry').itertuples():
  coin=getattr(r,'asset',getattr(r,'symbol',''))
  y,st=path(r)
  m,ret,why=sim(y,.005,.02,240)
  assert ret is not None and abs(ret-r.ret)<1e-7,(label,r,ret)
  paths.append((r.entry,coin,y,st))
  if why=='stop':
   hit=next((j for j,o,hi,l,c in y if m<j<240 and hi>=.02),None)
   audit.append([label,coin,pd.Timestamp(r.entry,unit='ms'),m,hit,hit-m if hit else None,min(l for j,o,h,l,c in y if j<(hit or 240))*100,any(h>=.02 for j,o,h,l,c in y if j==m),*[sim(y,b/10000,.02,240)[2] for b in [75,100,150,200]],y[-1][0]>=240])
 for b,g,h in grid:
  end=0;out=[]
  for t,c,y,st in paths:
   if t<=end:continue
   s=st[b] if b in st else .005 if b=='protect' else b/10000
   m,ret,why=sim(y,s,g/10000,h,b=='protect')
   end=t+m*M if ret!=None else (t//D+1)*D-1
   out.append((t,c,s,ret))
  for period in ['all','early','late']+sorted(set(x[1] for x in paths)):
   rows=[v for v in out if period in ('all',v[1],'early' if v[0]<cut else 'late')]
   valid=[v for v in rows if v[-1]!=None]
   if not valid:continue
   t,c,s,r=zip(*valid)
   if label.startswith('W') and b in (50,'atr') and g==200 and h==240 and period=='all':
    for tt,cc,ss,rr in valid:
     print(label,b,pd.Timestamp(tt,unit='ms').month,cc,ss,min(600,5/(ss+.001003))*(rr-.001*(1+rr/2)))
   days,idx=np.unique(np.array(t)//D,return_inverse=True)
   def pnl(f):
    return np.minimum(600,5/(np.array(s)+1.003*f))*(np.array(r)-f*(1+np.array(r)/2))
   q=pnl(.001);wins=q[q>0];loss=q[q<0]
   scores.append([label,period,b,g,h,len(rows)-len(valid),len(q),len(days),q.sum(),len(wins)/len(q),-wins.mean()/loss.mean() if len(wins)*len(loss) else np.nan,-wins.sum()/loss.sum() if len(loss) else np.nan,q.sum()-np.bincount(idx,q).max(),pnl(.0025).sum(),q.min(),pnl(0).sum()])
a=pd.DataFrame(audit,columns='model coin utc stop_min target_min wait_min low_before_target_pct tie b75 b100 b150 b200 covered'.split())
a.round(5).to_csv('paths15.csv',index=False)
print(a.groupby('model').agg({'utc':'size','target_min':'count','wait_min':'median','tie':'sum','covered':'sum','b75':lambda x:sum(x=='target'),'b100':lambda x:sum(x=='target'),'b200':lambda x:sum(x=='target')} ).to_string())
d=pd.DataFrame(scores,columns='model period stop_bp target_bp minutes missing n days net win payoff pf exbest stress worst zeroCost'.split())
d.round(6).to_csv('grid15.csv',index=False)
pick=d.query("period=='early' and missing==0 and payoff>=2 and win>=.4").sort_values('exbest',ascending=False).drop_duplicates('model')
sel=d.merge(pick[['model','stop_bp','target_bp','minutes']],how='inner')
sel=sel[sel.period.isin(['early','late'])]
print(sel.round(3).to_string(index=False))
main=d[(d.minutes==240)&(((d.target_bp==200)&d.stop_bp.isin([50,75,100,'atr','vol','protect','swing']))| (d.target_bp==250))]
print(main.query("period=='all'").round(3).to_string(index=False))
pd.concat([main,sel.assign(period='selected_'+sel.period)]).round(6).to_csv('scores15.csv',index=False)
