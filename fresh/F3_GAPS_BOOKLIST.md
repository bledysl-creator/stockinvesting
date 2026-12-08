# F3. 부족한 점 기록 + 다음에 읽을 책 20권 (2026-12-08)

## 1. 부족한 점 (새 학습과 자체 검증에서 확인)
| # | 부족한 점 | 증거 | 필요한 지식 |
|---|---|---|---|
| G1 | **데이터 품질 점검 체계가 없다** | 2025-09-19 하루 구멍 하나가 10개월간 이평을 망가뜨렸고, 이전 보고서 5개에 영향을 줬다 | 데이터 파이프라인·검증 자동화 |
| G2 | **테마 거품 붕괴를 피하지 못한다** | N1 2023-07~2024-02 −37% (지수는 평탄, 승률 22%, 코스닥 테마 주도주) | 거품·과열 판별, 차트 패턴 실패율 |
| G3 | **초변동 장세에서 시장 필터가 늦다** | 2026년 코스피 +101% → −38%. 200일선 필터로는 고점 뒤에 진입 | 이평 타이밍의 한계, 변동성 목표화 |
| G4 | **강한 상승장에서 지수에 뒤진다 (현금 과다)** | OLD 평균 투자 비율 약 15%, 최근 3년 +98.5% vs 지수 +107.6%. 현금 → 지수 단순 덮어쓰기는 실패(−54%) | 자산배분·절대 모멘텀·현금 활용 |
| G5 | **횡보·하락장에서 추세형은 0%** | N1 횡보 0%, 하락 +0.4% | 단기 평균회귀(검증된 형태) |
| G6 | **소수 대박 의존** | N1 상위 10건이 이익의 161%, 승률 25% | 포지션 관리·피라미딩·분산 |
| G7 | **OLD(v5)의 비용·용량 민감도** | 슬리피지 상관 −0.65, 용량 약 5억 | 체결 비용 모델, 동시호가 실행 |
| G8 | **한국 시장 고유 데이터 부족** | 수급(외국인·기관)·신용잔고·공매도·업종 자료를 아직 쓰지 못함 | 국내 데이터 수집, 한국 시장 실증 |
| G9 | **여러 전략을 묶는 이론이 약하다** | 혼합이 오히려 하위 5%를 악화. 상관이 낮아도 도움이 안 되는 경우 | 포트폴리오 구성·위험 예산 |
| G10 | **작은 표본의 머신러닝·통계** | 메타 라벨링 실패(신호 수백 개), DSR 미달 | 소표본 검정, 순열 검정 |
| G11 | **실전 심리** | 첫 주·첫 달 중앙 0%, 월 손실 확률 31% — 지루함과 조급함 | 트레이딩 심리·자기 코칭 |

## 2. 다음에 읽을 책 20권
- 교보문고·아마존에서 존재와 판본을 검색으로 확인했다(2026-12-08).
- 영문 원서의 한국어판 유무는 확인하지 못한 것이 많다. 교보문고에서 원제로 한 번 더 검색해 주세요. 번역본이 없으면 원서(PDF·EPUB)도 괜찮다.

| # | 책 | 저자·출판 | 메울 약점 | 왜 필요한가 |
|---|---|---|---|---|
| 1 | Testing and Tuning Market Trading Systems | Timothy Masters, Apress 2018 | G1·G10 | 이중 워크포워드, 파국적 낙폭 확률, 성과 하한 추정 (아론슨이 추천) |
| 2 | Permutation and Randomization Tests for Trading System Development | Timothy Masters, 2020 | G10 | 과최적화 조기 탐지, 운/실력 구분을 순열 검정으로 |
| 3 | Trading Evolved | Andreas Clenow, 2019 | G1 | 파이썬 백테스트 환경과 데이터 처리를 실무 수준으로 |
| 4 | Systematic Trading | Robert Carver, Harriman House 2015 | G3·G9 | 변동성 목표화, 여러 신호·전략 결합, 위험 예산 |
| 5 | Trading Systems and Methods (6판) | Perry Kaufman, Wiley 2019 | G5·G6 | 추세·평균회귀·청산·포지션 기법 백과사전 |
| 6 | Market Timing with Moving Averages | Valeriy Zakamulin, Palgrave 2017 | G3 | 이평 타이밍 규칙의 해부. 지연·위양성의 정량 분석 |
| 7 | Dual Momentum Investing | Gary Antonacci, McGraw-Hill 2014 | G4 | 절대+상대 모멘텀으로 현금 ↔ 주식 전환 |
| 8 | 거인의 포트폴리오 | 강환국, 2021 | G4·G9 | 한국 투자자 관점의 자산배분·마켓 타이밍 전략 23개 |
| 9 | Global Asset Allocation | Meb Faber, 2015 | G4 | 주요 자산배분 전략 비교, 비용의 중요성 |
| 10 | Trend Following (5판) | Michael Covel, Wiley 2017 | G6 | 추세 추종의 손익 구조(소수 대박)와 운용 사례 |
| 11 | Following the Trend (2판) | Andreas Clenow, Wiley 2023 | G6·G9 | 분산 추세 추종의 포지션 크기·포트폴리오 |
| 12 | Encyclopedia of Chart Patterns (3판) | Thomas Bulkowski, Wiley 2021 | G2 | 패턴별 실패율 통계(15만 표본). 돌파 실패·거품형 패턴 |
| 13 | Manias, Panics, and Crashes (7판) | Kindleberger·Aliber, Palgrave 2015 | G2·G3 | 거품의 형성과 붕괴 단계 |
| 14 | Short Term Trading Strategies That Work | Connors·Alvarez, 2008 | G5 | 상승 추세 속 단기 눌림 평균회귀 (데이터 마이닝 비판도 있으므로 검증 대상) |
| 15 | The Science of Algorithmic Trading and Portfolio Management | Robert Kissell, Academic Press 2013 | G7 | 시장 충격·거래비용 분석(TCA) 모델 |
| 16 | Machine Learning for Asset Managers | Marcos López de Prado, Cambridge 2020 | G10 | 소표본 ML, 군집, 포트폴리오 구성 |
| 17 | Active Portfolio Management (2판) | Grinold·Kahn, McGraw-Hill 2000 | G9 | 정보비율, 적극 운용의 기본 법칙, 위험 예산 |
| 18 | Investing Amid Low Expected Returns | Antti Ilmanen, Wiley 2022 | G4·G9 | 요인·타이밍·비용을 아우르는 기대수익 관점 |
| 19 | 파이썬을 이용한 퀀트 투자 포트폴리오 만들기 | 이현열, 제이펍 2023 | G1·G8 | 국내 주식 데이터 수집(재무·가격·업종)과 백테스트 |
| 20 | 메트릭 스튜디오 | 문병로, 김영사 2014 | G8 | 2000~2012 한국 상장 전 종목을 계량 분석한 한국 시장 실증 |

- 예비 후보: The Daily Trading Coach (Brett Steenbarger, Wiley 2009) → G11 심리.
- 아쉬운 점: 한국 수급(외국인·기관)·종가베팅을 다룬 **정식 출간 도서**는 검색으로 확인하지 못했다. 찾은 것은 대부분 크몽 전자책이었다. 교보문고에서 "수급", "외국인 기관 매매"로 직접 검색해 믿을 만한 책이 있으면 함께 주세요.

## 3. 책을 받으면 할 일 (예고)
1. G1: 데이터 점검 자동화 → **완료**(sim10/data_audit.py). 남은 일: 분할·합병 이벤트를 원천 데이터에서 보정.
2. G4·G3: 노출 보강 → **F4로 1차 시험 완료**(불채택, X4가 근접). Carver·Antonacci·Zakamulin을 읽은 뒤 2차 설계.
3. G2: 포물선 테마 회피 필터(급등 기울기·거래대금 과열) → N1·VCP에 시험한다.
4. G5: 단기 평균회귀를 OLD의 보완 부품으로 시험한다(한국 1·2단계의 실패 기록과 대조).
5. 모든 새 규칙은 F1처럼 사전 등록한 뒤 시뮬레이션한다.
