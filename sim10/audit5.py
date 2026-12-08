from f_lib import *
import engine10 as E
pc=np.vstack([np.full(N,np.nan),Cl[:-1]]); J=(np.abs(Cl/pc-1)>0.31)&UNIV
# 점프 전 60일 ~ 점프일 사이 해당 종목 신규 매수 금지 (점프를 '알 수 없는 사건'으로 제외)
blk=np.zeros((T,N),bool)
for t,j in np.argwhere(J): blk[max(0,t-250):t+1,j]=True
sp,K,f=N1; s2=dict(sp); s2['order']=sp['order']&~blk
r0=run_n1()[1]; r1=run_n1(model=(s2,K,f))[1]
print('N1 원래',r0['cagr'],r0['mdd'],'점프 종목 제외',r1['cagr'],r1['mdd'],r1['n'])
