import sys, glob, re
pat, rx = sys.argv[1], sys.argv[2]
f = [x for x in glob.glob('C:/stockinvesting/Reference/'+__import__('os').environ.get('REF','3')+'/txt/*.txt') if pat.lower() in x.lower()][0]
t = open(f, encoding='utf-8').read()
parts = re.split(r'\n\[\[[ps](\d+)\]\]\n', t)
sys.stdout.reconfigure(encoding='utf-8')
for i in range(1, len(parts), 2):
    for m in re.finditer(rx, parts[i+1]):
        s = parts[i+1][max(0,m.start()-60):m.end()+60].replace('\n',' ')
        print(parts[i], '|', s)
