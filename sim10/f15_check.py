"""F15 사후 점검 (기준 외, 해석용): 지수 200일선 타이밍 비교 · 연도별 · v5와 상관 · 블록 부트스트랩"""
import sys; sys.stdout.reconfigure(encoding='utf-8')
exec(open('f15_run.py', encoding='utf-8').read().split('R = {}')[0])
from f8_run import V5
v = mk(C3, '코스피', EX['X2 20일선 이탈'], True, P(TV)); r, a, b = run_v(v); c = r['curve']
rv5, _, _ = run_v(dict(fam='A', name='v5', sp=V5, K=3, f=F_V5)); c5 = rv5['curve']
ki = pd.Series(kc, index=DATES); kr = ki.pct_change()
tim = (1 + kr * pd.Series(P(UPK.astype(float)), index=DATES).fillna(0)).cumprod()
for nm, x in (('F15 주 가설', c), ('코스피 보유', ki), ('코스피 200일선 타이밍', tim), ('v5', c5)):
    s1, s2, s3 = st(x, pd.DataFrame(columns=['t0', 'ret']), *IS), st(x, pd.DataFrame(columns=['t0', 'ret']), *OOS), st(x, pd.DataFrame(columns=['t0', 'ret']), *ALLP)
    print(f"{nm:<14} 앞 {s1['cagr']:5.1f}%/{s1['sr']:.2f} 뒤 {s2['cagr']:5.1f}%/{s2['sr']:.2f} 낙폭 {s2['mdd']:.0f} 전체 {s3['cagr']:5.1f}%/{s3['sr']:.2f}")
yr = lambda x: x.loc['2017':].resample('YE').last().pct_change().fillna(x.loc['2017':].resample('YE').last().iloc[0] / x.loc[:'2016'].iloc[-1] - 1) * 100
Y = pd.DataFrame({'F15': yr(c), '코스피': yr(ki), 'v5': yr(c5)}).round(1); Y.index = Y.index.year; print(Y.to_string())
d1, d5 = c.pct_change().loc['2017':], c5.pct_change().loc['2017':]
print('일간 수익 상관 F15 vs v5:', round(d1.corr(d5), 3), '· 시장 노출 비율(보유 중인 날):', round((r['expo'] > 0).mean() if 'expo' in r else np.nan, 2))
mix = (1 + 0.5 * d1.fillna(0) + 0.5 * d5.fillna(0)).cumprod()
s = st(mix, pd.DataFrame(columns=['t0', 'ret']), *OOS); print(f"50:50 섞기 뒤 {s['cagr']:.1f}%/{s['sr']:.2f} 낙폭 {s['mdd']:.0f}")
x = d1.loc[OOS[0]:].fillna(0).to_numpy(); y = tim.pct_change().loc[OOS[0]:].fillna(0).to_numpy(); rng = np.random.default_rng(151)
for bl in (5, 20, 60):
    w = []
    for _ in range(500):
        ix = np.concatenate([np.arange(s0, s0 + bl) for s0 in rng.integers(0, len(x) - bl, len(x) // bl + 1)])[:len(x)]
        w.append(np.prod(1 + x[ix]) > np.prod(1 + y[ix]))
    print(f'부트스트랩 블록 {bl}: F15가 지수 200일선 타이밍 이긴 비율 {np.mean(w):.0%}')
