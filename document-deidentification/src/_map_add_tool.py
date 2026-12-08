"""[관리자 치환표 추가] 검토에서 확인한 표기를 프로젝트의 _map_add.json에 넣는다(같은 회사의 변형은 같은 가명, 안 쓴 라벨 사용).
"""
import os, sys, json, glob, string
BASE = os.environ.get('DEID_BASE', r'C:\deid_workspace')
W = os.path.join(BASE, '작업기록')
proj = [p for p in glob.glob(os.path.join(W, sys.argv[1] + '*')) if os.path.isdir(p)]
assert len(proj) == 1, proj
wd = proj[0]
used = set()
for fn in ('_repl_map.json', '_map_add.json'):
    fp = os.path.join(wd, fn)
    if os.path.exists(fp):
        used |= {str(v).split(' ')[0] for v in json.load(open(fp, encoding='utf-8')).values()}
for fp in glob.glob(os.path.join(wd, '_repl_map.s*.json')):
    used |= {str(v).split(' ')[0] for v in json.load(open(fp, encoding='utf-8')).values()}
ap = os.path.join(wd, '_map_add.json')
add = json.load(open(ap, encoding='utf-8')) if os.path.exists(ap) else {}
mp = json.load(open(os.path.join(wd, '_repl_map.json'), encoding='utf-8'))
labels = ['회사Z' + c for c in string.ascii_uppercase] + ['회사Y' + c for c in string.ascii_uppercase]
for grp in sys.argv[2:]:
    words = [w.strip() for w in grp.split('|') if w.strip()]
    lab = next((add.get(w) or mp.get(w) for w in words if add.get(w) or mp.get(w)), None)
    if lab is None:
        lab = next((l for l in labels if l not in used), None)
        if lab is None:
            import mapfix as _M
            lab = _M._next_label('회사', used)
        used.add(lab)
    for w in words:
        if w not in mp and w not in add:
            add[w] = lab
    print(os.path.basename(wd)[:30], lab, '<-', len(words), 'forms')
tmp = ap + '.tmp'
json.dump(add, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
os.replace(tmp, ap)
