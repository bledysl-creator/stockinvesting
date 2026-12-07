"""네이버 증권 종목 뉴스 헤드라인 (2024-01 이후, 코스피 유니버스) → news_naver.pkl  (이어받기 가능)"""
import requests, os, time, pandas as pd
os.chdir(os.path.dirname(os.path.abspath(__file__)))
U = pd.read_csv('news_univ.csv', dtype={'code': str}); U = U[U.mkt == 'KS']
OUT = 'news_naver.pkl'; done = pd.read_pickle(OUT) if os.path.exists(OUT) else {}
s = requests.Session(); H = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/130'}
for i, (_, r) in enumerate(U.iterrows()):
    if r.code in done: continue
    rows, pg = [], 1
    while pg <= 80:
        try:
            x = s.get(f'https://m.stock.naver.com/api/news/stock/{r.code}?pageSize=50&page={pg}', headers=H, timeout=30)
        except Exception:
            time.sleep(10); continue
        if x.status_code != 200 or not x.text.startswith('['): break
        its = [it for g in x.json() for it in g['items']]
        if not its: break
        rows += [(it['datetime'], it.get('titleFull') or it['title'], (it.get('body') or '')[:200], it.get('officeName', '')) for it in its]
        if its[-1]['datetime'] < '202401010000': break
        pg += 1; time.sleep(0.7)
    done[r.code] = pd.DataFrame(rows, columns=['dt', 'title', 'body', 'office']).drop_duplicates()
    if i % 10 == 0: pd.to_pickle(done, OUT); print(i, r.code, r['name'], len(rows), rows[-1][0] if rows else '', flush=True)
    time.sleep(0.7)
pd.to_pickle(done, OUT); print('done', len(done), flush=True)
