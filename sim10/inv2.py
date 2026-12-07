"""하락장 대응 방식 비교: 코스피200 보유자가 신호 때 ① 현금 ② 인버스 1배 ③ 절반 현금+절반 인버스 / 폭락 구간별"""
import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
from inv import *
lr = LONG.Close.pct_change().fillna(0).to_numpy()
# 보유 자산 청산/재진입 비용 반영
def hedge(pos, ir, mode):
    pos = pos.to_numpy(); sw = np.r_[False, pos[1:] != pos[:-1]]
    if mode == '현금': r = np.where(pos, 0, lr)
    elif mode == '인버스 1배': r = np.where(pos, ir, lr)
    else: r = np.where(pos, 0.5 * ir, lr)
    return pd.Series(r - sw * 0.00045, index=d)
EP = {'2011 미국 신용등급 강등': ('2011-07-01', '2011-12-31'), '2018 무역분쟁': ('2018-01-29', '2018-12-31'), '2020 코로나': ('2020-01-20', '2020-06-30'),
      '2021~22 긴축 약세장': ('2021-06-25', '2022-10-31'), '2024-08 블랙먼데이': ('2024-07-11', '2024-09-30'), '2026 하반기 급락': ('2026-06-30', '2026-12-04')}
UP = {'2017 상승': ('2017-01-01', '2017-12-31'), '2020-04~2021-06 반등': ('2020-04-01', '2021-06-30'), '2025 상승': ('2025-01-01', '2025-12-31')}
rules = [('20일 신저가', '진입 조건 풀리면', 3), ('20일 신저가 + 60일선 아래', '진입 조건 풀리면', 3), ('60일 신저가 + 고점 −10%', '진입 조건 풀리면', 3),
         ('종가 < 20·60일선 둘 다', '종가 > 20일선', 3), ('5일선 < 20일선 < 60일선 (역배열)', '진입 조건 풀리면', 3), ('종가 < 60일선', '종가 > 60일선', 3), ('데드크로스 + 종가 < 20일선', '종가 > 10일선', 3), ('종가 < 120일선', '종가 > 60일선', 3)]
rows = []; ep = []; base = pd.Series(lr, index=d)
bs = stats(base); rows.append(dict(rule='코스피200 그냥 보유', mode='-', days=0, **bs, IS=stats(base[:'2017'])['cagr'], OOS=stats(base['2018':])['cagr']))
for e in list(EP) + list(UP): a, b = (EP | UP)[e]; ep.append(dict(rule='코스피200 그냥 보유', mode='-', ep=e, ret=((1 + base[a:b]).prod() - 1) * 100))
for en, ex, cf in rules:
    ir, pos = sim(ENT[en], EXIT[ex], cf, '인버스 1배', False)
    for mode in ('현금', '인버스 1배', '절반 현금·절반 인버스'):
        h = hedge(pos, ir.to_numpy(), mode); s = stats(h)
        rows.append(dict(rule=f'{en} → {ex} ({cf}일 확인)', mode=mode, days=pos.mean() * 100, **s, IS=stats(h[:'2017'])['cagr'], OOS=stats(h['2018':])['cagr']))
        for e in list(EP) + list(UP): a, b = (EP | UP)[e]; ep.append(dict(rule=f'{en} → {ex} ({cf}일 확인)', mode=mode, ep=e, ret=((1 + h[a:b]).prod() - 1) * 100))
R = pd.DataFrame(rows); E = pd.DataFrame(ep).pivot_table(index=['rule', 'mode'], columns='ep', values='ret', sort=False)[list(EP) + list(UP)]
pd.set_option('display.width', 260); pd.set_option('display.max_colwidth', 44)
print(R.round(1).to_string(index=False)); print('\n■ 구간별 수익률 (%)'); print(E.round(1).to_string())
pd.to_pickle(dict(R=R, E=E.reset_index()), 'inv2.pkl')
