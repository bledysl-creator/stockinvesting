#!/bin/bash
# F16 야간 수집: A0(진행 중) 끝나길 기다린 뒤 A1 → B(공매도·프로그램·신용) → C 대조군. 각 단계 로그 f16_*.log
cd /c/stockinvesting/sim10
until grep -qE "표본|Traceback|Error" f16_a0.log 2>/dev/null; do sleep 30; done; echo "A0 종료 $(date +%H:%M)"
python f16_a1_fetch.py > f16_a1_fetch.log 2>&1; echo "A1 수집 종료 $(date +%H:%M) $(tail -1 f16_a1_fetch.log)"
python f16_b_fetch.py short > f16_b_short.log 2>&1; echo "B 공매도 종료 $(date +%H:%M) $(tail -1 f16_b_short.log)"
python f16_b_fetch.py prog > f16_b_prog.log 2>&1; echo "B 프로그램 종료 $(date +%H:%M) $(tail -1 f16_b_prog.log)"
python f16_b_fetch.py credit 400 > f16_b_credit.log 2>&1; echo "B 신용 종료 $(date +%H:%M) $(tail -1 f16_b_credit.log)"
echo "전체 수집 종료 $(date +%H:%M)"
