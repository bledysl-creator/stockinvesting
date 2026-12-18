"""F12 (fresh/F12_PREREG_BOOK7.md) — 가족 O(야간수익률 성향) · V(변동성 관리, 줄이기만) · D(과최적화 진단). 출력 f12_res.pkl"""
from f8_run import *
from f8_run import st, run_v, adversarial, IS, OOS, V5, DI, p1
from itertools import combinations
from statistics import NormalDist
class norm:
    cdf = staticmethod(lambda x: NormalDist().cdf(float(x))); ppf = staticmethod(lambda q: NormalDist().inv_cdf(float(q)))
def skew(x): x = np.asarray(x); z = (x - x.mean()) / x.std(); return float((z ** 3).mean())
def kurtosis(x, fisher=False): x = np.asarray(x); z = (x - x.mean()) / x.std(); return float((z ** 4).mean()) - (3 if fisher else 0)
import engine10

def shift1(a): return np.vstack([np.full((1, a.shape[1]), np.nan), a[:-1]])
ON = engine10.O / shift1(Cl) - 1
ON[~np.isfinite(ON)] = np.nan
def cto(n): return pd.DataFrame(ON).rolling(n, min_periods=n).mean().to_numpy()
def xpct(a): return pd.DataFrame(np.where(UNIV, a, np.nan)).rank(axis=1, pct=True).to_numpy()

BASE = dict(fam='O', name='기준선 v5', base=True, sp=V5, K=3, f=F_V5)
def fam_o():
    V = []
    for n in (20, 60):
        c = cto(n); pc = xpct(c); o = V5['order']
        V.append(dict(fam='O', name=f'O1 점수=CTO{n}', sp={**V5, 'score': np.nan_to_num(c, nan=-1)}, K=3, f=F_V5))
        V.append(dict(fam='O', name=f'O2 CTO{n}>0', sp={**V5, 'order': o & (c > 0)}, K=3, f=F_V5))
        V.append(dict(fam='O', name=f'O3 CTO{n} 백분위≥0.5 (같은 방향)', sp={**V5, 'order': o & (pc >= 0.5)}, K=3, f=F_V5))
        V.append(dict(fam='O', name=f'O4 CTO{n} 상위10% 제외 (반대)', sp={**V5, 'order': o & (pc < 0.9)}, K=3, f=F_V5))
        V.append(dict(fam='O', name=f'O5 CTO{n} 백분위<0.5 (반대)', sp={**V5, 'order': o & (pc < 0.5)}, K=3, f=F_V5))
    return V

def stc(c, tr):
    return st(c, tr, *IS), st(c, tr, *OOS)

def vol_overlay(c, kind, n, q):
    r = c.pct_change().fillna(0)
    src = pd.Series(kc, index=DATES).pct_change().reindex(c.index) if kind == '코스피' else r
    var = src.rolling(n).var().shift(1)
    cc = var.loc[IS[0]:IS[1]].quantile(q)
    w = (cc / var).clip(upper=1).fillna(1)
    tc = w.diff().abs().fillna(0) * 0.0007
    return (1 + w * r - tc).cumprod() * c.iloc[0], w

def main():
    rows, curves = [], {}
    r0, a0, b0 = run_v(BASE); _, _, b02 = run_v(BASE, slip=2.0)
    rows.append(dict(i=0, fam='O', name=BASE['name'], base=True, **{f'IS_{k}': a0[k] for k in a0}, **{f'OOS_{k}': b0[k] for k in b0}, OOS2_cagr=b02['cagr']))
    curves[0] = r0['curve']; print('기준선', a0, b0, flush=True)
    VO = fam_o()
    for v in VO:
        r, a, b = run_v(v); _, _, b2 = run_v(v, slip=2.0); i = len(rows)
        rows.append(dict(i=i, fam='O', name=v['name'], base=False, **{f'IS_{k}': a[k] for k in a}, **{f'OOS_{k}': b[k] for k in b}, OOS2_cagr=b2['cagr']))
        curves[i] = r['curve']; print(i, v['name'], f"앞 {a['cagr']:.1f}/{a['sr']:.2f} n{a['n']} | 뒤 {b['cagr']:.1f}/{b['sr']:.2f} 낙폭 {b['mdd']:.1f} n{b['n']} | 2배 {b2['cagr']:.1f}", flush=True)
    r02 = run_v(BASE, slip=2.0)[0]
    for kind in ('코스피', 'v5'):
        for n in (21, 63):
            for q in (0.5, 0.75):
                c, w = vol_overlay(r0['curve'], kind, n, q); c2, _ = vol_overlay(r02['curve'], kind, n, q)
                a, b = stc(c, r0['trades']); b2 = st(c2, r02['trades'], *OOS); i = len(rows)
                rows.append(dict(i=i, fam='V', name=f'V {kind} 분산{n}일 c=앞{int(q*100)}%', base=False, **{f'IS_{k}': a[k] for k in a}, **{f'OOS_{k}': b[k] for k in b}, OOS2_cagr=b2['cagr'], w_mean=float(w.loc[OOS[0]:].mean())))
                curves[i] = c; print(i, rows[-1]['name'], f"앞 {a['cagr']:.1f}/{a['sr']:.2f} | 뒤 {b['cagr']:.1f}/{b['sr']:.2f} 낙폭 {b['mdd']:.1f} | 2배 {b2['cagr']:.1f} | 뒤 평균비중 {rows[-1]['w_mean']:.2f}", flush=True)
    res = pd.DataFrame(rows); base = res.iloc[0]; win = {}
    for fam in 'OV':
        g = res[(res.fam == fam) & (~res.base)]; cand = g[g.IS_n >= 30]
        w = cand.sort_values('IS_sr', ascending=False).iloc[0]; nb = (g.OOS_cagr > base.OOS_cagr).mean()
        chk = {'뒤 연수익 > 기준선': w.OOS_cagr > base.OOS_cagr, '뒤 샤프 ≥ 기준선': w.OOS_sr >= base.OOS_sr,
               '슬리피지 2배도 > 기준선': w.OOS2_cagr > base.OOS2_cagr, '이웃 60% 기준선 이김': nb >= 0.6}
        win[fam] = dict(i=int(w.i), name=w['name'], nb=nb * 100, chk=chk, passed=all(chk.values()))
        print(fam, '1위', w['name'], '→', '통과' if all(chk.values()) else '탈락: ' + ', '.join(k for k, ok in chk.items() if not ok), f'(이웃 {nb*100:.0f}%)', flush=True)
    adv = {}
    for fam in 'O':
        if win[fam]['passed']:
            v = VO[win[fam]['i'] - 1]; print('반대 논리 500회', v['name'], flush=True)
            adv[fam] = adversarial(v, np.random.default_rng(12)); print(adv[fam], flush=True)
    # ---------- D: 과최적화 진단 ----------
    f8 = pd.read_pickle('f8_res.pkl'); ids = f8['res'][f8['res'].fam.isin(['A', 'E'])].i.tolist()
    M = pd.DataFrame({i: f8['curves'][i].pct_change() for i in ids}).loc[IS[0]:OOS[1]].dropna()
    S = 16; blocks = np.array_split(np.arange(len(M)), S); X = M.to_numpy(); lam = []
    srb = lambda idx: X[idx].mean(0) / X[idx].std(0)
    for comb in combinations(range(S), S // 2):
        ins = np.concatenate([blocks[j] for j in comb]); oos = np.concatenate([blocks[j] for j in range(S) if j not in comb])
        s_in, s_out = srb(ins), srb(oos); best = np.argmax(s_in)
        wr = (s_out < s_out[best]).sum() + 1; wr = wr / (len(ids) + 1); lam.append(np.log(wr / (1 - wr)))
    pbo = float((np.array(lam) <= 0).mean())
    rv = r0['curve'].pct_change().loc[IS[0]:OOS[1]].dropna().to_numpy(); sr_ = rv.mean() / rv.std(); Tn = len(rv)
    trial_sr = [f8['curves'][i].pct_change().loc[IS[0]:OOS[1]].dropna() for i in f8['curves']]
    trial_sr = np.array([x.mean() / x.std() for x in trial_sr if x.std() > 0] + [ (c.pct_change().dropna().mean() / c.pct_change().dropna().std()) for c in curves.values()])
    f11 = pd.read_pickle('f11_res.pkl'); n11 = sum(len(v) if hasattr(v, '__len__') else 1 for v in f11.values())
    Nfile = len(f8['res']) + n11 + len(res)
    g3, g4 = skew(rv), kurtosis(rv, fisher=False); emc = 0.5772156649
    def dsr(N):
        sr0 = np.sqrt(trial_sr.var()) * ((1 - emc) * norm.ppf(1 - 1 / N) + emc * norm.ppf(1 - 1 / (N * np.e)))
        return float(norm.cdf((sr_ - sr0) * np.sqrt(Tn - 1) / np.sqrt(1 - g3 * sr_ + (g4 - 1) / 4 * sr_ ** 2))), float(sr0)
    D = dict(pbo=pbo, n_variants_pbo=len(ids), sr_daily=float(sr_), sr_ann=float(sr_ * np.sqrt(252)), skew=float(g3), kurt=float(g4),
             N_file=Nfile, dsr={N: dsr(N) for N in (Nfile, 200, 1000)})
    print('D', D, flush=True)
    pd.to_pickle(dict(res=res, curves=curves, win=win, adv=adv, D=D), 'f12_res.pkl')

if __name__ == '__main__':
    main()
