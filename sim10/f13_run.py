"""F13 (fresh/F13_PREREG_V5L_CTO.md) — V5L × CTO 백분위. 출력 f13_run.log"""
from f8_run import *
from f8_run import st, run_v, IS, OOS, V5
import engine10

def shift1(a): return np.vstack([np.full((1, a.shape[1]), np.nan), a[:-1]])
ON = engine10.O / shift1(Cl) - 1; ON[~np.isfinite(ON)] = np.nan
def pct(n): return pd.DataFrame(np.where(UNIV, pd.DataFrame(ON).rolling(n, min_periods=n).mean().to_numpy(), np.nan)).rank(axis=1, pct=True).to_numpy()
OFF = ~F_V5
base = dict(fam='L', name='V5L 기준', sp=V5, K=3, f=OFF)
V = [dict(fam='L', name=f'V5L & CTO{n} 백분위≥{p}', sp={**V5, 'order': V5['order'] & (pct(n) >= p)}, K=3, f=OFF) for n in (20, 60) for p in (0.5, 0.7)]
rows = []
for v in [base] + V:
    r, a, b = run_v(v); _, _, b2 = run_v(v, slip=2.0)
    rows.append(dict(name=v['name'], IS_sr=a['sr'], IS_n=a['n'], IS_cagr=a['cagr'], OOS_cagr=b['cagr'], OOS_sr=b['sr'], OOS_mdd=b['mdd'], OOS_n=b['n'], OOS_avg=b['avg'], OOS2=b2['cagr']))
    print(v['name'], f"앞 {a['cagr']:.1f}%/{a['sr']:.2f} n{a['n']} | 뒤 {b['cagr']:.1f}%/{b['sr']:.2f} 낙폭 {b['mdd']:.1f} n{b['n']} 거래당 {b['avg']:.2f}% | 2배 {b2['cagr']:.1f}", flush=True)
res = pd.DataFrame(rows); b0 = res.iloc[0]; g = res.iloc[1:]
w = g[g.IS_n >= 20].sort_values('IS_sr', ascending=False).iloc[0]; nb = (g.OOS_cagr > b0.OOS_cagr).mean()
chk = {'뒤 연수익 > 0': w.OOS_cagr > 0, '뒤 연수익 > V5L 기준': w.OOS_cagr > b0.OOS_cagr, '뒤 샤프 ≥ 0.5': w.OOS_sr >= 0.5, '슬리피지 2배 > 0': w.OOS2 > 0, '변형 60% 기준 이김': nb >= 0.6}
print('1위', w['name'], '→', '통과(그림자만)' if all(chk.values()) else '탈락: ' + ', '.join(k for k, ok in chk.items() if not ok), f'(변형 {nb*100:.0f}% 기준 이김)')
