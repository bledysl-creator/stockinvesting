"""V5sss (F7 개정 사전 등록) — 개별 종목 D~D+5 단기 스윙, 지수 흐름 게이트. 변형 192개 + 가족 1위 강건성 + 원숭이 100회.
출력: sss2_res.pkl"""
import os, sys, itertools
os.environ.setdefault('SIM_UNI', 'ALL')
import numpy as np, pandas as pd
sys.stdout.reconfigure(encoding='utf-8')
from book2lib import *
from book2lib import go
import engine10
K5 = 5
DI = pd.DatetimeIndex(DATES); T, N = len(DATES), len(CODES); CI = {c: j for j, c in enumerate(CODES)}

# ---------- 시간봉 특징 (15:00 판단, T×N) ----------
H60 = pd.read_pickle('pricesH60.pkl')
R15, R12, VDAY, VAFT = (np.full((T, N), np.nan) for _ in range(4))
for c, h in H60.items():
    j = CI.get(c)
    if j is None or h.empty: continue
    h = h[h.index.hour <= 14].copy(); h['d'] = h.index.normalize(); g = h.groupby('d')
    f = pd.DataFrame({'o': g.Open.first(), 'c15': g.Close.last(), 'n': g.size(), 'v': g.Volume.sum()})
    f['c12'] = h[h.index.hour == 11].set_index('d').Close; f['va'] = h[h.index.hour >= 12].groupby('d').Volume.sum()
    f = f[f.n >= 6]; ti = DI.get_indexer(f.index); ok = ti >= 0; ti = ti[ok]; f = f[ok]
    R15[ti, j] = f.c15 / f.o - 1; R12[ti, j] = f.c15 / f.c12 - 1; VDAY[ti, j] = f.v; VAFT[ti, j] = f.va / f.v
VMA20p = P(VMA20)                                      # 전일까지 20일 평균 일거래량
VXH = VDAY / VMA20p                                    # 09~15시 거래량 / 20일 평균 일거래량
HAS = np.isfinite(R15)
# 지수 장중 대리: ETF 60분봉 (09 시가 → 14시 봉 종가) + 시장 폭 (cache_hourly)
EH = pd.read_pickle('etf_h60.pkl')
def etf_r15(code):
    h = EH[code]; h = h[h.index.hour <= 14]; h = h.assign(d=h.index.normalize()); g = h.groupby('d')
    s = g.Close.last() / g.Open.first() - 1; return s.reindex(DI).to_numpy()
IKS, IKQ = etf_r15('069500'), etf_r15('229200')
CH = pd.read_pickle('cache_hourly.pkl')
def breadth(kq):
    msk = CH['UNIV'] & (CH['ISKQ'][None, :] == kq); Cb = CH['B']['C'][:, :, 5]
    up = (Cb > CH['pC']) & np.isfinite(Cb) & msk; val = np.isfinite(Cb) & msk
    return pd.Series(up.sum(1) / np.maximum(val.sum(1), 1), CH['DAYS']).reindex(DI).to_numpy()
BKS, BKQ = breadth(False), breadth(True)
G = {'G1': own(kc > KMA[20], kq > KQMA[20]), 'G2': F_V5,
     'G3': own((IKS > 0) & (BKS > 0.5), (IKQ > 0) & (BKQ > 0.5))}
G['G4'] = G['G1'] & G['G3']
IDOWN = own(IKS < 0, IKQ < 0)

# ---------- 가족 ----------
def hold_kw(h): return dict(hold='next_open') if h == 0.5 else dict(hold='nd', maxd=int(h))
def variants():
    V = []
    for h, stp, g in itertools.product((1, 2, 3, 5), (None, 0.05), ('G1', 'G2')):
        V.append(dict(fam='S1', p='D', name=f'강한 돌파 · 보유 {h}일 · 손절 {"없음" if stp is None else "−5%"} · {g}', g=g,
                      sp=dict(order=SIGB, score=SC, kind='close', stop=None if stp is None else Cl * (1 - stp), **hold_kw(h))))
    R3 = Cl / shift(Cl, 3) - 1; UPT = (Cl > MA[60]) & (MA[20] > MA[60])
    for x, h, g in itertools.product((0.05, 0.08, 0.12), (1, 2, 3, 5), ('G1', 'G2')):
        V.append(dict(fam='S2', p='D', name=f'눌림 · 3일 ≤ −{x:.0%} · 보유 {h}일 · {g}', g=g, sp=dict(order=UPT & (R3 <= -x), score=-R3, kind='close', **hold_kw(h))))
    for a, v, h, g in itertools.product((0.03, 0.05, 0.08), (1.0, 2.0), (0.5, 1, 3, 5), ('G1', 'G2', 'G3', 'G4')):
        V.append(dict(fam='S3', p='H', name=f'장중 상대강도 · 15시 +{a:.0%} · 거래량 ×{v:g} · 보유 {h} · {g}', g=g,
                      sp=dict(order=HAS & (R15 >= a) & (VXH >= v), score=np.nan_to_num(VXH, nan=-1), kind='close', **hold_kw(h))))
    for x, y, h, g in itertools.product((0.01, 0.02, 0.03), (0.40, 0.50), (0.5, 1, 3, 5), ('G1', 'G4')):
        V.append(dict(fam='S4', p='H', name=f'오후 매집 · 12→15시 +{x:.0%} · 오후 거래량 ≥ {y:.0%} · 보유 {h} · {g}', g=g,
                      sp=dict(order=HAS & (R12 >= x) & (VAFT >= y), score=np.nan_to_num(R12, nan=-1), kind='close', **hold_kw(h))))
    for a, h in itertools.product((0.02, 0.04), (0.5, 1, 3, 5)):
        V.append(dict(fam='S5', p='H', name=f'약한 지수 속 강한 종목 · +{a:.0%} · 거래량 ×1.5 · 보유 {h} · G1', g='G1',
                      sp=dict(order=HAS & IDOWN & (R15 >= a) & (VXH >= 1.5), score=np.nan_to_num(R15, nan=-1), kind='close', **hold_kw(h))))
    return V

PER = {'D': (('2017-01-01', '2021-12-31'), ('2022-01-01', '2026-12-31'), '2016-12-01'),
       'H': (('2024-01-01', '2024-12-31'), ('2025-01-01', '2026-12-31'), '2024-01-01')}
def st(c, tr, a, b):
    x = c[(c.index >= a) & (c.index <= b)]
    if len(x) < 20: return dict(cagr=np.nan, sr=np.nan, mdd=np.nan, n=0, avg=np.nan)
    r = x.pct_change().dropna(); yrs = (x.index[-1] - x.index[0]).days / 365.25
    d0 = DI[tr.t0.astype(int)] if len(tr) else DI[:0]; t = tr[(d0 >= a) & (d0 <= b)] if len(tr) else tr
    return dict(cagr=((x.iloc[-1] / x.iloc[0]) ** (1 / yrs) - 1) * 100, sr=r.mean() / r.std() * np.sqrt(252) if r.std() > 0 else 0,
                mdd=(x / x.cummax() - 1).min() * 100, n=len(t), avg=t.ret.mean() * 100 if len(t) else np.nan)
def run_v(v, delay=False, slip2=False, order=None, score=None):
    sp = dict(v['sp']); per = PER[v['p']]
    if order is not None: sp['order'] = order
    if score is not None: sp['score'] = score
    filt = G[v['g']]
    if delay:                                           # 다음 날 시가 매수 (신호·게이트는 전날 것)
        sp['order'] = P(np.nan_to_num(sp['order'], nan=0).astype(float)).astype(bool); sp['score'] = P(sp['score']); sp['kind'] = 'open'
        filt = P(filt.astype(float)).astype(bool)
        if sp.get('stop') is not None: sp['stop'] = P(sp['stop'])
    if slip2: engine10.SLIPJ = BASE_SLIP * 2
    try: r = go(sp, K5, filt, record=True, lot=True, start=per[2])
    finally: engine10.SLIPJ = BASE_SLIP
    c = r['curve']; tr = r['trades']
    return r, st(c, tr, *per[0]), st(c, tr, *per[1]), st(c, tr, per[0][0], per[1][1])

def main():
    V = variants(); rows = []
    for i, v in enumerate(V):
        r, a, b, f = run_v(v)
        rows.append(dict(i=i, fam=v['fam'], name=v['name'], **{f'IS_{k}': a[k] for k in a}, **{f'OOS_{k}': b[k] for k in b}, **{f'ALL_{k}': f[k] for k in ('cagr', 'sr', 'mdd', 'n')}))
        if i % 20 == 0: print('진행', i, len(V), flush=True)
    res = pd.DataFrame(rows); pd.to_pickle(dict(res=res), 'sss2_res.pkl'); top, curves = [], {}
    rng = np.random.default_rng(11)
    for fam, g in res.groupby('fam'):
        g2 = g[g.IS_n >= 30]
        if g2.empty: top.append(dict(fam=fam, name='(선택 구간 거래 30건 이상 변형 없음)', passed=False)); print(fam, '선택 가능 변형 없음'); continue
        w = g2.sort_values('IS_sr', ascending=False).iloc[0]; v = V[int(w.i)]; per = PER[v['p']]
        r, a, b, f = run_v(v); _, _, b2, _ = run_v(v, slip2=True); _, _, bd, _ = run_v(v, delay=True)
        nb = (g.OOS_cagr > 0).mean()
        # 원숭이: 같은 날 같은 수만큼 유니버스(게이트 통과)에서 무작위 종목
        o = np.nan_to_num(v['sp']['order'], nan=0).astype(bool) & UNIV & G[v['g']]; cnt = o.sum(1)
        elig = UNIV & G[v['g']] & (HAS if v['p'] == 'H' else True); mk = []
        for k in range(100):
            m = np.zeros((T, N), bool)
            for t in np.where(cnt > 0)[0]:
                js = np.where(elig[t])[0]
                if len(js): m[t, rng.choice(js, size=min(cnt[t], len(js)), replace=False)] = True
            _, _, _, fm = run_v(v, order=m, score=rng.random((T, N))); mk.append(fm['cagr'])
        pctl = (np.array(mk) < f['cagr']).mean() * 100
        yr = {y: st(r['curve'], r['trades'], f'{y}-01-01', f'{y}-12-31')['cagr'] for y in (2025, 2026)} if v['p'] == 'H' else {}
        chk = {'뒤 연수익 > 0': b['cagr'] > 0, '뒤 샤프 ≥ 0.5': b['sr'] >= 0.5, '뒤 거래당 > 0': b['avg'] > 0, '뒤 낙폭 ≥ −20%': b['mdd'] >= -20,
               '슬리피지 2배 뒤 > 0': b2['cagr'] > 0, '진입 지연 뒤 > 0': bd['cagr'] > 0, '이웃 ≥ 60% 플러스': nb >= 0.6, '원숭이 95% 이김': pctl >= 95}
        if yr: chk['2025·2026 각각 플러스'] = all(yr[y] > 0 for y in yr)
        top.append(dict(fam=fam, name=w['name'], IS_cagr=a['cagr'], IS_sr=a['sr'], IS_n=a['n'], OOS_cagr=b['cagr'], OOS_sr=b['sr'], OOS_mdd=b['mdd'], OOS_n=b['n'], OOS_avg=b['avg'],
                        slip2=b2['cagr'], delay=bd['cagr'], nb=nb * 100, monkey_pctl=pctl, monkey_med=float(np.median(mk)), ALL_cagr=f['cagr'], yr=yr, chk=chk, passed=all(chk.values())))
        curves[fam] = r['curve']
        print(f"{fam} {w['name']} | 앞 {a['cagr']:.1f}% 샤프 {a['sr']:.2f} ({a['n']}건) | 뒤 {b['cagr']:.1f}% 샤프 {b['sr']:.2f} 낙폭 {b['mdd']:.1f}% {b['n']}건 건당 {b['avg']:.2f}% | "
              f"슬리피지2배 {b2['cagr']:.1f} 지연 {bd['cagr']:.1f} 이웃 {nb:.0%} 원숭이 {pctl:.0f}% {yr} → {'통과' if all(chk.values()) else '탈락: ' + ', '.join(k for k, ok in chk.items() if not ok)}", flush=True)
    pd.to_pickle(dict(res=res, top=pd.DataFrame(top), curves=curves), 'sss2_res.pkl')

if __name__ == '__main__': main()
