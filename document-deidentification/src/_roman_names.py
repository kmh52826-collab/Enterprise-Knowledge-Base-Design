"""[로마자 이름 보강] 한글 이름 키의 로마자 표기 후보(성 표기표 × 음절 표기)를 원본에서 찾아 같은 가명으로 치환표에 추가한다.
"""
import os, sys, re, json, glob, zipfile, itertools
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

INIT = [['g', 'k'], ['kk', 'gg', 'k'], ['n'], ['d', 't'], ['tt', 'dd'], ['r', 'l', 'n'], ['m'], ['b', 'p'], ['pp', 'bb'],
        ['s', 'sh'], ['ss', 's'], [''], ['j', 'ch', 'z'], ['jj', 'tch'], ['ch', 'c'], ['k'], ['t'], ['p'], ['h']]
MED = [['a'], ['ae', 'ai'], ['ya'], ['yae'], ['eo', 'u', 'o'], ['e'], ['yeo', 'yu', 'yo'], ['ye'], ['o', 'oh'], ['wa'], ['wae'],
       ['oe', 'oi', 'wae'], ['yo'], ['u', 'oo', 'woo'], ['wo', 'weo'], ['we'], ['wi', 'wee'], ['yu', 'yoo'], ['eu', 'u'],
       ['ui', 'eui', 'ee', 'i'], ['i', 'ee']]
FIN = [[''], ['k', 'g'], ['k'], ['k'], ['n'], ['n'], ['n'], ['t', 'd'], ['l', 'r'], ['k'], ['m'], ['l'], ['l'], ['l'], ['p'],
       ['l'], ['m'], ['p', 'b'], ['p'], ['t', 's'], ['t'], ['ng'], ['t'], ['t'], ['k'], ['t'], ['p'], ['t']]
SUR = {
    '김': 'kim gim ghim', '이': 'lee yi rhee ri rhie lie', '박': 'park pak bak bahk', '최': 'choi choe choy',
    '정': 'jung jeong chung joung jeung cheong chong jong', '강': 'kang gang', '조': 'cho jo joe choh', '윤': 'yoon yun youn',
    '장': 'jang chang', '임': 'lim im yim rim', '한': 'han', '오': 'oh o', '서': 'seo suh so sur', '신': 'shin sin shinn',
    '권': 'kwon gwon', '황': 'hwang', '안': 'ahn an', '송': 'song', '유': 'yoo yu you ryu', '류': 'ryu yoo yu ryoo lyu',
    '홍': 'hong', '전': 'jeon jun chun cheon jon', '고': 'ko go koh', '문': 'moon mun', '양': 'yang', '손': 'son sohn',
    '배': 'bae pae', '백': 'baek paik baik back paek', '허': 'heo huh hur her', '남': 'nam', '노': 'noh roh no ro', '하': 'ha',
    '곽': 'kwak gwak', '성': 'sung seong song', '차': 'cha', '주': 'joo ju chu', '우': 'woo wu', '민': 'min', '나': 'na ra',
    '진': 'jin chin', '지': 'ji jee chi', '엄': 'eom um uhm', '채': 'chae chai', '원': 'won', '방': 'bang pang',
    '공': 'gong kong', '현': 'hyun hyeon', '변': 'byeon byun pyun byon pyeon', '염': 'yeom yum youm', '여': 'yeo yoh',
    '도': 'do doh', '석': 'seok suk sok', '설': 'seol sul sol', '마': 'ma', '길': 'gil kil', '표': 'pyo pyoh',
    '명': 'myung myeong', '기': 'ki gi', '반': 'ban pan', '왕': 'wang', '옥': 'ok ock', '육': 'yuk yook', '맹': 'maeng',
    '탁': 'tak tahk', '국': 'kook guk kuk', '연': 'yeon yun youn', '예': 'ye yea', '심': 'shim sim', '함': 'ham',
    '천': 'cheon chun', '구': 'koo gu ku goo', '봉': 'bong', '경': 'kyung gyeong kyeong', '소': 'so', '위': 'wi wee',
    '금': 'keum geum', '편': 'pyeon pyun', '용': 'yong', '선': 'sun seon', '제': 'je jae', '모': 'mo', '인': 'in',
    '형': 'hyung hyeong', '태': 'tae', '라': 'ra la', '피': 'pi pee', '감': 'kam gam', '어': 'eo uh', '추': 'choo chu',
    '음': 'eum', '빈': 'bin', '단': 'dan', '사': 'sa', '시': 'si shi', '범': 'beom bum', '견': 'kyeon gyeon', '당': 'dang',
}


def syl_alts(ch):
    c = ord(ch) - 0xAC00
    if not 0 <= c < 11172:
        return None
    L, V, T = c // 588, (c % 588) // 28, c % 28
    return sorted({i + m + f for i, m, f in itertools.product(INIT[L], MED[V], FIN[T])}, key=len, reverse=True)


def name_regex(k):
    if not re.fullmatch(r'[가-힣]{3}', k):
        return None
    s = SUR.get(k[0], ' '.join(syl_alts(k[0]))).split()
    a1, a2 = syl_alts(k[1]), syl_alts(k[2])
    sur = '(?:%s)' % '|'.join(sorted(set(s), key=len, reverse=True))
    giv = '(?:%s)[\\-\\s]?(?:%s)' % ('|'.join(a1), '|'.join(a2))
    body = '(?i:%s[\\s\\xa0]{1,3}%s|%s[\\s\\xa0]{0,2},?[\\s\\xa0]{1,3}%s)' % (giv, sur, sur, giv)
    return re.compile(r'(?<![A-Za-z])' + body + r'(?![a-z])')


def texts_of(path):
    e = os.path.splitext(path)[1].lower()
    out = []
    try:
        if e in ('.docx', '.docm', '.xlsx', '.xlsm', '.pptx', '.pptm'):
            z = zipfile.ZipFile(path)
            for n in z.namelist():
                if n.endswith('.xml') and not n.startswith(('customXml', 'docProps/custom')):
                    out.append(re.sub(r'<[^>]+>', ' ', z.read(n).decode('utf-8', 'replace')))
        elif e == '.zip':
            z = zipfile.ZipFile(path)
            for zi in z.infolist():
                if os.path.splitext(zi.filename)[1].lower() in ('.docx', '.xlsx', '.pptx', '.docm', '.xlsm') and zi.file_size < 80_000_000:
                    import io
                    zz = zipfile.ZipFile(io.BytesIO(z.read(zi)))
                    for n in zz.namelist():
                        if n.endswith('.xml'):
                            out.append(re.sub(r'<[^>]+>', ' ', zz.read(n).decode('utf-8', 'replace')))
        elif e == '.pdf':
            import pymupdf as fitz
            doc = fitz.open(path)
            for i, pg in enumerate(doc):
                if i >= 3000:
                    break
                out.append(pg.get_text())
            doc.close()
        elif e in ('.txt', '.csv', '.log', '.xml', '.htm', '.html', '.json', '.ini', '.cfg', '.sql'):
            b = open(path, 'rb').read(30_000_000)
            for enc in ('utf-8', 'cp949', 'utf-16'):
                try:
                    out.append(b.decode(enc)); break
                except Exception:
                    pass
    except Exception:
        pass
    return out


def scan(proj, log=print):
    import run_project as R
    st = R.load_state(proj)
    mp = dict(st.get('map') or {})
    # 조각 처리 중이면 조각 치환표에만 있는 사람 키도(합칠 때 조각 대체명 그대로 들어감)
    for sf in glob.glob(os.path.join(R.WORK, proj, '_state.s*.json')):
        if sf.endswith('.merged.json'):
            continue
        try:
            for k, v in (json.load(open(sf, encoding='utf-8')).get('map') or {}).items():
                mp.setdefault(k, v)
        except Exception:
            pass
    rm = R.removed_keys(proj)
    people = {k: v for k, v in mp.items() if v.startswith('담당자') and k not in rm and re.fullmatch(r'[가-힣]{3}', k)}
    pats = [(k, v, name_regex(k)) for k, v in people.items()]
    pats = [x for x in pats if x[2]]
    if not pats:
        log('[roman] %s people=0' % proj[:30])
        return {}
    big = re.compile('|'.join('(?:%s)' % rx.pattern for _, _, rx in pats))
    mpl = {x.lower() for x in mp}
    found = {}
    root = os.path.join(R.ORIG, proj)
    conv = getattr(R, '_conv_cache_path', None)
    nf = 0
    for dp, _, fs in os.walk(root):
        for f in fs:
            p = os.path.join(dp, f)
            ts = texts_of(p)
            if conv and os.path.splitext(f)[1].lower() in ('.doc', '.xls', '.ppt'):
                try:
                    cp = conv(proj, os.path.relpath(p, root))
                    if cp and os.path.exists(cp):
                        ts += texts_of(cp)
                except Exception:
                    pass
            nf += 1
            for t in ts:
                for m in big.finditer(t):
                    s = re.sub(r'[\s\xa0]+', ' ', m.group(0)).strip()
                    if s in found or s.lower() in mpl:
                        continue
                    for k, v, rx in pats:
                        if rx.fullmatch(m.group(0)) or rx.search(m.group(0)):
                            found[s] = (k, v, os.path.relpath(p, root))
                            break
    log('[roman] %s files=%d people=%d found=%d' % (proj[:30], nf, len(pats), len(found)))
    return found


def apply(proj, found):
    import run_project as R
    ap = os.path.join(R.WORK, proj, '_map_add.json')
    add = json.load(open(ap, encoding='utf-8')) if os.path.exists(ap) else {}
    n = 0
    for s, (k, v, _) in found.items():
        if s not in add:
            add[s] = v; n += 1
    if n:
        tmp = ap + '.tmp'
        json.dump(add, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        os.replace(tmp, ap)
    return n


if __name__ == '__main__':
    import run_project as R
    pref = sys.argv[1]
    proj = os.path.basename([d for d in glob.glob(os.path.join(R.ORIG, pref + '*')) if os.path.isdir(d)][0])
    found = scan(proj)
    for s, (k, v, rel) in sorted(found.items()):
        print('  %-28s ← %s(%s)  %s' % (s, k, v, rel[-60:]))
    if '--apply' in sys.argv:
        print('[roman] _map_add 추가', apply(proj, found))
