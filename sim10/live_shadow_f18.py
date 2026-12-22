"""F18 그림자 기록 (주문 없음, 2026-12-23 사용자 승인) — knowledge/25_F18_FLOW_CORE_BEAR.md
 (1) VCP·N52 매수 후보마다 '신호일(= 진입 전날) 프로그램 순매수 비율'의 유니버스 백분위 → 하위 1/5 표시
 (2) N52: 기준(코스피 > 200일선) 과 C3(10거래일 연속 200일선 위) 상태를 매일 기록, C3였다면 건너뛸 후보 표시
결과(진입 = 신호 다음 날 시가, 5일·20일 뒤 종가, 비용 전)는 데이터가 쌓이면 채운다.
tools/kis_flow.py 끝에서 자동 실행 (kis_prog.pkl 갱신 직후). 출력: live/shadow_f18.csv, live/shadow_f18_latest.md"""
import os, sys, json, glob, re
import numpy as np, pandas as pd
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__)); LIVE = os.path.join(HERE, 'live')
OUT = os.path.join(LIVE, 'shadow_f18.csv'); MD = os.path.join(LIVE, 'shadow_f18_latest.md'); START = '2026-12-18'   # V6 실전 시작
COLS = ['date', 'kind', 'model', 'code', 'name', 'rank', 'base_on', 'c3_on', 'consec', 'prog_ratio', 'prog_pct', 'low20', 'entry_date', 'r5', 'r20']
COST = 0.0033

px = {}
for pk in ('prices10.pkl', 'pricesKSX.pkl', 'pricesKQ.pkl'):
    for c, d in pd.read_pickle(os.path.join(HERE, pk)).items(): px.setdefault(c, d)
K = px['KOSPI'].Close; up = K > K.rolling(200).mean()
consec = up.astype(int).groupby((~up).cumsum()).cumsum()                      # 연속 200일선 위 일수
DAYS = K.index

pg = pd.read_pickle(os.path.join(HERE, 'kis_prog.pkl')) if os.path.exists(os.path.join(HERE, 'kis_prog.pkl')) else pd.DataFrame(columns=['code', 'date', 'qty', 'vol'])
pg = pg[(pg.vol > 0) & pg.qty.notna()].copy(); pg['ratio'] = pg.qty / pg.vol
pg['pct'] = pg.groupby('date').ratio.rank(pct=True); pg['n'] = pg.groupby('date').ratio.transform('size')
PG = pg.set_index(['date', 'code'])

df = pd.read_csv(OUT, dtype={'code': str, 'date': str, 'entry_date': str}, encoding='utf-8-sig') if os.path.exists(OUT) else pd.DataFrame(columns=COLS)
done = set(df.date)
new = []
for f in sorted(glob.glob(os.path.join(LIVE, 'signal_*.json'))):
    m = re.search(r'signal_(\d{4}-\d{2}-\d{2})\.json$', f)                      # 장 마감(EOD) 신호만 (_live = 15:10 제외)
    if not m or m.group(1) < START or m.group(1) in done: continue
    d = m.group(1); ts = pd.Timestamp(d)
    if ts not in DAYS: continue
    s = json.load(open(f, encoding='utf-8')); b, c3, n = bool(up[ts]), bool(consec[ts] >= 10), int(consec[ts])
    new.append(dict(date=d, kind='n52_state', model='n52', code='', name='', base_on=b, c3_on=c3, consec=n))
    for model, key in (('vcp', 'vcp_buy'), ('n52', 'n52_buy')):
        for i, x in enumerate(s.get(key) or []):
            new.append(dict(date=d, kind='cand', model=model, code=x['code'], name=x.get('name', ''), rank=i + 1, base_on=b, c3_on=c3, consec=n))
if new: df = pd.concat([df, pd.DataFrame(new)], ignore_index=True)
df = df.reindex(columns=COLS)

# 채우기: 프로그램 백분위 · 결과
for i, r in df[df.kind == 'cand'].iterrows():
    ts = pd.Timestamp(r.date)
    if pd.isna(r.prog_pct) and (ts, r.code) in PG.index:
        z = PG.loc[(ts, r.code)]
        if z.n >= 300: df.loc[i, ['prog_ratio', 'prog_pct', 'low20']] = [round(float(z.ratio), 5), round(float(z.pct), 3), bool(z.pct < 0.2)]
    if pd.isna(r.r20) and r.code in px:
        d = px[r.code]; k = d.index.searchsorted(ts, side='right')               # 다음 거래일 시가 진입
        if k < len(d) and d.Open.iloc[k] > 0:
            o = float(d.Open.iloc[k]); df.loc[i, 'entry_date'] = str(d.index[k].date())
            if k + 4 < len(d): df.loc[i, 'r5'] = round(float(d.Close.iloc[k + 4]) / o - 1, 4)
            if k + 19 < len(d): df.loc[i, 'r20'] = round(float(d.Close.iloc[k + 19]) / o - 1, 4)
df.to_csv(OUT, index=False, encoding='utf-8-sig')

# 요약
c = df[df.kind == 'cand'].copy()
for col in ('r5', 'r20', 'prog_pct'): c[col] = pd.to_numeric(c[col], errors='coerce')
c['low20'] = c.low20.astype(str).str.lower().eq('true'); c['c3_on'] = c.c3_on.astype(str).str.lower().eq('true')
def g(x, col): y = x[col].dropna(); return f'n{len(y)} {y.mean()*100:+.2f}%' if len(y) else 'n0'
st = df[df.kind == 'n52_state'].tail(1)
L = [f'# F18 그림자 (갱신 {pd.Timestamp.now():%Y-%m-%d %H:%M}) — 주문 없음, 결과는 비용 전 (왕복 약 {COST*100:.2f}%)', '',
     f'- 기록일 {df.date.nunique()}일 · 후보 {len(c)}건 (VCP {sum(c.model == "vcp")} · N52 {sum(c.model == "n52")}) · 프로그램 값 있음 {c.prog_pct.notna().sum()}',
     f'- 오늘 N52 상태: 기준 {"켜짐" if st.base_on.iloc[0] else "꺼짐"} · C3(10일 연속) {"켜짐" if st.c3_on.iloc[0] else "꺼짐"} · 연속 {st.consec.iloc[0]}일' if len(st) else '- N52 상태 없음', '',
     '## (1) 전날 프로그램 하위 1/5 vs 나머지 (5일 / 20일)']
for model in ('vcp', 'n52'):
    x = c[(c.model == model) & c.prog_pct.notna()]
    L.append(f'- {model}: 하위 1/5 {g(x[x.low20], "r5")} / {g(x[x.low20], "r20")} · 나머지 {g(x[~x.low20], "r5")} / {g(x[~x.low20], "r20")}')
x = c[c.model == 'n52']
L += ['', '## (2) N52 C3(10일 연속)였다면 건너뛸 후보 vs C3에서도 사는 후보 (5일 / 20일)',
      f'- 건너뛸 후보 {g(x[~x.c3_on], "r5")} / {g(x[~x.c3_on], "r20")} · C3에서도 사는 후보 {g(x[x.c3_on], "r5")} / {g(x[x.c3_on], "r20")}',
      f'- 기준 켜짐·C3 꺼짐 날 {int(((df.kind == "n52_state") & df.base_on.astype(str).str.lower().eq("true") & ~df.c3_on.astype(str).str.lower().eq("true")).sum())}일',
      '', '판정은 3~6개월 표본 뒤 (knowledge/25). 지금 수치는 참고만.']
open(MD, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
print(f'F18 그림자 ok · 새 기록 {len(new)}행 · 후보 {len(c)} · 프로그램 값 {c.prog_pct.notna().sum()} · ' + (f'N52 기준 {bool(st.base_on.iloc[0])} C3 {bool(st.c3_on.iloc[0])} 연속 {st.consec.iloc[0]}일' if len(st) else ''))
