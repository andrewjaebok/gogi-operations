import pandas as pd,numpy as np,glob
M=60000
h=pd.read_csv('minutes/market.csv.gz')
e=pd.read_csv('late_events.csv').query('threshold==1000000 and lag==1').sort_values('event_ms')
data={};records=[];features=[]
for asset in ['BTC','ETH']:
 a=h[h.coin==asset].set_index('t').sort_index()
 k=pd.concat([pd.read_csv(f,names='t o h l c v n'.split()) for f in glob.glob('check/2026*'+asset+'.csv')])
 data[asset]={'HL':a,'Kraken':k.set_index(k.t*1000).sort_index()}
for r in e.itertuples():
 coin=r.asset;t=r.event_ms//M*M
 w=pd.read_csv(('iv' if r.block in ('discovery','Aug') else 'late')+'/w'+r.day+'.csv.gz',dtype={'order_id':'uint64'})
 w=w[w.coin==coin].sort_values(['t','order_id'],kind='stable')
 w['ep']=w.s.eq(0).cumsum()
 b=w[(w.ep==r.episode)&(w.sign_==1)&(w.t<=r.event_ms)]
 assert (b.p*b.q).sum()>=1e6
 a=data[coin]['HL']
 fx=dict(day=r.day,asset=coin,event=r.event_ms,seconds=(r.event_ms-b.t.min())/1000,orders=b.order_id.nunique(),move=100*(b.p.iloc[-1]/b.p.iloc[0]-1),last60=((b.p*b.q)[b.t>r.event_ms-M]).sum()/1e6,passive=(b.p*b.q*~b.crossed).sum()/(b.p*b.q).sum())
 for i in [1,5,15,60]:fx['pre'+str(i)]=100*(a.at[t-M,'c']/a.at[t-M-i*M,'c']-1)
 for i in [1,3,5,10,15,30,60,120]:fx['post'+str(i)]=100*(a.c.get(t+i*M,np.nan)/a.at[t,'c']-1)
 features.append(fx)
 entries={'base':t+2*M,'delay':t+4*M}
 for i in range(1,6):
  z=t+i*M
  prev=w[w.t<z+M].iloc[-1]
  pause=prev.ep==r.episode and prev.s+prev.q*prev.sign_>1e-8 and not ((w.t>=z)&(w.t<z+M)&(w.sign_==1)).any()
  turn=a.at[z,'c']>a.at[z-M,'h']
  for tag,ok in [('pause',pause),('turn',turn),('both',pause and turn)]:
   if ok:entries.setdefault(tag,z+2*M)
 for venue,d in data[coin].items():
  for tag,j in entries.items():
   if j//86400000!=(j+120*M)//86400000 or j>d.index.max():continue
   v=d.reindex(range(j,j+121*M,M))[['o','h','l','c']].to_numpy()
   if not np.isfinite(v[0,0]):continue
   v=v/v[0,0]-1
   for style in ['fixed','early','protect']:
    stop=-.005
    for i,(o,hi,lo,c) in enumerate(v):
     if not np.isfinite(o):continue
     if i==120:ret=o;why='time';break
     if o>=.019:ret=.019;why='target';break
     if o<=stop:ret=o;why='stop';break
     if i==15 and style=='early' and v[14,3]<0:ret=o;why='early';break
     if lo<=stop:ret=stop;why='stop';break
     if hi>=.019:ret=.019;why='target';break
     if style=='protect' and c>=.01:stop=0
    else:continue
    records.append([r.event_ms,r.day,coin,venue,tag,style,j,j+i*M,ret,why])
x=pd.DataFrame(records,columns='event day asset venue entry style start end gross reason'.split()).sort_values(['start','event'])
x['use']=False;summary=[]
rng=np.random.default_rng(20261213)
for key,g in x.groupby(['venue','entry','style']):
 end=0
 for row in g.itertuples():
  if row.start>end:
   x.at[row.Index,'use']=True;end=row.end
 g=x.loc[g.index].query('use')
 for bp in ([10,25] if key[0]=='HL' else [10,80,160]):
  size=min(600,5/(.005+bp/10000))
  q=size*(g.gross-bp/10000)
  if bp>=80:q-=size*g.gross*bp/20000
  days=q.groupby(g.day).agg(['sum','count']).to_numpy()
  z=days[rng.integers(len(days),size=(10000,len(days)))].sum(axis=1)
  ci=np.percentile(z[:,0]/z[:,1],[2.5,97.5])
  summary.append([*key,bp,size,len(q),len(days),(q>0).mean(),-q[q>0].mean()/q[q<0].mean(),-q[q>0].sum()/q[q<0].sum(),q.sum(),q.sum()-days[:,0].max(),q.mean(),*ci])
s=pd.DataFrame(summary,columns='venue entry style bp size n days win payoff PF net exbest mean low high'.split())
s.round(6).to_csv('scores6.csv',index=False)
x.to_csv('trades6.csv',index=False)
f=pd.DataFrame(features).merge(x.query('venue=="HL" and entry=="base" and style=="fixed"')[['event','gross','use','reason']],how='left')
f.to_csv('features6.csv',index=False)
print(s.query('venue=="HL" and bp==10 or style=="fixed" and (bp==25 or bp==160)').round(3).to_string(index=False))
print(f[f.use==True].groupby(f.gross>.001).median(numeric_only=True).T.round(3))
print(x.groupby(['venue','entry','style']).size().unstack())
