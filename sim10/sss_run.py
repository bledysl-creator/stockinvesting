"""V5sss (F7 사전 등록) — 지수 ETF 단기 스윙 D~D+5. 변형 228개 + 가족 1위 강건성 + 무작위 진입 200회.
출력: sss_res.pkl (res: 변형별 결과, top: 가족 1위 판정, curves: 1위 자산곡선)"""
import sys, itertools, numpy as np, pandas as pd, warnings
warnings.filterwarnings('ignore'); np.seterr(all='ignore'); sys.stdout.reconfigure(encoding='utf-8')
COST = 0.0009                                       # 왕복: 수수료 0.015%×2 + 슬리피지 0.03%×2 (ETF 거래세 없음)
ETF = {'069500': 'KODEX 200', '229200': 'KODEX 코스닥150'}
D = pd.read_pickle('etf_daily.pkl'); H = pd.read_pickle('etf_h60.pkl')
CH = pd.read_pickle('cache_hourly.pkl')
PER = {'D': (('2017-01-01', '2021-12-31'), ('2022-01-01', '2026-12-31')), 'H': (('2024-01-01', '2024-12-31'), ('2025-01-01', '2026-12-31'))}

def ma(x, n): return x.rolling(n, min_periods=n).mean()
def rsi(c, n=2):
    d = c.diff(); up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn)

# ---------- 시간봉 특징 (15:00 판단) ----------
def hourly_feats(code):
    h = H[code].copy(); h['d'] = h.index.normalize(); h['hr'] = h.index.hour
    g = h[h.hr <= 14].groupby('d')
    f = pd.DataFrame({'o': g.Open.first(), 'c15': g.Close.last(), 'n': g.size(), 'v': g.Volume.sum()})
    first = h[h.hr == 9].set_index('d'); f['r1'] = first.Close / first.Open - 1
    f = f[f.n >= 6]
    f['ret15'] = f.c15 / f.o - 1; f['vr'] = f.v / f.v.rolling(20, min_periods=20).mean().shift(1)
    # 시장 폭: 같은 시장 종목 중 그 시각 가격 > 전일 종가 비율 (cache_hourly B: 09~14시 봉 종가)
    kq = code == '229200'; msk = CH['UNIV'] & (CH['ISKQ'][None, :] == kq)
    up = (CH['B']['C'] > CH['pC'][:, :, None]) & np.isfinite(CH['B']['C'])
    valid = np.isfinite(CH['B']['C']) & msk[:, :, None]
    br = (up & valid).sum(1) / np.maximum(valid.sum(1), 1)
    B = pd.DataFrame({'b09': br[:, 0], 'b14': br[:, 5]}, index=CH['DAYS'])
    return f.join(B, how='inner')

# ---------- 시뮬레이터 ----------
def sim(code, sig, hold, early=None, rsi_exit=False, delay=False, cost=COST, start=None, end=None):
    """sig: 날짜 인덱스 bool Series (D일 15:00/종가 판단). hold: 0.5(다음 날 시가) 또는 1~5(D+h 종가).
    반환: 일별 수익 Series, 거래 DataFrame"""
    d = D[code]; d = d[(d.index >= (start or d.index[0])) & (d.index <= (end or d.index[-1]))]
    O, C = d.Open.to_numpy(), d.Close.to_numpy(); idx = d.index; n = len(d)
    s = sig.reindex(idx).fillna(False).to_numpy(bool)
    ma5 = ma(d.Close, 5).to_numpy()
    r = np.zeros(n); trades = []; t = 0; free = 0
    while t < n:
        if not s[t] or t < free: t += 1; continue
        e0 = t + 1 if delay else t                       # 진입 지연: 다음 날 시가
        if e0 >= n: break
        ep = O[e0] if delay else C[e0]
        if hold == 0.5:
            x = e0 + 1
            if x >= n: break
            xp = O[x]; r[x] += (xp / ep - 1) - cost; trades.append((idx[t], idx[x], xp / ep - 1 - cost)); free = x; t += 1; continue
        last = min(e0 + int(hold), n - 1); x = last
        for k in range(e0 + 1, last + 1):
            if early and C[k] < ma5[k]: x = k; break
            if rsi_exit and C[k] > ma5[k]: x = k; break
        prev = ep
        for k in range(e0 + 1, x + 1):
            r[k] += C[k] / prev - 1; prev = C[k]
        if delay: r[e0] += C[e0] / ep - 1                 # 지연 진입일: 시가 → 종가
        r[x] -= cost; trades.append((idx[t], idx[x], C[x] / ep - 1 - cost)); free = x; t += 1
    return pd.Series(r, idx), pd.DataFrame(trades, columns=['sig', 'exit', 'ret'])

def stats(r, tr, a, b):
    x = r[(r.index >= a) & (r.index <= b)]; t = tr[(tr.sig >= a) & (tr.sig <= b)] if len(tr) else tr
    if len(x) < 20: return dict(cagr=np.nan, sr=np.nan, mdd=np.nan, n=0, avg=np.nan, expo=np.nan)
    eq = (1 + x).cumprod(); yrs = (x.index[-1] - x.index[0]).days / 365.25
    return dict(cagr=(eq.iloc[-1] ** (1 / yrs) - 1) * 100, sr=x.mean() / x.std() * np.sqrt(252) if x.std() > 0 else 0,
                mdd=(eq / eq.cummax() - 1).min() * 100, n=len(t), avg=t.ret.mean() * 100 if len(t) else np.nan, expo=(x != 0).mean() * 100)

# ---------- 규칙 가족 ----------
def variants():
    V = []
    for code in ETF:
        d = D[code]; c = d.Close
        for fn, f in (('없음', pd.Series(True, c.index)), ('20일선', c > ma(c, 20)), ('20·60일선', (c > ma(c, 20)) & (c > ma(c, 60)))):
            V.append(dict(fam='D1', code=code, name=f'하룻밤 · 필터 {fn}', sig=f, hold=0.5))
        for m, N, x, h in itertools.product((100, 200), (2, 3), (0.01, 0.02, 0.03), (1, 2, 3, 5)):
            V.append(dict(fam='D2', code=code, name=f'눌림 · MA{m} · {N}일 ≤ −{x:.0%} · 보유 {h}일', sig=(c > ma(c, m)) & (c / c.shift(N) - 1 <= -x), hold=h))
        for N, h, e in itertools.product((10, 20, 60), (1, 2, 3, 5), (False, True)):
            V.append(dict(fam='D3', code=code, name=f'돌파 · {N}일 고가 · 보유 {h}일' + (' · 5일선 이탈 청산' if e else ''), sig=(c > c.shift(1).rolling(N).max()) & (c > ma(c, 20)), hold=h, early=e))
        for th in (5, 10, 20):
            V.append(dict(fam='D4', code=code, name=f'RSI(2) < {th} · 200일선 위 · 5일선 위 청산', sig=(rsi(c) < th) & (c > ma(c, 200)), hold=5, rsi_exit=True))
        F = hourly_feats(code)
        for a, b, h in itertools.product((0.005, 0.01, 0.015), (0.55, 0.65), (0.5, 1, 3)):
            V.append(dict(fam='H1', code=code, name=f'장중 +{a:.1%} · 시장 폭 > {b:.0%} · 보유 {h}', sig=(F.ret15 > a) & (F.b14 > b), hold=h))
        for cc, h in itertools.product((0.005, 0.01), (0.5, 1, 3)):
            V.append(dict(fam='H2', code=code, name=f'첫 시간 < −{cc:.1%} → 15시 시가 회복 · 보유 {h}', sig=(F.r1 < -cc) & (F.c15 > F.o), hold=h))
        for dd, h in itertools.product((0.20, 0.30), (0.5, 1, 3)):
            V.append(dict(fam='H3', code=code, name=f'시장 폭 09→14시 +{dd:.0%}p · 보유 {h}', sig=(F.b14 - F.b09) >= dd, hold=h))
        for v, h in itertools.product((1.5, 2.0), (0.5, 1, 3)):
            V.append(dict(fam='H4', code=code, name=f'거래량 > 20일 평균 × {v} · 장중 상승 · 보유 {h}', sig=(F.vr > v) & (F.ret15 > 0), hold=h))
    return V

def run_v(v, **kw):
    per = PER[v['fam'][0]]; st = per[0][0] if v['fam'][0] == 'H' else '2016-06-01'
    r, tr = sim(v['code'], v['sig'], v['hold'], early=v.get('early'), rsi_exit=v.get('rsi_exit', False), start=st, **kw)
    a, b = stats(r, tr, *per[0]), stats(r, tr, *per[1]); full = stats(r, tr, per[0][0], per[1][1])
    return r, tr, a, b, full

def main():
    V = variants(); rows = []; R = {}
    for i, v in enumerate(V):
        r, tr, a, b, full = run_v(v)
        rows.append(dict(i=i, fam=v['fam'], etf=ETF[v['code']], code=v['code'], name=v['name'],
                         **{f'IS_{k}': a[k] for k in a}, **{f'OOS_{k}': b[k] for k in b}, **{f'ALL_{k}': full[k] for k in ('cagr', 'sr', 'mdd', 'n')}))
    res = pd.DataFrame(rows); print('변형', len(res))
    top, curves = [], {}
    for fam, g in res.groupby('fam'):
        g2 = g[g.IS_n >= 20]
        if g2.empty: top.append(dict(fam=fam, name='(선택 구간 거래 20건 이상 변형 없음)', passed=False)); continue
        w = g2.sort_values('IS_sr', ascending=False).iloc[0]; v = V[int(w.i)]; per = PER[fam[0]]
        r, tr, a, b, full = run_v(v)
        _, _, _, b2, _ = run_v(v, cost=COST * 2)
        _, _, _, bd, _ = run_v(v, delay=True)
        nb = (g.OOS_cagr > 0).mean()
        # 무작위 진입 200회: 같은 거래 수 · 같은 보유 규칙
        days = r.index[(r.index >= per[0][0]) & (r.index <= per[1][1])]; ntr = len(tr[(tr.sig >= per[0][0]) & (tr.sig <= per[1][1])])
        rng = np.random.default_rng(7); rc = []
        for k in range(200):
            pick = pd.Series(False, days); pick.iloc[rng.choice(len(days), size=min(ntr, len(days)), replace=False)] = True
            rr, tt, _, _, ff = run_v(dict(v, sig=pick)); rc.append(ff['cagr'])
        pctl = (np.array(rc) < full['cagr']).mean() * 100
        yr = {}
        if fam[0] == 'H':
            for y in (2025, 2026): yr[y] = stats(r, tr, f'{y}-01-01', f'{y}-12-31')['cagr']
        chk = {'OOS 연수익 > 0': b['cagr'] > 0, 'OOS 샤프 ≥ 0.5': b['sr'] >= 0.5, 'OOS 거래당 > 0': b['avg'] > 0, 'OOS 낙폭 ≥ −15%': b['mdd'] >= -15,
               '비용 2배 OOS > 0': b2['cagr'] > 0, '진입 지연 OOS > 0': bd['cagr'] > 0, '이웃 ≥ 60% 플러스': nb >= 0.6, '무작위 95% 이김': pctl >= 95}
        if fam[0] == 'H': chk['2025·2026 각각 플러스'] = all(yr[y] > 0 for y in yr)
        top.append(dict(fam=fam, etf=w.etf, name=w['name'], IS_cagr=a['cagr'], IS_sr=a['sr'], OOS_cagr=b['cagr'], OOS_sr=b['sr'], OOS_mdd=b['mdd'], OOS_n=b['n'], OOS_avg=b['avg'],
                        OOS_expo=b['expo'], cost2=b2['cagr'], delay=bd['cagr'], nb=nb * 100, rand_pctl=pctl, rand_med=float(np.median(rc)), yr=yr, chk=chk, passed=all(chk.values())))
        curves[fam] = (1 + r[(r.index >= per[0][0])]).cumprod()
        print(f"{fam} {w.etf} {w['name']} | 앞 {a['cagr']:.1f}% 샤프 {a['sr']:.2f} | 뒤 {b['cagr']:.1f}% 샤프 {b['sr']:.2f} 낙폭 {b['mdd']:.1f}% 거래 {b['n']} 건당 {b['avg']:.2f}% | 비용2배 {b2['cagr']:.1f} 지연 {bd['cagr']:.1f} 이웃 {nb:.0%} 무작위 {pctl:.0f}% {yr} → {'통과' if all(chk.values()) else '탈락: ' + ', '.join(k for k, ok in chk.items() if not ok)}")
    # 보유만 (기준): 같은 기간 ETF 계속 보유
    bh = {}
    for code in ETF:
        for p in 'DH':
            c = D[code].Close; x = c.pct_change().fillna(0); x = x[x.index >= PER[p][0][0]]
            bh[(code, p)] = (stats(x, pd.DataFrame(columns=['sig', 'ret']), *PER[p][0]), stats(x, pd.DataFrame(columns=['sig', 'ret']), *PER[p][1]))
    pd.to_pickle(dict(res=res, top=pd.DataFrame(top), curves=curves, bh=bh), 'sss_res.pkl')
    for (code, p), (a, b) in bh.items(): print('보유만', ETF[code], p, f"앞 {a['cagr']:.1f}% 샤프 {a['sr']:.2f} / 뒤 {b['cagr']:.1f}% 샤프 {b['sr']:.2f} 낙폭 {b['mdd']:.1f}%")

if __name__ == '__main__': main()
