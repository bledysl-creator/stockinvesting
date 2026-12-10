# 2026-12-10 대시보드 데이터: v5e 그림자 · 모의투자 첫날 운영 · V5sss 시험 → dash_src/data10.json['d1210']
import os, json, math, glob
import numpy as np, pandas as pd

def f(v, d=2):
    try: v = float(v)
    except (TypeError, ValueError): return None
    return None if (math.isnan(v) or math.isinf(v)) else round(v, d)

X = {}
# ---------- v5e ----------
B = json.load(open('live/v5e_baseline.json', encoding='utf-8'))
X['v5e_base'] = dict(v5_avg=f(B['v5_avg']), extra_n=B['extra_n'], extra_avg=f(B['extra_avg']), extra_win=f(B['extra_win'], 1), q_n=B['q_n'], q_pos=f(B['q_pos'], 1),
                     by_q=[[k, f(v)] for k, v in B['by_q'].items()])
sh = pd.read_csv('live/shadow.csv', dtype={'code': str}, encoding='utf-8-sig') if os.path.exists('live/shadow.csv') else pd.DataFrame()
X['v5e_ledger'] = dict(rows=len(sh), days=int(sh.date.nunique()) if len(sh) else 0,
                       last=[[r.model, r.date, r.code if isinstance(r.code, str) else '', r['name']] for _, r in sh.tail(6).iterrows()] if len(sh) else [])
# ---------- 모의투자 운영 (12-10) ----------
mins = sorted(glob.glob('live/minute/*.pkl')); mrow = sum(len(pd.read_pickle(p)) for p in mins)
X['ops'] = [['08:58', '연결 점검', 'KIS 모의계좌 1,000만 원 · 보유 0 · 시세 일치', '정상'],
            ['08:58', '데이터 점검', '전날 갱신 문제 3건 = 수정주가 감지 후 자동 재수신 (정상)', '정상'],
            ['08:59', 'daemon 재가동', '어제 저녁 띄운 daemon이 Claude 세션 종료와 함께 꺼짐 → 다시 켬 · 중복 실행 방지의 한글 Windows 버그 수정', '수정'],
            ['09:01', '자동 시작 등록', '작업 스케줄러 KIS_PaperTrading_Daemon — 로그인 시 · 평일 08:20 (절전 해제) · 창 없이 실행 (pythonw)', '완료'],
            ['09:11', 'v5e 그림자 기록', '시장 필터 20일선만 완화한 v5를 주문 없이 기록 (F6 사전 등록)', '가동'],
            ['09:26', '1분봉 수집', f'전 종목 1,201 + 지수 2 · 1분 간격 · 누적 {mrow:,}행 ({len(mins)}일)', '가동'],
            ['15:10', '매수 판단', '코스피 5,404 (60일선 5,787 아래) → v5 · VCP 필터 꺼짐 예상 (v5e 필터는 켜짐)', '예정'],
            ['16:10', '장 마감 처리', '체결 대조 · 데이터 갱신 · v5/v5e 그림자 정산 · 일일 보고서', '예정']]
X['filt'] = [['v5 (메인)', '코스피 > 20일선 5,115 그리고 > 60일선 5,787', '5,404 → 꺼짐 (60일선까지 +7%)'],
             ['v5e (그림자)', '코스피 > 20일선 5,115', '5,404 → 켜짐'],
             ['VCP-WF2', '코스피 > 30주선 6,747 그리고 30주선 상승', '꺼짐 (30주선 하락 중)']]
# ---------- V5sss ----------
R = pd.read_pickle('sss2_res.pkl'); res, top = R['res'], R['top']
FAM = {'S1': '강한 돌파 스윙 (일봉 10년)', 'S2': '상승 추세 속 눌림 (일봉 10년)', 'S3': '장중 상대강도 (60분봉 3년)', 'S4': '오후 매집 (60분봉 3년)', 'S5': '약한 지수 속 강한 종목 (60분봉 3년)'}
X['sss_fam'] = []
for fam, g in res.groupby('fam'):
    t = top[top.fam == fam].iloc[0]
    X['sss_fam'].append([FAM[fam], int(len(g)), f((g.IS_cagr > 0).mean() * 100, 0), f((g.OOS_cagr > 0).mean() * 100, 0), f(g.OOS_cagr.median(), 1), t['name'],
                         f(t.IS_cagr, 1), f(t.OOS_cagr, 1), f(t.OOS_mdd, 1), '통과' if t.passed else '탈락'])
X['sss_chk'] = []
for _, t in top.iterrows():
    X['sss_chk'].append([t.fam, f(t.OOS_sr), f(t.OOS_avg), f(t.slip2, 1), f(t['delay'], 1), f(t.nb, 0), f(t.monkey_pctl, 0),
                         ' · '.join(k for k, ok in t.chk.items() if not ok) or '-'])
s5 = res[res.fam == 'S5']
X['sss_s5'] = [[r['name'].split(' · ')[1], r['name'].split(' · ')[3].replace('보유 ', ''), f(r.IS_cagr, 1), f(r.OOS_cagr, 1), f(r.OOS_sr), f(r.OOS_mdd, 1), int(r.OOS_n)] for _, r in s5.iterrows()]
# 보유 기간별 (시간봉 가족 전체): 뒤 구간 중앙
res['h'] = res.name.str.extract(r'보유 ([0-9.]+)')[0]
X['sss_hold'] = [[('다음 날 시가' if h == '0.5' else f'{h}일 종가'), int(len(g)), f((g.OOS_cagr > 0).mean() * 100, 0), f(g.OOS_cagr.median(), 1)]
                 for h, g in res[res.fam.isin(['S3', 'S4', 'S5'])].groupby('h')]
# 곡선: 시간봉 가족 1위 (2024~) + 코스피
cv = {k: v for k, v in R['curves'].items() if k in ('S3', 'S4', 'S5')}
ks = pd.read_pickle('prices10.pkl')['KOSPI'].Close
df = pd.DataFrame(cv); df['ks'] = ks.reindex(df.index).ffill(); df = df.dropna(); df = df / df.iloc[0]; wk = df.resample('W-FRI').last().dropna()
X['sss_curve'] = {'d': [x.strftime('%Y-%m-%d') for x in wk.index], **{k.lower(): [round(v, 4) for v in wk[k]] for k in wk.columns}}
J = json.load(open('../dash_src/data10.json', encoding='utf-8')); J['d1210'] = X
json.dump(J, open('../dash_src/data10.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('ok', len(X['sss_fam']), X['sss_hold'], X['v5e_ledger']['rows'], mrow)
