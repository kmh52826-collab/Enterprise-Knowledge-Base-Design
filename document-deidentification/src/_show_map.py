"""[치환표 보기] 치환표를 가명 유형별로 묶어 짧게 보여 준다.
"""
import os, sys, json, re, collections
BASE = os.environ.get('DEID_BASE', r'C:\deid_workspace')
proj = sys.argv[1]
lim = int(sys.argv[2]) if len(sys.argv) > 2 else 15
m = json.load(open(os.path.join(BASE, '작업기록', proj, '_repl_map.json'), encoding='utf-8'))
g = collections.defaultdict(list)
for k, v in m.items():
    g[re.sub(r'[A-Z]+$|\d+$', '', v) or v].append((v, k))
print('total', len(m), {t: len(x) for t, x in g.items()})
for t, xs in sorted(g.items()):
    xs.sort()
    print('##', t, len(xs))
    print('  ' + ' | '.join('%s=%s' % (k[:40], v) for v, k in xs[:lim]) + (' ...' if len(xs) > lim else ''))
