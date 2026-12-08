"""[처리 대상 선별] 완전 중복(SHA-1 동일)은 하나만, 같은 문서의 이전 버전(이름 정규화로 묶고 본문 유사도 ≥ 0.95)은 제외 목록(_select.json)으로.
"""
import os, re, sys, json, hashlib, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import processors as P

BASE = os.environ.get('DEID_BASE', r'C:\deid_workspace')
SIM_MIN = 0.95

OLD_DIR = re.compile(r'(^|[\\/])(old|구버전|이전|삭제|백업|backup|bak|수정전|폐기|archive)([\\/]|$)', re.I)
PREFIX = re.compile(r'^(?:삭제_|수정전_|「반출」|\[반출\]|반출_|사본\s*-\s*|copy of\s+)+', re.I)
OBSOLETE = re.compile(r'^(?:「반출」|\[반출\]|반출_)?(?:삭제_|수정전_)')
NEWER = re.compile(r'수정본?|최종|final', re.I)
VER = re.compile(r'(?:ver\.?\s*|(?<![A-Za-z])(?:rev|v|r)\.?\s*)(\d+(?:\.\d+)*)', re.I)
DATE = re.compile(r'(?<!\d)(20\d{2})[\.\-_]?(0[1-9]|1[0-2])[\.\-_]?([0-3]\d)(?!\d)|(?<!\d)(\d{2})(0[1-9]|1[0-2])([0-3]\d)(?!\d)')
NOISE = re.compile(r'수정본|수정|최종|final|new|old|복사본|사본|draft|초안|\(\d+\)', re.I)
FAMILY = {'.doc': 'doc', '.docx': 'doc', '.docm': 'doc', '.xls': 'xls', '.xlsx': 'xls', '.xlsm': 'xls',
          '.ppt': 'ppt', '.pptx': 'ppt', '.pptm': 'ppt', '.pdf': 'pdf'}
READABLE = {'.docx', '.docm', '.xlsx', '.xlsm', '.pptx', '.pptm', '.pdf'}

def sha1(path):
    h = hashlib.sha1()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()

def norm_name(rel):
    stem = os.path.splitext(os.path.basename(rel))[0]
    s = PREFIX.sub('', stem)
    s = VER.sub(' ', s); s = DATE.sub(' ', s); s = NOISE.sub(' ', s)
    s = re.sub(r'[\s_\-\.\(\)\[\]]+', '', s).lower()
    return s if len(s) >= 4 else None

def version_of(rel):
    m = VER.findall(os.path.basename(rel))
    return tuple(int(x) for x in m[-1].split('.')) if m else ()

def date_of(rel):
    m = DATE.findall(os.path.basename(rel))
    if not m: return ''
    a = m[-1]
    return ''.join(a[:3]) if a[0] else '20' + ''.join(a[3:])

def text_of(path, ext):
    try:
        if ext == '.pdf': return P.extract_pdf_text(path, max_pages=30) or ''
        return P.extract_office_text(path) or ''
    except Exception:
        return ''

def similarity(a, b):
    ta = collections.Counter(re.findall(r'\w+', a.lower())); tb = collections.Counter(re.findall(r'\w+', b.lower()))
    na, nb = sum(ta.values()), sum(tb.values())
    if not na or not nb: return None
    return 2 * sum((ta & tb).values()) / (na + nb)

def main():
    proj = sys.argv[1]
    root = os.path.join(BASE, '1.원본', proj)
    files = []
    for dp, dn, fn in os.walk(root):
        for f in fn:
            fp = os.path.join(dp, f); r = os.path.relpath(fp, root)
            try: mt = os.path.getmtime(fp)
            except OSError: mt = 0
            stem = os.path.splitext(f)[0]
            files.append({'rel': r, 'path': fp, 'ext': os.path.splitext(f)[1].lower(), 'mtime': mt,
                          'old': bool(OLD_DIR.search(os.path.dirname(r)) or OBSOLETE.search(stem)),
                          'newer': bool(NEWER.search(PREFIX.sub('', stem)))})
    out = {}

    # 1) 완전 중복
    by_hash = collections.defaultdict(list)
    for x in files:
        try: by_hash[sha1(x['path'])].append(x)
        except OSError: pass
    for grp in by_hash.values():
        if len(grp) < 2: continue
        grp.sort(key=lambda x: (not x['old'], x['mtime'], -len(x['rel'])), reverse=True)
        for x in grp[1:]:
            out[x['rel']] = '완전 중복(남긴 파일: %s)' % grp[0]['rel']

    # 2) 이전 버전
    groups = collections.defaultdict(list)
    for x in files:
        if x['rel'] in out or x['ext'] not in FAMILY: continue
        k = norm_name(x['rel'])
        # [보완] 같은 폴더(또는 그 안의 old/이전 폴더) 안에서만 이전 버전으로 본다. 다른 사업장·차수 폴더의 비슷한 문서는 별개 산출물
        eff_dir = OLD_DIR.sub(r'\1', os.path.dirname(x['rel'])).rstrip('\\/').lower()
        if k: groups[(FAMILY[x['ext']], k, eff_dir)].append(x)
    ver_lines = []
    for grp in groups.values():
        if len(grp) < 2: continue
        grp.sort(key=lambda x: (not x['old'], version_of(x['rel']), date_of(x['rel']), x['newer'], x['mtime']), reverse=True)
        latest = grp[0]
        if latest['ext'] not in READABLE: continue
        lt = text_of(latest['path'], latest['ext'])
        for x in grp[1:]:
            if x['ext'] not in READABLE: continue
            sim = similarity(lt, text_of(x['path'], x['ext']))
            if sim is not None and sim >= SIM_MIN:
                out[x['rel']] = '이전 버전(유사도 %.2f, 최신본: %s)' % (sim, latest['rel'])
                ver_lines.append('%.2f  %s  →  %s' % (sim, x['rel'], latest['rel']))

    wd = os.path.join(BASE, '작업기록', proj); os.makedirs(wd, exist_ok=True)
    with open(os.path.join(wd, '_select.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    cnt = collections.Counter(v.split('(')[0] for v in out.values())
    print('[select] 전체 %d개 / 제외 %d개 %s' % (len(files), len(out), dict(cnt)))
    for l in ver_lines[:15]:
        print('  ' + l)
    if len(ver_lines) > 15:
        print('  ... 외 %d건 (_select.json 참고)' % (len(ver_lines) - 15))

if __name__ == '__main__':
    main()
