"""③ 주간 500회: 주봉 조건 × 지수 주봉 필터 × 진입 요일 × 보유 기간 → 약 520주 평가 + 주간 워크포워드"""
import numpy as np, pandas as pd, time, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
from specs10 import *
vx = V / P(VMA20); R5 = Cl / shift(Cl, 5) - 1
NS = (vx >= 5).astype(int) + (BODY >= 0.12) + (DISP20 >= 0.20) + (R5 >= 0.25)
base = lambda vmin: (Cl > P(HH[20])) & (BODY >= 0.02) & (CLV >= 0.7) & (vx >= vmin)
STR = {'v3(2배·겹침2)': (base(2) & (NS >= 2), MF['ma20'] & MF['ma60']), 'v2(1.5배·1개)': (base(1.5) & (NS >= 1), MF['ma20']), '2배·1개': (base(2) & (NS >= 1), MF['ma20'] & MF['ma60'])}
# 주봉 (완료된 직전 주 기준 → 미래 정보 없음)
wk = DATES.to_period('W-FRI'); wid = pd.factorize(wk)[0]; nW = wid.max() + 1
def wagg(x, f):
    return pd.DataFrame(x).groupby(wid).agg(f).to_numpy()
WC, WO, WH, WV = wagg(Cl, 'last'), wagg(O, 'first'), wagg(H, 'max'), wagg(V, 'sum')
def wma(x, n): return pd.DataFrame(x).rolling(n, min_periods=n).mean().to_numpy()
def back(xw):  # 직전 완료 주 값을 일별로
    prev = np.vstack([np.full((1, xw.shape[1]), np.nan), xw[:-1]]); return prev[wid]
WMA = {n: wma(WC, n) for n in (10, 20, 40)}
W52 = pd.DataFrame(WH).rolling(52, min_periods=40).max().to_numpy()
WF = {'없음': np.ones((T, N), bool), '주봉 10주선 위': back(WC > WMA[10]), '주봉 20주선 위': back(WC > WMA[20]),
      '주봉 정배열(10>20>40)': back((WMA[10] > WMA[20]) & (WMA[20] > WMA[40])), '52주 신고가 돌파': Cl > back(W52),
      '직전 주 양봉': back(WC > WO), '직전 주 거래량 2배': back(WV > 2 * wma(WV, 10)), '직전 주 음봉(눌림 후)': back(WC < WO)}
kw = pd.Series(kc).groupby(wid).last().to_numpy(); kwp = np.r_[np.nan, kw[:-1]]
km = lambda n: np.r_[np.nan, pd.Series(kw).rolling(n).mean().to_numpy()[:-1]][wid]
WF = {k: np.nan_to_num(v.astype(float)) > 0.5 for k, v in WF.items()}
MW = {'없음': np.ones(T, bool), '지수 주봉 10주선 위': np.nan_to_num(kwp[wid] > km(10)) > 0, '지수 주봉 20주선 위': np.nan_to_num(kwp[wid] > km(20)) > 0}
WD = DATES.weekday.to_numpy()
DAYS = {'전 요일': np.ones(T, bool), '월요일 제외': WD != 0, '금요일 제외': WD != 4}
DN = ['월', '화', '수', '목', '금']
grid = []
for st in STR:
    for wf in WF:
        for mw in MW:
            for dy in DAYS: grid.append((st, wf, mw, dy, 3, 'next_open'))
for st in STR:
    for wf in WF:
        for mw in MW:
            for K in (2, 5): grid.append((st, wf, mw, '전 요일', K, 'next_open'))
for st in STR:
    for d in range(5):
        for mw in MW: grid.append((st, '없음', mw, d, 3, 'next_open'))
for wf in WF:
    for mw in MW:
        for h in ('nd2', 'nd5'): grid.append(('v3(2배·겹침2)', wf, mw, '전 요일', 3, h))
for wf in WF:
    for mw in MW: grid.append(('v3(2배·겹침2)', wf, mw, '전 요일', 4, 'next_open'))
for wf in WF:
    for mw in MW: grid.append(('v2(1.5배·1개)', wf, mw, '전 요일', 3, 'nd5'))
grid = grid[:500]; print('runs', len(grid))
rows, Wk = [], {}; t0 = time.time()
for rid, (st, wf, mw, dy, K, h) in enumerate(grid, 1):
    o, fm = STR[st]; o = o & WF[wf] & ((WD == dy)[:, None] if isinstance(dy, int) else DAYS[dy][:, None])
    sp = S(o, vx * (Cl / P(HH[20])), 'close', **close_exit(h))
    r = run(sp, K, fm & MW[mw]); w = r['weekly']; w = w[w.index >= '2017-01']; Wk[rid] = w
    act = w[w != 0]
    rows.append(dict(run=rid, strength=st, wfilt=wf, mkt=mw, day=DN[dy] + '요일만' if isinstance(dy, int) else dy, K=K, hold=h, cagr=r['cagr'], IS=r['IS'], OOS=r['OOS'], mdd=r['mdd'], n=r['n'], win=r['win'], avg=r['avg'],
                     wwin=round((act > 0).mean() * 100, 1), wact=round(len(act) / len(w) * 100, 1), wworst=round(w.min() * 100, 1), wsharpe=round(w.mean() / w.std() * np.sqrt(52), 2) if w.std() > 0 else 0))
    if rid % 100 == 0: print(rid, round(time.time() - t0), 's', flush=True)
R = pd.DataFrame(rows); WM = pd.DataFrame(Wk).T; R.to_csv('wk500.csv', index=False, encoding='utf-8-sig')
pd.set_option('display.width', 250)
print(R.sort_values('wsharpe', ascending=False).head(12).drop(columns=['run']).to_string(index=False))
b = R[(R.hold == 'next_open') & (R.K == 3)]
for c in ('wfilt', 'mkt', 'day', 'strength'):
    g = b[b.day.isin(['전 요일', '월요일 제외', '금요일 제외'])] if c != 'day' else b
    print('\n■', c); print(g.groupby(c)[['cagr', 'IS', 'OOS', 'mdd', 'avg', 'wsharpe']].median().round(2).sort_values('wsharpe', ascending=False).to_string())
h = R[(R.strength == 'v3(2배·겹침2)') & (R.day == '전 요일') & (R.K == 3)]
print('\n■ hold (v3)'); print(h.groupby('hold')[['cagr', 'IS', 'OOS', 'mdd', 'wsharpe']].median().round(2).to_string())
# 짝 비교: 주봉 필터 vs 없음 (v3, 전 요일, K3, next_open)
x = b[b.day == '전 요일']; base_ = x[x.wfilt == '없음'][['strength', 'mkt', 'cagr', 'IS', 'OOS', 'mdd', 'wsharpe']]
pr = x.merge(base_, on=['strength', 'mkt'], suffixes=('', '_b'))
pr = pr.assign(dc=pr.cagr - pr.cagr_b, dIS=pr.IS - pr.IS_b, dOOS=pr.OOS - pr.OOS_b, dmdd=pr.mdd - pr.mdd_b, dsh=pr.wsharpe - pr.wsharpe_b)
PW = pr.groupby('wfilt')[['dc', 'dIS', 'dOOS', 'dmdd', 'dsh']].median().round(2).sort_values('dsh', ascending=False); print('\n■ 주봉 필터 짝 비교'); print(PW.to_string())
# 주간 워크포워드
ws = list(WM.columns); res = []
def ann(x): return (np.prod(1 + np.array(x)) ** (52 / len(x)) - 1) * 100
st0 = 156
for lb in (13, 26, 52, 104):
    for nm, sc in {'누적수익': lambda h: (1 + h).prod(1), '주간 샤프': lambda h: h.mean(1) / h.std(1).replace(0, np.nan)}.items():
        out = [WM.loc[sc(WM[ws[i - lb:i]]).idxmax(), ws[i]] for i in range(st0, len(ws))]
        res.append(dict(method=f'{nm}/{lb}주', cagr=round(ann(out), 2), worst=round(min(out) * 100, 1)))
out = [WM.loc[(WM[ws[i - 52:i]].mean(1) / WM[ws[i - 52:i]].std(1)).idxmin(), ws[i]] for i in range(st0, len(ws))]
res.append(dict(method='반대: 직전 최악/52주', cagr=round(ann(out), 2), worst=round(min(out) * 100, 1)))
v3id = R[(R.strength == 'v3(2배·겹침2)') & (R.wfilt == '없음') & (R.mkt == '없음') & (R.day == '전 요일') & (R.K == 3) & (R.hold == 'next_open')].run.iloc[0]
fx = WM.loc[v3id, ws[st0:]]; res.append(dict(method='고정 v3', cagr=round(ann(fx.values), 2), worst=round(fx.min() * 100, 1)))
W = pd.DataFrame(res); print(W.to_string(index=False))
# 요일 효과 (v3·v2 신호의 진입 요일별 평균 순수익, 앞/뒤 5년)
nxtO = shift(O, -1); NET = nxtO * (1 - FEE - SLIP - TAXV[:, None]) / (Cl * (1 + FEE + SLIP)) - 1
dow = []
for st in ('v3(2배·겹침2)', 'v2(1.5배·1개)'):
    o, fm = STR[st]; o = o & UNIV & ~BAD & ~BAD_NEXT & fm[:, None]; o[:S0] = False
    tt, jj = np.where(o)
    df = pd.DataFrame(dict(d=WD[tt], r=NET[tt, jj] * 100, half=np.where(DATES[tt] < SPLIT, 'IS', 'OOS'), gap=GAPDAYS[tt]))
    g = df.groupby(['d', 'half']).r.agg(['mean', 'count']).unstack().round(3); g.index = [DN[i] for i in g.index]; print('\n■ 요일별', st); print(g.to_string())
    gg = df.groupby([df.gap >= 3, 'half']).r.mean().unstack().round(3); print('주말/연휴 넘김', gg.to_string())
    dow.append(dict(st=st, rows=[dict(d=DN[i], **{f'{a}_{b}': float(g.loc[DN[i], (a, b)]) for a in ('mean', 'count') for b in ('IS', 'OOS')}) for i in range(5)]))
pd.to_pickle(dict(R=R, WM=WM, W=W, PW=PW.reset_index(), v3id=int(v3id), dow=dow), 'wk500_all.pkl')
