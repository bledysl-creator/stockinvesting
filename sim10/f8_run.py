"""F8 (fresh/F8_PREREG_BOOK5.md) — v5 · v5e · v5sss 가족 43개 + 반대 논리 500회. 출력 f8_res.pkl"""
import os, sys, itertools
os.environ.setdefault('SIM_UNI', 'ALL')
import numpy as np, pandas as pd
sys.stdout.reconfigure(encoding='utf-8')
from book2lib import *
from book2lib import go
import engine10
DI = pd.DatetimeIndex(DATES); T, N = len(DATES), len(CODES)
IS, OOS = ('2017-01-01', '2021-12-31'), ('2022-01-01', '2026-12-31')
p1 = lambda a: np.r_[np.nan, np.asarray(a, float)[:-1]]
ALL = np.ones((T, N), bool)

# ---------- 시장 지표 ----------
def rvpct(ix):
    r = pd.Series(ix).pct_change(); rv = r.rolling(20).std()
    return rv.rolling(250).apply(lambda x: (x[:-1] < x[-1]).mean(), raw=True).to_numpy()
RVK, RVQ = rvpct(kc), rvpct(kq)
ewmac = lambda ix, f: (pd.Series(ix).ewm(span=f).mean() - pd.Series(ix).ewm(span=4 * f).mean()).to_numpy() > 0
r60 = lambda ix: np.asarray(ix) / p1(pd.Series(ix).shift(59).to_numpy()) - 1
F20 = own(kc > KMA[20], kq > KQMA[20])
KS = KSM[None, :]

def topk_on(order, score, filt, days, k):
    """days(T bool)인 날은 주문 후보를 점수 상위 k개로 제한"""
    o = np.nan_to_num(order, nan=0).astype(bool) & filt & UNIV; s = np.where(o, np.nan_to_num(score, nan=-1e9), -np.inf)
    out = o.copy()
    for t in np.where(days)[0]:
        js = np.where(o[t])[0]
        if len(js) > k: keep = js[np.argsort(-s[t, js])[:k]]; out[t] = False; out[t, keep] = True
    return out

def rankscore():
    parts = [vx, Cl / P(HH[20]), CLV, BODY]
    return sum(pd.DataFrame(np.where(SIGB, x, np.nan)).rank(axis=1, pct=True).to_numpy() for x in parts)

V5 = dict(order=SIGB & KS, score=SC, kind='close', hold='next_open')
def variants():
    V = [dict(fam='A', name='기준선 v5', base=True, sp=V5, K=3, f=F_V5)]
    for c in (8, 12, 20): V.append(dict(fam='A', name=f'A1 거래량 폭증 제외 vx < {c}', sp={**V5, 'order': SIGB & KS & (vx < c)}, K=3, f=F_V5))
    for p, mode in itertools.product((0.8, 0.9), ('skip', 'k1')):
        hv = RVK > p
        if mode == 'skip': f = F_V5 & ~hv[:, None]; sp = V5
        else: f = F_V5; sp = {**V5, 'order': topk_on(SIGB & KS, SC, F_V5, hv, 1)}
        V.append(dict(fam='A', name=f'A2 고변동(분위>{p:g}) {"건너뜀" if mode == "skip" else "K=1"}', sp=sp, K=3, f=f))
    V.append(dict(fam='A', name='A3 등급 점수(순위 합)', sp={**V5, 'score': rankscore()}, K=3, f=F_V5))
    for k in (2, 4, 5): V.append(dict(fam='A', name=f'A4 K={k}', sp=V5, K=k, f=F_V5))
    V.append(dict(fam='E', name='기준선 v5e (20일선)', base=True, sp=V5, K=3, f=F20))
    for fz in (8, 16, 32): V.append(dict(fam='E', name=f'E1 EWMAC({fz},{4*fz}) > 0', sp=V5, K=3, f=own(ewmac(kc, fz), ewmac(kq, fz))))
    V.append(dict(fam='E', name='E2 20일선 & 등락비율 10일 > 0', sp=V5, K=3, f=F20 & own(MI(ADK, 10) > 0, MI(ADQ, 10) > 0)))
    V.append(dict(fam='E', name='E2 20일선 & 신고가−신저가 5일 > 0', sp=V5, K=3, f=F20 & own(NHS(NHK, 5) > 0, NHS(NHQ, 5) > 0)))
    for x in (0.2, 0.3): V.append(dict(fam='E', name=f'E3 20일선 & 60일 상승 < {x:.0%}', sp=V5, K=3, f=F20 & own(r60(kc) < x, r60(kq) < x)))
    V.append(dict(fam='E', name='E4 20일선 & 변동성 분위 < 0.9', sp=V5, K=3, f=F20 & own(RVK < 0.9, RVQ < 0.9)))
    IDN = own(kc < p1(kc), kq < p1(kq))
    for a, v, k, g in itertools.product((0.02, 0.04, 0.06), (1.5, 2.0), (3, 5), ('없음', '20일선')):
        V.append(dict(fam='S', name=f'S 약한 지수 속 강한 종목 +{a:.0%} vx≥{v:g} K{k} 게이트 {g}', sp=dict(order=IDN & (RET >= a) & (vx >= v), score=RET, kind='close', hold='next_open'),
                      K=k, f=F20 if g == '20일선' else ALL))
    return V

def st(c, tr, a, b):
    x = c[(c.index >= a) & (c.index <= b)]
    if len(x) < 20: return dict(cagr=np.nan, sr=np.nan, mdd=np.nan, n=0, avg=np.nan)
    r = x.pct_change().dropna(); yrs = (x.index[-1] - x.index[0]).days / 365.25
    t = tr[(DI[tr.t0.astype(int)] >= a) & (DI[tr.t0.astype(int)] <= b)] if len(tr) else tr
    return dict(cagr=((x.iloc[-1] / x.iloc[0]) ** (1 / yrs) - 1) * 100, sr=r.mean() / r.std() * np.sqrt(252) if r.std() > 0 else 0,
                mdd=(x / x.cummax() - 1).min() * 100, n=len(t), avg=t.ret.mean() * 100 if len(t) else np.nan)
def run_v(v, slip=1.0, order=None, score=None):
    sp = dict(v['sp'])
    if order is not None: sp['order'] = order
    if score is not None: sp['score'] = score
    engine10.SLIPJ = BASE_SLIP * slip
    try: r = go(sp, v['K'], v['f'], record=True, lot=True, start='2016-12-01')
    finally: engine10.SLIPJ = BASE_SLIP
    return r, st(r['curve'], r['trades'], *IS), st(r['curve'], r['trades'], *OOS)

def adversarial(v, rng, n=500):
    """반대 논리: 원숭이 · 날짜 섞기 · 거꾸로 점수 · 부트스트랩 · 비용 충격"""
    r, a, b = run_v(v); c = r['curve']; full = st(c, r['trades'], IS[0], OOS[1])['cagr']
    o = np.nan_to_num(v['sp']['order'], nan=0).astype(bool) & UNIV & v['f']
    # 실제 체결 일자·수
    tr = r['trades']; cnt = np.bincount(tr.t0.astype(int), minlength=T) if len(tr) else np.zeros(T, int)
    elig = UNIV & v['f'] & (KS if v['fam'] != 'S' else True) & np.isfinite(Cl)
    on_days = np.where(elig.any(1) & (DI >= IS[0]))[0]
    mk, sh = [], []
    for i in range(n):
        m = np.zeros((T, N), bool); m2 = np.zeros((T, N), bool)
        days2 = rng.choice(on_days, size=(cnt > 0).sum(), replace=True)
        for t, t2 in zip(np.where(cnt > 0)[0], days2):
            js = np.where(elig[t])[0]
            if len(js): m[t, rng.choice(js, size=min(cnt[t], len(js)), replace=False)] = True
            js2 = np.where(elig[t2])[0]
            if len(js2): m2[t2, rng.choice(js2, size=min(cnt[t], len(js2)), replace=False)] = True
        sc = rng.random((T, N))
        mk.append(st(*[(x := run_v(v, order=m, score=sc)[0])['curve'], x['trades']], IS[0], OOS[1])['cagr'])
        sh.append(st(*[(x := run_v(v, order=m2, score=sc)[0])['curve'], x['trades']], IS[0], OOS[1])['cagr'])
        if i % 100 == 0: print('   반대 논리', v['name'], i, flush=True)
    inv = st(*[(x := run_v(v, score=-np.nan_to_num(np.asarray(v['sp']['score'], float), nan=0))[0])['curve'], x['trades']], IS[0], OOS[1])['cagr']
    dr = c[c.index >= IS[0]].pct_change().dropna().to_numpy(); L = len(dr); bl = 20; p10, y1 = [], []
    for i in range(n):
        idx = np.concatenate([np.arange(s, s + bl) for s in rng.integers(0, L - bl, 252 // bl + 1)])
        path = np.cumprod(1 + dr[idx]); p10.append(path[209] - 1); y1.append(path[251] - 1)
    cs = []
    for i in range(n // 5):                                             # 비용 충격: 100회 시뮬 + 선형 보간으로 500점 (배수 U(1,3))
        m_ = rng.uniform(1, 3); rr = run_v(v, slip=m_)[0]; cs.append((m_, st(rr['curve'], rr['trades'], IS[0], OOS[1])['cagr']))
    cs = np.array(cs); fit = np.polyfit(cs[:, 0], cs[:, 1], 1); cs500 = np.polyval(fit, rng.uniform(1, 3, n))
    return dict(full=full, monkey=float((np.array(mk) < full).mean() * 100), monkey_med=float(np.median(mk)),
                shuffle=float((np.array(sh) < full).mean() * 100), shuffle_med=float(np.median(sh)), inverse=inv,
                p_loss10m=float((np.array(p10) < 0).mean() * 100), y1_p5=float(np.percentile(y1, 5) * 100), y1_med=float(np.median(y1) * 100),
                p_cost_neg=float((cs500 < 0).mean() * 100), cost_slope=float(fit[0]), cost_at3=float(np.polyval(fit, 3)))

def main():
    rng = np.random.default_rng(8); V = variants(); rows, curves = [], {}
    for i, v in enumerate(V):
        r, a, b = run_v(v); _, _, b2 = run_v(v, slip=2.0)
        rows.append(dict(i=i, fam=v['fam'], name=v['name'], base=v.get('base', False), **{f'IS_{k}': a[k] for k in a}, **{f'OOS_{k}': b[k] for k in b}, OOS2_cagr=b2['cagr']))
        curves[i] = r['curve']; print(i, v['name'], f"앞 {a['cagr']:.1f}/{a['sr']:.2f} 뒤 {b['cagr']:.1f}/{b['sr']:.2f} 낙폭 {b['mdd']:.1f} n {a['n']}/{b['n']}", flush=True)
    res = pd.DataFrame(rows); pd.to_pickle(dict(res=res, curves=curves), 'f8_res.pkl')
    v5ret = curves[0].pct_change()
    win = {}
    for fam, g in res.groupby('fam'):
        bs = g[g.base]; cand = g[(~g.base) & (g.IS_n >= 30)]
        w = cand.sort_values('IS_sr', ascending=False).iloc[0]
        if fam in 'AE':
            b0 = bs.iloc[0]; nb = (g[~g.base].OOS_cagr > b0.OOS_cagr).mean()
            chk = {'뒤 연수익 > 기준선': w.OOS_cagr > b0.OOS_cagr, '뒤 샤프 ≥ 기준선': w.OOS_sr >= b0.OOS_sr, '슬리피지 2배도 > 기준선': w.OOS2_cagr > b0.OOS2_cagr, '이웃 60% 기준선 이김': nb >= 0.6}
        else:
            nb = (g.OOS_cagr > 0).mean(); cor = curves[int(w.i)].pct_change().loc[OOS[0]:].corr(v5ret.loc[OOS[0]:])
            chk = {'뒤 연수익 > 0': w.OOS_cagr > 0, '뒤 샤프 ≥ 0.5': w.OOS_sr >= 0.5, '뒤 거래당 > 0': w.OOS_avg > 0, '뒤 낙폭 ≥ −20%': w.OOS_mdd >= -20,
                   '슬리피지 2배 > 0': w.OOS2_cagr > 0, '이웃 60% 플러스': nb >= 0.6, 'v5 상관 < 0.5': cor < 0.5}
        win[fam] = dict(i=int(w.i), name=w['name'], nb=nb * 100, chk=chk, passed=all(chk.values()))
        print(fam, '1위', w['name'], '→', '통과' if all(chk.values()) else '탈락: ' + ', '.join(k for k, ok in chk.items() if not ok), flush=True)
    adv = {}
    targets = {0: 'v5', int(res[(res.fam == 'E') & res.base].i.iloc[0]): 'v5e', win['S']['i']: 'v5sss 후보'}
    for fam in 'AE':
        if win[fam]['passed']: targets[win[fam]['i']] = f'{fam} 통과 변형'
    for i, lab in targets.items():
        print('반대 논리 500회:', lab, V[i]['name'], flush=True); adv[lab] = dict(i=i, name=V[i]['name'], **adversarial(V[i], rng)); print('  ', adv[lab], flush=True)
    # 정반대 가설: 같은 날 가장 많이 떨어진 종목 하룻밤 (시스템 신뢰성 책 역추세)
    opp = dict(fam='S', name='정반대: 낙폭 상위 하룻밤', sp=dict(order=(RET <= -0.04) & (vx >= 1.5), score=-RET, kind='close', hold='next_open'), K=3, f=F20)
    r, a, b = run_v(opp); adv['정반대'] = dict(name=opp['name'], IS=a, OOS=b)
    print('정반대', a, b, flush=True)
    pd.to_pickle(dict(res=res, curves=curves, win=win, adv=adv), 'f8_res.pkl')

if __name__ == '__main__': main()
