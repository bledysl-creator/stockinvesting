"""재무 결합 학습 500회 — 약점 A(소수 대박 의존) · G(재무 없음) 보완
A 단일 재무 필터 × 3전략 | B 자료 없음 제외(엄격) | C 재무 순위로 후보 우선순위 | D 재무·모멘텀 월간 포트폴리오
E 필터 2개 조합 (앞 5년 상위만) | F S1 시장별 × 재무 | G 플라시보(같은 통과율 무작위 재무) | H 견고성(공시 지연·비용·이웃)
선택은 앞 5년(2017~21)만 보고, 뒤 5년(2022~26)은 확인용."""
import time, itertools
from finlib import *
OUT = 'fin_rounds.pkl'
RES = []
t0 = time.time()
IS_END = int(np.searchsorted(DATES, engine10.SPLIT))

def tstats(r, sp, part=None):
    tr = r['trades']
    if part == 'IS': tr = tr[tr.t0 < IS_END]
    elif part == 'OOS': tr = tr[tr.t0 >= IS_END]
    if len(tr) < 5: return dict(q=np.nan, top10=np.nan, n=len(tr))
    st = sp.get('stop')
    risk = np.array([(1 - st[a, b] / e) if st is not None and np.isfinite(st[a, b]) else np.nan for a, b, e in zip(tr.t0, tr.j, tr.entry)])
    risk = np.where(np.isfinite(risk) & (risk > 0.005), risk, 0.07)
    R = tr.ret.to_numpy() / risk; pnl = tr.pnl.to_numpy()
    top = np.sort(pnl)[::-1][:10].sum() / pnl.sum() * 100 if pnl.sum() > 0 else np.nan
    return dict(q=round(R.mean() / R.std(), 3), top10=round(top, 0), n=len(tr))

def rec(part, strat, filt, r, sp, **kw):
    a, i, o = tstats(r, sp), tstats(r, sp, 'IS'), tstats(r, sp, 'OOS')
    d = dict(part=part, strat=strat, filt=filt, cagr=r['cagr'], IS=r['IS'], OOS=r['OOS'], mdd=r['mdd'], n=a['n'], q=a['q'], top10=a['top10'],
             q_IS=i['q'], top10_IS=i['top10'], n_IS=i['n'], q_OOS=o['q'], top10_OOS=o['top10'], win=r['win'], pf=r['pf'])
    d.update(kw); RES.append(d)
    if len(RES) % 10 == 0:
        pd.to_pickle(pd.DataFrame(RES), OUT); print(len(RES), part, strat, filt, d['cagr'], d['IS'], d['OOS'], d['q'], d['top10'], round(time.time() - t0), flush=True)
    return d

STRAT = {}
STRAT['v5'] = base('v5')
_sv, _k, _ = base('VCP'); STRAT['VCP-W'] = (_sv, 10, MK['와인스타인: 지수 30주선 위·상승'])
STRAT['S1'] = base('S1')

def runf(name, mask, sp_over=None, part='A', filt='', **kw):
    sp, K, f = STRAT[name]; sp = dict(sp)
    if sp_over: sp.update(sp_over)
    sp['order'] = sp['order'] & mask
    r = go(sp, K, f, record=True)
    return rec(part, name, filt, r, sp, **kw)

# ---------- A: 단일 필터 × 3전략 (31 × 3 = 93) ----------
for nm in STRAT:
    for fk, fm in FILT.items():
        runf(nm, fm, part='A', filt=fk)

# ---------- B: 자료 없음도 제외 (엄격) — v5 · VCP-W (30 × 2 = 60) ----------
STRICT_F = {}
for fk in list(FILT)[2:]:
    STRICT_F[fk] = FILT[fk] & HAS
STRICT_F['재무 자료 있음'] = HAS
for nm in ('v5', 'VCP-W'):
    for fk, fm in STRICT_F.items():
        runf(nm, fm, part='B', filt=fk + ' (엄격)')

# ---------- C: 재무 순위로 후보 우선순위 (3 × 4 × 2 = 24) ----------
RANKS = {'품질': QUAL, '성장': GROW, '가치': VALU, 'ROE': frank(FA['roe'])}
for nm in STRAT:
    sp, K, f = STRAT[nm]
    for rk, ra in RANKS.items():
        for mode in ('곱하기', '순위만'):
            rr = np.nan_to_num(ra, nan=0.5)
            sc = sp['score'] * (0.5 + rr) if mode == '곱하기' else rr + 1e-3 * np.nan_to_num(sp['score'])
            runf(nm, np.ones((T, N), bool), sp_over={'score': sc}, part='C', filt=f'{rk} 순위 {mode}')

pd.to_pickle(pd.DataFrame(RES), OUT)

# ---------- D: 재무 · 모멘텀 월간 포트폴리오 (9 × 2 × 2 × 2 = 72) ----------
MOM = frank(Cl / shift(Cl, 250) - 1)
COST1 = 2 * engine10.FEE + 2 * 0.001
month_idx = [i for i in range(S0, T) if i == S0 or DATES[i].month != DATES[i - 1].month]
def monthly(score, K, univ_mask, timing):
    eq, curve, pos, pnls, rets = 1.0, [], {}, [], []
    for a, b in zip(month_idx[:-1], month_idx[1:]):
        if timing is not None and not timing[a]:
            new = {}
        else:
            s = np.where(univ_mask[a] & ~BAD[a] & np.isfinite(score[a]) & np.isfinite(Cl[a]), score[a], -np.inf)
            top = [j for j in np.argsort(-s)[:K] if np.isfinite(s[j])]
            new = {j: 1 / len(top) for j in top} if top else {}
        turn = sum(abs(new.get(j, 0) - pos.get(j, 0)) for j in set(new) | set(pos))
        tax = engine10.TAXV[a] * sum(max(pos.get(j, 0) - new.get(j, 0), 0) for j in pos)
        eq *= 1 - turn * COST1 / 2 - tax
        pr = 0.0
        for j, w in new.items():
            c0 = Cl[a, j]; c1 = Cl[b, j]
            if not np.isfinite(c1):
                lv = LASTV[j]; c1 = Cl[lv, j] * 0.5 if 0 <= lv < b else c0
            rr = c1 / c0 - 1; pr += w * rr; pnls.append(eq * w * rr); rets.append(rr)
        eq *= 1 + pr; pos = new; curve.append((DATES[b], eq))
    cv = pd.Series(dict(curve)); yrs = (cv.index[-1] - DATES[S0]).days / 365.25
    cagr = (cv.iloc[-1] ** (1 / yrs) - 1) * 100
    isv = cv[cv.index < engine10.SPLIT]; oos = cv[cv.index >= engine10.SPLIT]
    ci = (isv.iloc[-1] ** (1 / ((isv.index[-1] - DATES[S0]).days / 365.25)) - 1) * 100
    co = ((oos.iloc[-1] / isv.iloc[-1]) ** (1 / ((oos.index[-1] - isv.index[-1]).days / 365.25)) - 1) * 100
    mdd = (cv / cv.cummax() - 1).min() * 100
    p = np.array(pnls); rt = np.array(rets)
    return dict(cagr=round(cagr, 2), IS=round(ci, 2), OOS=round(co, 2), mdd=round(mdd, 1), n=len(rt), q=round(rt.mean() / rt.std(), 3),
                top10=round(np.sort(p)[::-1][:10].sum() / p.sum() * 100, 0) if p.sum() > 0 else np.nan, curve=cv)

nzr = lambda x: np.where(np.isfinite(x), x, np.nan)
COMPO = {'품질': QUAL, '성장': GROW, '가치': VALU, '품질+가치': (QUAL + VALU) / 2, '품질+모멘텀': (QUAL + MOM) / 2, '성장+모멘텀': (GROW + MOM) / 2,
         '품질+성장+모멘텀': (QUAL + GROW + MOM) / 3, '가치+모멘텀': (VALU + MOM) / 2, '모멘텀만 (대조)': MOM}
IDX200 = kc > pd.Series(kc).rolling(200).mean().to_numpy()   # 코스피 200일선 (절대 모멘텀)
CURVES = {}
for cn, cs in COMPO.items():
    for um, umask in (('코스피', UNIV & ~ISKQ[None, :]), ('코스피+코스닥', UNIV)):
        for K in (10, 20):
            for tm, tmask in (('항상', None), ('지수 200일선 위', IDX200)):
                m = monthly(nzr(cs), K, umask & HAS, tmask)
                CURVES[(cn, um, K, tm)] = m.pop('curve')
                RES.append(dict(part='D', strat='월간 포트폴리오', filt=f'{cn} · {um} · {K}종목 · {tm}', **m, q_IS=np.nan, top10_IS=np.nan))
print('D done', len(RES), round(time.time() - t0), flush=True)
pd.to_pickle(pd.DataFrame(RES), OUT); pd.to_pickle(CURVES, 'fin_curves_D.pkl')

# ---------- E: 앞 5년 상위 필터 2개 조합 (v5 · VCP-W, 상위 8개 → 28 × 2 = 56) ----------
R = pd.DataFrame(RES)
for nm in ('v5', 'VCP-W'):
    a = R[(R.part == 'A') & (R.strat == nm) & ~R.filt.isin(['없음', '재무 자료 있음'])]
    base_n = R[(R.part == 'A') & (R.strat == nm) & (R.filt == '없음')].n_IS.iloc[0]
    a = a[a.n_IS >= 0.5 * base_n].sort_values('IS', ascending=False).head(8)
    for f1, f2 in itertools.combinations(a.filt, 2):
        runf(nm, FILT[f1] & FILT[f2], part='E', filt=f'{f1} + {f2}')

# ---------- F: S1 시장별 × 재무 (30 × 2 = 60) ----------
for mk, msk in (('코스피만', ~ISKQ), ('코스닥만', ISKQ)):
    for fk in list(FILT)[0:1] + list(FILT)[2:]:
        if fk == '자본잠식 제외': continue
        runf('S1', FILT[fk] & msk[None, :], part='F', filt=f'{mk} · {fk}')
pd.to_pickle(pd.DataFrame(RES), OUT)

# ---------- G: 플라시보 — 같은 통과율의 무작위 '재무' (종목×분기 단위로 고정) ----------
R = pd.DataFrame(RES)
qid = np.array([d.year * 4 + (d.month - 1) // 3 for d in DATES])
def fake_mask(rate, seed):
    rng = np.random.default_rng(seed); u = rng.random((qid.max() - qid.min() + 1, N))
    return u[qid - qid.min()] < rate
FINAL = {}
for nm in ('v5', 'VCP-W', 'S1'):
    a = R[(R.part.isin(['A', 'E'])) & (R.strat == nm) & ~R.filt.isin(['없음', '재무 자료 있음'])]
    base_n = R[(R.part == 'A') & (R.strat == nm) & (R.filt == '없음')].n_IS.iloc[0]
    a = a[a.n_IS >= 0.5 * base_n]
    best = a.sort_values('IS', ascending=False).iloc[0]   # 앞 5년 1등
    qbest = a.sort_values('q_IS', ascending=False).iloc[0]   # 앞 5년 품질 1등
    FINAL[nm] = [best.filt, qbest.filt]
    for fk in dict.fromkeys(FINAL[nm]):
        fm = FILT[fk] if fk in FILT else np.logical_and.reduce([FILT[x] for x in fk.split(' + ')])
        rate = fm[S0:][UNIV[S0:]].mean()
        for sd in range(8):
            runf(nm, fake_mask(rate, 1000 + sd) | ~UNIV, part='G', filt=f'플라시보 {sd} ({fk}, 통과율 {rate:.2f})', ref=fk)
pd.to_pickle(FINAL, 'fin_final.pkl'); pd.to_pickle(pd.DataFrame(RES), OUT)

# ---------- H: 견고성 — 공시 지연 +1개월 · 비용 2배 · 기준값 이웃 ----------
def getmask(fk): return FILT[fk] if fk in FILT else np.logical_and.reduce([FILT[x] for x in fk.split(' + ')])
for nm, fks in FINAL.items():
    for fk in dict.fromkeys(fks):
        fm = getmask(fk)
        runf(nm, shift(fm.astype(float), 21) > 0.5, part='H', filt=f'{fk} · 공시 1개월 더 늦게', ref=fk)
        engine10.SLIPJ = BASE_SLIP * 2; runf(nm, fm, part='H', filt=f'{fk} · 비용 2배', ref=fk); engine10.SLIPJ = BASE_SLIP
        sp, K, f = STRAT[nm]
        runf(nm, fm, sp_over={'order': shift(sp['order'].astype(float), 1) > 0.5} if nm != 'v5' else None, part='H', filt=f'{fk} · 하루 늦게 매수' if nm != 'v5' else f'{fk} · 재확인', ref=fk)
NB = {'ROE': [0.03, 0.05, 0.08, 0.10, 0.12, 0.15, 0.20], '영업이익 증가': [-0.1, 0.0, 0.1, 0.2, 0.3, 0.5], 'F-점수': [3, 4, 5, 6, 7, 8], '부채비율': [0.5, 1, 1.5, 2, 3]}
for nm in ('v5', 'VCP-W', 'S1'):
    for k, vals in NB.items():
        for v in vals:
            if k == 'ROE': fm = F(nz('roe') > v)
            elif k == '영업이익 증가': fm = F(nz('op_g') > v)
            elif k == 'F-점수': fm = F(nz('fscore') >= v)
            else: fm = F(np.nan_to_num(FA['debt'], nan=np.inf) < v)
            runf(nm, fm, part='H', filt=f'이웃 {k} {v}')
pd.to_pickle(pd.DataFrame(RES), OUT)
print('done', len(RES), round(time.time() - t0), flush=True)
