"""뉴스 필터 확인: VCP-WF2 + 사고 공시 60일 제외 — 플라시보 8회 + 최종 혼합"""
import time
from news_en_lib import *
exec(open('news_rounds.py', encoding='utf-8').read().split('# ---------- 0.')[0].split('from news_en_lib import *')[1].replace("OUT = 'news_rounds.pkl'", "OUT = 'news_confirm.pkl'"))
grp = ['횡령·배임', '감자', '불성실공시', '조회공시 요구', '소송', '최대주주 변경']; G = EV[EV.etype.isin(grp)]
sp0, K, f = STRAT['VCP-WF2']
for nm, m in (('실제 60일', ~recent(G, 60)), ('실제 120일', ~recent(G, 120))):
    sp = dict(sp0); sp['order'] = sp['order'] & m; rec('C', 'VCP-WF2', nm, go(sp, K, f, record=True), sp)
for sd in range(8):
    rng = np.random.default_rng(4000 + sd); fk = G.copy(); fk['te'] = rng.integers(61, T - 2, len(G))
    sp = dict(sp0); sp['order'] = sp['order'] & ~recent(fk, 60); rec('C', 'VCP-WF2', f'플라시보 {sd}', go(sp, K, f, record=True), sp)
# 최종 혼합
CV = {}
for nm, (s, m) in {'v5': (STRAT['v5'], None), 'VCP-WF2': (STRAT['VCP-WF2'], None), 'VCP-WF2N': (STRAT['VCP-WF2'], ~recent(G, 60))}.items():
    sp = dict(s[0]); 
    if m is not None: sp['order'] = sp['order'] & m
    CV[nm] = go(sp, s[1], s[2], record=True)['curve']
exec(open('fin_relearn.py', encoding='utf-8').read().split('# 혼합 (월간 재조정)')[1].split('MIX = ')[0].replace('CURV', 'CV'))
for k, ws in {'v5 70 + VCP-WF2 30': {'v5': .7, 'VCP-WF2': .3}, 'v5 70 + VCP-WF2N 30': {'v5': .7, 'VCP-WF2N': .3}}.items():
    m, c = mix(ws); RES.append(dict(part='MIX', strat='혼합', filt=k, **m))
D = pd.DataFrame(RES); pd.to_pickle(D, OUT)
print(D[['part', 'filt', 'cagr', 'IS', 'OOS', 'mdd', 'n', 'q', 'top10', 'ratio']].to_string(index=False))
