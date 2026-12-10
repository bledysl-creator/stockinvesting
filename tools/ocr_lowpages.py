"""PDF에서 글자 층이 거의 없는 쪽만 RapidOCR. 사용: .ocrenv python ocr_lowpages.py PDF OUT.txt"""
import sys, pymupdf, numpy as np
from rapidocr import RapidOCR
d = pymupdf.open(sys.argv[1]); eng = RapidOCR(); out = []
for i, p in enumerate(d):
    if len(p.get_text().strip()) >= 80: continue
    pm = p.get_pixmap(dpi=200); img = np.frombuffer(pm.samples, np.uint8).reshape(pm.h, pm.w, pm.n)[:, :, :3]
    r = eng(img); tx = list(r.txts) if r.txts is not None else []
    out.append(f'[[p{i+1} OCR]] ' + ' | '.join(tx))
open(sys.argv[2], 'w', encoding='utf-8').write('\n'.join(out)); print('done', len(out))
