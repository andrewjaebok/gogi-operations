from study36 import bars,idx,ts,B,D,tapes,np,pd,bad
f=pd.read_pickle('states44.pkl')
train=f.t.between(ts('2026-05-18'),ts('2026-10-01')-1)
f=f.assign(j=(f.t-idx[0])//B+1).sort_values(['j','score','coin'],ascending=[True,False,True])
def signals(key):
 fit=f[f.t.between(ts('2026-05-18'),ts('2026-10-01')-1)]
 p=f.score>=fit.score.quantile(.95)
 if key=='confirm':
  # previous half hour contained an extreme score. Require a completed break of previous high.
  flag=pd.Series(False,index=f.index)
  for coin,a in bars.items():
   if coin not in ['BTC','ETH','SOL']:continue
   prev=f[p&(f.coin==coin)].t.values
   y=f[f.coin==coin]
   t=y.t.values
   hit=np.isin(t[:,None]-np.arange(1,7)*B,prev).any(axis=1)
   good=((a.c>a.h.shift())&(a.buy*2>a.usd)).reindex(t-B).values
   flag.loc[y.index]=hit&good
  p=flag
 if key=='rare':p=f.score>=fit.score.quantile(.99)
 if key=='btcDip':p=p&(f.btc60<=-.01)
 if key=='sol':p=p&(f.coin=='SOL')
 if key=='all':p=f.score>=fit.score.quantile(.75)
 if key=='W05':p=f.W05>=fit.W05.quantile(.95)
 if key=='flow':p=p&(f.flow15>0)
 if key=='control':p=(f.t+B)%(6*B)==0
 return f[p&(f.t>=ts('2024-10-01'))&((f.t+B)%D<235*B)&(f.j<len(idx)-50)]
def run(x,mode,extra=0):
 rows=[];busy=day=-1;last={}
 for s in x.itertuples():
  j=s.j+extra
  if j<=busy or j-last.get(s.coin,-999)<6:continue
  if idx[j]//D!=day:day=idx[j]//D;n=0
  if n>=5:continue
  last[s.coin]=j
  a=tapes[s.coin];o,h,l,_,vol=a[j]
  if not np.isfinite(o):continue
  passive=mode in ['limit','scale','split','strict']
  p=s.close*.998 if passive else o
  if passive and (o<=p or l>=p or (mode=='strict' and (l>p*.9995 or vol<6000))):continue
  size=.5 if mode=='scale' else 1.
  stop=p*.995;target=p*1.02;avg=p;partial=0.;paid=0.;added=False
  for u in range(j,j+288-j%288):
   o,h,l,_,_=a[u]
   if not np.isfinite(o):continue
   if u>=j+48:out=o;reason='time';break
   if u>j and o>=target:out=target;reason='target';break
   if mode=='scale' and not added and u<j+3 and l<p*.9975:
    added=True;avg=2/(1/p+1/(p*.9975));size=1
   if l<=stop:out=min(stop,o);reason='stop';break
   if passive and u==j:continue
   if mode=='split' and not partial and h>=p*1.01:partial=.5;paid=.005
   if h>=target:out=target;reason='target';break
  else:out=stop;reason='unpriced'
  g=(out/avg-1)*(1-partial)+paid
  n+=1;busy=u
  rows.append([idx[j],idx[u],s.coin,size,g,reason,added,partial,vol])
 return pd.DataFrame(rows,columns='entry exit asset size gross reason added partial volume'.split())
def calc(y,start,end):
 q=y[y.entry.between(ts(start),ts(end)-1)].copy()
 for label,cost in [('net',.001),('stress',.0025),('free',0),('low',.0004)]:
  bal=1000;pn=[]
  for size,g in zip(q['size'],q.gross):
   v=min(600,bal/(1+cost/2))*size*(g-cost*(1+g/2))
   pn.append(v);bal+=v
  q[label]=pn
 q['date']=pd.to_datetime(q.entry,unit='ms').dt.strftime('%Y-%m-%d')
 d=q.groupby('date');n=d.size();p=q.net;w=p[p>0];l=-p[p<0];eq=np.r_[1000,1000+p.cumsum()]
 assert (q.entry//D==q.exit//D).all() and (q.entry.values[1:]>q.exit.values[:-1]).all() and (n<=5).all()
 return q,dict(days=(ts(end)-ts(start))//D-sum(ts(start)//D<=dd<ts(end)//D for dd in bad),trades=len(q),active=len(n),multi=(n>=2).sum(),green=(d.net.sum()>0).sum(),net=p.sum(),stress=q.stress.sum(),free=q.free.sum(),low=q.low.sum(),win=(p>0).mean(),pay=w.mean()/l.mean(),pf=w.sum()/l.sum() if len(l) else None,dd=max(np.maximum.accumulate(eq)-eq),exbest=p.sum()-d.net.sum().max(),thin=(q.volume<600*q['size']).sum(),missing=(q.reason=='unpriced').sum())
windows={'prior':('2024-10-01','2026-05-18'),'fit':('2026-05-18','2026-10-01'),'later':('2026-10-01','2026-12-14'),'Oct':('2026-10-01','2026-11-01'),'Nov':('2026-11-01','2026-12-01'),'Dec':('2026-12-01','2026-12-14'),'week':('2026-12-07','2026-12-14')}
rows=[];led=[]
for key in ['blend','confirm','rare','btcDip','sol','all','W05','flow','control']:
 x=signals(key)
 for mode in ['market','limit','scale','split','strict','delay']:
  y=run(x,'limit' if mode=='delay' else mode,int(mode=='delay'))
  for period,dates in windows.items():
   q,res=calc(y,*dates)
   rows.append(dict(key=key,mode=mode,period=period,**res))
   if period=='later' and ((key=='blend' and mode=='limit') or (key=='confirm' and mode=='limit')):led.append(q.assign(strategy=key))
r=pd.DataFrame(rows);r.round(6).to_csv('results44.csv',index=False)
q=pd.concat(led);q.to_csv('ledger44.csv',index=False)
d=q[q.strategy=='confirm'].groupby('date').net.agg(['size','sum']).reindex(pd.date_range('2026-11-01','2026-11-30').strftime('%Y-%m-%d'),fill_value=0)
d['balance']=1000+d['sum'].cumsum();d.round(5).to_csv('nov44.csv',index_label='UTC')
print(r.query('period=="later" and (key=="blend" or mode=="limit") or (key=="blend" and mode=="limit")').round(3).to_string(index=False))
