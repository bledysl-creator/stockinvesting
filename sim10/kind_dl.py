"""KIND(한국거래소 공시) 종목별 공시 목록 2016~2026 → kind_disc.pkl  (이어받기 가능)"""
import requests, re, os, sys, time, html
import pandas as pd
os.chdir(os.path.dirname(os.path.abspath(__file__)))
U = pd.read_csv('news_univ.csv', dtype={'code': str})
if len(sys.argv) > 1: U = U.head(int(sys.argv[1]))
OUT = 'kind_disc.pkl'
done = pd.read_pickle(OUT) if os.path.exists(OUT) else {}
s = requests.Session()
H = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/130', 'Referer': 'https://kind.krx.co.kr/disclosure/details.do?method=searchDetailsMain'}
ROW = re.compile(r'<tr[^>]*>\s*<td class="first txc">\d+</td>\s*<td class="txc">([0-9-]{10} [0-9:]{5})</td>(.*?)</tr>', re.S)

def page(code, name, fr, to, pg):
    d = {'method': 'searchDetailsSub', 'currentPageSize': 100, 'pageIndex': pg, 'orderMode': 1, 'orderStat': 'D', 'forward': 'details_sub',
         'repIsuSrtCd': 'A' + code, 'isurCd': code[:5], 'fromDate': fr, 'toDate': to, 'searchCorpName': name}
    for a in range(5):
        try:
            r = s.post('https://kind.krx.co.kr/disclosure/details.do', data=d, headers=H, timeout=40)
            if r.status_code == 200: break
        except Exception: pass
        time.sleep(5 * (a + 1))
    out = []
    for dt, rest in ROW.findall(r.text):
        m = re.search(r"openDisclsViewer\('(\d+)'[^>]*title='([^']*)'", rest)
        tds = re.findall(r'<td>([^<]*)</td>', rest)
        if m: out.append((dt, html.unescape(m.group(2)).strip(), m.group(1), tds[-1].strip() if tds else ''))
    return out

for i, r in U.iterrows():
    if r.code in done: continue
    rows = []
    for y0, y1 in ((2016, 2018), (2019, 2021), (2022, 2024), (2025, 2026)):   # KIND 검색 기간 최대 3년
        pg = 1
        while True:
            o = page(r.code, r['name'], f'{y0}-01-01', f'{y1}-12-31', pg); rows += o; time.sleep(1.0)
            if len(o) < 100 or pg >= 40: break
            pg += 1
    done[r.code] = pd.DataFrame(rows, columns=['dt', 'title', 'rcp', 'by'])
    if i % 10 == 0:
        pd.to_pickle(done, OUT); print(i, r.code, r['name'], len(rows), flush=True)
pd.to_pickle(done, OUT); print('done', len(done), flush=True)
