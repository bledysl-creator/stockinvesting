# 2026-12-09 책 4차 학습 + 반대 논리 + 모의투자 준비 → docs/data10.json['book4']
import json, math, csv
import pandas as pd, numpy as np

def f(v, d=2):
    try: v = float(v)
    except (TypeError, ValueError): return None
    return None if (math.isnan(v) or math.isinf(v)) else round(v, d)

R1 = pd.read_pickle('b4_r1.pkl'); d1 = R1['res']; C = R1['curves']
R2 = pd.read_pickle('b4_r2.pkl'); d2 = R2['res']
S0 = pd.read_pickle('b4_r1src_0.pkl'); S1 = pd.read_pickle('b4_r1src_1.pkl')
X = {}
old = d1[d1.name == 'OLD'].iloc[0]
X['base'] = [{'tag': n, 'cagr': f(r.cagr), 'IS': f(r.IS), 'OOS': f(r.OOS), 'mdd': f(r.mdd, 1), 'sr': f(r.sr), 'y2026': f(r.y2026, 1)}
             for n, r in d1[d1.part == '0'].set_index('name').iterrows()]
# 곡선 (주간)
KEY = {'old': '0|OLD', 'ew': 'A|EWMAC 32/128 · 변동성 15% · 비율 0.5', 'm3': 'A|모멘텀 3개월 · 변동성 15% · 비율 0.5', 'ks': '0|코스피'}
df = pd.DataFrame({k: C[v] for k, v in KEY.items()}).ffill().dropna(); df = df / df.iloc[0]; wk = df.resample('W-FRI').last().dropna()
X['curve'] = {'d': [x.strftime('%Y-%m-%d') for x in wk.index], **{k: [round(v, 4) for v in wk[k]] for k in wk.columns}}
# 1차 파트 요약
X['r1'] = [['A 덮어쓰기 (놀고 있는 현금 → 코스피)', 96, '앞 5년 1위 "3개월 모멘텀·변동성 15%·비율 0.5": 10년 18.2%, 뒤 21.3%, 낙폭 −14.4% — 하루 늦추면 뒤 19.82% < 기준 20.85%', '불채택'],
           ['B 과열 제외 필터', 54, 'VCP 개선 0% · N1은 거품 구간 손실 96% 축소, 샤프·낙폭 동시 개선 48% (기준 70%)', '불채택'],
           ['C RSI(2) 눌림 매수 (코너스)', 48, '중앙 연 −3.0%, 뒤 5년 플러스 19%', '기각'],
           ['D 소형주·가치 (강환국)', 144, '앞 5년 최고 20.4% → 뒤 5년 −5.0%', '기각'],
           ['E 결합 비중', 35, '셋째 부품 추가 시 앞 샤프 +0.30 · 뒤 −0.32', '불채택 (70/30 유지)'],
           ['F 비용·용량', 40, 'v5 제곱근 충격: 1억 11.7% · 5억 8.0% · 10억 4.7%', '위협 기록'],
           ['G 순열 (날짜 무작위)', 48, '실제가 100% 이김 · VCP 뒤 5년은 순열 최대 22.4% > 실제 21.0%', '우위 확인'],
           ['기준 실행', 35, 'OLD · v5 · VCP · N1 · 코스피 + 보충', '']]
a = d1[d1.part == 'A'].copy(); a['fam'] = a.sig.str.split(' ').str[0]
cond = (a.OOS >= old.OOS + 1) & (a.mdd >= -18) & (a.sr >= 1.3) & (a.L2_OOS >= old.OOS + 1) & (a.L2_mdd >= -18)
X['afam'] = [[k, int(len(g)), f(cond[g.index].mean() * 100, 0), f(g.cagr.mean(), 1), f(g.mdd.mean(), 1)] for k, g in a.groupby('fam')]
X['atop'] = [[r['name'], f(r.is_sr), f(r.cagr), f(r.OOS), f(r.mdd, 1), f(r.sr), f(r.L2_OOS), f(r.L2_mdd, 1)] for _, r in a.sort_values('is_sr', ascending=False).head(8).iterrows()]
fc = d1[(d1.part == 'F')]
X['cap'] = []
for cap in (5e7, 1e8, 3e8, 5e8, 10e8):
    g = lambda s, sm, imp: f(fc[(fc.strat == s) & (fc.cap == cap) & (fc.sm == sm) & (fc.imp == imp)].cagr.iloc[0], 1)
    X['cap'].append([f'{cap / 1e8:g}억', g('v5', 1, False), g('v5', 1, True), g('v5', 2, True), g('VCP-WF2', 1, True)])
# 2차
r2 = d2[d2.part == 'R2']; pv = r2.pivot_table(index='p', columns='x', values='cagr', aggfunc='median')
xs = [0, 0.002, 0.005, 0.01]; X['r2'] = {'x': [f'+{x * 100:.1f}%p' for x in xs], 'rows': [[f'{p:.0%}'] + [f(pv.loc[p, x], 1) if x in pv.columns and pd.notna(pv.loc[p, x]) else None for x in xs] for p in (0, 0.1, 0.2, 0.3)]}
X['threat'] = [
    ['R2', '체결이 백테스트처럼 안 된다', '편도 +0.2%p → 연 11.0%, +0.5%p → 5.4%, +1%p → 0%. 체결 실패 30%만이면 11.7%', '높음'],
    ['R10', 'v5 실행 시점을 놓친다', '시가 매도를 놓치면 0.9~8.1%, 종가 매수를 놓치고 다음 날 따라 사면 연 −19.7%', '높음'],
    ['R1', '백테스트 종가 ≠ 실제 매수 가격 (네이버 = NXT 20:00)', f"KRX 15:30 종가로 바꾸면 v5 {f(S0['v5']['cagr'],1)} → {f(S1['v5']['cagr'],1)}%, VCP {f(S0['VCP-WF2']['cagr'],1)} → {f(S1['VCP-WF2']['cagr'],1)}% (뒤 5년 {f(S0['VCP-WF2']['OOS'],1)} → {f(S1['VCP-WF2']['OOS'],1)}%)", '중간'],
    ['R4', '꼬리 사건 (하한가 연속·CFD 사태)', '1% 확률 −30% 충격 → 연 13.6%, 낙폭 −17.0% · 고르게 −30% 5건 → 낙폭 −18.5%', '중간'],
    ['F2', '비용이 이익을 먹는다 (카버 ≤ 1/3)', 'v5 비용 비율 28.5% · VCP 5.4%', '중간'],
    ['R8', '유니버스 미래 정보', '그 시점 시총 상위 약 200에서만 고름 → 편향 아님. 단 상장폐지 코스피 73종목(10년) 완전성 확인 필요', '중간'],
    ['R3', '앞으로 10년은 다르다', '3년 부트스트랩 230경로: 손실 확률 1.7% (고변동 3배 가중 2.6%), 하위 5% +10%', '낮음'],
    ['R5', '시장 필터가 우연히 맞았다', 'v5 이웃 10개 11.8~14.9%, VCP 이웃 10개 14.4~19.0%, 반 토막 0개', '낮음'],
    ['R6', '세금·수수료가 오른다', '거래세 +0.2%p → OLD 13.3%, v5 10.9%', '낮음'],
    ['R7', '우위가 사라지고 있다 (불코우스키)', 'v5 거래당 추세 −0.045%p/년 (t −0.31) · 최근 24개월 샤프 OLD 2.25', '낮음'],
    ['LdP', '1만 5천 번 중 최고를 골랐다 (거짓 전략 정리)', '우연 기대 최대 샤프 ≈ 2.0 > OLD 1.50 · 원숭이·순열은 100% 이김', '증명 불가 → 모의투자로 확인']]
r3 = d2[d2.part == 'R3']
X['r3'] = [[r['name'], f(r.loss_p, 1), f(r.p5, 1), f(r.med, 1), f(r.mdd_p5, 1), f(r.worst12_p5, 1)] for _, r in r3.iterrows()]
X['r10'] = [[r['name'], f(r.cagr), f(r.OOS), f(r.mdd, 1)] for _, r in d2[d2.part == 'R10'].iterrows()]
# 모의투자 준비
X['live'] = [['데이터 갱신', 'live_update.py — 원래 소스(야후·네이버) 유지, 겹치는 날 0.5% 넘게 다르면 이력 재수신, 지수 지연 시 네이버 보충', '완료 · 12-08까지 문제 0건'],
             ['신호 일치 검증', 'live_verify.py — 2024-01 ~ 2026-12-08 실전 신호 vs 백테스트 엔진', 'v5 201일 중 불일치 0일 · VCP 112건 모두 후보 포함'],
             ['장중 판단', '15:10 전 종목 스냅숏(네이버 일괄 시세 약 1,200종목) → 오늘 봉으로 신호 계산 (약 3분)', '완료 · 장중 시험 통과'],
             ['주문', 'KIS 모의투자 전용 (실전 주문은 코드에서 차단) · 15:20 종가 동시호가 · 예상가 +5% 초과 시 취소', '키 입력 후 시험 필요'],
             ['v5 청산', '08:40 시가 매도, 실패 시 10:00까지 재시도 (R10: 늦어도 반드시 판다)', '완료'],
             ['VCP 손절', '장중 60초 간격 감시, 손절선 = 직전 5일 저가 × 0.99', '완료'],
             ['기록', '체결 대조 · 구현 부족분(체결가/신호가) · 일일 보고서 · 중단선 −15%', '완료'],
             ['KIS 키', '.env의 KIS_APP_KEY · KIS_APP_SECRET · KIS_ACCOUNT', '입력 대기'],
             ['현재 신호 (12-08 종가)', '코스피 60일선·30주선 아래 → 시장 필터 꺼짐', '매수 신호 0 · 현금 보유']]
X['books'] = [['카버 『Systematic Trading』', '지속 샤프 > 1은 기관도 드묾 · 변형은 고르지 말고 섞어라 · 비용 ≤ 기대 이익 1/3', 'EWMAC 덮어쓰기 · v5 비용 비율'],
              ['자카뮬린 『Market Timing with Moving Averages』', '이평 타이밍은 수익을 늘리지 않고 긴 하락장 손실만 줄임 · 급반전에 구조적으로 늦음', 'G3는 필터로 해결 불가'],
              ['안토나치 · 파버 · 강환국 『거인의 포트폴리오』', '절대 모멘텀·10개월선 현금 전환 · 비용과 고수가 핵심', '덮어쓰기 96변형'],
              ['강환국 『하면 된다 퀀트 투자』', '한국 시총 하위 10% 연 25.6% (2000~2020)', '소형주 144변형 → 2022~26 역전'],
              ['코너스 『Short Term Trading Strategies』', 'RSI(2) < 2 → 1주 +0.79% (미국 1995~2007)', '한국 48변형 실패'],
              ['키셀 『Science of Algorithmic Trading』', 'I-Star 충격 = a1·(Q/ADV)^a2·σ^a3', 'v5 용량 1억 수준'],
              ['불코우스키 『Encyclopedia of Chart Patterns』', '패턴 성과 하락, 실패율 2010년대 2~4배', '우위 소멸 시험 (소멸 없음)'],
              ['킨들버거 『Manias, Panics, and Crashes』', '변위 → 호황 → 도취 → 곤경 → 혐오', '과열 필터'],
              ['로페즈 데 프라도 『ML for Asset Managers』', '거짓 전략 정리', '우연 최대 샤프 ≈ 2.0'],
              ['보충 (책 미입수 7권)', 'Masters → 순열 검정 직접 구현 · Clenow FTT → Trading Evolved · Grinold·Kahn → CFA·JOIM 공개 자료', '해적판 사용 안 함']]
with open('../Reference/5/요청도서_20권.csv', encoding='utf-8-sig') as fh:
    X['next'] = [[r['번호'], r['제목'], r['저자'], r['출판연도'], r['메울 약점']] for r in csv.DictReader(fh)]
J = json.load(open('../docs/data10.json', encoding='utf-8')); J['book4'] = X
json.dump(J, open('../docs/data10.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('ok', len(X['curve']['d']), X['afam'], X['cap'][1], X['r2']['rows'][0])
