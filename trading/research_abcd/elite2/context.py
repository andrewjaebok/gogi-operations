import pandas as pd,numpy as np
from pathlib import Path
codes=pd.read_csv('codes',index_col='w',dtype={'w':'uint64'})
keys=['w','coin','ep']
for i in range(4,18):
 x=pd.read_csv(f'sample/{i}.csv.gz',dtype={'w':'uint64','order_id':'uint64'})
 x['minute']=x.t//60000
 px=x.groupby(['coin','minute']).p.median()
 px.to_pickle(f'px{i}.pkl')
 x=x[x.w.isin(codes.index)].sort_values(['w','coin','t','order_id'],kind='stable')
 x.to_csv(f'nov{i}.csv.gz',index=False)
 print(i,len(x),flush=True)
