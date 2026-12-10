"""epub 본문의 이미지(수식·표·그림)를 제자리에서 텍스트로: 수식 = RapidLaTeXOCR, 표·그림 = RapidOCR.
사용: .ocrenv python epub_imgocr.py EPUB OUT.txt"""
import sys, re, zipfile, posixpath, io, numpy as np
from bs4 import BeautifulSoup
from rapidocr import RapidOCR
from rapid_latex_ocr import LaTeXOCR
from PIL import Image
src, out = sys.argv[1], sys.argv[2]
z = zipfile.ZipFile(src); ocr = RapidOCR(); tex = LaTeXOCR(); cache = {}
cont = BeautifulSoup(z.read('META-INF/container.xml'), 'xml'); opf = cont.find('rootfile')['full-path']; base = posixpath.dirname(opf)
o = BeautifulSoup(z.read(opf), 'xml'); man = {i['id']: i['href'] for i in o.find_all('item')}
def bad(t): return len(t) > 400 or t.count('\begin{array}') > 2 or t.count('{{}}') > 3
def conv(path):
    if path in cache: return cache[path]
    try: b = z.read(path)
    except KeyError: return ''
    im = Image.open(io.BytesIO(b)).convert('RGB'); w, h = im.size; name = path.split('/')[-1]
    eq = re.match(r'(eq|e\d|EQ|fe)', name) and h < 260
    if eq:
        try: t = tex(b)[0]
        except Exception: t = ''
        r = f' $${t}$$ ' if t and not bad(t) else f' [수식 이미지: {name}] '
    else:
        rr = ocr(np.array(im)); tx = list(rr.txts) if rr.txts is not None else []
        r = f'\n[{"표" if name.startswith(("tab", "t")) else "그림"} {name}] ' + ' | '.join(tx) + '\n'
    cache[path] = r; return r
parts = []; n = 0
for k, ir in enumerate(o.find('spine').find_all('itemref')):
    h = man.get(ir['idref'])
    if not h: continue
    fp = posixpath.normpath(posixpath.join(base, h.split('#')[0]))
    try: s = BeautifulSoup(z.read(fp), 'html.parser')
    except KeyError: continue
    for img in s.find_all('img'):
        p = posixpath.normpath(posixpath.join(posixpath.dirname(fp), img.get('src', ''))); img.replace_with(conv(p)); n += 1
    parts.append(f'\n[[s{k}]]\n' + s.get_text('\n'))
    print(k, n, flush=True)
txt = re.sub(r'\n\s*\n+', '\n\n', ''.join(parts)); open(out, 'w', encoding='utf-8').write(txt)
print('done', len(txt), '이미지', n, '수식 실패', txt.count('[수식 이미지'))
