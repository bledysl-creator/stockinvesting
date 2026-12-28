"""KIS 종목별 투자자 수급(최근 30거래일) → sim10/kis_flow.pkl, 프로그램 매매(최근 약 30거래일) → sim10/kis_prog.pkl 누적 (date, code 기준 덮어쓰기).
끝나면 sim10/live_shadow_f18.py (F18 그림자 기록) 실행. 사용: python tools/kis_flow.py"""
import os, sys, time, subprocess, pandas as pd
sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, 'tools'))
from kis import KIS
SIM = os.path.join(ROOT, 'sim10'); OUT = os.path.join(SIM, 'kis_flow.pkl')
codes = sorted({c for pk in ('prices10.pkl', 'pricesKSX.pkl', 'pricesKQ.pkl') for c in pd.read_pickle(os.path.join(SIM, pk)) if c != 'KOSPI'})
k = KIS(); rows = []; prog = []; bad = 0; badp = 0; t = time.time(); today = time.strftime('%Y%m%d')
for i, c in enumerate(codes):
    try: rows += [dict(code=c, **x) for x in k.investor(c)]
    except Exception as e: bad += 1
    try:                                                   # 프로그램 매매 일별 (F18 그림자: 전날 프로그램 순매수 비율)
        j = k._get('/uapi/domestic-stock/v1/quotations/program-trade-by-stock-daily', 'FHPPG04650201', {'FID_COND_MRKT_DIV_CODE': 'J', 'FID_INPUT_ISCD': c, 'FID_INPUT_DATE_1': today})
        prog += [dict(code=c, date=x['stck_bsop_date'], qty=float(x['whol_smtn_ntby_qty'] or 'nan'), vol=float(x.get('acml_vol') or 'nan')) for x in (j.get('output') or []) if x.get('stck_bsop_date')]
    except Exception as e: badp += 1
    if i % 200 == 0: print(i, len(codes), round(time.time() - t), '초', flush=True)
df = pd.DataFrame(rows).dropna(subset=['frgn']); df['date'] = pd.to_datetime(df.d); df = df.drop(columns='d')
if os.path.exists(OUT): old = pd.read_pickle(OUT); df = pd.concat([old, df]).drop_duplicates(['date', 'code'], keep='last')
def _save(d, path):                                   # 임시 파일 → 교체 (쓰는 중 끊겨도 누적 자료 보존: KIS는 30일치만 줘서 깨지면 못 되살림)
    d.to_pickle(path + '.tmp'); os.replace(path + '.tmp', path)
_save(df.sort_values(['date', 'code']), OUT)
print('완료', len(df), '행', df.code.nunique(), '종목', df.date.min().date(), '~', df.date.max().date(), '실패', bad)
try:
    pg = pd.DataFrame(prog); pg['date'] = pd.to_datetime(pg.date); PO = os.path.join(SIM, 'kis_prog.pkl')
    if os.path.exists(PO): pg = pd.concat([pd.read_pickle(PO), pg]).drop_duplicates(['date', 'code'], keep='last')
    _save(pg.sort_values(['date', 'code']), PO); print('프로그램 완료', len(pg), '행', pg.code.nunique(), '종목', pg.date.min().date(), '~', pg.date.max().date(), '실패', badp, flush=True)
except Exception as e: print('프로그램 저장 실패', repr(e)[:200], flush=True)
r = subprocess.run([sys.executable, os.path.join(SIM, 'live_shadow_f18.py')], cwd=SIM, capture_output=True, text=True, encoding='utf-8', errors='replace')
print('F18 그림자', (r.stdout or '').strip()[-800:], (r.stderr or '')[-400:], flush=True)
