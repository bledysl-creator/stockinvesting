import pandas as pd, numpy as np, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from engine import summarize
B = os.path.dirname(os.path.abspath(__file__))
T = pd.read_pickle(f'{B}/trades.pkl'); F = pd.read_pickle(f'{B}/fwd.pkl'); BS = pd.read_pickle(f'{B}/base.pkl')
pd.set_option('display.width', 250)

print('=== 1. 신호 후 선행수익률(%) vs 무작위 기준 (비용 미차감) ===')
base = BS.dropna();
def ev(x):
    return pd.Series(dict(n=len(x), f5=x.f5.mean()*100, f20=x.f20.mean()*100, f20med=x.f20.median()*100, p20up=(x.f20>0).mean()*100))
e = F.dropna().groupby('rule').apply(ev)
e.loc['BASE_전체'] = ev(base)
e.loc['BASE_시장필터ON'] = ev(base[base.mf])
e.loc['BASE_시장필터OFF'] = ev(base[~base.mf])
print(e.round(2).to_string())
print()
print('=== 1b. 시장필터 ON 일 때의 신호 선행수익 ===')
print(F[F.mf].dropna().groupby('rule').apply(ev).round(2).to_string())

print('\n=== 2. 매매 시뮬레이션 (비용 0.3% 차감) ===')
res = []
for (r, ex, mf), g in T.groupby(['rule', 'exit_cfg', 'mfilter']):
    s = summarize(g.to_dict('records'), r); s.update(exit=ex, mf=mf)
    g2 = g.assign(y=pd.to_datetime(g.entry_date).dt.year)
    s['IS_avg(~2019)'] = round(g2[g2.y <= 2019].ret.mean() * 100, 2)
    s['OOS_avg(2020~)'] = round(g2[g2.y >= 2020].ret.mean() * 100, 2)
    res.append(s)
R = pd.DataFrame(res)
cols = ['rule', 'exit', 'mf', 'n', 'win', 'avg', 'med', 'pf', 'avg_win', 'avg_loss', 'days', 'IS_avg(~2019)', 'OOS_avg(2020~)']
R = R[cols]
R.to_csv(f'{B}/summary.csv', index=False, encoding='utf-8-sig')
for ex in sorted(R.exit.unique()):
    print('\n---', ex)
    print(R[R.exit == ex].sort_values(['mf', 'pf'], ascending=[True, False]).to_string(index=False))

print('\n=== 3. 연도별 평균수익(%) — B_스윙, 시장필터 ON ===')
g = T[(T.exit_cfg.str.startswith('B')) & T.mfilter].copy(); g['y'] = pd.to_datetime(g.entry_date).dt.year
print((g.pivot_table(index='rule', columns='y', values='ret', aggfunc='mean') * 100).round(1).to_string())
