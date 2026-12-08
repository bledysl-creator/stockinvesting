"""3차 B부: 책의 새 전략을 한국 자료로 시험 (2017~2026, 코스피·코스닥 각 상위 200 + 상장폐지, 비용·세금 포함)
B1 클레나우 모멘텀 | B2 그레이·보겔 퀀트 모멘텀(FIP) | B3 챈 갭 하락 매수 | B4 가치(홍용찬·오쇼너시·그레이/칼라일)
선택은 앞 5년(2017~21)만, 뒤 5년은 확인."""
import time, itertools
from b3lib import *
t0 = time.time(); RES = []; CURV = {}; OUT = 'b3_new.pkl'
def rec(part, name, out, **kw):
    d = {k: v for k, v in out.items() if k not in ('curve', 'yearly', 'trades', 'weekly', 'monthly')}
    d.update(part=part, name=name, **kw); RES.append(d)
    if 'curve' in out: CURV[f'{part}|{name}'] = out['curve']
    print(part, name, {k: d.get(k) for k in ('cagr', 'IS', 'OOS', 'mdd', 'sr', 'n', 'turnover_y')}, round(time.time() - t0), flush=True)
    if len(RES) % 10 == 0: save()
def save(): pd.to_pickle(pd.DataFrame(RES), OUT); pd.to_pickle(CURV, 'b3_new_curves.pkl')
def eng(o, name, part, **kw):
    r = go(o[0], o[1], o[2], record=True); r['sr'] = round(sr(dret(r['curve'])) * SQ(245), 2); rec(part, name, r, **kw); return r

KSU = UNIV & KSM[None, :]; ALLU = UNIV
IDX200 = own(kc > pd.Series(kc).rolling(200).mean().to_numpy(), kq > pd.Series(kq).rolling(200).mean().to_numpy())
logC = np.log(np.where(Cl > 0, Cl, np.nan))

# ---------- B1 클레나우 ----------
def reg_mom(n=90):
    y = pd.DataFrame(logC); x = np.arange(n, dtype=float); xm = x.mean(); sxx = ((x - xm) ** 2).sum()
    # 가중합 Σ k·y_{t-n+1+k} 를 합성곱으로
    Y = y.to_numpy(); out = np.full_like(Y, np.nan); r2 = np.full_like(Y, np.nan)
    sy = y.rolling(n).sum().to_numpy(); sy2 = (y ** 2).rolling(n).sum().to_numpy()
    idx = np.arange(T, dtype=float)[:, None]
    sty = pd.DataFrame(Y * idx).rolling(n).sum().to_numpy()
    sxy = sty - (idx - n + 1) * sy                      # Σ k·y
    cov = sxy - xm * sy; slope = cov / sxx
    vy = sy2 - sy ** 2 / n
    r2 = np.where(vy > 0, cov ** 2 / (sxx * vy), np.nan)
    ann = np.exp(slope * 250) - 1
    return ann * r2, ann, r2
CLS, CLA, CLR2 = reg_mom(90)
GAPMAX = pd.DataFrame(np.abs(RET)).rolling(90).max().to_numpy()
def clenow_W(univ, top=0.2, risk=0.001, gap=0.15, ma=MA100, idxf=IDX200, freq_w=True, maxw=0.1):
    reb = rebal_days('W'); W = np.zeros((T, N)); held = np.zeros(N, bool)
    rk = pd.DataFrame(np.where(univ & np.isfinite(CLS), CLS, np.nan)).rank(axis=1, ascending=False, pct=True).to_numpy()
    for t in np.where(reb)[0]:
        ok = univ[t] & np.isfinite(CLS[t]) & (Cl[t] > ma[t]) & (GAPMAX[t] < gap) & (rk[t] <= top) & ~BAD[t]
        held = held & ok                     # 보유 중 자격 상실 → 매도
        if idxf[t].any() if idxf.ndim == 2 else idxf[t]:
            cand = np.where(ok & ~held)[0]; cand = cand[np.argsort(-CLS[t, cand])]
        else: cand = np.array([], int)
        w = np.zeros(N); atrp = np.nan_to_num(ATRP[t], nan=1)
        for j in np.where(held)[0]: w[j] = min(maxw, risk / max(atrp[j], 1e-3))
        for j in cand:
            if idxf.ndim == 2 and not idxf[t, j]: continue
            wj = min(maxw, risk / max(atrp[j], 1e-3))
            if w.sum() + wj > 1.0: break
            w[j] = wj; held[j] = True
        if w.sum() > 1: w /= w.sum()
        W[t] = w
    return W, reb
for unm, un in (('코스피200', KSU), ('코스피+코스닥', ALLU)):
    for top, risk in ((0.2, 0.001), (0.1, 0.001), (0.2, 0.0015)):
        W, reb = clenow_W(un, top, risk); rec('B1', f'클레나우 {unm} 상위{int(top*100)}% 위험{risk*1000:.1f}bp×10', port_sim(W, reb))
    W, reb = clenow_W(un, 0.2, 0.001, idxf=np.ones(T, bool)); rec('B1', f'클레나우 {unm} 지수필터 없음', port_sim(W, reb))
save()

# ---------- 점검: 동일가중 보유 (시뮬레이터 검증) ----------
_mr = rebal_days('M')
for unm, un in (('코스피200', KSU), ('코스피+코스닥', ALLU)):
    W = np.where(un, 1.0, 0); W = W / np.maximum(W.sum(1, keepdims=True), 1)
    rec('B0', f'동일가중 {unm} 월간', port_sim(W, _mr))
# ---------- B2 그레이·보겔 ----------
MOM12 = shift(Cl, 21) / shift(Cl, 252) - 1
posd = pd.DataFrame((RET > 0).astype(float)).rolling(252).mean().to_numpy(); negd = pd.DataFrame((RET < 0).astype(float)).rolling(252).mean().to_numpy()
FIP = np.sign(MOM12) * (negd - posd)
def qm_W(univ, reb, dec=0.1, half=0.5, fip=True, idxf=None, mid=False):
    W = np.zeros((T, N))
    for t in np.where(reb)[0]:
        ok = univ[t] & np.isfinite(MOM12[t]) & ~BAD[t]
        if idxf is not None and not (idxf[t].any() if idxf.ndim == 2 else idxf[t]): continue
        c = np.where(ok)[0]
        if not len(c): continue
        m = MOM12[t, c]
        if mid:   # 홍용찬: 1년 상승률 중간 10%
            lo, hi = np.percentile(m, 45), np.percentile(m, 55); sel = c[(m >= lo) & (m <= hi)]
        else:
            sel = c[m >= np.percentile(m, 100 * (1 - dec))]
            if fip and len(sel) > 2: sel = sel[np.argsort(FIP[t, sel])][:max(1, int(len(sel) * half))]
        if len(sel): W[t, sel] = 1.0 / len(sel)
    return W
QREB = rebal_days('M', months=(2, 5, 8, 11)); MREB = rebal_days('M')
for unm, un in (('코스피200', KSU), ('코스피+코스닥', ALLU)):
    rec('B2', f'QM {unm} (12-1 상위10% → FIP 절반, 분기)', port_sim(qm_W(un, QREB), QREB))
    rec('B2', f'일반 모멘텀 {unm} (12-1 상위10%, 분기)', port_sim(qm_W(un, QREB, fip=False), QREB))
    rec('B2', f'QM {unm} 월간', port_sim(qm_W(un, MREB), MREB))
    rec('B2', f'QM {unm} + 지수 200일선', port_sim(qm_W(un, QREB, idxf=IDX200), QREB))
    rec('B2', f'홍용찬 중간 10% {unm} (흑자)', port_sim(qm_W(un & (nz('ni_ttm') > 0), QREB, mid=True), QREB))
save()

# ---------- B3 챈 갭 하락 매수 ----------
SIG90 = shift(pd.DataFrame(RET).rolling(90).std().to_numpy(), 1)
GAPL = O / P(L) - 1
for unm, msk in (('코스피200', KSM), ('코스피+코스닥', np.ones(N, bool))):
    for z, ma20, K in ((1.0, True, 10), (1.0, False, 10), (1.5, True, 10), (1.0, True, 5), (0.5, True, 10)):
        o = (GAPL < -z * SIG90) & msk[None, :]
        if ma20: o &= O > P(MA[20])
        sp = dict(order=o, score=-GAPL, kind='open', hold='day')
        eng((sp, K, np.ones((T, N), bool)), f'갭 하락 매수 {unm} z{z} {"20일선 위" if ma20 else "필터 없음"} K{K}', 'B3')
    o = (GAPL < -1.0 * SIG90) & msk[None, :] & (O > P(MA[20]))
    eng((dict(order=o, score=-GAPL, kind='open', hold='day'), 10, F_IDX), f'갭 하락 매수 {unm} z1 + 하락장 필터', 'B3')
save()

# ---------- B4 가치 ----------
# 추가 재무 배열: 자본·부채 (공시 기한 지난 최신 보고서)
_c = 'b3_fin2.pkl'
if os.path.exists(_c): EQ, LIAB = pd.read_pickle(_c)
else:
    EQ, LIAB = np.full((T, N), np.nan), np.full((T, N), np.nan); byc = dict(tuple(FR.groupby('code')))
    for j, c in enumerate(CODES):
        if c not in byc: continue
        g = byc[c].sort_values('avail').drop_duplicates('avail', keep='last')
        pos = np.searchsorted(g.avail.values.astype('datetime64[ns]'), DATES.values.astype('datetime64[ns]'), side='right') - 1
        ok = pos >= 0; stale = np.zeros(T, bool); stale[ok] = (DATES.values[ok] - g.pend.values[pos[ok]]) > np.timedelta64(460, 'D'); ok &= ~stale
        EQ[ok, j] = g.eq_c.to_numpy(float)[pos[ok]]; LIAB[ok, j] = g.liab_c.to_numpy(float)[pos[ok]]
    pd.to_pickle((EQ, LIAB), _c)
CAP = Cl * np.array([SHARES[c] for c in CODES], float)[None, :]
inv = lambda num: np.where((num > 0) & (CAP > 0), num / CAP, np.nan)   # 수익률 형태(클수록 쌈)
BP, EPv, SP, CP = inv(EQ), inv(FA['ni_ttm']), inv(FA['rev_ttm']), inv(FA['cfo_ttm'])
EBEV = np.where((CAP + np.nan_to_num(LIAB)) > 0, FA['op_ttm'] / (CAP + np.nan_to_num(LIAB)), np.nan)
PROF = (nz('ni_ttm') > 0) & (nz('op_ttm') > 0)
def prk(x, univ):
    return pd.DataFrame(np.where(univ & np.isfinite(x), x, np.nan)).rank(axis=1, pct=True).to_numpy()
def vc(univ):
    rs = np.stack([prk(x, univ) for x in (BP, EPv, SP, CP, EBEV)]); return np.nanmean(rs, 0)
AREB = rebal_days('M', months=(4,));
MOM6 = Cl / shift(Cl, 126) - 1
for unm, un in (('코스피200', KSU), ('코스피+코스닥', ALLU)):
    up = un & PROF
    for reb_nm, reb in (('연 1회(4월말)', AREB), ('분기', QREB)):
        for k in (20, 30):
            rec('B4', f'저PBR(흑자) {unm} {k}종목 {reb_nm}', port_sim(topk_weights(BP, up, reb, k), reb))
            rec('B4', f'가치 종합 VC(흑자) {unm} {k}종목 {reb_nm}', port_sim(topk_weights(vc(up), up, reb, k), reb))
            rec('B4', f'EBIT/EV(흑자) {unm} {k}종목 {reb_nm}', port_sim(topk_weights(EBEV, up, reb, k), reb))
        # 추세형 가치: VC 상위 10% 중 6개월 모멘텀 상위 25
        V = prk(vc(up), up); tv = up & (V >= 0.9)   # 종합 점수를 다시 백분위로
        rec('B4', f'추세형 가치(오쇼너시) {unm} 25종목 {reb_nm}', port_sim(topk_weights(MOM6, tv, reb, 25), reb))
        # 홍용찬: 매출 감소 + 영업이익 증가 (흑자), 저PBR 순 30
        hm = up & (FA['rev_g'] < 0) & (FA['op_g'] > 0)
        rec('B4', f'매출 감소·영업이익 증가(홍용찬) {unm} 30종목 {reb_nm}', port_sim(topk_weights(BP, hm, reb, 30), reb))
        # QV 약식: 발생액 상위 5%·부채 과다·적자 제외 후 EBIT/EV 상위 30 중 F-점수 상위 절반
        accr_ok = prk(FA['accr'], up) < 0.95; dist_ok = np.nan_to_num(FA['debt'], nan=9) < 4
        qv = up & accr_ok & dist_ok & (prk(EBEV, up) >= 0.8)
        rec('B4', f'QV 약식(그레이·칼라일) {unm} {reb_nm}', port_sim(topk_weights(np.nan_to_num(FA['fscore']) + prk(EBEV, up), qv, reb, 20), reb))
    # 시장 필터 버전 (지수 200일선 아래면 현금)
    for nm in ('저PBR', 'VC'):
        reb = QREB; sc = BP if nm == '저PBR' else vc(up)
        W = topk_weights(sc, up, reb, 30)
        ixf = IDX200[:, 0] if un is KSU else IDX200.any(1)
        W[~ixf] = 0; rec('B4', f'{nm}(흑자) {unm} 30종목 분기 + 지수 200일선', port_sim(W, reb | (ixf != np.r_[ixf[0], ixf[:-1]])))
# 기준: 지수 보유
for nm, idxc in (('코스피 지수', kc), ('코스닥 지수', kq)):
    c = pd.Series(idxc, index=DATES).iloc[S0:]; rec('B0', nm + ' 보유', summarize(c / c.iloc[0] * SEED, nm) | {'curve': c / c.iloc[0] * SEED})
save(); print('done', round(time.time() - t0))
