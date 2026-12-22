"""F18 A (fresh/F18_PREREG_FLOW_CORE_BEAR.md) — 수급 신호 5분위 검정. SIM_END=2026-12-18 로 실행. 출력 f18_a.log"""
import os, sys; sys.stdout.reconfigure(encoding='utf-8'); os.environ['SIM_UNI'] = 'ALL'
assert os.environ.get('SIM_END') == '2026-12-18'
import numpy as np, pandas as pd, engine10 as E
from statistics import NormalDist
pr = lambda *a: print(*a, flush=True)
DI = pd.DatetimeIndex(E.DATES); T, N = E.T, E.N; ci = {c: j for j, c in enumerate(E.CODES)}
def mat(df, col, dcol='date'):
    x = df[df.code.isin(ci)].copy(); x[col] = pd.to_numeric(x[col], errors='coerce')
    p = x.pivot_table(index=dcol, columns='code', values=col, aggfunc='last').reindex(DI)
    out = np.full((T, N), np.nan)
    for c in p.columns: out[:, ci[c]] = p[c].to_numpy()
    return out
sh = pd.read_pickle('f16/b_short.pkl'); pg = pd.read_pickle('f16/b_prog.pkl'); cr = pd.read_pickle('f16/b_credit.pkl')
SR = mat(sh, 'ssts_vol_rlim'); SR5 = pd.DataFrame(SR).rolling(5, min_periods=3).mean().to_numpy()
pq, pv = mat(pg, 'whol_smtn_ntby_qty'), mat(pg, 'acml_vol')
PNB = np.where(pv > 0, pq / pv, np.nan)
PNB5 = pd.DataFrame(pq).rolling(5, min_periods=3).sum().to_numpy() / pd.DataFrame(pv).rolling(5, min_periods=3).sum().to_numpy()
CR = mat(cr, 'whol_loan_rmnd_rate'); CRL = np.vstack([np.full((3, N), np.nan), CR[:-3]])                       # 3거래일 지연
CRD5 = CRL - np.vstack([np.full((5, N), np.nan), CRL[:-5]])
SIG = {'A1 공매도 비중 5일': (SR5, -1), 'A2 프로그램 순매수 비율 1일': (PNB, +1), 'A3 프로그램 순매수 비율 5일': (PNB5, +1),
       'A4 신용잔고율 5일 변화(3일 지연)': (CRD5, -1), 'A5 신용잔고율 수준(3일 지연)': (CRL, -1)}
t0 = int(np.searchsorted(DI, pd.Timestamp('2025-12-22'))); tE = T - 1
def fwd(h):
    R = np.full((T, N), np.nan)
    for t in range(t0, T - h): R[t] = E.Cl[t + h] / E.O[t + 1] - 1
    return R
def nw_t(x, lag):
    x = np.asarray(x, float); x = x[np.isfinite(x)]; n = len(x); m = x.mean(); e = x - m
    s = e @ e / n
    for l in range(1, lag + 1): s += 2 * (1 - l / (lag + 1)) * (e[l:] @ e[:-l]) / n
    return m, m / np.sqrt(s / n), n
HALF = pd.Timestamp('2026-07-01'); rows = []
pr(f'A 기간 {DI[t0].date()} ~ {DI[tE].date()} · 유니버스 = 엔진 UNIV (코스피·코스닥)')
for h in (1, 5, 20):
    R = fwd(h); Rx = R - np.nanmean(np.where(E.UNIV & np.isfinite(R), R, np.nan), axis=1, keepdims=True)
    for nm, (S, sgn) in SIG.items():
        ls, q5raw, dts = [], [], []
        for t in range(t0, T - h):
            m = E.UNIV[t] & np.isfinite(S[t]) & np.isfinite(Rx[t]) & ~E.BAD[t]
            if m.sum() < 50: continue
            s, r, rr = S[t, m], Rx[t, m], R[t, m]; q = pd.qcut(pd.Series(s).rank(method='first'), 5, labels=False).to_numpy()
            ls.append(r[q == 4].mean() - r[q == 0].mean()); q5raw.append(rr[q == 4].mean()); dts.append(DI[t])
        ls, dts = np.array(ls), pd.DatetimeIndex(dts)
        if len(ls) < 20: pr(f'  {nm} h={h}: 표본 부족 ({len(ls)}일)'); continue
        m_, t_, n_ = nw_t(ls, h); a = nw_t(ls[dts < HALF], h); b = nw_t(ls[dts >= HALF], h)
        p1 = 1 - NormalDist().cdf(sgn * t_)
        rows.append(dict(sig=nm, h=h, n=n_, mean=m_, t=t_, p=p1, a=a[0], ta=a[1], b=b[0], tb=b[1], q5net=np.mean(q5raw) - 0.0033, sgn=sgn))
        pr(f'  {nm:<22} h={h:>2}: 일수 {n_} · Q5−Q1 {m_*100:+.3f}% (t={t_:+.2f}, 가설 방향 단측 p={p1:.4f}) · 앞 {a[0]*100:+.3f}% (t={a[1]:+.2f}) / 뒤 {b[0]*100:+.3f}% (t={b[1]:+.2f}) · Q5 매수 비용 후 {np.mean(q5raw)*100 - 0.33:+.3f}%')
D = pd.DataFrame(rows).sort_values('p').reset_index(drop=True); k = len(D)
D['holm'] = [0.05 / (k - i) for i in range(k)]; ok_holm = []
passed = True
for i, r in D.iterrows():
    passed = passed and r.p < r.holm; ok_holm.append(passed)
D['holm_ok'] = ok_holm
D['pass'] = D.holm_ok & (np.sign(D['mean']) == D.sgn) & (D.t.abs() >= 3) & (np.sign(D.a) == D.sgn) & (np.sign(D.b) == D.sgn)
pr('\n== 판정 (가설 방향 + |t| ≥ 3 + Holm 15개 + 앞·뒤 같은 방향)')
for _, r in D.iterrows(): pr(f'  {r.sig} h={r.h}: t={r.t:+.2f} p={r.p:.4f} (Holm 기준 {r.holm:.4f}) 앞 {r.ta:+.2f} 뒤 {r.tb:+.2f} → {"통과" if r["pass"] else "탈락"}')
D.to_csv('f18_a.csv', index=False, encoding='utf-8-sig')

# ---- 서술: 외국인·기관 (37일) ----
pr('\n== 서술: 외국인·기관 순매수 (kis_flow, 37일뿐 — 검정 아님)')
fl = pd.read_pickle('kis_flow.pkl'); fl['date'] = pd.to_datetime(fl.date)
TV = E.Cl * E.V
for col in ('frgn_amt', 'orgn_amt'):
    X = mat(fl, col); X = X / np.where(TV > 0, TV, np.nan)
    R = fwd(1); Rx = R - np.nanmean(np.where(E.UNIV & np.isfinite(R), R, np.nan), axis=1, keepdims=True); ls = []
    for t in range(t0, T - 1):
        m = E.UNIV[t] & np.isfinite(X[t]) & np.isfinite(Rx[t])
        if m.sum() < 50: continue
        q = pd.qcut(pd.Series(X[t, m]).rank(method='first'), 5, labels=False).to_numpy(); r = Rx[t, m]; ls.append(r[q == 4].mean() - r[q == 0].mean())
    if ls: m_, t_, n_ = nw_t(ls, 1); pr(f'  {col} 순매수/거래대금 상위−하위 5분위, 다음 날(t+1 시가→종가) 초과: {m_*100:+.3f}% (t={t_:+.2f}, {n_}일)')

# ---- 서술: v5 신호 안에서 ----
pr('\n== 서술: v5 종가 신호(F16 A1, 코스피 1년) 안에서 다음 날 시가 수익(비용 후)')
a1 = pd.read_csv('f16/a1_result.csv', dtype={'code': str, 'd': str}); a1 = a1[a1.s_close & (a1.t < T)].copy()
tt, jj = a1.t.astype(int).to_numpy(), a1.code.map(ci).to_numpy()
for nm, S in (('공매도 5일', SR5), ('프로그램 1일', PNB)):
    a1['x'] = S[tt, jj]; z = a1[np.isfinite(a1.x)]
    if len(z) > 30:
        q = pd.qcut(z.x.rank(method='first'), 3, labels=['낮음', '중간', '높음'])
        pr(f'  {nm}: ' + ' · '.join(f'{k} n{len(g)} {g.rn.mean()*100:+.2f}%' for k, g in z.groupby(q, observed=True)))
