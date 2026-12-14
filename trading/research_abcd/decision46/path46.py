from study36 import B,idx,tapes,np,pd
x=pd.read_csv('november46.csv')
x['afterTwo']=(~x.won).groupby(x.date).cumsum()-(~x.won).astype(int)>=2
out=[]
for r in x[x.reason=='stop'].itertuples():
 j=(r.entry-idx[0])//B;u=(r.exit-idx[0])//B
 t=tapes[r.asset]
 p=t[j-2,3]*.998 if r.src=='reversal' else t[j,0]
 assert np.isclose(min(p*.995,t[u,0])/p-1,r.gross,atol=1e-7)
 rem=t[u+1:j+48,1]
 peak=np.nanmax(rem)/p-1 if np.isfinite(rem).any() else np.nan
 out.append([r.entry,r.asset,r.src,r.afterTwo,peak])
q=pd.DataFrame(out,columns='entry asset src afterTwo peak'.split())
print(q.peak.count(),(q.peak>=.02).sum(),(q.peak>=.00101).sum(),q.peak.isna().sum())
print(q.assign(target=q.peak>=.02).groupby('afterTwo').target.agg(['size','sum']))
q.to_csv('stops46.csv',index=False)
