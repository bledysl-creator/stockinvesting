import sys, os, re, zipfile, posixpath
import pymupdf
from bs4 import BeautifulSoup
src, dst = sys.argv[1], sys.argv[2]
os.makedirs(dst, exist_ok=True)
def short(n):
    return re.sub(r'\s*\(z-library.*$', '', os.path.splitext(n)[0])[:60].strip()
for f in sorted(os.listdir(src)):
    p = os.path.join(src, f)
    if not os.path.isfile(p): continue
    out = os.path.join(dst, short(f) + '.txt')
    if f.lower().endswith('.pdf'):
        d = pymupdf.open(p); parts=[]
        for i, pg in enumerate(d):
            parts.append(f'\n[[p{i+1}]]\n' + pg.get_text())
        txt = ''.join(parts); n = len(d)
    elif f.lower().endswith('.epub'):
        z = zipfile.ZipFile(p)
        cont = BeautifulSoup(z.read('META-INF/container.xml'), 'xml')
        opf = cont.find('rootfile')['full-path']; base = posixpath.dirname(opf)
        o = BeautifulSoup(z.read(opf), 'xml')
        man = {i['id']: i['href'] for i in o.find_all('item')}
        parts=[]
        for k, ir in enumerate(o.find('spine').find_all('itemref')):
            h = man.get(ir['idref']);
            if not h: continue
            fp = posixpath.normpath(posixpath.join(base, h.split('#')[0]))
            try: html = z.read(fp)
            except KeyError: continue
            s = BeautifulSoup(html, 'html.parser')
            parts.append(f'\n[[s{k}]]\n' + s.get_text('\n'))
        txt = re.sub(r'\n\s*\n+', '\n\n', ''.join(parts)); n = len(parts)
    else: continue
    open(out, 'w', encoding='utf-8').write(txt)
    print(f'{len(txt):>9} chars  {n:>4} units  {short(f)}')
