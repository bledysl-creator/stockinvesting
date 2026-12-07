"""DART 일괄 재무 파일(fin/*.zip) → 보고서 단위 표 fin_reports.pkl
보고서마다: 종목, 결산기준일, 보고서(1Q/2Q/3Q/4Q), 연결 여부, 핵심 항목의 당기·전년 동기 값.
공시 시점(미래 정보 방지): 분기 = 결산일 + 50일, 사업보고서 = 결산일 + 95일 (법정 기한 45·90일 + 여유)."""
import zipfile, glob, os, re, io, csv
import pandas as pd, numpy as np
os.chdir(os.path.dirname(os.path.abspath(__file__)))

ITEMS = {  # 정규화된 항목코드 → 이름
    'PL': {'Revenue': 'rev', 'OperatingIncomeLoss': 'op', 'ProfitLoss': 'ni', 'ProfitLossAttributableToOwnersOfParent': 'nip',
           'BasicEarningsLossPerShare': 'eps'},
    'BS': {'Assets': 'assets', 'Liabilities': 'liab', 'Equity': 'eq', 'EquityAttributableToOwnersOfParent': 'eqp',
           'CurrentAssets': 'ca', 'CurrentLiabilities': 'cl'},
    'CF': {'CashFlowsFromUsedInOperatingActivities': 'cfo'}}
REV_ALT = ('영업수익', '매출액', '수익(매출액)', '매출')

def norm(code):
    return re.sub(r'^(ifrs-full_|ifrs_|dart_)', '', code)

def num(s):
    s = s.strip().replace(',', '')
    if s in ('', '-'): return np.nan
    try: return float(s)
    except ValueError: return np.nan

def cols(h, kind, q):
    h = [x.strip() for x in h]
    def find(f):
        for i, x in enumerate(h):
            if f(x): return i
        return None
    if kind == 'PL':
        if q == '4Q':
            return find(lambda x: x == '당기'), find(lambda x: x == '전기')
        return find(lambda x: x.startswith('당기') and '누적' in x), find(lambda x: x.startswith('전기') and '누적' in x)
    if kind == 'CF':
        if q == '4Q':
            return find(lambda x: x == '당기'), find(lambda x: x == '전기')
        return find(lambda x: x.startswith('당기')), find(lambda x: x.startswith('전기') and x not in ('전기', '전전기'))
    # BS: 당기말, 전기말(직전 사업연도 말)
    return find(lambda x: x.startswith('당기')), find(lambda x: x == '전기말')

recs = {}
files = sorted(glob.glob('fin/*.zip'))
for f in files:
    m = re.search(r'(\d{4})_(\dQ)_(BS|PL|CF)_', os.path.basename(f))
    if not m: continue
    yr, q, kind = m.groups()
    z = zipfile.ZipFile(f)
    for n in z.namelist():
        txt = z.read(n).decode('cp949', 'replace')
        rd = csv.reader(io.StringIO(txt), delimiter='\t')
        h = next(rd); ci, pi = cols(h, kind, q)
        if ci is None: continue
        for r in rd:
            if len(r) <= max(ci, pi or 0): continue
            code = r[1].strip().strip('[]')
            if not re.fullmatch(r'\d{6}', code): continue
            it = norm(r[10].strip()); key = ITEMS[kind].get(it)
            if key is None and kind == 'PL' and r[11].strip() in REV_ALT and 'Revenue' not in it: key = 'rev_alt'
            if key is None: continue
            cons = '연결' in r[0]
            k = (code, r[7].strip(), q, cons)
            d = recs.setdefault(k, {'name': r[2].strip(), 'mkt': r[3].strip(), 'fsm': r[6].strip(), 'ind': r[5].strip()})
            if key + '_c' not in d:
                d[key + '_c'] = num(r[ci]); d[key + '_p'] = num(r[pi]) if pi is not None else np.nan
    print(f, len(recs), flush=True)

df = pd.DataFrame([{'code': k[0], 'pend': k[1], 'q': k[2], 'cons': k[3], **v} for k, v in recs.items()])
df['pend'] = pd.to_datetime(df['pend'], errors='coerce')
df = df.dropna(subset=['pend'])
df['rev_c'] = df['rev_c'].fillna(df.get('rev_alt_c')); df['rev_p'] = df['rev_p'].fillna(df.get('rev_alt_p'))
# 연결이 있으면 연결, 없으면 별도
df = df.sort_values('cons', ascending=False).drop_duplicates(['code', 'pend', 'q'])
df['avail'] = df['pend'] + pd.to_timedelta(np.where(df['q'] == '4Q', 95, 50), 'D')
df = df.sort_values(['code', 'pend']).reset_index(drop=True)
df.to_pickle('fin_reports.pkl')
print('reports', len(df), 'codes', df.code.nunique(), df.pend.min(), df.pend.max())
print(df.notna().mean().round(2).to_string())
