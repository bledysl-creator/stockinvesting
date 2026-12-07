"""DART 공시 검색(웹) — 보고서명별 전 종목 공시 목록 2016~2026 → dart_events.pkl (이어받기 가능)
키 없이 dart.fss.or.kr 상세검색 사용. 공시 시각이 없으므로 '공시일 다음 거래일 시가 진입'으로만 매매한다."""
import requests, re, os, sys, time, html
import pandas as pd
os.chdir(os.path.dirname(os.path.abspath(__file__)))
TYPES = ['단일판매ㆍ공급계약체결', '자기주식취득결정', '자기주식취득신탁계약체결결정', '주식소각결정', '무상증자결정', '유상증자결정',
         '현금ㆍ현물배당결정', '전환사채권발행결정', '신주인수권부사채권발행결정', '교환사채권발행결정', '횡령ㆍ배임', '손익구조',
         '영업(잠정)실적', '신규시설투자', '타법인주식및출자증권취득결정', '자기주식처분결정', '최대주주변경', '감자결정',
         '소송등의제기', '조회공시요구', '풍문또는보도에대한해명', '기업가치제고계획', '특허권취득', '자기주식취득신탁계약해지결정',
         '주식분할결정', '회사합병결정', '회사분할결정', '영업양수결정', '공개매수', '불성실공시법인지정']
OUT = 'dart_events2.pkl'; done = pd.read_pickle(OUT) if os.path.exists(OUT) else {}
s = requests.Session(); H = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/130', 'Referer': 'https://dart.fss.or.kr/dsab007/main.do'}
s.get('https://dart.fss.or.kr/dsab007/main.do', headers=H, timeout=30)
ROW = re.compile(r'<tr>(.*?)</tr>', re.S)
def page(rn, sd, ed, pg):
    d = {'currentPage': pg, 'maxResults': 100, 'maxLinks': 10, 'sort': 'date', 'series': 'desc', 'textCrpCik': '', 'lateKeyword': '', 'keyword': '',
         'reportNamePopYn': 'N', 'textkeyword': '', 'businessCode': 'all', 'autoSearch': 'N', 'option': 'report', 'textCrpNm': '', 'reportName': rn,
         'tocSrch': '', 'textPresenterNm': '', 'startDate': sd, 'endDate': ed, 'decadeType': '', 'finalReport': 'recent', 'businessNm': '전체',
         'corporationType': 'all', 'closingAccountsMonth': 'all', 'tocSrch2': ''}
    for a in range(6):
        try:
            r = s.post('https://dart.fss.or.kr/dsab007/detailSearch.ax', data=d, headers=H, timeout=40)
            if r.status_code == 200 and 'tagCom' in r.text or '조회 결과가 없습니다' in r.text or 'no_data' in r.text: break
        except Exception: pass
        time.sleep(10 * (a + 1))
    out = []
    for row in ROW.findall(r.text):
        m = re.search(r"openCorpInfoNew\('(\d+)'", row); rc = re.search(r'rcpNo=(\d+)', row)
        if not (m and rc): continue
        mk = re.search(r'class="tagCom_(\w+)"', row); nm = re.search(r'기업개황 새창"\s*>\s*([^<]+?)\s*<', row)
        tt = re.search(r'공시뷰어 새창">\s*(.*?)\s*</a>', row, re.S); dt = re.findall(r'<td>(\d{4}\.\d\d\.\d\d)</td>', row)
        out.append((dt[0] if dt else '', nm.group(1).strip() if nm else '', m.group(1), mk.group(1) if mk else '',
                    re.sub(r'\s+', ' ', html.unescape(re.sub('<[^>]+>', '', tt.group(1)))).strip() if tt else '', rc.group(1)))
    tot = re.findall(r'\[총\s*([\d,]+)건\]', r.text)
    return out, int(tot[0].replace(',', '')) if tot else 0
for rn in TYPES[::-1][:22]:
    for y in range(2016, 2027):
        key = (rn, y)
        if key in done: continue
        rows, pg = [], 1
        while True:
            o, tot = page(rn, f'{y}0101', f'{y}1231', pg); rows += o; time.sleep(0.8)
            if len(o) < 100 or pg * 100 >= tot or pg >= 60: break
            pg += 1
        done[key] = pd.DataFrame(rows, columns=['date', 'name', 'cik', 'mkt', 'title', 'rcp'])
        pd.to_pickle(done, OUT); print(rn, y, len(rows), tot, flush=True)
print('done', len(done), flush=True)
