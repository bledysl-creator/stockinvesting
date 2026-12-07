"""DART 재무정보 일괄다운로드 (금융감독원 공개 파일, 키 불필요) → fin/"""
import requests, re, os, time
os.chdir(os.path.dirname(os.path.abspath(__file__)))
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36'}
REF = 'https://opendart.fss.or.kr/disclosureinfo/fnltt/dwld/main.do'
s = requests.Session(); s.get(REF, headers=UA, timeout=30)
t = s.post('https://opendart.fss.or.kr/disclosureinfo/fnltt/dwld/list.do', headers={**UA, 'X-Requested-With': 'XMLHttpRequest', 'Referer': REF}, timeout=30).text
fl = re.findall(r"download_ext002\('(\d+)','(\w+)', '(\w+)', '([^']+)'\)", t)
want = [f for f in fl if f[2] in ('BS', 'PL', 'CF')]
print('files', len(want), flush=True)
for y, p, k, fn in want:
    out = os.path.join('fin', fn)
    if os.path.exists(out) and open(out, 'rb').read(2) == b'PK': continue
    for a in range(4):
        try:
            r = s.get('https://opendart.fss.or.kr/cmm/downloadFnlttZip.do?fl_nm=' + fn, headers={**UA, 'Referer': REF}, timeout=300)
            if r.content[:2] == b'PK':
                open(out, 'wb').write(r.content); print('ok', fn, len(r.content), flush=True); break
        except Exception as e: print('err', fn, e, flush=True)
        time.sleep(10)
    else: print('FAIL', fn, flush=True)
    time.sleep(2)
print('done', flush=True)
