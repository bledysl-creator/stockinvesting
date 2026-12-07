"""구글 뉴스 RSS 영문 헤드라인 — 코스피 대형주 30개, 2017~2026 분기별 검색 → news_en.pkl  (이어받기 가능)"""
import requests, re, os, time, html, urllib.parse as up, pandas as pd
os.chdir(os.path.dirname(os.path.abspath(__file__)))
EN = {'005930': 'Samsung Electronics', '000660': 'SK Hynix', '402340': 'SK Square', '373220': 'LG Energy Solution', '009150': 'Samsung Electro-Mechanics',
      '207940': 'Samsung Biologics', '005380': 'Hyundai Motor', '032830': 'Samsung Life Insurance', '105560': 'KB Financial', '068270': 'Celltrion',
      '028260': 'Samsung C&T', '055550': 'Shinhan Financial', '000270': 'Kia', '012450': 'Hanwha Aerospace', '006400': 'Samsung SDI',
      '086790': 'Hana Financial', '034020': 'Doosan Enerbility', '012330': 'Hyundai Mobis', '329180': 'HD Hyundai Heavy Industries', '035420': 'Naver',
      '066570': 'LG Electronics', '011200': 'HMM', '005490': 'POSCO Holdings', '267260': 'HD Hyundai Electric', '010130': 'Korea Zinc',
      '033780': 'KT&G', '015760': 'KEPCO', '042700': 'Hanmi Semiconductor', '096770': 'SK Innovation', '051910': 'LG Chem'}
OUT = 'news_en.pkl'; done = pd.read_pickle(OUT) if os.path.exists(OUT) else {}
H = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/130'}
Q = [(f'{y}-{m:02d}-01', f'{y + (m == 10)}-{(m + 3 - 1) % 12 + 1:02d}-01') for y in range(2017, 2027) for m in (1, 4, 7, 10)]
for code, nm in EN.items():
    if code in done: continue
    rows = []
    for a, b in Q:
        q = f'"{nm}" after:{a} before:{b}'
        for t in range(3):
            try:
                r = requests.get(f'https://news.google.com/rss/search?q={up.quote(q)}&hl=en-US&gl=US&ceid=US:en', headers=H, timeout=30); break
            except Exception: time.sleep(10)
        for it in re.findall(r'<item>(.*?)</item>', r.text, re.S):
            ti = re.search(r'<title>(.*?)</title>', it, re.S); pd_ = re.search(r'<pubDate>(.*?)</pubDate>', it); so = re.search(r'<source[^>]*>(.*?)</source>', it)
            rows.append((pd_.group(1) if pd_ else '', html.unescape(ti.group(1)) if ti else '', html.unescape(so.group(1)) if so else ''))
        time.sleep(2.0)
    done[code] = pd.DataFrame(rows, columns=['dt', 'title', 'source']).drop_duplicates()
    pd.to_pickle(done, OUT); print(code, nm, len(rows), flush=True)
print('done', flush=True)
