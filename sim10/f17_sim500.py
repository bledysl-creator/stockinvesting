"""F17 500회 시뮬레이션 (fresh/F17_PREREG_BOOK8.md): V6 합성 일간 수익(f17_v6daily.pkl)으로 무작위 구간 500개 → 약점 찾기. 출력 f17_sim500.log, f17_sim500.csv"""
import sys; sys.stdout.reconfigure(encoding='utf-8')
from f8_run import *
import live_old as LO
pr = lambda *a: print(*a, flush=True)
d = pd.read_pickle('f17_v6daily.pkl'); Dv, Dv2 = d['Dv'], d['Dv2']
# V5L (필터 꺼진 날 v5 신호, 코스피, 종목당 10%) — 실전 실험 포함판
v5l = go(dict(order=SIGB & KSM[None, :] & ~F_V5, score=SC, kind='close', hold='next_open'), 3, np.ones((T, N), bool), record=True, lot=True, start='2016-12-01')['curve'].pct_change().reindex(Dv.index).fillna(0)
W = np.array([.6, .2, .2])
M = {'V6': Dv @ W, 'V6+V5L': Dv @ W + 0.3 * v5l, 'V6 비용2배': Dv2 @ W}
ks = pd.Series(kc, index=DI).reindex(Dv.index); kr = ks.pct_change().fillna(0)
ma200 = pd.Series(kc, index=DI).rolling(200).mean().reindex(Dv.index)
idx = Dv.index; rng = np.random.default_rng(17); rows = []
for h, lab in ((21, '1개월'), (63, '3개월'), (126, '6개월'), (252, '1년'), (504, '2년')):
    for s in rng.integers(0, len(idx) - h, 100):
        e = s + h; w = slice(s, e); row = dict(h=lab, start=idx[s].date(), end=idx[e - 1].date())
        for k, r in M.items():
            c = (1 + r.iloc[w]).cumprod(); row[k] = c.iloc[-1] - 1; row[k + '_mdd'] = (c / c.cummax() - 1).min()
        for comp in ('v5', 'vcp', 'n52'): row['c_' + comp] = (1 + Dv[comp].iloc[w]).prod() - 1
        row['kospi'] = ks.iloc[e - 1] / ks.iloc[s] - 1; row['kvol'] = kr.iloc[w].std() * np.sqrt(252)
        row['above200'] = float(np.mean((ks.iloc[w] > ma200.iloc[w]).to_numpy())); row['active'] = float(np.mean((M['V6'].iloc[w] != 0).to_numpy()))
        rows.append(row)
R = pd.DataFrame(rows); R.to_csv('f17_sim500.csv', index=False, encoding='utf-8-sig')
pr(f'500회: 구간 {idx[0].date()} ~ {idx[-1].date()}')
pr('\n== 기간별 분포 (V6)')
for lab, g in R.groupby('h', sort=False):
    pr(f"  {lab:>4}: 중앙 {g.V6.median()*100:+6.1f}% · 하위5% {g.V6.quantile(.05)*100:+6.1f}% · 손실 확률 {np.mean(g.V6 < 0):.0%} · MDD 중앙 {g.V6_mdd.median()*100:.1f}% · 코스피 중앙 {g.kospi.median()*100:+.1f}% · 코스피보다 낮은 비율 {np.mean(g.V6 < g.kospi):.0%} | V5L 포함 중앙 {g['V6+V5L'].median()*100:+.1f}% · 비용 2배 중앙 {g['V6 비용2배'].median()*100:+.1f}%")
pr('\n== 시장 국면별 (3개월·6개월·1년 구간 합침, n=300)')
G = R[R.h.isin(['3개월', '6개월', '1년'])].copy()
G['추세'] = pd.cut(G.kospi, [-9, -0.05, 0.05, 9], labels=['하락(코스피 −5% 미만)', '횡보(±5%)', '상승(+5% 초과)'])
G['변동성'] = pd.qcut(G.kvol, 3, labels=['낮음', '중간', '높음'])
G['200일선'] = pd.cut(G.above200, [-0.01, 0.3, 0.7, 1.01], labels=['대부분 아래', '섞임', '대부분 위'])
for col in ('추세', '변동성', '200일선'):
    for k, g in G.groupby(col, observed=True):
        pr(f"  {col} {k}: n={len(g)} · V6 중앙 {g.V6.median()*100:+.1f}% · 손실 확률 {np.mean(g.V6 < 0):.0%} · 코스피 중앙 {g.kospi.median()*100:+.1f}% · 지수보다 낮음 {np.mean(g.V6 < g.kospi):.0%} · 활동일 비율 {g.active.mean():.0%} · 구성 중앙 v5 {g.c_v5.median()*100:+.1f}/VCP {g.c_vcp.median()*100:+.1f}/N52 {g.c_n52.median()*100:+.1f}")
pr('\n== 최악 구간 (1년, V6 하위 8)')
for _, x in R[R.h == '1년'].nsmallest(8, 'V6').iterrows():
    pr(f"  {x.start}~{x.end}: V6 {x.V6*100:+.1f}% (MDD {x.V6_mdd*100:.1f}) · 코스피 {x.kospi*100:+.1f}% · 변동성 {x.kvol*100:.0f}% · 200일선 위 {x.above200:.0%} · v5 {x.c_v5*100:+.1f}/VCP {x.c_vcp*100:+.1f}/N52 {x.c_n52*100:+.1f}")
pr('\n== 지수 대비 가장 크게 뒤진 1년 구간 (하위 8)')
R['gap'] = R.V6 - R.kospi
for _, x in R[R.h == '1년'].nsmallest(8, 'gap').iterrows():
    pr(f"  {x.start}~{x.end}: V6 {x.V6*100:+.1f}% vs 코스피 {x.kospi*100:+.1f}% (차 {x.gap*100:+.1f}%p) · 활동일 {x.active:.0%} · v5 {x.c_v5*100:+.1f}/VCP {x.c_vcp*100:+.1f}/N52 {x.c_n52*100:+.1f}")
pr('\n== 1개월 손실 연속성: 1개월 구간 손실 확률 {:.0%}, 3개월 연속 손실 구간 비율 {:.0%}'.format(np.mean(R[R.h == '1개월'].V6 < 0), np.mean(R[R.h == '3개월'].V6 < 0)))
r6 = M['V6']; mo = (1 + r6).resample('ME').prod() - 1
streak = (mo < 0).astype(int); mx = int(streak.groupby((streak == 0).cumsum()).sum().max())
pr(f'  월간 수익: 손실 달 비율 {np.mean(mo < 0):.0%} · 최장 연속 손실 {mx}개월 · 최악 달 {mo.min()*100:.1f}% ({mo.idxmin():%Y-%m}) · 최고 달 {mo.max()*100:.1f}%')
yr = (1 + r6).groupby(r6.index.year).prod() - 1; kyr = (1 + kr).groupby(kr.index.year).prod() - 1
pr('  연도별 V6 vs 코스피: ' + ' · '.join(f'{y} {yr[y]*100:+.0f}/{kyr[y]*100:+.0f}' for y in yr.index))
