import pandas as pd, numpy as np, warnings; warnings.filterwarnings('ignore')
from engine import *; from strats import *
mf = lambda t: bool(KI.mf.get(t, False)); mf60 = lambda t: bool(KI.mf60.get(t, False))
print('KOSPI 월말:', KI.Close[KI.index>=START].resample('ME').last().round(0).astype(int).to_dict().values())
print('지수>20선 비율 H1 %.0f%% H2 %.0f%%'%(KI.mf[(KI.index>=START)&(KI.index<MID)].mean()*100, KI.mf[KI.index>=MID].mean()*100))
CB=close_bet2(20,1.5,0.02,0.7); VB=vol_breakout(0.5,True,'next_open'); WR=weak_close_rebound()
C3=combo([(CB,1),(VB,1),(WR,1)],'조합_종가베팅+변동성돌파+저가마감반등')
runs=[(C3,dict(mfilter=mf)),(C3,dict(mfilter=mf,K=3)),(gap_aware_exit(C3),dict(mfilter=mf)),
      (vb_close(0.5),{}),(vb_close(0.5),dict(mfilter=mf)),(WR,dict(mfilter=mf)),(gap_aware_exit(WR),{}),
      (CB,dict(mfilter=mf,K=3)),(gap_aware_exit(trend_close_hold()),dict(mfilter=mf)),(C3,dict(mfilter=mf60))]
rows=[]
for i,(s,kw) in enumerate(runs,36):
    r=run(s,**kw); r['run']=i; r['label']+=''.join(f' {k}={v.__name__ if callable(v) else v}' for k,v in kw.items()).replace('<lambda>','지수>20선'); rows.append(r)
R=pd.DataFrame(rows); R.to_csv('round3.csv',index=False,encoding='utf-8-sig')
print(R[['run','label','ret','H1','H2','mdd','n','win','avg','avgH1','avgH2','pf']].to_string(index=False))
