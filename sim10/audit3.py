import os; os.environ.setdefault('SIM_UNI','ALL')
import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
import engine10 as E
O,H,L,C,V,U,D=E.O,E.H,E.L,E.Cl,E.V,E.UNIV,E.DATES
f=np.isfinite(H)&U
a=f&(C>H*1.0001); print('C>H 중 H==0',int((a&(H<=0)).sum()),'H>0',int((a&(H>0)).sum()))
i=np.argwhere(a&(H>0))[:8]; print([(str(D[t].date()),E.NAMES[E.CODES[j]],O[t,j],H[t,j],L[t,j],C[t,j],V[t,j]) for t,j in i])
z=U&(O<=0); print('O==0 & V==0',int((z&(V<=0)).sum()),'O==0 & V>0',int((z&(V>0)).sum()))
