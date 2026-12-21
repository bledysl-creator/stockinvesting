"""F16 A1: 코스피 후보 종목-일의 15:10 봉 재구성. 1분봉(13:31~15:30)으로 시작, 15:10 시점 고가·저가가 애매하면 앞 시간 1분봉 추가 조회.
출력 f16/a1_bars.csv: d, code, O, H_day, L_day, C_day, V_day, C1510, H1510, L1510, V1510, auc(15:30 체결가), auc_v, bars_after_v, n_extra"""
import os, sys; sys.stdout.reconfigure(encoding='utf-8'); os.environ['SIM_UNI'] = 'ALL'
import numpy as np, pandas as pd, engine10 as E, f16_kis as K
CAND, OUT = (sys.argv[1], sys.argv[2]) if len(sys.argv) > 2 else ('f16/a1_cand.csv', 'f16/a1_bars.csv')
cand = pd.read_csv(CAND, dtype={'code': str, 'd': str}); cand = cand[~cand.kq].reset_index(drop=True)
idx = {c: j for j, c in enumerate(E.CODES)}; out = []
for i, r in cand.iterrows():
    j, t = idx[r.code], int(r.t); O, H, L, C, V = E.O[t, j], E.H[t, j], E.L[t, j], E.Cl[t, j], E.V[t, j]
    bars = [b for b in K.minute(r.code, r.d, '153100') if b['d'] == r.d]
    if not bars: out.append(dict(d=r.d, code=r.code, err='1분봉 없음')); continue
    b1510 = [b for b in bars if b['t'] <= '151000']; aft = [b for b in bars if b['t'] > '151000']
    if not b1510: out.append(dict(d=r.d, code=r.code, err='15:10 전 봉 없음')); continue
    c1510 = b1510[0]['c'] if b1510[0]['t'] == '151000' else b1510[0]['c']      # 15:10봉 없으면 직전 체결
    auc = next((b for b in bars if b['t'] == '153000'), None)
    hi, lo = max(b['h'] for b in b1510), min(b['l'] for b in b1510); n_extra = 0; earliest = bars[-1]['t']
    ah = max((b['h'] for b in aft), default=-1); al = min((b['l'] for b in aft), default=1e18)
    # 규칙: 15:11 이후에 일 고가(저가)가 처음 나온 게 아니면 → 15:10까지 고가 = 일 고가. 애매하면 앞 시간 1분봉으로 하루 전체를 덮어 직접 계산.
    amb = lambda: (ah >= H and hi < H) or (al <= L and lo > L)
    for hh in ('133100', '113100', '093100'):
        if not amb() or earliest <= '090000': break
        more = [b for b in K.minute(r.code, r.d, hh) if b['d'] == r.d and b['t'] <= '151000']; n_extra += 1
        if more: hi = max(hi, max(b['h'] for b in more)); lo = min(lo, min(b['l'] for b in more)); earliest = min(earliest, min(b['t'] for b in more))
    full = earliest <= '090100'
    H1510 = hi if (full or (ah >= H and hi < H)) else H
    L1510 = lo if (full or (al <= L and lo > L)) else L
    H1510, L1510 = max(H1510, O, c1510), min(L1510, O, c1510)
    unresolved = amb() and not full
    va = sum(b['v'] for b in aft)
    out.append(dict(d=r.d, code=r.code, O=O, H_day=H, L_day=L, C_day=C, V_day=V, C1510=c1510, H1510=H1510, L1510=L1510, V1510=V - va,
                    auc=auc['c'] if auc else np.nan, auc_v=auc['v'] if auc else np.nan, bars_after_v=va, n_extra=n_extra, unresolved=unresolved, err=''))
    if i % 200 == 0: print(i, '/', len(cand), K.STATS, flush=True); pd.DataFrame(out).to_csv(OUT, index=False, encoding='utf-8-sig')
pd.DataFrame(out).to_csv(OUT, index=False, encoding='utf-8-sig'); print('완료', len(out), K.STATS)
