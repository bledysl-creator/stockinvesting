#!/bin/bash
# 수집이 모두 끝난 뒤: B 정리·검증 → C 분석(대조군 포함) → A0 보정 영향 (원래 DB vs KIS 보정). 출력 f16_after.log
cd /c/stockinvesting/sim10
until grep -q "A0 보정 데이터 종료" f16_runall.log 2>/dev/null; do sleep 60; done
F='Warn\|BODY\|UPW\|BREADTH\|nanmean\|rc = '
echo "== B 정리 $(date +%H:%M)"; python f16_b_parse.py 2>&1 | grep -v "$F"
echo "== C 분석 $(date +%H:%M)"; python f16_c_an.py 2>&1 | grep -v "$F\|Pandas4\|isfinite"
echo "== A0 영향 $(date +%H:%M)"
SIM_END=2026-12-18 SIM_KISOV=0 python f16_a0_impact.py run 2>&1 | grep -v "$F"
SIM_END=2026-12-18 SIM_KISOV=1 python f16_a0_impact.py run 2>&1 | grep -v "$F"
python f16_a0_impact.py cmp 2>&1 | grep -v "$F"
echo "== 끝 $(date +%H:%M)"
