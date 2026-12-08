"""[잘못 들어간 키 되돌리기] 일반어가 사람·회사 키로 들어가 과잉 치환된 경우: 키를 _map_remove.json에 넣고 영향받은 결과만 재처리하게 한다.
"""
import os, sys, re, json, glob, zipfile, shutil, time
BASE = os.environ.get('DEID_BASE', r'C:\deid_workspace')
W = os.path.join(BASE, '작업기록'); DEID = os.path.join(BASE, '2.작업중'); ORIG = os.path.join(BASE, '1.원본')
pref, key = sys.argv[1], sys.argv[2]
apply = '--apply' in sys.argv
wd = [p for p in glob.glob(os.path.join(W, pref + '*')) if os.path.isdir(p)][0]; proj = os.path.basename(wd)
st = json.load(open(os.path.join(wd, '_state.json'), encoding='utf-8'))
mp = st['map']
lab = mp.get(key)
if lab is None:
    try:
        lab = json.load(open(os.path.join(wd, '_repl_map.json'), encoding='utf-8')).get(key)
    except Exception:
        pass
print(proj, 'key', key, 'label', lab)
others = [k for k, v in mp.items() if v == lab and k != key]
if others:
    print('  같은 대체명을 쓰는 다른 키(결과 글자로는 구분 불가 — 원본 글자 기준만 사용):', others[:5])


def office_text(p):
    out = []
    try:
        z = zipfile.ZipFile(p)
        for n in z.namelist():
            if n.endswith('.xml'):
                out.append(re.sub(r'<[^>]+>', '', z.read(n).decode('utf-8', 'ignore')))
    except Exception:
        pass
    return '\n'.join(out)


def pdf_text(p):
    try:
        import pymupdf as fitz
        d = fitz.open(p)
        t = '\n'.join(pg.get_text() for pg in d)
        d.close()
        return t
    except Exception:
        return ''


hits = []
for rp, rec in st['files'].items():
    if rec.get('status') != 'done':
        continue
    dst = os.path.join(DEID, proj, rec.get('dst_rel') or rp)
    e = os.path.splitext(dst)[1].lower()
    hit = False
    if lab and not others and os.path.exists(dst):
        t = office_text(dst) if e in ('.docx', '.xlsx', '.pptx', '.docm', '.xlsm', '.pptm', '.zip') else pdf_text(dst) if e == '.pdf' else ''
        if re.search(re.escape(lab) + r'(?![A-Z])', t):
            hit = True
    if not hit:
        src = os.path.join(ORIG, proj, rp)
        e0 = os.path.splitext(src)[1].lower()
        if os.path.exists(src):
            t0 = office_text(src) if e0 in ('.docx', '.xlsx', '.pptx', '.docm', '.xlsm', '.pptm') else pdf_text(src) if e0 == '.pdf' else ''
            if key in t0:
                hit = True
    if hit:
        hits.append((rp, dst))
print('  다시 처리할 파일', len(hits))
for rp, _ in hits[:8]:
    print('   ', rp[-90:])
if apply:
    rmp = os.path.join(wd, '_map_remove.json')
    rm = json.load(open(rmp, encoding='utf-8')) if os.path.exists(rmp) else []
    if key not in rm:
        rm.append(key)
    json.dump(rm, open(rmp, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    shutil.copy2(os.path.join(wd, '_state.json'), os.path.join(wd, '_state.before_reprocess_%s.json' % time.strftime('%H%M%S')))
    for rp, dst in hits:
        st['files'].pop(rp, None)
        try:
            if os.path.exists(dst) and os.path.abspath(dst).lower().startswith(os.path.abspath(os.path.join(DEID, proj)).lower() + os.sep):
                os.remove(dst)
        except OSError:
            pass
    mp.pop(key, None)
    json.dump(st, open(os.path.join(wd, '_state.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    try:
        m2 = json.load(open(os.path.join(wd, '_repl_map.json'), encoding='utf-8')); m2.pop(key, None)
        json.dump(m2, open(os.path.join(wd, '_repl_map.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass
    print('  적용: 기록 %d개 지움, 키 제거 목록에 추가' % len(hits))
