"""대시보드 데이터(docs/data.json) 생성"""
import os, json, pandas as pd, numpy as np, warnings; warnings.filterwarnings('ignore')
from engine import *; from strats import *
mf = lambda t: bool(KI.mf.get(t, False))
CB=close_bet2(20,1.5,0.02,0.7); VBC=vb_close(0.5)
MY=combo([(CB,1),(VBC,1)],'MY')
best=run(MY,K=3,mfilter=mf,record=True)
nof=run(MY,K=3,record=True)
c=best['curve']; idx=c.index
k=KI.Close.reindex(idx).ffill(); k=k/k.iloc[1]*SEED; k.iloc[0]=SEED
ew=pd.concat([D[x].Close.reindex(idx).ffill()/D[x].Close.reindex(idx).ffill().iloc[1] for x in D],axis=1).mean(axis=1)*SEED; ew.iloc[0]=SEED
curve=[dict(d=str(t.date()),my=round(c[t]),kospi=round(k[t]),ew=round(ew[t]),nof=round(nof['curve'].reindex(idx).ffill()[t])) for t in idx]
T=best['trades'].copy(); T['name']=T.code.map(NAMES)
T['m']=pd.to_datetime(T.entry_date).dt.strftime('%Y-%m')
months=pd.period_range('2025-12','2026-12',freq='M').strftime('%Y-%m')
mg=T.groupby('m').agg(n=('ret','size'),pnl=('pnl','sum'),win=('ret',lambda x:(x>0).mean()*100))
monthly=[dict(m=m,n=int(mg.n.get(m,0)),pnl=round(float(mg.pnl.get(m,0))),win=round(float(mg.win.get(m,0)),1)) for m in months]
sigs={}
for x in D:
    a=CB(x,D[x]); b=VBC(x,D[x]); sigs[x]=(a.order.fillna(False).astype(bool),b.order.fillna(False).astype(bool),D[x].Volume/D[x].vma20.shift(1))
def sigtype(code,t):
    a,b,v=sigs[code]; return ('종가베팅' if a.get(t,False) else '변동성돌파 확정' if b.get(t,False) else '-'), round(float(v.get(t,np.nan)),2)
trades=[]
for i,r in enumerate(T.itertuples(),1):
    st,vx=sigtype(r.code,pd.Timestamp(r.entry_date))
    trades.append(dict(no=i,e=str(pd.Timestamp(r.entry_date).date()),x=str(pd.Timestamp(r.exit_date).date()),code=r.code,name=r.name,
        ep=round(float(r.entry)),xp=round(float(r.exit)),ret=round(r.ret*100,2),gross=round((r.exit/r.entry-1)*100,2),pnl=round(r.pnl),size=round(r.size),sig=st,volx=vx,reason='익일 시가 청산'))
ohlc={}
for x in D:
    d=D[x][(D[x].index>=START-pd.Timedelta(days=45))&(D[x].index<=END)]
    ohlc[x]=dict(d=[str(t.date()) for t in d.index],o=d.Open.round(2).tolist(),h=d.High.round(2).tolist(),l=d.Low.round(2).tolist(),c=d.Close.round(2).tolist(),
                 ma5=d.ma5.round(1).tolist(),ma20=d.ma20.round(1).tolist())
st=T.groupby('name').agg(n=('ret','size'),pnl=('pnl','sum'),avg=('ret','mean')).sort_values('pnl')
stocks=[dict(name=n,n=int(r.n),pnl=round(r.pnl),avg=round(r.avg*100,2)) for n,r in st.iterrows()]
R=pd.read_csv('all_50_runs.csv')
rnd=lambda i:1 if i<=20 else 2 if i<=35 else 3 if i<=45 else 4
runs=[dict(run=int(r.run),round=rnd(r.run),label=r.label,ret=r.ret,H1=r.H1,H2=r.H2,mdd=r.mdd,n=int(r.n),win=r.win,avg=r.avg,pf=None if pd.isna(r.pf) else r.pf) for r in R.itertuples()]
# 야간/장중 분해
on=[];intra=[]
for x,d in D.items():
    y=d[d.index>=START]; on.append(y.Open/d.Close.shift(1).reindex(y.index)-1); intra.append(y.Close/y.Open-1)
on=pd.concat(on); intra=pd.concat(intra)
def half(s,a,b): m=(s.index>=a)&(s.index<b); return round(s[m].mean()*100,3)
decomp=dict(on=round(on.mean()*100,3),intra=round(intra.mean()*100,3),onH1=half(on,START,MID),onH2=half(on,MID,END+pd.Timedelta(days=1)),
            intraH1=half(intra,START,MID),intraH2=half(intra,MID,END+pd.Timedelta(days=1)),onPos=round((on>0).mean()*100,1),intraPos=round((intra>0).mean()*100,1))
kc=KI.Close; a=kc[kc.index>=START].iloc[0]; m=kc[kc.index<MID].iloc[-1]
summary=dict(seed=SEED,final=int(c.iloc[-1]),ret=best['ret'],H1=best['H1'],H2=best['H2'],mdd=best['mdd'],n=best['n'],win=best['win'],avg=best['avg'],pf=best['pf'],
             kospi=round((kc.iloc[-1]/a-1)*100,1),kospiH1=round((m/a-1)*100,1),kospiH2=round((kc.iloc[-1]/m-1)*100,1),ew=round((ew.iloc[-1]/SEED-1)*100,1),
             start=str(START.date()),end=str(END.date()),mid=str(MID.date()),peak=int(c.max()),peakDate=str(c.idxmax().date()))
uni=[dict(code=r.Code,name=r.Name,marcap=round(r.MarcapAtStart/1e12,1)) for r in U.itertuples()]
def clean(o):
    if isinstance(o,dict): return {k:clean(v) for k,v in o.items()}
    if isinstance(o,list): return [clean(v) for v in o]
    if isinstance(o,(float,np.floating)): return None if not np.isfinite(o) else float(o)
    if isinstance(o,np.integer): return int(o)
    return o
json.dump(clean(dict(ohlc=ohlc,summary=summary,curve=curve,monthly=monthly,trades=trades,stocks=stocks,runs=runs,decomp=decomp,universe=uni,generated='2026-12-06')),
          open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','docs','data.json'),'w',encoding='utf-8'),ensure_ascii=False,allow_nan=False)
print(summary); print(decomp); print(len(trades),'trades')
