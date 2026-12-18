"""F14 보조: 같은 조건의 원숭이(무작위 종목) 포트폴리오 — 손실이 기법 탓인지 구조 탓인지 확인"""
import sys; sys.stdout.reconfigure(encoding='utf-8')
from f8_run import *
from f8_run import st, run_v, IS, OOS
rng = np.random.default_rng(1414); out = []
for i in range(20):
    sc = rng.random((T, N))
    v = dict(fam='M', name='원숭이', sp=dict(order=P(np.ones((T, N))).astype(bool) & KS, score=sc, kind='open', hold='nd', maxd=10), K=10, f='none')
    r, a, b = run_v(v); out.append((a['cagr'], b['cagr'], b['avg']))
o = np.array(out); print(f"원숭이 20회 (무작위 10종목·10일 보유, 비용 후): 앞 {o[:,0].mean():.1f}% (범위 {o[:,0].min():.1f}~{o[:,0].max():.1f}) · 뒤 {o[:,1].mean():.1f}% (범위 {o[:,1].min():.1f}~{o[:,1].max():.1f}) · 거래당 {o[:,2].mean():+.2f}%")
