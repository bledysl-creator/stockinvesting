"""F16 A0 영향: 같은 전략을 원래 DB(SIM_KISOV=0) vs KIS 보정(=1)으로 돌려 2026-09-14~12-18 성과 차이를 잰다.
사용: SIM_END=2026-12-18 SIM_KISOV=0|1 python f16_a0_impact.py run  →  python f16_a0_impact.py cmp"""
import os, sys; sys.stdout.reconfigure(encoding='utf-8')
import numpy as np, pandas as pd
if sys.argv[1] == 'run':
    import live_old as LO, engine10
    exec(open('f15_run.py', encoding='utf-8').read().split('R = {}')[0])
    from f8_run import run_v
    flag = os.environ.get('SIM_KISOV', '0'); print('보정 종목', engine10.KISOV_N, '· 제외', len(engine10.KISOV_SKIP), engine10.KISOV_SKIP[:10])
    out = {}
    r = LO.go(LO.SP_V5, 3, LO.F5, record=True, start='2016-12-01', lot=True); out['v5'] = r
    r = LO.go(LO.SP_VCP, 10, LO.STAGE, record=True, start='2016-12-01', lot=True); out['vcp'] = r
    for mkt in ('코스피', '코스닥'):
        r, _, _ = run_v(mk(C3, mkt, EX['X2 20일선 이탈'], True, P(TV))); out['n52_' + mkt] = r
    def trd(t): t = pd.DataFrame(t); return set(zip(engine10.DATES[t.t0.astype(int)].strftime('%Y%m%d'), [engine10.CODES[int(j)] for j in t.j]))
    pd.to_pickle({k: dict(curve=v['curve'], trades=trd(v['trades'])) for k, v in out.items()}, f'f16/a0_impact_{flag}.pkl'); print('저장', flag, {k: len(trd(v['trades'])) for k, v in out.items()})
else:
    a, b = pd.read_pickle('f16/a0_impact_0.pkl'), pd.read_pickle('f16/a0_impact_1.pkl')
    for k in a:
        ca, cb = a[k]['curve'], b[k]['curve']
        w = lambda c: c.loc['2026-09-14':'2026-12-18'].iloc[-1] / c.loc[:'2026-09-11'].iloc[-1] - 1
        same_before = np.allclose(ca.loc[:'2026-09-11'].to_numpy(), cb.loc[:'2026-09-11'].to_numpy())
        tr = lambda x: {z for z in x if z[0] >= '20260914'}
        ta, tb = tr(a[k]['trades']), tr(b[k]['trades'])
        print(f'{k:<10} 9/14~12/18 수익: 원래 DB {w(ca)*100:+6.2f}% · KIS 보정 {w(cb)*100:+6.2f}% · 차이 {(w(cb)-w(ca))*100:+.2f}%p | 9/11까지 곡선 같음 {same_before} | 거래 원래 {len(ta)} 보정 {len(tb)} 겹침 {len(ta & tb)}')
