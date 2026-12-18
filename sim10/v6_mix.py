"""V6 비중 점검: 기존(v5 70 + VCP 30) vs V6 후보(v5 · VCP · N52 섞기), 일간 수익 가중합 (매일 재조정 가정 — 근사)"""
import sys; sys.stdout.reconfigure(encoding='utf-8')
import live_old as LO
from f8_run import st, IS, OOS
from f8_run import run_v
exec(open('f15_run.py', encoding='utf-8').read().split('R = {}')[0])
rv5 = LO.go(LO.SP_V5, 3, LO.F5, record=True, start='2016-12-01', lot=True)
rvc = LO.go(LO.SP_VCP, 10, LO.STAGE, record=True, start='2016-12-01', lot=True)
v = mk(C3, '코스피', EX['X2 20일선 이탈'], True, P(TV)); rn, _, _ = run_v(v)
D = pd.DataFrame({'v5': rv5['curve'].pct_change(), 'vcp': rvc['curve'].pct_change(), 'n52': rn['curve'].pct_change()}).loc['2017':].fillna(0)
print('상관\n', D.corr().round(2).to_string())
E = pd.DataFrame(columns=['t0', 'ret'])
for nm, w in (('기존 v5 70·VCP 30', (.7, .3, 0)), ('V6 v5 50·VCP 20·N52 30', (.5, .2, .3)), ('V6 v5 60·VCP 10·N52 30', (.6, .1, .3)), ('V6 v5 60·VCP 20·N52 20', (.6, .2, .2)), ('v5 단독', (1, 0, 0)), ('VCP 단독', (0, 1, 0)), ('N52 단독', (0, 0, 1))):
    c = (1 + D @ np.array(w)).cumprod()
    a, b, f = st(c, E, *IS), st(c, E, *OOS), st(c, E, '2017-01-01', '2026-12-31')
    print(f"{nm:<24} 앞 {a['cagr']:5.1f}%/{a['sr']:.2f} 낙폭 {a['mdd']:.0f} | 뒤 {b['cagr']:5.1f}%/{b['sr']:.2f} 낙폭 {b['mdd']:.0f} | 전체 {f['cagr']:5.1f}%/{f['sr']:.2f} 낙폭 {f['mdd']:.0f}")
