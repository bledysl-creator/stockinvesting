"""3차 A부: 채택 전략 통계 감사 (아론슨·로페즈 데 프라도·파도·데이비·챈·해리스)
A1 전략 가족(v5 200개 · VCP 200개) 일간 곡선 → A2 PBO(CSCV) → A3 WRC/SPA → A4 워크포워드 WFE
A5 PSR/DSR/최소 기록 길이 → A6 원숭이 시험 200회×2 → A7 전략 실패 확률 · 데이비 중단선"""
import time, itertools, sys
from b3lib import *
t0 = time.time(); rng = np.random.default_rng(7)
OUT = 'b3_audit.pkl'; RES = {}
exec(open('fin_rounds.py', encoding='utf-8').read().split('# ---------- A:')[0].split('from finlib import *')[1])  # STRAT, rec 등
OUT = 'b3_audit.pkl'; RES = {}   # exec가 덮어쓴 이름 복구 (fin_rounds.pkl 보호)

# ---------- A1: 가족 ----------
def v5_variant(vxt, nst, clv, body, hh, K, filt, score):
    sig = (Cl > P(HH[hh])) & (BODY >= body) & (CLV >= clv) & (vx >= vxt) & (ns >= nst) & KSM[None, :]
    fl = {'ma20&60': F_V5, 'ma20': own(kc > KMA[20], kq > KQMA[20]), 'ma60': own(kc > KMA[60], kq > KQMA[60]), 'none': np.ones((T, N), bool)}[filt]
    sc = SC if score == 'SC' else vx
    return dict(order=sig, score=sc, kind='close', hold='next_open'), K, fl
V5_GRID = list(itertools.product((1.5, 2, 3), (1, 2, 3), (0.5, 0.7, 0.85), (0, 0.02, 0.05), (20, 60), (2, 3, 5), ('ma20&60', 'ma20', 'ma60', 'none'), ('SC', 'vx')))
V5_BASE = (2, 2, 0.7, 0.02, 20, 3, 'ma20&60', 'SC')
pick = [V5_BASE] + [V5_GRID[i] for i in rng.choice(len(V5_GRID), 199, replace=False) if V5_GRID[i] != V5_BASE][:199]

STAGE = MK['와인스타인: 지수 30주선 위·상승']
FIN = {'none': np.ones((T, N), bool), 'rev': FILT['매출 증가'], 'rev+op': FILT['매출 증가'] & FILT['영업흑자 (누적)']}
def vcp_variant(fin, dry, bv, ex, K, filt, stp, ff):
    sig = vcp(fin=fin, dry=dry, bv=bv) & KSM[None, :] & FIN[ff]
    exit_ma = {'MA50': MA50, 'MA20': MA[20], 'T10': TRAIL10}[ex]
    stop = VCP_STOP if stp == 'v' else Cl * 0.93
    fl = {'idx': F_IDX, 'stage': STAGE, 'none': np.ones((T, N), bool)}[filt]
    return dict(order=sig, score=vx, kind='close', hold='ma', maxd=120, exit_ma=exit_ma, stop=stop), K, fl
VCP_GRID = list(itertools.product((0.08, 0.12, 0.16), (0.8, 0.9, 1.0), (1.2, 1.4, 1.8), ('MA50', 'MA20', 'T10'), (5, 10, 15), ('idx', 'stage', 'none'), ('v', '7'), ('none', 'rev', 'rev+op')))
VCP_BASE = (0.12, 0.9, 1.4, 'MA50', 10, 'stage', 'v', 'rev+op')   # = VCP-WF2
pickv = [VCP_BASE] + [VCP_GRID[i] for i in rng.choice(len(VCP_GRID), 199, replace=False) if VCP_GRID[i] != VCP_BASE][:199]

FAM = pd.read_pickle('b3_fam.pkl') if os.path.exists('b3_fam.pkl') else {}
for fam, lst, fn in (('v5', pick, v5_variant), ('VCP', pickv, vcp_variant)):
    if fam in FAM: continue
    curves, stats = {}, []
    for i, p in enumerate(lst):
        sp, K, fl = fn(*p); r = go(sp, K, fl, record=True)
        curves[i] = r['curve']; stats.append(dict(i=i, params=p, cagr=r['cagr'], IS=r['IS'], OOS=r['OOS'], mdd=r['mdd'], n=r['n'],
                                                   trades=r['trades'] if i == 0 else None))
    M = pd.DataFrame(curves).pct_change().fillna(0)
    FAM[fam] = dict(M=M, stats=pd.DataFrame(stats))
    print(fam, 'family done', round(time.time() - t0), flush=True); pd.to_pickle(FAM, 'b3_fam.pkl')
RES['FAM_stats'] = {k: v['stats'].drop(columns=['trades']) for k, v in FAM.items()}

# ---------- A2: PBO ----------
for fam in FAM:
    M = FAM[fam]['M'].to_numpy()
    pb = cscv_pbo(M, S=16)
    st = FAM[fam]['stats']; srs = M.mean(0) / M.std(0, ddof=1) * SQ(245)
    RES[f'PBO_{fam}'] = dict(pbo=pb['pbo'], lam_med=pb['lam_med'], oos_best_sr_med=pb['oos_best_sr_med'] * SQ(245),
                            base_rank=int((srs > srs[0]).sum()) + 1, n=M.shape[1], frac_pos=float((st.cagr > 0).mean()),
                            frac_pos_both=float(((st.IS > 0) & (st.OOS > 0)).mean()), sr_mean=float(srs.mean()), sr_std=float(srs.std()),
                            base_sr=float(srs[0]), best_sr=float(srs.max()))
    print('PBO', fam, RES[f'PBO_{fam}'], flush=True)

# ---------- A3: WRC / SPA ----------
kret = pd.Series(kc, index=DATES).pct_change().reindex(FAM['v5']['M'].index).fillna(0).to_numpy()
for fam in FAM:
    M = FAM[fam]['M'].to_numpy()
    beta = np.array([np.cov(M[:, i], kret)[0, 1] / kret.var() for i in range(M.shape[1])])
    for lab, X in (('절대(현금 대비)', M), ('시장 위험 제거(알파)', M - kret[:, None] * beta[None, :])):
        rc = reality_check(X, B=1000, mean_block=20, seed=1)
        rcb = reality_check(X[:, :1], B=1000, mean_block=20, seed=2)   # 기준 전략 하나만
        RES[f'RC_{fam}_{lab}'] = dict(p_wrc=rc['p_wrc'], p_spa=rc['p_spa'], best=rc['best'], p_single=rcb['p_wrc'], beta0=float(beta[0]))
        print('RC', fam, lab, RES[f'RC_{fam}_{lab}'], flush=True)

# ---------- A4: 워크포워드 (파도) ----------
def walk_forward(M, train_y=3, test_y=1, anchored=False):
    idx = M.index; yrs = sorted(set(idx.year)); out = []; isr = []; oos_parts = []; chosen = []
    for k in range(len(yrs)):
        ty = yrs[k]
        tr_years = yrs[:k] if anchored else yrs[max(0, k - train_y):k]
        if len(tr_years) < train_y: continue
        trm = M[idx.year.isin(tr_years)]; tem = M[idx.year == ty]
        s = trm.mean() / trm.std(); b = int(s.values.argmax()); chosen.append(b)
        isr.append((1 + trm.iloc[:, b]).prod() ** (245 / len(trm)) - 1)
        oos_parts.append(tem.iloc[:, b])
    o = pd.concat(oos_parts); oc = (1 + o).cumprod()
    oos_ann = oc.iloc[-1] ** (245 / len(o)) - 1; is_ann = float(np.mean(isr))
    return dict(oos_cagr=round(oos_ann * 100, 2), is_cagr=round(is_ann * 100, 2), wfe=round(oos_ann / is_ann, 2) if is_ann > 0 else np.nan,
                oos_mdd=round(mdd_of(oc.values) * 100, 1), chosen=chosen, base_share=float(np.mean(np.array(chosen) == 0)), curve=oc)
for fam in FAM:
    M = FAM[fam]['M']
    for tr_y, anc in ((2, False), (3, False), (4, False), (3, True)):
        wf = walk_forward(M, tr_y, 1, anc); RES[f'WF_{fam}_{tr_y}{"A" if anc else ""}'] = wf
        print('WF', fam, tr_y, anc, {k: v for k, v in wf.items() if k not in ('curve', 'chosen')}, flush=True)
    base = (1 + M.iloc[:, 0]); RES[f'WF_{fam}_fixed'] = dict(cagr_from2020=round(((1 + M.iloc[:, 0][M.index.year >= 2020]).prod() ** (245 / (M.index.year >= 2020).sum()) - 1) * 100, 2))

# ---------- A5: PSR / DSR / MinTRL ----------
CUR = pd.read_pickle('fin_curves.pkl')
ADOPT = {'v5': CUR['v5'], 'VCP-WF2': CUR['VCP-WF2 (매출 증가 + 영업흑자)'], '혼합 v5 70 + VCP-WF2 30': CUR['MIX v5 70 + VCP-WF2 30'],
         'S1-F20': CUR['S1-F20 (영업이익 +20%)']}
kos = pd.Series(kc, index=DATES)
for nm, c in ADOPT.items():
    r = dret(c); s_ann = sr(r) * SQ(245); g3, g4 = moments(r)
    d = dict(sr_ann=round(s_ann, 2), skew=round(g3, 2), kurt=round(g4, 1), psr0=round(psr(r, 0), 4),
             mintrl_y_sr0=round(min_trl(r, 0) / 245, 1), mintrl_y_sr05=round(min_trl(r, 0.5 / SQ(245)) / 245, 1))
    for fam in ('v5', 'VCP'):
        M = FAM[fam]['M'].to_numpy(); v = (M.mean(0) / M.std(0, ddof=1)).var()
        for Ntr in (200, 1000, 10000):
            d[f'dsr_{fam}var_N{Ntr}'] = round(dsr(r, v, Ntr), 4)
        d[f'sr_star_{fam}_N10000'] = round(sr0_expected_max(v, 10000) * SQ(245), 2)
    RES[f'PSR_{nm}'] = d; print('PSR', nm, d, flush=True)

# ---------- A6: 원숭이 시험 (데이비) ----------
def monkey(sp, K, fl, mask_pool, n=200, seed=0):
    """매일 실제 후보 수만큼 같은 풀에서 무작위 종목 → 같은 청산·필터. 실제 대비 백분위"""
    rng = np.random.default_rng(seed); order = sp['order'] & UNIV & ~BAD & (fl if fl.ndim == 2 else fl[:, None])
    cnt = order.sum(1); pool = mask_pool & UNIV & ~BAD
    out = []
    for k in range(n):
        o = np.zeros((T, N), bool)
        for t in np.where(cnt > 0)[0]:
            c = np.where(pool[t])[0]
            if len(c): o[t, rng.choice(c, min(cnt[t], len(c)), replace=False)] = True
        sp2 = dict(sp); sp2['order'] = o; sp2['score'] = rng.random((T, N))
        r = go(sp2, K, fl); out.append((r['cagr'], r['IS'], r['OOS'], r['mdd']))
    return np.array(out)
for nm, (fn, p) in {'v5': (v5_variant, V5_BASE), 'VCP-WF2': (vcp_variant, VCP_BASE)}.items():
    sp, K, fl = fn(*p); real = go(sp, K, fl)
    mk = monkey(sp, K, fl, np.broadcast_to(KSM[None, :], (T, N)), n=200, seed=11)
    RES[f'MONKEY_{nm}'] = dict(real=(real['cagr'], real['IS'], real['OOS'], real['mdd']), beat=float((mk[:, 0] < real['cagr']).mean()),
                              beat_IS=float((mk[:, 1] < real['IS']).mean()), beat_OOS=float((mk[:, 2] < real['OOS']).mean()),
                              mk_med=np.median(mk, 0).round(2).tolist(), mk_p95=np.percentile(mk, 95, 0).round(2).tolist(), raw=mk)
    print('MONKEY', nm, {k: v for k, v in RES[f'MONKEY_{nm}'].items() if k != 'raw'}, round(time.time() - t0), flush=True)
pd.to_pickle(RES, OUT)

# ---------- A7: 전략 실패 확률 · 데이비 중단선 ----------
for nm, (fn, p) in {'v5': (v5_variant, V5_BASE), 'VCP-WF2': (vcp_variant, VCP_BASE)}.items():
    sp, K, fl = fn(*p); r = go(sp, K, fl, record=True); tr = r['trades']
    yrs = len(r['curve']) / 245
    fp = {thr: strategy_fail_prob(tr.ret.values, yrs, thr, 2) for thr in (0.0, 0.5, 1.0)}
    # 거래 순서 몬테카를로 1년 낙폭 (데이비): 거래 손익을 1년치 개수만큼 복원추출, 같은 비중(1/K)
    rng2 = np.random.default_rng(5); ny = int(len(tr) / yrs); dds = []; rets = []
    for b in range(2500):
        x = rng2.choice(tr.ret.values, ny); eqc = np.cumprod(1 + x / K); dds.append(mdd_of(np.r_[1, eqc])); rets.append(eqc[-1] - 1)
    dds, rets = np.array(dds), np.array(rets)
    wf_dd = RES[f'WF_{"v5" if nm == "v5" else "VCP"}_3']['oos_mdd'] / 100
    quit_dd = (wf_dd * 1.5 + np.percentile(dds, 5)) / 2
    RES[f'RISK_{nm}'] = dict(fail={k: {kk: round(vv, 3) for kk, vv in v.items()} for k, v in fp.items()},
                            mc_dd_med=round(np.median(dds) * 100, 1), mc_dd_95=round(np.percentile(dds, 5) * 100, 1),
                            mc_ret_med=round(np.median(rets) * 100, 1), mc_loss_prob=round((rets < 0).mean() * 100, 1),
                            ret_dd=round(np.median(rets) / -np.median(dds), 2), wf_dd=round(wf_dd * 100, 1), quit_dd=round(quit_dd * 100, 1))
    print('RISK', nm, RES[f'RISK_{nm}'], flush=True)
pd.to_pickle(RES, OUT); print('done', round(time.time() - t0))
