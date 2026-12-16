"""위키백과 일별 조회수 (한국어 + 영어) — 유니버스 종목 → wiki_views.pkl (이어받기 가능)
제목은 회사명으로 찾고 넘겨주기(리다이렉트)를 따라간 실제 문서 제목 기준. 조회수 0인 날은 API가 빼므로 첫 기록 이후 0으로 채운다."""
import requests, os, time, urllib.parse as up
import pandas as pd
os.chdir(os.path.dirname(os.path.abspath(__file__)))
U = pd.read_csv('news_univ.csv', dtype={'code': str})
EN = {'005930': 'Samsung Electronics', '000660': 'SK Hynix', '373220': 'LG Energy Solution', '207940': 'Samsung Biologics',
      '005380': 'Hyundai Motor Company', '000270': 'Kia', '035420': 'Naver Corporation', '035720': 'Kakao', '051910': 'LG Chem',
      '006400': 'Samsung SDI', '005490': 'POSCO', '012330': 'Hyundai Mobis', '068270': 'Celltrion', '028260': 'Samsung C&T',
      '105560': 'KB Financial Group', '055550': 'Shinhan Financial Group', '015760': 'Korea Electric Power Corporation',
      '017670': 'SK Telecom', '030200': 'KT Corporation', '066570': 'LG Electronics', '003550': 'LG Corporation', '034730': 'SK Inc.',
      '009540': 'HD Korea Shipbuilding & Offshore Engineering', '042660': 'Hanwha Ocean', '012450': 'Hanwha Aerospace',
      '034020': 'Doosan Enerbility', '011200': 'HMM (company)', '323410': 'KakaoBank', '259960': 'Krafton', '352820': 'Hybe Corporation'}
OUT = 'wiki_views.pkl'; done = pd.read_pickle(OUT) if os.path.exists(OUT) else {}
s = requests.Session(); s.headers['User-Agent'] = 'stock-research-script/0.1 (personal research; python-requests)'

def get(url, **kw):
    for a in range(6):
        r = s.get(url, timeout=30, **kw)
        if r.status_code == 429: time.sleep(20 * (a + 1)); continue
        return r
    return r

def resolve_all(lang, titles):
    """제목 50개씩 한 번에 조회 → {원래 제목: 실제 문서 제목}"""
    out = {}
    for i in range(0, len(titles), 50):
        b = titles[i:i + 50]
        j = get(f'https://{lang}.wikipedia.org/w/api.php', params={'action': 'query', 'titles': '|'.join(b), 'redirects': 1, 'format': 'json'}).json()['query']
        mp = {t: t for t in b}
        for k in ('normalized', 'redirects'):
            for x in j.get(k, []):
                for t, v in mp.items():
                    if v == x['from']: mp[t] = x['to']
        ok = {p['title'] for p in j['pages'].values() if 'missing' not in p and 'invalid' not in p}
        out.update({t: v for t, v in mp.items() if v in ok}); time.sleep(1)
    return out

def views(lang, title):
    t = up.quote(title.replace(' ', '_'), safe='')
    r = get(f'https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/{lang}.wikipedia/all-access/user/{t}/daily/20160101/20261206')
    if r.status_code != 200: return None
    it = r.json().get('items', [])
    if not it: return None
    sr = pd.Series({pd.Timestamp(x['timestamp'][:8]): x['views'] for x in it})
    return sr.reindex(pd.date_range(sr.index[0], '2026-12-06'), fill_value=0)

RK = resolve_all('ko', list(U['name'])); RE = resolve_all('en', [v for v in EN.values()])
print('resolved ko', len(RK), 'en', len(RE), flush=True)
for i, r in U.iterrows():
    if r.code in done: continue
    out = {}
    for lang, title in (('ko', r['name']), ('en', EN.get(r.code))):
        if not title: continue
        try:
            rt = (RK if lang == 'ko' else RE).get(title)
            if rt:
                v = views(lang, rt)
                if v is not None: out[lang] = v; out[lang + '_title'] = rt
        except Exception as e:
            print('err', r.code, lang, e, flush=True)
        time.sleep(0.3)
    done[r.code] = out
    if i % 25 == 0:
        pd.to_pickle(done, OUT); print(i, r.code, r['name'], {k: (len(v) if not isinstance(v, str) else v) for k, v in out.items()}, flush=True)
pd.to_pickle(done, OUT); print('done', len(done), sum(1 for v in done.values() if 'ko' in v), flush=True)
