"""F16 A0: 종가 정합성 — DB 종가 vs KIS 일봉 종가 vs KIS 1분봉 15:30(종가 단일가 체결가). 2026-09-01 이후. 출력 f16/a0.csv, f16_a0.log"""
import os, sys, random; sys.stdout.reconfigure(encoding='utf-8'); os.environ['SIM_UNI'] = 'ALL'
import numpy as np, pandas as pd, engine10 as E, f16_kis as K
t0 = int(np.searchsorted(E.DATES, pd.Timestamp('2026-09-01'))); days = E.DATES[t0:]
liq = [E.CODES[j] for j in np.where(E.UNIV[-1])[0]]
random.seed(1621); pick = random.sample(liq, 30) + ['005930', '000660']
rows = []
for n, c in enumerate(pick, 1):
    j = E.CODES.index(c)
    kd = {x['d']: x['c'] for x in K.daily(c, '20260801', '20261221')}
    for t, d in enumerate(days, t0):
        ymd = d.strftime('%Y%m%d'); m = K.minute(c, ymd, '153100')
        b = [x for x in m if x['d'] == ymd and x['t'] == '153000']
        rows.append(dict(code=c, d=ymd, db=E.Cl[t, j], kis_day=kd.get(ymd), auc=b[0]['c'] if b else np.nan, auc_v=b[0]['v'] if b else np.nan,
                         last_bar=m[0]['t'] if m and m[0]['d'] == ymd else '', date_ok=bool(m) and m[0]['d'] == ymd))
    print(n, c, K.STATS, flush=True)
df = pd.DataFrame(rows); df.to_csv(os.path.join(K.D, 'a0.csv'), index=False, encoding='utf-8-sig')
ok = df[np.isfinite(df.db) & np.isfinite(df.auc)]
f = lambda a, b: (np.abs(ok[a] / ok[b] - 1) > 1e-9)
print(f'\n표본 {len(df)} 종목-일 · 비교 가능 {len(ok)} · 날짜 불일치(휴장/정지) {(~df.date_ok).sum()} · 15:30봉 없음 {df.auc.isna().sum()}')
print(f'DB 종가 ≠ 15:30 동시호가 체결가: {f("db","auc").sum()}건 · KIS 일봉 ≠ 15:30: {f("kis_day","auc").sum()}건 · DB ≠ KIS 일봉: {f("db","kis_day").sum()}건')
bad = ok[f('db', 'auc')]; print(bad.head(15).to_string(index=False) if len(bad) else '불일치 없음')
for nm, sub in (('9/14 이전', ok[ok.d < '20260914']), ('9/14 이후', ok[ok.d >= '20260914'])): print(nm, len(sub), '건 중 DB≠동시호가', int((np.abs(sub.db / sub.auc - 1) > 1e-9).sum()))

# (추가 2026-12-21) 거래량 정합성: DB 거래량 vs KIS 일봉 거래량 — 9/14 애프터마켓 전후, 그리고 16:10 실시간 갱신분(최근) vs 과거 백필분
import glob, json
vr = []
for f in glob.glob(os.path.join(K.D, 'day', '*.json')):
    c = os.path.basename(f).split('_')[0]
    if c not in E.CODES: continue
    j = E.CODES.index(c)
    for x in json.load(open(f, encoding='utf-8')):
        t = int(np.searchsorted(E.DATES, pd.Timestamp(x['d'])))
        if t < E.T and E.DATES[t] == pd.Timestamp(x['d']) and x.get('v'): vr.append(dict(code=c, d=x['d'], db_v=E.V[t, j], kis_v=float(x['v']), db_c=E.Cl[t, j], kis_c=float(x['c'])))
vr = pd.DataFrame(vr); vr['r'] = vr.db_v / vr.kis_v - 1; vr.to_csv(os.path.join(K.D, 'a0_vol.csv'), index=False, encoding='utf-8-sig')
print('\n== 거래량: DB / KIS 일봉 − 1 (중앙값 · 1% 넘게 다른 비율) ==')
for nm, sub in (('8/1~9/11', vr[vr.d < '20260914']), ('9/14~12/09', vr[(vr.d >= '20260914') & (vr.d < '20261210')]), ('12/10~ (실전 16:10 갱신)', vr[vr.d >= '20261210'])):
    print(f'{nm}: {len(sub)}건 · 중앙값 {sub.r.median():+.2%} · 1% 넘게 다름 {(sub.r.abs() > 0.01).mean():.0%} · 종가 다름 {(np.abs(sub.db_c / sub.kis_c - 1) > 1e-9).mean():.0%}')
