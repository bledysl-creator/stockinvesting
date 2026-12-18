"""F14 (fresh/F14_PREREG_CHART_CRITIC.md) — 고전 차트 매매법 20개 비판적 재검증. 출력 f14_run.log"""
import sys, itertools; sys.stdout.reconfigure(encoding='utf-8')
from f8_run import *
from f8_run import st, run_v, IS, OOS
from statistics import NormalDist
import engine10
O_ = engine10.O
ema = lambda x, n: pd.DataFrame(x).ewm(span=n, adjust=False, min_periods=n).mean().to_numpy()
MA20 = R_(Cl, 20, 'mean'); SD20 = R_(Cl, 20, 'std')
macd = ema(Cl, 12) - ema(Cl, 26); sig9 = pd.DataFrame(macd).ewm(span=9, adjust=False, min_periods=9).mean().to_numpy()
d = np.diff(np.vstack([np.full((1, N), np.nan), Cl]), axis=0)
up = pd.DataFrame(np.where(d > 0, d, 0)).ewm(alpha=1/14, adjust=False, min_periods=14).mean().to_numpy()
dn = pd.DataFrame(np.where(d < 0, -d, 0)).ewm(alpha=1/14, adjust=False, min_periods=14).mean().to_numpy()
RSI = 100 - 100 / (1 + up / np.where(dn > 0, dn, np.nan))
H55 = R_(H, 55, 'max'); rng_ = H - L; body = np.abs(Cl - O_)
lw = np.fmin(O_, Cl) - L; uw = H - np.fmax(O_, Cl)
L20 = R_(L, 20, 'min')
GAPU = O_ / P(Cl) - 1
SIG = {
 'C1 골든크로스 50/200': (MA50 > MA200) & (P(MA50) <= P(MA200)),
 'C2 터틀 55일 돌파': Cl > P(H55),
 'C3 52주 신고가 근접': Cl >= 0.98 * H250,
 'C4 MACD 신호선 돌파': (macd > sig9) & (P(macd) <= P(sig9)),
 'C5 RSI14 < 30': RSI < 30,
 'C6 볼린저 하단 이탈': Cl < MA20 - 2 * SD20,
 'C7 볼린저 상단+거래량1.5배': (Cl > MA20 + 2 * SD20) & (V >= 1.5 * P(VMA50)),
 'C8 갭상승3%+양봉': (GAPU >= 0.03) & (Cl > O_),
 'C9 망치형 @20일 저점': (lw >= 2 * body) & (uw <= 0.3 * rng_) & (Cl >= L + rng_ * 2 / 3) & (L <= L20) & (rng_ > 0),
 'C10 20일 돌파+거래량2배': (Cl > P(HH[20])) & (V >= 2 * P(VMA20)),
}
TV = Cl * V
elig = UNIV & KS & np.isfinite(Cl)
EX = {'X1 10일': dict(hold='nd', maxd=10), 'X2 20일선 이탈': dict(hold='ma', maxd=60, exit_ma=MA20)}

# ---- 1) 이벤트 연구 (비용 전): t 종가 신호 → t+1 시가 매수 → t+10 종가, 같은 날 유니버스 평균 대비 ----
F10 = np.full((T, N), np.nan); F10[:-10] = Cl[10:] / O_[1:-9] - 1
F10[~np.isfinite(F10) | (O_ <= 0)] = np.nan
F10 = np.where(np.isfinite(np.vstack([O_[1:], np.full((1, N), np.nan)])), F10, np.nan)
mkt = np.nanmean(np.where(elig, F10, np.nan), 1)
up200 = KS_up = (kc > pd.Series(kc).rolling(200).mean().to_numpy())
nd = NormalDist(); ev = []
print('== 1) 이벤트 연구: 10일 초과수익(비용 전), 날짜 묶음 t값 ==')
for name, s in SIG.items():
    m = np.nan_to_num(s, nan=0).astype(bool) & elig
    x = np.where(m, F10 - mkt[:, None], np.nan)
    def stat(mask_t):
        dm = np.nanmean(np.where(mask_t[:, None], x, np.nan), 1); dm = dm[np.isfinite(dm)]
        if len(dm) < 30: return np.nan, np.nan, len(dm)
        return dm.mean() * 100, dm.mean() / dm.std() * np.sqrt(len(dm)), len(dm)
    yrs = np.array([dd.year for dd in DATES])
    a = stat(np.ones(T, bool)); bu = stat(up200); bd = stat(~up200); b26 = stat(yrs == 2026)
    bis = stat((DI >= IS[0]) & (DI <= IS[1])); boo = stat(DI >= OOS[0])
    p = 2 * (1 - nd.cdf(abs(a[1]))) if np.isfinite(a[1]) else 1
    ev.append(dict(name=name, ex=a[0], t=a[1], days=a[2], p=p, up=bu[0], dn=bd[0], y26=b26[0], IS=bis[0], OOS=boo[0]))
evd = pd.DataFrame(ev).sort_values('p'); m_ = len(evd); holm = []
for i, (_, r) in enumerate(evd.iterrows()): holm.append(r.p * (m_ - i) <= 0.05 and (i == 0 or holm[-1]))
evd['holm'] = holm
for _, r in evd.iterrows():
    print(f"{r['name']:<24} 초과 {r.ex:+.2f}% t={r.t:+.1f} 날수 {r.days} Holm {'유의' if r.holm else '-'} | 앞 {r.IS:+.2f} 뒤 {r.OOS:+.2f} | 200일선 위 {r.up:+.2f} 아래 {r.dn:+.2f} | 2026 {r.y26:+.2f}", flush=True)

# ---- 2) 포트폴리오 (비용 후), K=10, 다음 날 시가 진입 ----
print('\n== 2) 포트폴리오 (비용 후, 10종목, 다음 날 시가 매수) ==')
rows, curves = [], {}
for (sn, s), (xn, x) in itertools.product(SIG.items(), EX.items()):
    o = P(np.nan_to_num(s, nan=0).astype(float)).astype(bool) & KS
    v = dict(fam='F14', name=f'{sn} → {xn}', sp=dict(order=o, score=P(TV), kind='open', **x), K=10, f='none')
    r, a, b = run_v(v); _, _, b2 = run_v(v, slip=2.0)
    c = r['curve']; curves[v['name']] = c.pct_change()
    y26 = st(c, r['trades'], '2026-01-01', '2026-12-31')
    rows.append(dict(sig=sn, ex=xn, name=v['name'], IS_sr=a['sr'], IS_n=a['n'], IS_cagr=a['cagr'], OOS_cagr=b['cagr'], OOS_sr=b['sr'], OOS_mdd=b['mdd'], OOS_n=b['n'], OOS_avg=b['avg'], OOS2=b2['cagr'], y26=y26['cagr']))
    print(f"{v['name']:<34} 앞 {a['cagr']:5.1f}%/{a['sr']:.2f} n{a['n']} | 뒤 {b['cagr']:5.1f}%/{b['sr']:.2f} 낙폭 {b['mdd']:.0f} n{b['n']} 거래당 {b['avg']:+.2f}% | 2배 {b2['cagr']:5.1f} | 2026 {y26['cagr']:5.1f}", flush=True)
res = pd.DataFrame(rows); res.to_csv('f14_result.csv', index=False, encoding='utf-8-sig')
ki = pd.Series(kc, index=DATES)
idx = {k: st(ki, pd.DataFrame(columns=['t0', 'ret']), *p)['cagr'] for k, p in (('IS', IS), ('OOS', OOS))}
print(f"코스피 지수 연수익: 앞 {idx['IS']:.1f}% · 뒤 {idx['OOS']:.1f}%")
w = res[res.IS_n >= 20].sort_values('IS_sr', ascending=False).iloc[0]
sib = res[(res.sig == w.sig) & (res.name != w['name'])].OOS_cagr
chk = {'뒤 연수익 > 0': w.OOS_cagr > 0, '뒤 샤프 ≥ 0.5': w.OOS_sr >= 0.5, '슬리피지 2배 > 0': w.OOS2 > 0,
       '뒤 연수익 ≥ 코스피': w.OOS_cagr >= idx['OOS'], '다른 청산도 뒤 +': bool((sib > 0).all())}
print('앞 샤프 1위', w['name'], '→', '후보' if all(chk.values()) else '탈락: ' + ', '.join(k for k, ok in chk.items() if not ok))
print('뒤 연수익 > 0 인 변형', int((res.OOS_cagr > 0).sum()), '/', len(res), '· 코스피 이긴 변형', int((res.OOS_cagr >= idx['OOS']).sum()))

# ---- 3) PBO (CSCV 16구간) ----
R = pd.DataFrame(curves).loc['2017-01-01':].fillna(0).to_numpy(); S_ = 16; L_ = len(R) // S_
blocks = [R[i * L_:(i + 1) * L_] for i in range(S_)]; lam = []
sr = lambda X: X.mean(0) / np.where(X.std(0) > 0, X.std(0), np.nan)
for comb in itertools.combinations(range(S_), S_ // 2):
    tr_ = np.vstack([blocks[i] for i in comb]); te = np.vstack([blocks[i] for i in range(S_) if i not in comb])
    best = np.nanargmax(sr(tr_)); rk = pd.Series(sr(te)).rank(pct=True).iloc[best]
    lam.append(np.log(rk / (1 - rk + 1e-9)))
print(f"PBO (20개 변형, CSCV 16구간) = {np.mean(np.array(lam) <= 0):.3f}")

# ---- 4) 후보만 부트스트랩 vs v5 ----
if all(chk.values()):
    from f8_run import V5
    rb, _, _ = run_v(dict(fam='A', name='v5', sp=V5, K=3, f=F_V5))
    a_ = curves[w['name']].loc[OOS[0]:].fillna(0).to_numpy(); b_ = rb['curve'].pct_change().loc[OOS[0]:].fillna(0).to_numpy()
    rng = np.random.default_rng(14)
    for bl in (5, 20, 60):
        win = []
        for _ in range(500):
            st_ = rng.integers(0, len(a_) - bl, len(a_) // bl + 1); ix = np.concatenate([np.arange(s0, s0 + bl) for s0 in st_])[:len(a_)]
            win.append(np.prod(1 + a_[ix]) > np.prod(1 + b_[ix]))
        print(f'부트스트랩 블록 {bl}: 후보가 v5 이긴 비율 {np.mean(win):.0%}')
