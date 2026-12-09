# 학습한 책 목록 → dash_src/data10.json['booklist'] (대시보드에서 비밀번호로 잠김)
# Reference/1~4 의 책 파일 이름에서 제목·저자를 뽑고, Reference/4·5 요청 CSV와 대조한다.
import os, re, csv, json, sys
sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF = os.path.join(ROOT, 'Reference')
ROUND = {'1': ('2026-12-06', '1차 · 차트·매매법 입문'), '2': ('2026-12-07', '2차 · 추세·성장주·운영'),
         '3': ('2026-12-08', '3차 · 과최적화·퀀트 검증'), '4': ('2026-12-09', '4차 · 덮어쓰기·용량·반대 논리')}

def parse(fn):
    base = re.sub(r'\s*\(z-library[^)]*\)', '', os.path.splitext(fn)[0])
    base = re.sub(r'\s*\(\d\)$', '', base).strip()
    m = re.match(r'^(.*)\(([^()]*(?:\([^()]*\)[^()]*)*)\)\s*$', base)
    t, a = (m.group(1), m.group(2)) if m else (base, '')
    t = re.sub(r'\s+', ' ', t).strip(' -'); a = re.sub(r'\(auth\.?\)|auth\.*', '', a).strip(' ,.')
    return t, a

rows, seen = [], set()
for r in '1234':
    d = os.path.join(REF, r)
    for fn in sorted(os.listdir(d)):
        if not re.search(r'\.(pdf|epub)$', fn, re.I): continue
        t, a = parse(fn)
        key = (re.sub(r'\W', '', t.lower())[:25], r)
        if key in seen: continue
        seen.add(key); rows.append([r + '차', ROUND[r][0], t, a, '학습'])

def read_csv(p):
    for enc in ('utf-8-sig', 'cp949'):
        try: return list(csv.DictReader(open(p, encoding=enc)))
        except UnicodeDecodeError: pass
    return []

# 4차 요청 중 파일로 받지 못한 책 → 공개 자료로 보충
got4 = ' '.join(x[2].lower() + ' ' + x[3].lower() for x in rows if x[0] == '4차')
SUB = {'Masters': '순열 검정을 직접 구현', 'Clenow': '같은 저자의 Trading Evolved로 대체', 'Grinold': 'CFA·JOIM 공개 자료',
       '이현열': '보충 못 함', '문병로': '보충 못 함', 'Steenbarger': '보충 못 함'}
miss = []
for x in read_csv(os.path.join(REF, '4', '요청도서_20권.csv')):
    t = x['제목']; a = x['저자']
    hit = not (any(k.lower() in a.lower() for k in ('Masters', 'Grinold', '이현열', '문병로', 'Steenbarger')) or t.lower().startswith('following the trend'))
    if not hit:
        how = next((v for k, v in SUB.items() if k.lower() in (a + t).lower()), '보충 못 함')
        miss.append(['4차', '2026-12-09', t, a, '미입수 · ' + how])
nxt = [['5차 (요청)', '-', x['제목'], x['저자'], '요청 · ' + x['메울 약점']] for x in read_csv(os.path.join(REF, '5', '요청도서_20권.csv'))]

cnt = {r + '차': sum(1 for x in rows if x[0] == r + '차') for r in '1234'}
out = dict(rounds=[[r + '차', ROUND[r][0], ROUND[r][1], cnt[r + '차']] for r in '1234'], read=rows, miss=miss, next=nxt,
           total=len(rows))
p = os.path.join(ROOT, 'dash_src', 'data10.json'); J = json.load(open(p, encoding='utf-8')); J['booklist'] = out
json.dump(J, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('학습', len(rows), cnt, '미입수', len(miss), '요청', len(nxt))
for x in miss: print('  미입수', x[2][:50], '|', x[3][:30], '|', x[4])
for x in rows[:3] + rows[-3:]: print('  ', x)
