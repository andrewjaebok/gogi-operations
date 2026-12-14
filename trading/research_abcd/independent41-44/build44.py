import glob,os,pandas as pd
from multiprocessing import Pool
import build40
build40.codes=pd.read_csv('codes44',dtype={'w':'uint64'}).set_index('w').code
os.makedirs('parts44',exist_ok=True)
from inspect import getsource
exec(getsource(build40.proc).replace("parts40/","parts44/"),build40.__dict__)
if __name__=='__main__':
 files=glob.glob("history44/*.gz")
 with Pool(4) as pool:pool.map(build40.proc,files)
 print(len(files))
