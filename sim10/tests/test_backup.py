"""backup_data: 오늘 폴더에 5개 파일 복사, 최근 5일만 남김 (임시 폴더, 실제 자료 안 건드림)"""
import os as _os; _H = _os.path.dirname(_os.path.abspath(__file__)); _SIM = _os.path.dirname(_H); _ROOT = _os.path.dirname(_SIM)
import sys, os, tempfile, datetime as dt
sys.path.insert(0, _SIM); sys.path.insert(0, _os.path.join(_ROOT, 'tools')); os.chdir(_SIM)
import live_run as L
src = tempfile.mkdtemp(); live = tempfile.mkdtemp(); L.HERE = src; L.LIVE = live
for f in L.BACKUP_FILES: open(os.path.join(src, f), 'wb').write(f.encode() * 10)
ok = True
for day in range(20, 29):
    L.now = lambda day=day: dt.datetime(2026, 12, day, 16, 10); d = L.backup_data()
kept = sorted(os.listdir(os.path.join(live, 'backup')))
good = kept == [f'202612{x}' for x in range(24, 29)]; ok &= good; print('PASS' if good else 'FAIL', '최근 5일만 남김', kept)
files = sorted(os.listdir(d)); good = files == sorted(L.BACKUP_FILES) and open(os.path.join(d, 'prices10.pkl'), 'rb').read() == b'prices10.pkl' * 10
ok &= good; print('PASS' if good else 'FAIL', '5개 파일 내용 그대로 복사', files)
print(chr(10) + ('ALL PASS' if ok else 'SOME FAIL'))
