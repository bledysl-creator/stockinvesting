import pandas as pd, numpy as np, warnings; warnings.filterwarnings('ignore')
from engine import *; from strats import *
mf = lambda t: bool(KI.mf.get(t, False)); mf60 = lambda t: bool(KI.mf60.get(t, False))
runs = [
 (random_close(1),{}),(random_close(2),{}),
 (trend_close_hold(),{}),(trend_close_hold(),dict(mfilter=mf)),
 (close_bet2(60,2.0,0.03,0.7),dict(mfilter=mf)),
 (close_bet2(20,1.5,0.02,0.7),{}),(close_bet2(20,1.5,0.02,0.7),dict(mfilter=mf)),
 (close_bet2(20,1.5,0.02,0.7,trend=True),{}),
 (strong_close(0.02,0.9,True),{}),(strong_close(0.02,0.9,True),dict(mfilter=mf)),
 (strong_close(0.01,0.8,False),{}),
 (weak_close_rebound(),{}),
 (vol_breakout(0.5,True,'next_open'),{}),(vol_breakout(0.5,True,'next_open'),dict(mfilter=mf)),
 (close_bet2(20,1.5,0.02,0.7,hold='next_close'),{}),
]
rows=[]
for i,(s,kw) in enumerate(runs,21):
    r=run(s,K=5,**kw); r['run']=i; r['label']+=(' +시장필터' if kw else ''); rows.append(r)
R=pd.DataFrame(rows); R.to_csv('round2.csv',index=False,encoding='utf-8-sig')
print(R[['run','label','ret','H1','H2','mdd','n','win','avg','pf']].to_string(index=False))
