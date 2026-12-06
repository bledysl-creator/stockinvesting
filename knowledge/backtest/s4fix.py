import pandas as pd,numpy as np,glob,os,sys,warnings
warnings.filterwarnings('ignore')
from engine import *
U=pd.read_csv('universe.csv',dtype={'Code':str}); mk=dict(zip(U.Code,U.Market))
idx={}
for k,f in [('KOSPI','KS11'),('KOSDAQ','KQ11')]:
    x=pd.read_csv(f'data/{f}.csv',parse_dates=['Date'],index_col='Date'); idx[k]=x.Close>x.Close.rolling(60).mean()
def s4(d,frac):
    ref=(d.Volume>=3*d.vma20)&(d.Volume>d.vmax120)&(d.body>=0.07)&(d.Close>d.hh60)&(d.upwick<d.body/2)
    lvl=(d.Close-(d.Close-d.Open)*frac).where(ref).ffill(limit=10)
    ro=d.Open.where(ref).ffill(limit=10)
    recent=ref.shift(1).rolling(10).max().fillna(0).astype(bool)
    # still valid: no close below ref open since ref (checked with previous days only)
    broke=(d.Close<ro).astype(int)
    m=recent&(d.Low<=lvl)&(d.Open>ro)&~(broke.shift(1).rolling(10).max().fillna(0).astype(bool))
    first=m&~(m.shift(1).rolling(10).max().fillna(0).astype(bool))
    return np.where(first.values)[0], np.minimum(d.Open,lvl).values, (ro*0.98).values
EX={'A_단타':dict(stop_pct=0.03,target_pct=0.05,max_days=3),'B_스윙':dict(ma=20,stop_pct=0.06,max_days=60),
    'C_추세':dict(ma=60,stop_pct=0.10,max_days=250),'D_고정':dict(stop_pct=0.06,target_pct=0.12,max_days=20)}
rows=[]
for f in glob.glob('data/*.csv'):
    c=os.path.basename(f)[:-4]
    if not c[0].isdigit(): continue
    mf=idx[mk.get(c,'KOSPI')]
    for seg in segments(load(c)):
        d=ind(seg).iloc[240:]
        if len(d)<100: continue
        mfa=mf.reindex(d.index).ffill().fillna(False).values; C=d.Close.values
        for frac in (1/3,1/2):
            sig,ep,sp=s4(d,frac)
            for en,e in EX.items():
                for filt in (False,True):
                    s=sig[mfa[sig]] if filt else sig
                    if not len(s): continue
                    kw=dict(target_pct=e.get('target_pct'),max_days=e['max_days'],entry_px=ep[s])
                    if en=='A_단타': kw['stop_pct']=0.03
                    else: kw['stop_px']=np.maximum(sp[s],ep[s]*(1-e['stop_pct']))
                    if 'ma' in e:
                        ma=d[f"ma{e['ma']}"].values; kw['exit_fn']=lambda dd,i,s0,ma=ma,C=C:C[i]<ma[i]
                    for t in simulate(d,s,**kw):
                        t.update(frac=round(frac,2),exit_cfg=en,mf=filt); rows.append(t)
T=pd.DataFrame(rows); T['y']=pd.to_datetime(T.entry_date).dt.year
out=[]
for k,g in T.groupby(['frac','exit_cfg','mf']):
    s=summarize(g.to_dict('records'),str(k)); s['IS']=round(g[g.y<=2019].ret.mean()*100,2); s['OOS']=round(g[g.y>=2020].ret.mean()*100,2); out.append(s)
print(pd.DataFrame(out).to_string(index=False))
T.to_pickle('s4trades.pkl')
