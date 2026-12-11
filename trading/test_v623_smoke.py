"""Small deterministic V6.23 runtime preflight; no downloads or orders."""
import numpy as np
from strategy_v623_management import paths, states, modify, run, compare, SCENARIOS, H
def main():
    # Flat synthetic prices, one absent next-bin print at first checkpoint.
    a=np.zeros((800,10),dtype=np.float64)
    a[:,:4]=100.;a[:,4]=1.;a[:,5]=.5;a[:,6]=1.;a[:,7]=1.;a[:,8]=100.
    a[62,4:]=0.
    for d in [-1,1]:
        for tg,st in [(.0075,.002),(.01,.002),(.0125,.003)]:
            out=paths(a,d,tg,st)
            x,y,k=states(a,d,np.array([60,100],dtype=np.int64),out[0],out[2],out[3],tg,st)
            assert x.shape==(18,14) and y.shape==(18,5) and k.shape==(18,2)
            assert np.isfinite(x).all() and np.isfinite(y).all()
            assert y[0,3]==0. and y[1,3]==1.
            assert np.array_equal(k[:9,0],np.full(9,60))
            # Force an early-exit policy on synthetic states; missing print must be skipped.
            ar=a[None,:,:];stacked=tuple(z[None,:] for z in out)
            mask=np.zeros((1,len(a)),bool);mask[0,[60,100]]=True
            cache={0:(x,y,k,np.full(len(x),-.001),np.zeros(len(x)),np.ones(len(x)))}
            sc=SCENARIOS["v620_hypothetical"]
            mod=modify(stacked,ar,cache,d,sc,tg,("value",0.))
            assert mod[1][0,60]==2 and mod[2][0,60]==64
            assert mod[1][0,100]==2 and mod[2][0,100]==102
            z,rows=run([0],ar,d,mask,mod,sc,["synthetic"],tg,st,True)
            assert z["n"]==2 and compare(z,rows,stacked,ar,d,sc)["early_exit"]==2
    print("V623_SMOKE_TEST_PASSED: both directions, three barrier sets, empty next print, early exit and replay.",flush=True)
if __name__=="__main__":main()
