import sys, glob, re
pat, rx, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
occ = int(sys.argv[4]) if len(sys.argv) > 4 else 1
f = [x for x in glob.glob('C:/stockinvesting/Reference/'+__import__('os').environ.get('REF','3')+'/txt/*.txt') if pat.lower() in x.lower()][0]
t = open(f, encoding='utf-8').read()
ms = list(re.finditer(rx, t))
sys.stdout.reconfigure(encoding='utf-8')
if len(ms) < occ: print('nf', len(ms)); sys.exit()
s = t[ms[occ-1].start(): ms[occ-1].start()+n]
s = re.sub(r'-\n(?=[a-z])', '', s); s = re.sub(r'(?<![.:!?])\n(?!\n)', ' ', s); s = re.sub(r'[ \t]+', ' ', s); s = re.sub(r'\n\s*\n+', '\n', s)
print(s)
