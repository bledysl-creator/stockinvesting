import os; os.environ.setdefault('SIM_UNI','ALL')
import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
import engine10 as E
O,H,L,C,V,U,D=E.O,E.H,E.L,E.Cl,E.V,E.UNIV,E.DATES
f=np.isfinite(H)&np.isfinite(L)&U
print('H<L',int((f&(H<L)).sum()),'C>H',int((f&(C>H*1.0001)).sum()),'C<L',int((f&(C<L*0.9999)).sum()),'O>H',int((f&(O>H*1.0001)).sum()),'O<L',int((f&(O<L*0.9999)).sum()),'O==0',int((U&(O<=0)).sum()))
b=f&((O>H*1.0001)|(O<L*0.9999)); print('O밖 연도별',pd.Series(b.sum(1),index=D).resample('YE').sum().to_dict())
bv=b&(V<=0); print('O밖 & 거래량0',int(bv.sum()))
# 크기
i=np.argwhere(b)[:5]; print([(str(D[t].date()),E.NAMES[E.CODES[j]],O[t,j],H[t,j],L[t,j],C[t,j],V[t,j]) for t,j in i])
# 2026 지수 급변 날 — 유니버스 종목 수익 중앙과 비교
pc=np.vstack([np.full(C.shape[1],np.nan),C[:-1]]); r=C/pc-1
kr=pd.Series(E.kc,index=D).pct_change()
for d in ['2026-03-04','2026-03-05','2026-07-28','2026-07-31','2020-03-19','2024-08-05']:
    t=D.get_loc(pd.Timestamp(d)); m=U[t]&~E.ISKQ
    w=np.nan_to_num(C[t]*np.array([E.SHARES.get(c,0) for c in E.CODES],float))
    cw=np.nansum(r[t][m]*w[m])/np.nansum(w[m]*np.isfinite(r[t][m]))
    print(d,'지수',round(kr.iloc[t]*100,1),'종목중앙',round(np.nanmedian(r[t][m])*100,1),'시총가중',round(cw*100,1))
