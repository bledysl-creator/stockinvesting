from f8_run import *
from f8_run import st, run_v, IS, OOS, V5
OFF = ~F_V5
for nm, f in (('v5 (필터 켜진 날)', F_V5), ('V5L (필터 꺼진 날만)', OFF), ('V5L 20일선 위', OFF & F20), ('V5L 20일선 아래', OFF & ~F20)):
    r, a, b = run_v(dict(fam='A', name=nm, sp=V5, K=3, f=f)); tr = r['trades']
    t = tr[DI[tr.t0.astype(int)] >= '2025-01-01']
    print(nm, f"앞 {a['cagr']:.1f}%/샤프 {a['sr']:.2f} n{a['n']} 거래당 {a['avg']:.2f}% | 뒤 {b['cagr']:.1f}%/{b['sr']:.2f} n{b['n']} 거래당 {b['avg']:.2f}% 낙폭 {b['mdd']:.1f} | 2025~ 거래당 {t.ret.mean()*100:.2f}% n{len(t)} 승률 {(t.ret>0).mean()*100:.0f}%", flush=True)
