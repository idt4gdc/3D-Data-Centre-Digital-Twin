import os as _os
_os.chdir(_os.path.dirname(_os.path.abspath(__file__)))   # run from anywhere
import ast,glob,os,re,json,numpy as np
D=os.environ.get('ECO_DATA','../datasets/eco-cube-ai4sec-main/data_retrieval/data')   # folder with Test1..Test6/{ECO-EAWA,Random}/*.txt
Z=[0]*24
def L(*a): return list(a)+[0]*(24-len(a))
DIST={ # report tables 14,16,18,20,26,28 (Random, EAWA)
 'Test1':(L(0,0,4,0,16),L(20)),
 'Test2':(L(11,39,0,0,6),L(56)),
 'Test3':(L(28,28,28,16),[0]*7+[56]+[0]*4+[44]+[0]*11),
 'Test4':(L(28,28,30,50,25,39),[0]*8+[56,0,0,56,32]+[0]*9+[56,0]),  # EAWA list re-aligned to measured power (report list does not match IPMI)
 'Test5':([18,26,48,20,24,28,43,9,22,2,3,14,15,50,8,16,16,19,15,11,9,15,23,50],[0,0,0,0,0,56,56,56,0,0,0,56,56,0,0,0,0,0,56,56,0,0,56,56]),
 'Test6':([56,56,0,0,56,0,56,56,56,0,0,56,8,56,56,0,56,0,0,0,0,0,56,56],[40,21,18,30,45,18,14,22,27,32,17,10,43,21,53,18,41,24,27,51,26,4,52,26])}
ORDER=[('Left',u) for u in range(1,24,2)]+[('Right',u) for u in range(1,24,2)]
def parse(f):
    rows=[]
    for line in open(f).read().splitlines()[1:]:
        if line.strip().startswith('{'):
            for ts,lst in ast.literal_eval(line.strip()).items():
                r={}
                for x in lst:
                    for k,v in x.items():
                        try:r[k]=float(v)
                        except:pass
                rows.append(r)
    return rows
def srv(t,alg):
    out={}
    for f in glob.glob(f'{D}/{t}/{alg}/*.txt'):
        b=os.path.basename(f); m=re.search(r'firstrow(\d+)height2position(\w+)\.txt',b)
        if not m: continue
        rows=parse(f); g=lambda k:np.nanmean([r.get(k,np.nan) for r in rows])
        out[(m.group(2),int(m.group(1)))]=dict(P=g('HSC Input Power[Watts]'),tin=g('Inlet Temp[C]'),fan=(g('SYS FAN0[RPM]')+g('SYS FAN1[RPM]'))/2,
            pkg=g('P0 Package Power[Watts]')+g('P1 Package Power[Watts]'),tc=max(g('P0 Temp[C]'),g('P1 Temp[C]')))
    return out
R={}
for t in DIST:
    for alg in ('ECO-EAWA','Random'): R[(t,alg)]=srv(t,alg)
print("24-server totals (W) [measured]  vs report:")
for t in DIST:
    for ai,alg in enumerate(('Random','ECO-EAWA')):
        S=R[(t,alg)]; P=[S[k]['P'] for k in ORDER]; 
        print(t,alg,round(sum(P),1), end=' | ')
    print()
# Test6 label check: correlate per-server P with each list
for alg in ('ECO-EAWA','Random'):
    S=R[('Test6',alg)]; P=np.array([S[k]['P'] for k in ORDER])
    print('Test6',alg,'corr with list "Random":',round(np.corrcoef(P,DIST['Test6'][0])[0,1],2),' with list "EAWA":',round(np.corrcoef(P,DIST['Test6'][1])[0,1],2))
for t in ('Test5','Test3'):
    for alg in ('ECO-EAWA','Random'):
        S=R[(t,alg)]; P=np.array([S[k]['P'] for k in ORDER]); i=0 if alg=='Random' else 1
        print(t,alg,'corr',round(np.corrcoef(P,DIST[t][i])[0,1],2))
import pickle; pickle.dump((R,DIST,ORDER),open('table.pkl','wb'))
