# stockinvesting — 차트 매매 학습 & 시뮬레이션

차트 매매 서적 10권을 학습해 매수·매도 타이밍 규칙을 만들고, 12년 백테스트와 1년 코스피50 시뮬레이션(50회)으로 검증한 기록입니다.

**📊 대시보드:** https://bledysl-creator.github.io/stockinvesting/ (GitHub Pages, `docs/`)

## 결과 요약 (2025-12-05 ~ 2026-12-04, 시드 5,000만원)
| | 1년 | 전반기 | 후반기 | MDD |
|---|---|---|---|---|
| MY 매매법 "종가 돌파 확정 베팅" | **+77.1%** | +83.0% | −3.3% | −15.7% |
| 코스피 보유 | +27.8% | +110.7% | −39.3% | |

- 대형주 수익은 야간(종가→익일 시가)에 발생, 장중 초단타는 구조적으로 손실
- MY 매매법: 지수 > 20일선일 때만, 종가 돌파 확정 종목을 종가 매수 → 다음 날 시가 전량 매도, 동시 3종목

## 구성
| 폴더 | 내용 |
|---|---|
| `docs/` | 대시보드 (index.html + data.json) |
| `knowledge/` | 룰북(00_RULEBOOK.md), 시뮬레이션 보고서, 12년 백테스트 코드 |
| `sim/` | 1년 시뮬레이션 엔진·전략·50회 결과 (`export_dashboard.py`로 대시보드 데이터 생성) |
| `tools/` | 국장 데이터 통합 로더 `krx_data.py` (네이버·다음·FDR·야후) |

## 재현
```bash
pip install pandas numpy requests matplotlib finance-datareader
python sim/data.py              # 가격 데이터 다운로드 → sim/prices.pkl
python sim/round1.py            # ~ round4.py
python sim/export_dashboard.py  # docs/data.json 갱신
```

> 학습·연구 기록이며 투자 권유가 아닙니다. 책 원본과 책 요약 노트는 저작권 때문에 포함하지 않았습니다.
