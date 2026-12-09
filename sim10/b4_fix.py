"""거래 기록 열 이름 버그 수정 후 재계산: R4 꼬리 충격 60 · R7 거래 추세 · R8b 거래당 수익 · F 비용 비율"""
import sys, itertools
from f_lib import *
from f_lib import _go
sys.stdout.reconfigure(encoding='utf-8')
def TR(r): return r['trades'].rename(columns={'ret': 'r', 'entry': 'e', 'exit': 'x'})
R2 = pd.read_pickle('b4_r2.pkl'); res = R2['res']
res = res[~res.part.isin(['R4']) & ~((res.part == 'R7') & res.name.str.contains('추세'))]
RES = []
co, rs = run_old(); TV5, TVC = TR(rs['v5']), TR(rs['VCP-WF2'])
def shocked(r, tr, prob, shock_fn, seed):
    rng = np.random.default_rng(seed); hit = rng.random(len(tr)) < prob
    c = r['curve'].copy(); d = pd.Series(0.0, index=c.index)
    for _, x in tr[hit].iterrows():
        size = x.pnl / x.r if abs(x.r) > 1e-9 else 0
        d.iloc[int(x.t1) - S0] += size * (shock_fn(x) - x.r)
    return c + d.cumsum(), int(hit.sum())
for prob, sd in itertools.product((0.001, 0.005, 0.01), range(20)):
    cv5, h5 = shocked(rs['v5'], TV5, prob, lambda x: -0.303, 500 + sd)
    cvc, hc = shocked(rs['VCP-WF2'], TVC, prob, lambda x: min(x.r, -0.15), 900 + sd)
    s = summarize(cv5 + cvc); RES.append(dict(part='R4', name=f'꼬리 확률 {prob:.1%} · 난수 {sd}', prob=prob, seed=sd, hits=h5 + hc, **{k: s[k] for k in ('cagr', 'IS', 'OOS', 'mdd', 'sr')}, worst=s['worst_year']))
# 결정론적 최악: v5 최악 하룻밤 5건을 −30%로 (2023-04 CFD 사태형 연쇄)
w5 = TV5.copy(); idx = w5.sort_values('t0').index[np.linspace(0, len(w5) - 1, 5).astype(int)]
c = rs['v5']['curve'].copy(); d = pd.Series(0.0, index=c.index)
for i in idx:
    x = w5.loc[i]; d.iloc[int(x.t1) - S0] += (x.pnl / x.r if abs(x.r) > 1e-9 else 0) * (-0.303 - x.r)
s = summarize(c + d.cumsum() + rs['VCP-WF2']['curve']); RES.append(dict(part='R4', name='v5 하룻밤 −30% 5건 (고르게 분산)', cagr=s['cagr'], IS=s['IS'], OOS=s['OOS'], mdd=s['mdd'], sr=s['sr'], worst=s['worst_year']))
# R7 거래 추세
for k, tr in (('v5', TV5), ('VCP-WF2', TVC)):
    tr = tr.assign(y=DATES[tr.t0.astype(int)].year); g = tr.groupby('y').r.agg(['mean', 'count']); R2['extra'][f'R7_trade_{k}'] = g
    yy = g.index.values.astype(float); m = g['mean'].values * 100; b = np.polyfit(yy, m, 1); resid = m - np.polyval(b, yy)
    se = np.sqrt((resid ** 2).sum() / (len(yy) - 2) / ((yy - yy.mean()) ** 2).sum())
    RES.append(dict(part='R7', name=f'{k} 거래당 평균 수익 추세 (%p/년)', slope=round(b[0], 3), t=round(b[0] / se, 2), last2=round(tr[tr.y >= 2025].r.mean() * 100, 3), first5=round(tr[tr.y <= 2021].r.mean() * 100, 3)))
    print(k, '연도별 거래당 %', (g['mean'] * 100).round(2).to_dict(), '건수', g['count'].to_dict())
# R8b 거래당: 현재 상위 400 여부
TOP400 = np.isin(CODES, list(pd.read_pickle(os.path.join(engine10.HERE, 'prices10.pkl')).keys()))
for k, tr in (('v5', TV5), ('VCP-WF2', TVC)):
    tr = tr.assign(now400=TOP400[tr.j.astype(int)]); g = tr.groupby('now400').r.agg(['count', 'mean', 'median'])
    print(k, '현재 상위 400 여부별 거래당 수익', (g * [1, 100, 100]).round(3).to_dict('index'))
    for nb, x in tr.groupby('now400'):
        RES.append(dict(part='R8b', name=f'{k} 거래당 · 현재 상위400={nb}', n=len(x), avg=round(x.r.mean() * 100, 3), med=round(x.r.median() * 100, 3), win=round((x.r > 0).mean() * 100, 1)))
# F 비용 비율 (Carver 속도 제한): 기준 슬리피지에서 비용 전 이익 대비 비용
for k, tr in (('v5', TV5), ('VCP-WF2', TVC)):
    gross = (tr.x / tr.e - 1).mean(); net = tr.r.mean(); print(k, f'비용 전 {gross:.4%} · 비용 후 {net:.4%} · 비용 비율 {(gross - net) / gross:.1%}')
    RES.append(dict(part='F2', name=f'{k} 비용 비율 (Carver ≤ 1/3)', gross=round(gross * 100, 3), net=round(net * 100, 3), cost_share=round((gross - net) / gross, 3)))
R2['res'] = pd.concat([res, pd.DataFrame(RES)], ignore_index=True); pd.to_pickle(R2, 'b4_r2.pkl')
x = pd.DataFrame(RES); print(x[x.part == 'R4'].groupby('prob')[['cagr', 'mdd', 'worst', 'hits']].median()); print(x[x.part == 'R4'].tail(1)[['name', 'cagr', 'mdd']].to_string()); print(x[x.part.isin(['R7', 'R8b', 'F2'])].dropna(axis=1, how='all').to_string(index=False)); print('total', len(R2['res']))
