"""500회 × 6구간 결과 분석 → f_analysis.pkl + 콘솔 요약"""
from f_lib import *
HS = ['W', 'M', 'Q', 'Y1', 'Y3', 'Y5']; MS = ['OLD', 'N1', 'N1p', 'MIX']
OUT = {}
# (나) 10년 내내 굴린 계좌 곡선
co, _ = run_old(); cn, rn = run_n1(); cp = overlay(cn, rn['expo']); cm = (co + cn) / 2
FULL = {'OLD': co, 'N1': cn, 'N1p': cp, 'MIX': cm}
OUT['full'] = {k: summarize(v) for k, v in FULL.items()}
for k, v in OUT['full'].items(): print('FULL', k, {kk: v[kk] for kk in ('cagr', 'IS', 'OOS', 'mdd', 'sr', 'worst_year')})
for H in HS:
    d = pd.read_pickle(f'f500_{H}.pkl'); res = {}
    for m in MS + ['v5', 'VCP']:
        r = d['r_' + m]
        res[m] = dict(med=r.median() * 100, mean=r.mean() * 100, p5=r.quantile(.05) * 100, p95=r.quantile(.95) * 100, loss=(r < 0).mean() * 100,
                      beat_idx=(r > d.idx).mean() * 100, dd_med=d['dd_' + m].median() * 100, dd_p5=d['dd_' + m].quantile(.05) * 100)
    res['IDX'] = dict(med=d.idx.median() * 100, mean=d.idx.mean() * 100, p5=d.idx.quantile(.05) * 100, p95=d.idx.quantile(.95) * 100, loss=(d.idx < 0).mean() * 100)
    # 굴린 계좌 관점: 같은 구간의 곡선 수익
    run = {}
    for m, c in FULL.items():
        cc = c.reindex(DATES).ffill()
        rr = np.array([cc.iloc[DATES.get_loc(e)] / cc.iloc[DATES.get_loc(s) - 1] - 1 for s, e in zip(d.start, d.end)])
        run[m] = dict(med=np.median(rr) * 100, p5=np.percentile(rr, 5) * 100, loss=(rr < 0).mean() * 100); d['run_' + m] = rr
    # 약점: 지수 구간 수익별
    lab = pd.cut(d.idx, [-9, -0.05, 0.05, 99], labels=['지수 하락(<−5%)', '지수 횡보', '지수 상승(>+5%)']) if H not in ('W',) else pd.cut(d.idx, [-9, -0.02, 0.02, 99], labels=['지수 하락(<−2%)', '지수 횡보', '지수 상승(>+2%)'])
    cond = {}
    for g in lab.cat.categories:
        x = d[lab == g]
        if len(x): cond[g] = dict(n=len(x), **{m: round(x['r_' + m].median() * 100, 2) for m in MS}, IDX=round(x.idx.median() * 100, 2))
    # 상호 보완
    comp = dict(corr=float(d.r_OLD.corr(d.r_N1)), corr_run=float(np.corrcoef(d.run_OLD, d.run_N1)[0, 1]),
                p_new_pos_when_old_neg=float((d.r_N1[d.r_OLD < 0] > 0).mean()) if (d.r_OLD < 0).any() else np.nan,
                p_old_pos_when_new_neg=float((d.r_OLD[d.r_N1 < 0] > 0).mean()) if (d.r_N1 < 0).any() else np.nan,
                both_neg=float(((d.r_OLD < 0) & (d.r_N1 < 0)).mean()), new_better=float((d.r_N1 > d.r_OLD).mean()),
                mix_p5_vs_old=float(d.r_MIX.quantile(.05) - d.r_OLD.quantile(.05)))
    worst = {m: d.nsmallest(5, 'r_' + m)[['start', 'end', 'r_' + m, 'idx', 'kq_idx']].assign(**{'r_' + m: lambda x, m=m: (x['r_' + m] * 100).round(1), 'idx': lambda x: (x.idx * 100).round(1), 'kq_idx': lambda x: (x.kq_idx * 100).round(1)}).astype(str).values.tolist() for m in ('OLD', 'N1')}
    extra = dict(trades_old=float(d.n_old.mean()), trades_new=float(d.n_new.mean()), expo_old=float(d.expo_old.mean()), expo_new=float(d.expo_new.mean()),
                 slip_corr_new=float(d.slipm.corr(d.r_N1)) if d.slipm.std() > 0 else np.nan, slip_corr_old=float(d.slipm.corr(d.r_OLD)) if d.slipm.std() > 0 else np.nan)
    OUT[H] = dict(res=res, run=run, cond=cond, comp=comp, worst=worst, extra=extra)
    print('\n=====', H)
    for m, v in res.items(): print(f'  {m:4s}', {k: round(x, 2) for k, x in v.items()})
    print('  굴린 계좌', {m: {k: round(x, 2) for k, x in v.items()} for m, v in run.items()})
    print('  국면', cond); print('  보완', {k: round(v, 3) for k, v in comp.items()}); print('  기타', {k: round(v, 3) for k, v in extra.items()})
    print('  최악 OLD', worst['OLD'][:3]); print('  최악 N1', worst['N1'][:3])
pd.to_pickle(OUT, 'f_analysis.pkl')
