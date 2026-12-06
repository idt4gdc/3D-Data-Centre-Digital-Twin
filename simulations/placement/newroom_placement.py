import os as _os
_os.chdir(_os.path.dirname(_os.path.abspath(__file__)))   # run from anywhere
# Usage: C=200 python3 newroom_placement.py   (or C=600). Needs table.pkl from build_table.py. ProLiant RL300 (Ampere, no SMT) uses a linear power curve.
import pickle,json,numpy as np,warnings; warnings.filterwarnings('ignore')
from xgboost import XGBRegressor
exec(open('xgb_real.py').read().split('print("Leave-one-test-out')[0])      # rows, X(), fit(), CAP, ORDER...
M=fit(rows,'ext')                                                          # trained on all 288 real Bitnet room points
dev=json.load(open('../data/devices_bitnet.json'))
dev=[d for d in dev if d['maxw'] is not None] if False else dev
cpu=[d for d in dev if d['role']=='Compute Server' and d['maxw']]; N2=len(cpu)
tin=lambda U:22.0+4.0*(U/42.0)**2
ks_all=[]
full=np.array([M.predict(np.array([[1.0,tin(float(d['position'])),min(float(d['position']),23),0 if d['rack'] in('K1','K3') else 1]]))[0] for d in cpu])
ref=full.mean()                                  # Bitnet room full-load watts (position-averaged)
curves=[]; caps=[]
for d,f in zip(cpu,full):
    cap=int(d['cores']); caps.append(cap); U=float(d['position']); side=0 if d['rack'] in('K1','K3') else 1
    u=np.arange(cap+1)/cap
    p=M.predict(np.column_stack([u,np.full(cap+1,tin(U)),np.full(cap+1,min(U,23)),np.full(cap+1,side)]))
    p=np.maximum.accumulate(p)*(0.94*float(d['maxw'])/ref)
    if 'RL300' in d['model']: p=p[0]+(p[-1]-p[0])*u      # no SMT: linear between idle and full load, same idle/full watts
    curves.append(p)
import os
C=int(os.environ.get('C',200))
# Extended pick: whole servers + one remainder server, exact C cores, min predicted watts
INF=1e18; best=np.full((C+1,2),INF); best[0,0]=sum(c[0] for c in curves)*0; 
S=[np.full((C+1,2),INF) for _ in range(N2+1)]; S[0][0,0]=0; ch=[[None]*0 for _ in range(N2)]
back=[]
for i in range(N2):
    new=np.full((C+1,2),INF); bk=np.zeros((C+1,2,3),int)
    for r in range(2):
        for used in range(C+1):
            v=S[i][used,r]
            if v>=INF: continue
            opts=[(0,r,curves[i][0])]
            if used+caps[i]<=C: opts.append((caps[i],r,curves[i][caps[i]]))
            if r==0:
                for k in range(1,min(caps[i]-1,C-used)+1): opts.append((k,1,curves[i][k]))
            for k,r2,c in opts:
                if v+c<new[used+k,r2]: new[used+k,r2]=v+c; bk[used+k,r2]=(used,r,k)
    S.append(None) if False else None; S[i+1]=new; back.append(bk)
r=int(np.argmin(S[N2][C])); used=C; kext=[0]*N2
for i in range(N2-1,-1,-1):
    pu,pr,k=back[i][used,r]; kext[i]=int(k); used,r=int(pu),int(pr)
assert sum(kext)==C
Pext=sum(curves[i][kext[i]] for i in range(N2))
# Base: random placement, mean of 3000 draws, representative draw closest to mean
rng=np.random.default_rng(7); draws=[]
for _ in range(3000):
    m=rng.integers(3*C//200,12*C//200+1); sel=rng.choice(N2,m,replace=False); k=np.zeros(N2,int); rem=C
    while rem>0:
        i=rng.choice(sel); room=caps[i]-k[i]
        if room>0: a=min(room,int(rng.integers(1,min(rem,room)+1))); k[i]+=a; rem-=a
        if all(k[j]>=caps[j] for j in sel): sel=rng.choice(N2,m,replace=False)
    draws.append((sum(curves[i][k[i]] for i in range(N2)),k))
tot=np.array([d[0] for d in draws]); Pbase=float(tot.mean()); kb=draws[int(np.argmin(abs(tot-Pbase)))][1]
others=[d for d in dev if not(d['role']=='Compute Server' and d['maxw'])]
gpu_idle=sum(d['idle'] for d in others if d['role']=='Gpu Server'); fixed=sum(float(d['maxw']) for d in others if d['role']!='Gpu Server' and d['maxw'])
COP=3.0
def pack(kvec,Pcpu):
    it=Pcpu+gpu_idle+fixed; return dict(cpu_kw=Pcpu/1000,it_kw=it/1000,cool_kw=it/COP/1000,total_kw=it*(1+1/COP)/1000)
base=pack(kb,float(sum(curves[i][kb[i]] for i in range(N2)))); ext=pack(kext,Pext)
mean_base=pack(None,Pbase)
# per-rack IT kW
rack={}
for key,kv in (('base',kb),('ext',kext)):
    rk={r:0.0 for r in ('K1','K2','K3','K4')}
    for i,d in enumerate(cpu): rk[d['rack']]+=curves[i][kv[i]]
    for d in others: rk[d['rack']]+= (d['idle'] if d['role']=='Gpu Server' else float(d['maxw'] or 0))
    rack[key]={r:v/1000 for r,v in rk.items()}
out=dict(C=C,base=base,ext=ext,mean_base_total=mean_base['total_kw'],
  save_it=100*(1-ext['it_kw']/base['it_kw']),save_total=100*(1-ext['total_kw']/base['total_kw']),
  save_cpu=100*(1-ext['cpu_kw']/base['cpu_kw']),rack=rack,
  servers=[dict(name=d['name'],rack=d['rack'],U=float(d['position']),cap=caps[i],kb=int(kb[i]),ke=kext[i],pb=float(curves[i][kb[i]]),pe=float(curves[i][kext[i]])) for i,d in enumerate(cpu)],
  others=[dict(name=d['name'],rack=d['rack'],U=float(d['position']),role=d['role']) for d in others if d['position'] is not None],
  nb=int((kb>0).sum()),ne=int(sum(1 for k in kext if k>0)))
json.dump(out,open(f'../data/newroom{C}.json','w'))
print(json.dumps({k:out[k] for k in ('C','base','ext','mean_base_total','save_it','save_total','save_cpu','rack','nb','ne')},indent=1))
print("ext loads:",[(cpu[i]['name'][:6],caps[i],kext[i]) for i in range(N2) if kext[i]>0])
