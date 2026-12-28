"""데몬 안전장치 회귀 시험 전부 실행: python sim10/tests/run_all.py  (가짜 시계·계좌, 실제 주문·파일·KIS 호출 없음)
live_run.py · tools/manual_order.py 를 고친 뒤 데몬 재시작 전에 돌린다."""
import subprocess, sys, os, glob
H = os.path.dirname(os.path.abspath(__file__)); bad = 0
for f in sorted(glob.glob(os.path.join(H, 'test_*.py'))):
    r = subprocess.run([sys.executable, f], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
    out = r.stdout + r.stderr; fails = [l for l in out.splitlines() if l.startswith('FAIL')]
    good = r.returncode == 0 and not fails and ('ALL PASS' in out or 'PASS' in out)
    bad += not good; print('OK  ' if good else 'FAIL', os.path.basename(f), *(fails or ([out[-600:]] if not good else [])))
print('\n전부 통과' if not bad else f'\n{bad}개 실패'); sys.exit(1 if bad else 0)
