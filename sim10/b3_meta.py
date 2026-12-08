"""3차 C부: 메타 라벨링(로페즈 데 프라도·챈 2판) + 진입 신호 단독 시험(데이비)
C1 v5·VCP-WF2 의 모든 신호에 결과(이익/손실) 라벨 → 신호 당시 특징으로 로지스틱 회귀(넘파이)
   연도 단위 확장 학습(앞 해들로 학습 → 다음 해 예측), 보유기간만큼 퍼지(purge)
   예측 확률로 ① 거르기 ② 비중 조절(m = 2Φ(z)−1). 임계값은 2019~21만 보고 고름, 2022~26 확인.
C2 진입 신호만 시험: 고정 N일 보유 / 무작위 보유 → 이익 비율(데이비 기준 ≥70%)"""
import time
from b3lib import *
t0 = time.time(); RES = []; OUT = 'b3_meta.pkl'
def rec(part, name, r, **kw):
    d = dict(part=part, name=name, cagr=r['cagr'], IS=r.get('IS'), OOS=r.get('OOS'), mdd=r['mdd'], n=r['n'], win=r['win'], avg=r['avg'],
             y19_21=round(np.mean([r['yearly'].get(y, np.nan) for y in (2019, 2020, 2021)]), 2), **kw)
    RES.append(d); print(part, name, {k: d[k] for k in ('cagr', 'IS', 'OOS', 'mdd', 'n', 'y19_21')}, kw, round(time.time() - t0), flush=True)
    pd.to_pickle(pd.DataFrame(RES), OUT)

STAGE = MK['와인스타인: 지수 30주선 위·상승']
WF2 = FILT['매출 증가'] & FILT['영업흑자 (누적)']
STR = {'v5': base('v5'),
       'VCP-WF2': ((lambda s: (s.update(order=s['order'] & WF2) or s))(dict(base('VCP')[0])), 10, STAGE)}

# 특징 (신호 당일 종가까지)
kvr = KVOL20 / KVOL_MED
FEAT = {
    'vx': np.log(np.clip(vx, 0.1, 50)), 'body': BODY, 'clv': CLV, 'disp20': DISP20, 'r5': R5, 'atrp': ATRP,
    'rs': RS_IBD, 'brk': Cl / P(HH[20]) - 1, 'dist250': Cl / H250 - 1, 'ret1': RET,
    'breadth': np.broadcast_to(BREADTH[:, None], (T, N)), 'kvol': np.broadcast_to(kvr[:, None], (T, N)),
    'kmom': own(KMOM20, kq / shift(kq[:, None], 20)[:, 0] - 1), 'kq': np.broadcast_to(ISKQ[None, :].astype(float), (T, N)),
    'wkend': np.broadcast_to((GAPDAYS >= 3)[:, None].astype(float), (T, N)), 'lncap': np.log(np.clip(Cl * np.array([SHARES[c] for c in CODES])[None, :], 1e9, None)),
}
FK = list(FEAT)

def logit_fit(X, y, l2=1.0, it=300):
    m, s = X.mean(0), X.std(0) + 1e-9; Z = (X - m) / s; Z = np.c_[np.ones(len(Z)), Z]; w = np.zeros(Z.shape[1])
    for _ in range(it):   # 뉴턴법
        p = 1 / (1 + np.exp(-Z @ w)); g = Z.T @ (p - y) + l2 * np.r_[0, w[1:]]
        Hs = (Z * (p * (1 - p))[:, None]).T @ Z + l2 * np.eye(len(w)); Hs[0, 0] -= l2
        step = np.linalg.solve(Hs, g); w -= step
        if np.abs(step).max() < 1e-6: break
    return lambda Xn: 1 / (1 + np.exp(-np.c_[np.ones(len(Xn)), (Xn - m) / s] @ w)), w

for nm, (sp, K, fl) in STR.items():
    # 모든 신호를 받아들이도록 K 크게 → 신호별 결과
    allr = go(sp, 400, fl, record=True, max_part=None); tr = allr['trades']
    hold_max = 1 if nm == 'v5' else 120
    X = np.column_stack([np.nan_to_num(FEAT[k][tr.t0.values, tr.j.values]) for k in FK]); y = (tr.ret.values > 0).astype(float)
    yr = DATES[tr.t0.values].year.values; t1 = tr.t1.values
    P_ = np.full(len(tr), np.nan); coefs = {}
    for ty in range(2019, 2027):
        st = np.searchsorted(DATES, pd.Timestamp(f'{ty}-01-01'))
        trn = (yr < ty) & (t1 < st)          # 퍼지: 시험 시작 전에 결과가 확정된 신호만 학습
        tst = yr == ty
        if trn.sum() < 50 or not tst.any(): continue
        f, w = logit_fit(X[trn], y[trn]); P_[tst] = f(X[tst]); coefs[ty] = w
    ok = np.isfinite(P_)
    # 예측력: 연도별 AUC 대용(상위 절반 vs 하위 절반 평균 수익)
    def auc(p, yy):
        o = np.argsort(p); r = np.empty(len(p)); r[o] = np.arange(len(p)); n1 = yy.sum(); n0 = len(yy) - n1
        return (r[yy == 1].sum() - n1 * (n1 - 1) / 2) / (n1 * n0) if n1 and n0 else np.nan
    isi, ooi = ok & (yr <= 2021), ok & (yr >= 2022)
    diag = dict(n_sig=len(tr), base_win=round(y.mean(), 3), auc_IS=round(auc(P_[isi], y[isi]), 3), auc_OOS=round(auc(P_[ooi], y[ooi]), 3))
    for lab, msk in (('IS', isi), ('OOS', ooi)):
        p = P_[msk]; r = tr.ret.values[msk]; med = np.median(p)
        diag[f'top_half_avg_{lab}'] = round(r[p >= med].mean() * 100, 3); diag[f'bot_half_avg_{lab}'] = round(r[p < med].mean() * 100, 3)
    diag['coef_last'] = dict(zip(['b0'] + FK, np.round(coefs[max(coefs)], 3)))
    RES.append(dict(part='C1diag', name=nm, **{k: v for k, v in diag.items() if k != 'coef_last'})); print(nm, diag, flush=True)
    PM = np.full((T, N), np.nan); PM[tr.t0.values[ok], tr.j.values[ok]] = P_[ok]
    base_r = go(sp, K, fl); rec('C1', f'{nm} 기준', base_r)
    for q in (0.2, 0.33, 0.5):   # 확률 하위 q 신호 제거 (임계값 = 학습기간 예측 분포의 분위수 대신 그해 이전 OOS 예측 분위수)
        thr = np.full((T, N), -np.inf)
        for ty in range(2020, 2027):
            prev = P_[ok & (yr < ty)]
            if len(prev) < 30: continue
            tt = DATES.year == ty; thr[tt] = np.quantile(prev, q)
        keep = ~np.isfinite(PM) | (PM >= thr)   # 예측 없는 2017~19 신호는 그대로
        s2 = dict(sp); s2['order'] = sp['order'] & keep
        rec('C1', f'{nm} 메타 거르기 하위 {int(q*100)}% 제거', go(s2, K, fl))
    # 비중 조절: m = 2Φ(z) − 1, z = (p − 0.5)/√(p(1−p)), 평균 1이 되도록 정규화(그해 이전 예측의 평균 m)
    zz = (PM - 0.5) / np.sqrt(PM * (1 - PM)); mm = 2 * np.vectorize(ncdf)(np.nan_to_num(zz)) - 1
    mm = np.where(np.isfinite(PM), mm, np.nan); mshift = np.clip(mm - np.nanmin(mm), 0, None)
    for cap in (1.5, 2.0):
        sz = np.where(np.isfinite(PM), np.clip(0.5 + (mm - np.nanmedian(mm)) * 3, 0, cap), np.nan)
        rec('C1', f'{nm} 메타 비중 조절 (최대 ×{cap})', go(sp, K, fl, sizer=sz, size_cap=cap))
    # 플라시보: 같은 비율 무작위 제거 8회
    rng = np.random.default_rng(3); outs = []
    for b in range(8):
        keep = ~np.isfinite(PM) | (rng.random((T, N)) >= 0.33); s2 = dict(sp); s2['order'] = sp['order'] & keep
        r = go(s2, K, fl); outs.append((r['cagr'], r['IS'], r['OOS']))
    outs = np.array(outs); RES.append(dict(part='C1plc', name=f'{nm} 무작위 33% 제거 ×8', cagr=outs[:, 0].mean(), IS=outs[:, 1].mean(), OOS=outs[:, 2].mean(),
                                          cagr_sd=outs[:, 0].std())); print('placebo', nm, outs.mean(0), outs[:, 0].std(), flush=True)
pd.to_pickle(pd.DataFrame(RES), OUT)

# ---------- C2: 진입 신호 단독 (데이비) ----------
for nm, (sp, K, fl) in STR.items():
    for hd in (1, 3, 5, 10, 20):
        s2 = dict(order=sp['order'], score=sp['score'], kind='close', hold='nd', maxd=hd)
        r = go(s2, K, fl); rec('C2', f'{nm} 진입 + {hd}일 보유 후 종가', r)
    rng = np.random.default_rng(9); res = []
    for b in range(30):
        s2 = dict(order=sp['order'], score=sp['score'], kind='close', hold='nd', maxd=int(rng.integers(1, 21)))
        res.append(go(s2, K, fl)['cagr'])
    res = np.array(res); RES.append(dict(part='C2rand', name=f'{nm} 진입 + 무작위 1~20일 보유 ×30', frac_pos=float((res > 0).mean()), cagr=float(np.median(res))))
    print(nm, 'random hold frac pos', (res > 0).mean(), np.median(res), flush=True)
pd.to_pickle(pd.DataFrame(RES), OUT); print('done', round(time.time() - t0))
