import pandas as pd, numpy as np, warnings; warnings.filterwarnings('ignore')
from engine import *; from strats import *
mf = lambda t: bool(KI.mf.get(t, False))
runs = [
 (random_open(1),{}),(random_open(2),{}),(random_open(3),{}),
 (gap_go(0.02,0.02),{}),(gap_go(0.01,0.02,0.03),{}),
 (prev_high_break(True,0.02),{}),(prev_high_break(False,0.02),{}),
 (vol_breakout(0.5),{}),(vol_breakout(0.5,True),{}),(vol_breakout(0.5,False,'next_open'),{}),
 (ref_candle_half('day'),{}),(ma5_pullback('day'),{}),
 (gap_down_trap(0.02),{}),(close_bet('next_open'),{}),(close_bet('next_close',0.03,0.05),{}),
 (vol_surge_next_open(),{}),(disparity_rebound(-0.05),{}),(hwangbong(),{}),
 (rulebook_swing('B1'),{}),(rulebook_swing('B2'),{}),
]
rows=[]
for i,(s,kw) in enumerate(runs,1):
    r=run(s,K=5,**kw); r['run']=i; rows.append(r); print(i, r['label'], r['ret'], r['H1'], r['H2'], r['n'], flush=True)
# 벤치마크
k=KOSPI.Close[(KOSPI.index>=START)]; bh={c:D[c].Close[D[c].index>=START] for c in D}
ew=np.mean([s.iloc[-1]/s.iloc[0]-1 for s in bh.values()])*100
R=pd.DataFrame(rows); R.to_csv('round1.csv',index=False,encoding='utf-8-sig')
print(R[['run','label','ret','H1','H2','mdd','n','win','avg','pf']].to_string(index=False))
print('KOSPI B&H', round((k.iloc[-1]/k.iloc[0]-1)*100,1), ' 50종목 동일비중 B&H', round(ew,1))
