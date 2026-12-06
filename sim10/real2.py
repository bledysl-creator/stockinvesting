"""√신호강도 배분 강건성 + 알파 감쇠 + 몬테카를로 + 꼬리 위험"""
import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); np.seterr(all='ignore')
exec(open('real.py', encoding='utf-8').read().split('rows = []; t0')[0])
base = sig(); rk = SC / np.nanmedian(np.where(base, SC, np.nan)); SQ = np.sqrt(rk)
out = {}
rows = []
for nm, sz in (('균등', None), ('√신호강도', SQ)):
    for K in (3, 4, 5, 6):
        for sl in ('base', 'stress'):
            engine10.SLIPJ = np.where(ISKQ, 0.001, 0.0005) if sl == 'base' else np.where(ISKQ, 0.003, 0.0015)
            for mp in (0.01, 0.005):
                r = run(S(base, SC + RANKB, 'close', hold='next_open'), K, OWN, max_part=mp, sizer=sz, size_cap=2.0)
                rows.append(dict(sizer=nm, K=K, slip=sl, cap=mp, cagr=r['cagr'], IS=r['IS'], OOS=r['OOS'], mdd=r['mdd']))
engine10.SLIPJ = np.where(ISKQ, 0.001, 0.0005)
SZ = pd.DataFrame(rows); out['sz'] = SZ
print(SZ.pivot_table(index=['K', 'slip', 'cap'], columns='sizer', values=['cagr', 'OOS', 'mdd']).round(1).to_string())
# v4.1 = √신호강도, K5 / v4 = 균등 K5 → 기록 + 몬테카를로
R4 = run(S(base, SC + RANKB, 'close', hold='next_open'), 5, OWN, max_part=0.01, record=True)
R41 = run(S(base, SC + RANKB, 'close', hold='next_open'), 5, OWN, max_part=0.01, sizer=SQ, size_cap=2.0, record=True)
out['curve4'], out['curve41'] = R4['curve'], R41['curve']; out['y4'], out['y41'] = R4['yearly'], R41['yearly']
# 알파 감쇠: 연도별 전체 신호(시장 필터 통과)의 다음 날 시가 순수익
SL = np.where(ISKQ, 0.001, 0.0005)[None, :]
NET = shift(O, -1) * (1 - FEE - SL - TAXV[:, None]) / (Cl * (1 + FEE + SL)) - 1
o = base & UNIV & ~BAD & OWN; o[:S0] = False; tt, jj = np.where(o)
ev = pd.DataFrame(dict(y=DATES[tt].year, kq=ISKQ[jj], r=NET[tt, jj] * 100)).dropna()
dec = ev.groupby(['y', 'kq']).r.agg(['mean', 'median', 'count', lambda x: (x > 0).mean() * 100]).round(3); dec.columns = ['mean', 'median', 'n', 'win']
print(dec.unstack().to_string())
yy = ev.groupby('y').r.mean(); b = np.polyfit(yy.index, yy.values, 1)[0]; print('연도별 평균 추세 기울기 %.3f%%p/년' % b)
out['decay'] = dec.reset_index(); out['slope'] = b
# 연도별 거래당 평균 (실제 v4 거래)
tr = R4['trades']; tr['y'] = DATES[tr.t0].year; out['tr_y'] = tr.groupby('y').ret.agg(['mean', 'count']).reset_index()
# 꼬리 위험: v4 거래 중 최악 오버나이트
tr['name'] = [NAMES.get(CODES[j], CODES[j]) for j in tr.j]; tr['d'] = DATES[tr.t0].strftime('%Y-%m-%d'); tr['kq'] = ISKQ[tr.j]
worst = tr.nsmallest(12, 'ret')[['d', 'name', 'kq', 'ret', 'pnl']]; print(worst.to_string(index=False))
q = tr.ret.quantile([.01, .05, .5, .95, .99]) * 100; print('거래 분위', q.round(2).to_dict())
out['worst'] = worst; out['q'] = q.to_dict(); out['retdist'] = (tr.ret * 100).round(2).tolist()
# 몬테카를로: 일간 수익을 20일 블록 부트스트랩 → 1년(245일) / 3년
c = R4['curve']; dr = c.pct_change().fillna(c.iloc[0] / 1e8 - 1).values
rng = np.random.default_rng(7); n = len(dr); res1, dd1, res3 = [], [], []
for _ in range(5000):
    idx = np.concatenate([np.arange(s, s + 20) % n for s in rng.integers(0, n, 13)])[:245]
    path = np.cumprod(1 + dr[idx]); res1.append(path[-1] - 1); dd1.append((path / np.maximum.accumulate(np.r_[1, path])[1:] - 1).min())
    idx3 = np.concatenate([np.arange(s, s + 20) % n for s in rng.integers(0, n, 37)])[:735]; res3.append(np.prod(1 + dr[idx3]) - 1)
res1, dd1, res3 = np.array(res1) * 100, np.array(dd1) * 100, np.array(res3) * 100
mc = dict(p5=np.percentile(res1, 5), p25=np.percentile(res1, 25), p50=np.percentile(res1, 50), p75=np.percentile(res1, 75), p95=np.percentile(res1, 95), loss=(res1 < 0).mean() * 100,
          ltk=(res1 < 10.3).mean() * 100, dd50=np.percentile(dd1, 50), dd95=np.percentile(dd1, 5), loss3=(res3 < 0).mean() * 100, p5_3=np.percentile(res3, 5), p50_3=np.percentile(res3, 50))
print({k: round(v, 1) for k, v in mc.items()})
out['mc'] = mc; out['mc1'] = np.round(res1, 1).tolist(); out['mcdd'] = np.round(dd1, 1).tolist()
# 가장 긴 정체(신고점 못 넘은 기간)
cc = c.values; peak = np.maximum.accumulate(cc); uw = cc < peak; longest = cur = 0
for u in uw: cur = cur + 1 if u else 0; longest = max(longest, cur)
print('최장 정체(거래일)', longest); out['longest_flat'] = int(longest)
pd.to_pickle(out, 'real2.pkl')
