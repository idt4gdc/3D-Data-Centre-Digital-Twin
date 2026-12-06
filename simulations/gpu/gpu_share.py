import os as _os
_os.chdir(_os.path.dirname(_os.path.abspath(__file__)))   # run from anywhere
import json,math
dev=json.load(open('../data/devices_bitnet.json'))
G=[d for d in dev if d['role']=='Gpu Server']
S=[dict(name=d['name'],rack=d['rack'],U=float(d['position']),n=int(d['gpus']),idle=float(d['idle']),pmax=0.94*float(d['maxw']),model=d['model'],gm=d['gpu_model']) for d in G]
STANDBY=10.0; F=0.30                       # standby watts when off (assumed); average real GPU use of a requested GPU (assumed)
order=sorted(range(len(S)),key=lambda i:S[i]['pmax']/S[i]['n'])      # lowest watts per GPU at full load first
def power(i,L,on=True):
    s=S[i]; return (s['idle']+(s['pmax']-s['idle'])*min(L/s['n'],1.0)) if on else STANDBY
def run(jobs):
    # Base: whole-GPU jobs spread across all servers (least-allocated first), nothing switched off
    jb=[0]*len(S)
    for _ in range(jobs):
        i=max((i for i in range(len(S)) if jb[i]<S[i]['n']),key=lambda i:(S[i]['n']-jb[i])/S[i]['n']); jb[i]+=1
    base=[dict(on=True,load=F*jb[i],jobs=jb[i],gpus=jb[i]) for i in range(len(S))]
    # Idle off: whole-GPU jobs packed on the most efficient servers, servers without jobs off
    left=jobs; off=[dict(on=False,load=0,jobs=0,gpus=0) for _ in S]
    for i in order:
        k=min(left,S[i]['n']); left-=k
        if k: off[i]=dict(on=True,load=F*k,jobs=k,gpus=k)
    # Run:ai fractional sharing (theoretical maximum): total demand D GPU-equivalents packed at 100% on ceil(D) GPUs, rest off
    D=jobs*F; g=math.ceil(D-1e-9); left=g; D_left=D; ra=[dict(on=False,load=0,jobs=0,gpus=0) for _ in S]
    for i in order:
        k=min(left,S[i]['n']); left-=k
        if k:
            ld=min(D_left,k); D_left-=ld; ra[i]=dict(on=True,load=ld,jobs=0,gpus=k)
    res={}
    for key,st in (('base',base),('off',off),('ra',ra)):
        P=[power(i,st[i]['load'],st[i]['on']) for i in range(len(S))]
        res[key]=dict(kw=sum(P)/1000,servers_on=sum(1 for x in st if x['on']),gpus_alloc=sum(x['gpus'] for x in st),
                      util=100*sum(x['load'] for x in st)/max(1,sum(x['gpus'] for x in st)),per=[dict(p=P[i],on=st[i]['on'],load=st[i]['load'],gpus=st[i]['gpus']) for i in range(len(S))])
    res['jobs']=jobs; res['demand']=D
    return res
out={j:run(j) for j in (10,20)}
for j,r in out.items():
    print(j,"jobs, demand %.1f GPU-eq"%r['demand'],{k:(round(r[k]['kw'],2),r[k]['servers_on'],r[k]['gpus_alloc'],round(r[k]['util'])) for k in ('base','off','ra')},
          "off vs base %.1f%%  ra vs base %.1f%%"%(100*(r['off']['kw']/r['base']['kw']-1),100*(r['ra']['kw']/r['base']['kw']-1)))

# ---- Realistic, literature-calibrated mode -------------------------------------------------------------------------
MAXJ=3            # EaCO: GPU utilisation of co-located jobs <= ~96% (0.3 x 3 = 0.9; a 4th job would exceed it)
SLOW=0.078        # EaCO: runtime +3..7.8% for 2-3 co-located jobs (upper end used)
WAKES=2.0; BOOT_H=5/60   # CES: 1.1-2.6 wake-ups/day, 5-minute reboot assumed
def realistic(jobs):
    types={}
    for i,s in enumerate(S): types.setdefault(s['gm'],[]).append(i)
    tot=sum(S[i]['n'] for v in types.values() for i in v)
    raw={t:jobs*sum(S[i]['n'] for i in v)/tot for t,v in types.items()}
    alloc={t:int(raw[t]) for t in raw}; rem=jobs-sum(alloc.values())
    for t in sorted(raw,key=lambda t:-(raw[t]-alloc[t]))[:rem]: alloc[t]+=1
    st=[dict(on=False,load=0.0,jobs=0,gpus=0) for _ in S]
    for t,v in types.items():
        gpus=math.ceil(alloc[t]/MAXJ); left_g=gpus; left_j=alloc[t]
        for i in sorted(v,key=lambda i:S[i]['pmax']/S[i]['n']):
            k=min(left_g,S[i]['n']); left_g-=k
            if k:
                jn=min(left_j,k*MAXJ); left_j-=jn; st[i]=dict(on=True,load=F*jn,jobs=jn,gpus=k)
    spare=min((i for i in range(len(S)) if not st[i]['on']),key=lambda i:S[i]['idle'],default=None)
    if spare is not None: st[spare]=dict(on=True,load=0.0,jobs=0,gpus=0)         # buffer server (CES sigma = 1), idle
    P=[power(i,st[i]['load'],st[i]['on']) for i in range(len(S))]
    boot=sum(WAKES*BOOT_H/24*S[i]['idle'] for i in range(len(S)) if not st[i]['on'])   # average W from wake-ups of sleeping servers
    shared=any(x['jobs']>x['gpus'] for x in st)
    return dict(kw=(sum(P)+boot)/1000,servers_on=sum(1 for x in st if x['on']),gpus_alloc=sum(x['gpus'] for x in st),
                util=100*sum(x['load'] for x in st)/max(1,sum(x['gpus'] for x in st)),slow=SLOW if shared else 0.0,alloc=alloc,
                per=[dict(p=P[i],on=st[i]['on'],load=st[i]['load'],gpus=st[i]['gpus']) for i in range(len(S))])
for j in out: out[j]['rt']=realistic(j)
for j,r in out.items():
    b=r['base']['kw']; x=r['rt']
    print(j,'REALISTIC',round(x['kw'],2),'kW servers on',x['servers_on'],'gpus',x['gpus_alloc'],'util %.0f'%x['util'],'slow',x['slow'],'alloc',x['alloc'],
          'dPower %.1f%%'%(100*(x['kw']/b-1)),'dEnergy %.1f%%'%(100*(x['kw']*(1+x['slow'])/b-1)))
json.dump(dict(servers=S,runs=out),open('../data/gpu_share.json','w'))

print([ (S[i]['name'],S[i]['n']) for i in order])
