import pandas as pd, numpy as np
z=pd.read_csv('positions4.csv')
b=pd.read_csv('ledger4.csv')
records=[]
for r in z.itertuples():
 a=b[b.id==r.id]
 n=a[a.action=='entry'];first=n.iloc[0];second=n[n.price!=first.price]
 initial=(n[n.price==first.price].price*n[n.price==first.price]['size']).sum()
 gap=(second.iloc[0].price/first.price-1)*r.side*1e4 if len(second) else np.nan
 records.append((r.id,initial,r.entry/initial,gap,r.entry>1e6))
x=z.merge(pd.DataFrame(records,columns=['id','at_first_price','amount_multiple','second_bp','big']))
x['sizechange']=x.entry/250
x['grossBP']=1e4*x.gross/x.entry
x['rebateBP']=-1e4*x.fees/x.entry
print(x.groupby(['period','big']).agg(n=('id','size'),w=('net',lambda x:(x>0).mean()),avg=('grossBP','mean'),fees=('rebateBP','mean'),total=('net','sum'),peak=('peak','median')))
m=x[(x.period=='base')&(x.ordersIn>1)]
print(m[['amount_multiple','second_bp','at_first_price']].describe())
print(x.groupby('period').grossBP.mean())
print(x.groupby('period').apply(lambda y: y.loc[y.entry>1e6,'entry'].sum()/y.entry.sum(),include_groups=False))
x.to_csv('breakdown.csv',index=False)
