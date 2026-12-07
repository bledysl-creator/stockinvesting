"""재무 결합 재학습 — 개선판 곡선·연도별·이웃·플라시보 보강·혼합 (fin_rounds 500회 이후 확인용)"""
import time, itertools
from finlib import *
exec(open(os.path.join(engine10.HERE, 'fin_rounds.py'), encoding='utf-8').read().split('# ---------- A:')[0].split('from finlib import *')[1])
RES = []; OUT = 'fin_relearn.pkl'   # fin_rounds.pkl 덮어쓰기 방지
def nb_rev(v): return F(nz('rev_g') > v)
def nb_op(v): return F(nz('op_g') > v)
CAND = {
 'v5': ('v5', np.ones((T, N), bool)),
 'VCP-W': ('VCP-W', np.ones((T, N), bool)),
 'VCP-WF (매출 증가)': ('VCP-W', FILT['매출 증가']),
 'VCP-WF2 (매출 증가 + 영업흑자)': ('VCP-W', FILT['매출 증가'] & FILT['영업흑자 (누적)']),
 'S1': ('S1', np.ones((T, N), bool)),
 'S1-F (영업이익 증가)': ('S1', FILT['영업이익 증가 (전년 동기)']),
 'S1-F20 (영업이익 +20%)': ('S1', FILT['영업이익 +20% (오닐 C)']),
}
CURV, TRD = {}, {}
for nm, (s, m) in CAND.items():
    sp, K, f = STRAT[s]; sp = dict(sp); sp['order'] = sp['order'] & m
    r = go(sp, K, f, record=True); CURV[nm] = r['curve']; TRD[nm] = r['trades']
    rec('R1', nm, '곡선', r, sp, **{f'y{y}': v for y, v in r['yearly'].items() if y >= 2017},
        kq_pnl=round(r['trades'][np.isin(r['trades'].j, np.where(ISKQ)[0])].pnl.sum() / r['trades'].pnl.sum() * 100, 0))
# VCP 매출 증가 기준 이웃
for v in (-0.1, -0.05, 0.0, 0.05, 0.1, 0.15):
    sp, K, f = STRAT['VCP-W']; sp = dict(sp); sp['order'] = sp['order'] & nb_rev(v); rec('R2', 'VCP-W', f'이웃 매출 증가 > {v}', go(sp, K, f, record=True), sp)
# S1-F 시장별 + 코스닥 플라시보
qid = np.array([d.year * 4 + (d.month - 1) // 3 for d in DATES])
def fake_mask(rate, seed):
    rng = np.random.default_rng(seed); u = rng.random((qid.max() - qid.min() + 1, N)); return u[qid - qid.min()] < rate
fm = FILT['영업이익 증가 (전년 동기)']; rate = fm[S0:][UNIV[S0:]].mean()
for mk, msk in (('코스닥만', ISKQ), ('코스피만', ~ISKQ)):
    sp, K, f = STRAT['S1']; sp = dict(sp); sp['order'] = sp['order'] & fm & msk[None, :]; rec('R3', 'S1-F', mk, go(sp, K, f, record=True), sp)
for sd in range(8):
    sp, K, f = STRAT['S1']; sp = dict(sp); sp['order'] = sp['order'] & (fake_mask(rate, 2000 + sd) | ~UNIV) & ISKQ[None, :]
    rec('R3', 'S1-F', f'코스닥만 플라시보 {sd}', go(sp, K, f, record=True), sp)
# VCP-WF 플라시보 추가 8회 (총 16회)
rate = FILT['매출 증가'][S0:][UNIV[S0:]].mean()
for sd in range(8, 16):
    sp, K, f = STRAT['VCP-W']; sp = dict(sp); sp['order'] = sp['order'] & (fake_mask(rate, 1000 + sd) | ~UNIV)
    rec('R4', 'VCP-W', f'플라시보 {sd}', go(sp, K, f, record=True), sp)
pd.to_pickle(pd.DataFrame(RES), 'fin_relearn.pkl'); pd.to_pickle(CURV, 'fin_curves.pkl')

# 혼합 (월간 재조정)
def mix(ws):
    df = pd.DataFrame({k: CURV[k] for k in ws}).ffill().dropna(); r = df.pct_change().fillna(0)
    hold = {k: w for k, w in ws.items()}; out = []; lm = None
    for d, row in r.iterrows():
        if lm is not None and d.month != lm:
            tot = sum(hold.values()); hold = {k: tot * ws[k] for k in ws}
        lm = d.month; hold = {k: hold[k] * (1 + row[k]) for k in hold}; out.append(sum(hold.values()))
    c = pd.Series(out, index=df.index); yrs = (c.index[-1] - c.index[0]).days / 365.25
    isv = c[c.index < engine10.SPLIT]; oos = c[c.index >= engine10.SPLIT]
    cagr = (c.iloc[-1] ** (1 / yrs) - 1) * 100
    ci = (isv.iloc[-1] ** (365.25 / (isv.index[-1] - c.index[0]).days) - 1) * 100
    co = ((c.iloc[-1] / isv.iloc[-1]) ** (365.25 / (c.index[-1] - isv.index[-1]).days) - 1) * 100
    mdd = (c / c.cummax() - 1).min() * 100
    yr = c.resample('YE').last().pct_change(); yr.iloc[0] = c.resample('YE').last().iloc[0] - 1
    return dict(cagr=round(cagr, 2), IS=round(ci, 2), OOS=round(co, 2), mdd=round(mdd, 1), ratio=round(cagr / -mdd, 2), worst_year=round(yr.min() * 100, 1)), c
MIX = {'현행 v5 70 + VCP-W 30': {'v5': .7, 'VCP-W': .3},
       'v5 70 + VCP-WF 30': {'v5': .7, 'VCP-WF (매출 증가)': .3},
       'v5 70 + VCP-WF2 30': {'v5': .7, 'VCP-WF2 (매출 증가 + 영업흑자)': .3},
       'v5 60 + VCP-WF 25 + S1-F 15': {'v5': .6, 'VCP-WF (매출 증가)': .25, 'S1-F (영업이익 증가)': .15},
       'v5 50 + VCP-WF 30 + S1-F 20': {'v5': .5, 'VCP-WF (매출 증가)': .3, 'S1-F (영업이익 증가)': .2},
       'v5 50 + VCP-WF 50': {'v5': .5, 'VCP-WF (매출 증가)': .5}}
MC = {}
for k, ws in MIX.items():
    m, c = mix(ws); MC[k] = c; RES.append(dict(part='R5', strat='혼합', filt=k, **m))
pd.to_pickle(pd.DataFrame(RES), 'fin_relearn.pkl'); pd.to_pickle({**CURV, **{'MIX ' + k: v for k, v in MC.items()}}, 'fin_curves.pkl')
d = pd.DataFrame({k: CURV[k] for k in CAND}).pct_change().corr().round(2); print(d.to_string())
print('ok', len(RES))
