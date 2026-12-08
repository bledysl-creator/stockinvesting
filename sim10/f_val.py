"""새 모델 N1 자체 검증 (F1_PREREG §4) — 결과 f_val.pkl"""
import time, itertools
from f_lib import *
t0 = time.time(); R = {}; OUT = 'f_val.pkl'
def sv(): pd.to_pickle(R, OUT)
base_c, base_r = run_n1(); tr = base_r['trades']
R['base'] = {k: base_r[k] for k in ('cagr', 'IS', 'OOS', 'mdd', 'n', 'win', 'avg', 'pf', 'yearly')}
# 상위 10건 이익 비중, 시장별 손익
pnl = tr.pnl.values; R['top10'] = float(np.sort(pnl)[::-1][:10].sum() / pnl.sum())
kqm = np.isin(tr.j.values, np.where(ISKQ)[0]); R['kq_pnl_share'] = float(pnl[kqm].sum() / pnl.sum()); R['kq_trade_share'] = float(kqm.mean())
# 청산 사유: 손절(손절가 이하 체결) / 본전 / 50일선
R['hold_days_med'] = float(np.median(tr.t1 - tr.t0)); R['ret_q'] = np.percentile(tr.ret, [5, 25, 50, 75, 95]).round(3).tolist()
print('base', R['base'], R['top10'], R['kq_pnl_share'], flush=True)

# 1) 비용 · 지연 · 시장
for m in (2, 3):
    r = run_n1(slipm=m)[1]; R[f'cost{m}x'] = (r['cagr'], r['IS'], r['OOS'], r['mdd'])
r = run_n1(delay=1)[1]; R['delay1'] = (r['cagr'], r['IS'], r['OOS'], r['mdd'])
for nm, msk in (('코스피만', ~ISKQ), ('코스닥만', ISKQ)):
    sp, K, f = N1; sp = dict(sp); sp['order'] = sp['order'] & msk[None, :]
    r = run_n1(model=(sp, K, f))[1]; R[f'mkt_{nm}'] = (r['cagr'], r['IS'], r['OOS'], r['mdd'], r['n'])
print({k: R[k] for k in R if k.startswith(('cost', 'delay', 'mkt'))}, flush=True); sv()

# 2) 원숭이 200회
sp, K, f = N1
order = sp['order'] & UNIV & ~BAD & f; cnt = order.sum(1); pool = UNIV & ~BAD
rng = np.random.default_rng(21); mk = []
for b in range(200):
    o = np.zeros((T, N), bool)
    for t in np.where(cnt > 0)[0]:
        c = np.where(pool[t])[0]; o[t, rng.choice(c, min(cnt[t], len(c)), replace=False)] = True
    s2 = dict(sp); s2['order'] = o; s2['score'] = rng.random((T, N))
    r = run_n1(model=(s2, K, f))[1]; mk.append((r['cagr'], r['IS'], r['OOS'], r['mdd']))
mk = np.array(mk); R['monkey'] = dict(beat=float((mk[:, 0] < base_r['cagr']).mean()), beat_IS=float((mk[:, 1] < base_r['IS']).mean()),
                                      beat_OOS=float((mk[:, 2] < base_r['OOS']).mean()), med=np.median(mk, 0).round(2).tolist(), p95=np.percentile(mk, 95, 0).round(2).tolist())
print('monkey', R['monkey'], round(time.time() - t0), flush=True); sv()
# 원숭이 2: 같은 시장 필터 + 추세 템플릿 통과 종목 중 무작위 (추세 템플릿의 기여 분리)
pool2 = pool & TT; mk2 = []
for b in range(100):
    o = np.zeros((T, N), bool)
    for t in np.where(cnt > 0)[0]:
        c = np.where(pool2[t])[0]
        if len(c): o[t, rng.choice(c, min(cnt[t], len(c)), replace=False)] = True
    s2 = dict(sp); s2['order'] = o; s2['score'] = rng.random((T, N))
    r = run_n1(model=(s2, K, f))[1]; mk2.append((r['cagr'], r['IS'], r['OOS'], r['mdd']))
mk2 = np.array(mk2); R['monkey_TT'] = dict(beat=float((mk2[:, 0] < base_r['cagr']).mean()), med=np.median(mk2, 0).round(2).tolist())
print('monkey_TT', R['monkey_TT'], flush=True); sv()

# 3) 이웃 200개 + PBO
STG = MK['와인스타인: 지수 30주선 위·상승']; NOF = np.ones((T, N), bool)
MA100 = R_(Cl, 100, 'mean')
G = dict(rs=(0.7, 0.8, 0.9), vol=(1.2, 1.5, 2.0), chase=(1.03, 1.05, 1.10), base=(30, 50, 65), stop_pct=(0.06, 0.08, 0.10),
         natr=(1.5, 2.0, 3.0), be=(2.0, 3.0, 99.0), exit=('MA50', 'MA20', 'MA100'), opg=(0.0, 0.25, 0.5), idx=('200', 'stage', 'none'))
keys = list(G); combos = [dict(zip(keys, v)) for v in itertools.product(*G.values())]
basep = dict(rs=0.8, vol=1.5, chase=1.05, base=50, stop_pct=0.08, natr=2.0, be=3.0, exit='MA50', opg=0.25, idx='200')
pick = [basep] + [combos[i] for i in np.random.default_rng(5).choice(len(combos), 199, replace=False)]
curves, fam = {}, []
for i, p in enumerate(pick):
    q = dict(p); ex = {'MA50': MA50, 'MA20': MA[20], 'MA100': MA100}[q.pop('exit')]; ix = {'200': IDX200F, 'stage': STG, 'none': NOF}[q.pop('idx')]
    m = n1_spec(exit_ma=ex, idx=ix, **q); c, r = run_n1(model=m)
    curves[i] = c; fam.append(dict(i=i, **p, cagr=r['cagr'], IS=r['IS'], OOS=r['OOS'], mdd=r['mdd'], n=r['n']))
    if i % 25 == 24: print('fam', i + 1, round(time.time() - t0), flush=True)
fam = pd.DataFrame(fam); M = pd.DataFrame(curves).pct_change().fillna(0).to_numpy()
pb = cscv_pbo(M, 16); srs = M.mean(0) / M.std(0, ddof=1) * SQ(245)
R['family'] = dict(frac_pos=float((fam.cagr > 0).mean()), frac_both=float(((fam.IS > 0) & (fam.OOS > 0)).mean()), med=float(fam.cagr.median()),
                   q10=float(fam.cagr.quantile(.1)), q90=float(fam.cagr.quantile(.9)), mdd_med=float(fam.mdd.median()), base_rank=int((srs > srs[0]).sum()) + 1,
                   pbo=pb['pbo'], sr_med=float(np.median(srs)))
R['family_df'] = fam
# 파라미터별 평균 (어떤 요소가 중요한가)
R['family_by'] = {k: fam.groupby(k).cagr.mean().round(2).to_dict() for k in keys}
r0 = dret(base_c); R['psr'] = psr(r0); R['dsr_fam200'] = dsr(r0, (M.mean(0) / M.std(0, ddof=1)).var(), 200); R['dsr_N2'] = dsr(r0, (M.mean(0) / M.std(0, ddof=1)).var(), 2)
R['mintrl_y'] = min_trl(r0) / 245
print('family', R['family'], R['family_by'], R['psr'], R['dsr_fam200'], flush=True); sv()

# 4) 국면별 성과 (N1 · OLD)
co, _ = run_old()
kser = pd.Series(kc, index=DATES)
yr = kser.resample('YE').last().pct_change()
def regime_tab(c):
    d = c.pct_change().dropna(); kd = kser.pct_change().reindex(d.index)
    k60 = kser.pct_change(60).reindex(d.index).shift(1)
    lab = pd.cut(k60, [-1, -0.05, 0.05, 5], labels=['지수 60일 하락', '횡보', '상승'])
    vol = kd.rolling(20).std().shift(1); hv = vol > vol.expanding(250).median()
    out = {}
    for g in ['지수 60일 하락', '횡보', '상승']:
        x = d[lab == g]; out[g] = dict(days=len(x), ann=round(((1 + x).prod() ** (245 / max(len(x), 1)) - 1) * 100, 1))
    out['고변동'] = round(((1 + d[hv]).prod() ** (245 / max(hv.sum(), 1)) - 1) * 100, 1); out['저변동'] = round(((1 + d[~hv]).prod() ** (245 / max((~hv).sum(), 1)) - 1) * 100, 1)
    return out
R['regime_N1'] = regime_tab(base_c); R['regime_OLD'] = regime_tab(co); R['regime_KOSPI'] = regime_tab(kser.iloc[S0:])
print('regime', R['regime_N1'], R['regime_OLD'], R['regime_KOSPI'], flush=True)
# 5) 약점 해부: 최악 구간 (N1 최대 낙폭 구간의 거래)
dd = base_c / base_c.cummax() - 1; trough = dd.idxmin(); peak = base_c[:trough].idxmax()
pi, ti = DATES.get_loc(peak), DATES.get_loc(trough)
w = tr[(tr.t1 >= pi) & (tr.t0 <= ti)]
R['worst_dd'] = dict(peak=str(peak.date()), trough=str(trough.date()), dd=float(dd.min()), n=len(w), win=float((w.ret > 0).mean()),
                     avg=float(w.ret.mean()), kq_share=float(np.isin(w.j.values, np.where(ISKQ)[0]).mean()), kospi=float(kc[ti] / kc[pi] - 1), kosdaq=float(kq[ti] / kq[pi] - 1))
print('worst', R['worst_dd'], flush=True)
sv(); print('done', round(time.time() - t0))
