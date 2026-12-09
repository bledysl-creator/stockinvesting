import sys, glob, re
pat, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
mx = int(sys.argv[4]) if len(sys.argv) > 4 else 60000
f = [x for x in glob.glob('C:/stockinvesting/Reference/'+__import__('os').environ.get('REF','3')+'/txt/*.txt') if pat.lower() in x.lower()][0]
t = open(f, encoding='utf-8').read()
parts = re.split(r'\n\[\[[ps](\d+)\]\]\n', t)
out = []
for i in range(1, len(parts), 2):
    n = int(parts[i])
    if a <= n <= b:
        s = parts[i+1]
        s = re.sub(r'-\n(?=[a-z])', '', s); s = re.sub(r'(?<![.:!?])\n(?!\n)', ' ', s); s = re.sub(r'[ \t]+', ' ', s)
        out.append(f'<{n}> ' + s.strip())
o = '\n'.join(out)
sys.stdout.reconfigure(encoding='utf-8')
print(o[:mx]); print(f'\n[len {len(o)}]')
