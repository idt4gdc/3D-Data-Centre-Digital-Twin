import os as _os
_os.chdir(_os.path.dirname(_os.path.abspath(__file__)))   # run from anywhere
import pickle,numpy as np,warnings; warnings.filterwarnings('ignore')
from xgboost import XGBRegressor
R,DIST,ORDER=pickle.load(open('table.pkl','rb')); CAP=56
DIST=dict(DIST); DIST['Test6']=(DIST['Test6'][1],DIST['Test6'][0])   # report labels swapped (verified with measured power)
tests=sorted(DIST); N=24
tin_srv={}
for i,k in enumerate(ORDER): tin_srv[i]=np.mean([R[(t,a)][k]['tin'] for t in tests for a in ('ECO-EAWA','Random')])
rows=[]
for t in tests:
    for ai,alg in enumerate(('Random','ECO-EAWA')):
        for i,k in enumerate(ORDER):
            s=R[(t,alg)][k]; rows.append(dict(t=t,alg=alg,i=i,cores=DIST[t][ai][i],P=s['P'],tin=s['tin'],H=k[1],side=0 if k[0]=='Left' else 1))
def X(r,mode):
    u=np.array([x['cores'] for x in r])/CAP
    if mode=='basic': return u[:,None]
    return np.column_stack([u,[x['tin'] for x in r],[x['H'] for x in r],[x['side'] for x in r]])
def fit(r,mode):
    m=XGBRegressor(n_estimators=200,max_depth=3,learning_rate=.08,subsample=.9,random_state=1,verbosity=0,n_jobs=1,
                   monotone_constraints=('(1)' if mode=='basic' else '(1,0,0,0)'))
    m.fit(X(r,mode),[x['P'] for x in r]); return m
def predmat(m,mode):
    ks=np.arange(CAP+1)
    out=np.zeros((N,CAP+1))
    for i,k in enumerate(ORDER):
        rr=[dict(cores=c,tin=tin_srv[i],H=k[1],side=0 if k[0]=='Left' else 1) for c in ks]
        out[i]=m.predict(X(rr,mode))
    return out
def dp(P,C):
    best=np.full(C+1,np.inf); best[0]=0; ch=[]
    for i in range(N):
        new=np.full(C+1,np.inf); c=np.zeros(C+1,int)
        for k in range(min(CAP,C)+1):
            cand=np.full(C+1,np.inf); cand[k:]=best[:C+1-k]+P[i,k]
            mk=cand<new; new[mk]=cand[mk]; c[mk]=k
        best=new; ch.append(c)
    k_=np.zeros(N,int); c=C
    for i in range(N-1,-1,-1): k_[i]=ch[i][c]; c-=k_[i]
    return k_
print("Leave-one-test-out (held-out test never seen in training). Powers in W, 24 servers.")
print("test cores | measured: Random  EAWA  gain | XGB-ext predicted: Random  EAWA  gain | XGB-ext OPTIMUM: P  gain vs measured Random | basic-opt gain")
res=[]
for t in tests:
    tr=[r for r in rows if r['t']!=t]; te=[r for r in rows if r['t']==t]
    C=sum(DIST[t][0]); out={}
    for mode in ('basic','ext'):
        m=fit(tr,mode); pr=m.predict(X(te,mode)); 
        pm={alg:sum(r['P'] for r in te if r['alg']==alg) for alg in ('Random','ECO-EAWA')}
        pp={alg:float(sum(p for p,r in zip(pr,te) if r['alg']==alg)) for alg in ('Random','ECO-EAWA')}
        kopt=dp(predmat(m,mode),C); Popt=float(sum(predmat(m,mode)[i,kopt[i]] for i in range(N)))
        out[mode]=(pm,pp,Popt,kopt)
    pm,pp,Po,kx=out['ext']; Pb=out['basic'][2]
    print(f"{t} {C:4d} |  {pm['Random']:7.0f} {pm['ECO-EAWA']:6.0f} {100*(1-pm['ECO-EAWA']/pm['Random']):5.1f}% |  {pp['Random']:7.0f} {pp['ECO-EAWA']:6.0f} {100*(1-pp['ECO-EAWA']/pp['Random']):5.1f}% | {Po:6.0f} {100*(1-Po/pm['Random']):5.1f}% | {100*(1-Pb/pm['Random']):5.1f}%")
    res.append((t,C,pm,pp,Po,kx.tolist()))
pickle.dump(res,open('res.pkl','wb'))
for t,C,pm,pp,Po,kx in res[-2:]: print(t,"XGB-ext optimal cores per server:",kx)

print("\n=== Whole-server rule (each server 0 or 56 cores, one remainder server), XGB-ext trained leave-one-test-out ===")
print("test cores | measured Random  EAWA(meas) gain | XGB-ext pick: predicted W  gain vs meas.Random | servers picked == EAWA's?  overlap | basic pick gain")
def whole(P,C):
    nf,r=divmod(C,CAP); best=(np.inf,None)
    for j in (range(N) if r else [None]):
        others=[i for i in range(N) if i!=j]; d=sorted(others,key=lambda i:P[i,CAP]-P[i,0])[:nf]
        cost=sum(P[i,CAP] for i in d)+(P[j,r] if j is not None else 0)+sum(P[i,0] for i in range(N) if i not in d and i!=j)
        if cost<best[0]: best=(cost,(d,j))
    return best
for t in tests:
    tr=[r for r in rows if r['t']!=t]; C=sum(DIST[t][0]); pm=sum(r['P'] for r in rows if r['t']==t and r['alg']=='Random'); pe=sum(r['P'] for r in rows if r['t']==t and r['alg']=='ECO-EAWA')
    mE=fit(tr,'ext'); cE,(dE,jE)=whole(predmat(mE,'ext'),C)
    mB=fit(tr,'basic'); cB,_=whole(predmat(mB,'basic'),C)
    eset={i for i,c in enumerate(DIST[t][1]) if c>0}; xset=set(dE)|({jE} if jE is not None else set())
    print(f"{t} {C:4d} |  {pm:6.0f} {pe:6.0f} {100*(1-pe/pm):5.1f}% |  {cE:6.0f}  {100*(1-cE/pm):5.1f}%  |  {len(eset&xset)}/{len(eset)} same servers | {100*(1-cB/pm):5.1f}%")
