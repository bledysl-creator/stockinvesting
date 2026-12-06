import pandas as pd, numpy as np, warnings; warnings.filterwarnings('ignore')
import engine; from engine import *; from strats import *
mf = lambda t: bool(KI.mf.get(t, False))
CB=close_bet2(20,1.5,0.02,0.7); VBC=vb_close(0.5)
MY=combo([(CB,1),(VBC,1)],'MY_종가돌파확정베팅(종가베팅+변동성돌파확정)')
rows=[]
def go(i,s,label,**kw):
    r=run(s,record=True,**kw); r['run']=i; r['label']=label; rows.append(r); return r
best=go(46,MY,'MY 기본 K=3 +지수>20선',K=3,mfilter=mf)
go(47,MY,'MY K=5 +지수>20선',K=5,mfilter=mf)
go(48,MY,'MY K=3 시장필터 없음',K=3)
engine.BUY_COST+=0.001; engine.SELL_COST+=0.001
go(49,MY,'MY K=3 +필터, 슬리피지 +0.2%',K=3,mfilter=mf)
engine.BUY_COST-=0.001; engine.SELL_COST-=0.001
go(50,MY,'MY K=3 +필터, 시작 1개월 늦춤',K=3,mfilter=mf,start=pd.Timestamp('2026-01-05'))
R=pd.DataFrame(rows); R.drop(columns=['curve','trades']).to_csv('round4.csv',index=False,encoding='utf-8-sig')
print(R[['run','label','ret','H1','H2','mdd','n','win','avg','avgH1','avgH2','pf','final']].to_string(index=False))
T=best['trades']; T['name']=T.code.map(NAMES); T['m']=pd.to_datetime(T.entry_date).dt.to_period('M')
print(T.groupby('m').agg(n=('ret','size'),avg=('ret',lambda x:round(x.mean()*100,2)),pnl=('pnl',lambda x:int(x.sum()))).to_string())
print(T.groupby('name').agg(n=('ret','size'),pnl=('pnl',lambda x:int(x.sum()))).sort_values('pnl').iloc[[0,1,2,-3,-2,-1]].to_string())
c=best['curve']; print('최고평가', int(c.max()), c.idxmax().date(), '최종', int(c.iloc[-1]))
pd.to_pickle(best,'best.pkl')
