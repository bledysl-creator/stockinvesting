"""스캔 PDF → RapidOCR (중·영·숫자) 쪽별 텍스트. 사용: .ocrenv python ocr_rapid.py PDF OUTDIR [시작 끝]"""
import sys, os, pymupdf, numpy as np
from rapidocr import RapidOCR
pdf, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
d = pymupdf.open(pdf); a = int(sys.argv[3]) if len(sys.argv) > 3 else 0; b = int(sys.argv[4]) if len(sys.argv) > 4 else len(d)
eng = RapidOCR()
for i in range(a, b):
    fn = os.path.join(out, f'p{i+1:04d}.txt')
    if os.path.exists(fn): continue
    pm = d[i].get_pixmap(dpi=200); img = np.frombuffer(pm.samples, np.uint8).reshape(pm.h, pm.w, pm.n)[:, :, :3]
    r = eng(img)
    if r.txts is None: open(fn, 'w', encoding='utf-8').write(''); continue
    # 줄 정렬: y 중심 → x
    items = sorted(zip(r.boxes, r.txts, r.scores), key=lambda t: (round(np.mean(t[0][:, 1]) / 18), np.min(t[0][:, 0])))
    lines, cur, cy = [], [], None
    for bx, tx, sc in items:
        y = np.mean(bx[:, 1])
        if cy is not None and abs(y - cy) > 14: lines.append(' '.join(cur)); cur = []
        cur.append(tx); cy = y
    if cur: lines.append(' '.join(cur))
    open(fn, 'w', encoding='utf-8').write('\n'.join(lines))
    if i % 20 == 0: print(i + 1, flush=True)
