from f_lib import *
import engine10 as E
pc=np.vstack([np.full(N,np.nan),Cl[:-1]]); J=(np.abs(Cl/pc-1)>0.31)&UNIV
co,ro=run_old(); cn,rn=run_n1()
for nm,trs in [('OLD-'+k,v['trades']) for k,v in ro.items() if isinstance(v,dict) and 'trades' in v]+[('N1',rn['trades'])]:
    hit=[(str(DATES[int(a)].date()),E.NAMES[CODES[int(j)]],round(float(r),3)) for a,b,j,r in zip(trs.t0,trs.t1,trs.j,trs.ret) if J[int(a)+1:int(b)+1,int(j)].any()]
    print(nm,len(trs),'점프 포함 거래',hit)
