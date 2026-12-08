"""[검증기] 결과 파일 1개를 처리 코드와 독립적으로 검사한다 — "사람이 보는 그대로".

1) text  : 모든 XML 부분·PDF 글자층·텍스트 파일에서 치환표 원래 값·회사·사업장·이름·주소·이메일·IP·전화 등
2) visual: Office를 PDF로 렌더링해 화면 OCR + 로고 대조 (작은 글씨는 고해상도로 다시 확인)
3) media : 문서 속 그림 하나하나 OCR + 로고 대조
4) orig  : 원본과 대조 — 치환 말고 다른 변화(손상·과잉 치환)가 없는지
5) meta  : 숨은 사람 이름·경로(메모 작성자, 공유 통합문서 사용자 등)
"""
import os, re, io, sys, json, zipfile, tempfile, shutil, hashlib, html, collections, atexit
import deid_config as _C
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import engine as E, detect as D
import verify_existing as V

OFFICE = ('.docx', '.xlsx', '.pptx', '.docm', '.xlsm', '.pptm', '.vsdx', '.vsdm')
IMG = ('.png', '.jpg', '.jpeg', '.jfif', '.jpe', '.bmp', '.gif', '.tif', '.tiff')
_CUSTOMER_RE = re.compile(r'(?i)' + _C.regex('customer_name_regex'))
_SITE_PATS = None
_KR_FUZZY_BENIGN = set(_C.get('kr_fuzzy_benign', []))
_VIS_BENIGN_WORDS = tuple(_C.get('vis_benign_words', []))
_ID_SUBSTR_BENIGN = tuple(_C.get('id_substr_benign', []))
_LAYOUT_NUM_RX = re.compile(r'<(wp:posOffset|wp:align|wp14:pctWidth|wp14:pctHeight|wp14:pctPosHOffset|wp14:pctPosVOffset)>[^<]*</\1>')
_MEDIA_CACHE = {}


def _om():
    import ocr_mask as OM
    return OM


# 1) 텍스트
_RUN_JOIN = re.compile(r'</(w:t|a:t|t)>(?:\s*<(?!/?(?:w:p|a:p|si|is|w:tc|a:tc|w:tr|a:tr|c|row)\b|w:br\b|w:tab\b|a:br\b|w:cr\b)[^>]+>)*?\s*<(?:w:t|a:t|t)(?:\s[^>]*)?>')


def _xml_lines(t):
    t = _LAYOUT_NUM_RX.sub('', t)
    t = _RUN_JOIN.sub('', t)
    t = re.sub(r'<(?:w:tab|w:br|a:br|w:cr)\b[^>]*/>', ' ', t)
    t = re.sub(r'<[^>]+>', '\n', t)
    return re.sub(r'\n\s*\n+', '\n', t)

def deep_text(path, ext=None, depth=0):
    r"""모든 XML 텍스트(태그 제거·문단 단위). 삽입 Office는 재귀."""
    ext = (ext or os.path.splitext(path)[1]).lower()
    if ext in OFFICE:
        out = []
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                l = n.lower()
                if l.endswith('.xml') or l.endswith('.rels') or l.endswith('.vml'):
                    t = z.read(n).decode('utf-8', errors='replace')
                    if l.endswith('.rels'):
                        # 외부 연결 Target만(내부 부품 경로는 처리도 바꾸지 않는다 — 바꾸면 파일이 깨짐)
                        out.append('\n'.join(m.group(1) for el in re.findall(r'<Relationship\b[^>]*>', t) if 'TargetMode="External"' in el
                                             for m in [re.search(r'\sTarget="([^"]+)"', el)] if m))
                        continue
                    # 속성값(대체 텍스트 descr/title, 하이퍼링크 등)도 본다
                    # [보완] 처리(engine._replace_attrs_xml)가 바꾸는 사람에게 보이는 속성 전부 — w:instr(필드 명령 속 주소) 포함
                    attrs = re.findall(r'\s(?:descr|title|name|tooltip|alt|o:title|w:instr|displayName|userName|caption|label|'
                                       r'NameU|Prompt|Subject|Description)="([^"]{2,300})"', t)
                    out.append(html.unescape(_xml_lines(t))); out.append(html.unescape('\n'.join(attrs)))
                elif '/embeddings/' in l and l.endswith(OFFICE) and depth < 3:
                    td = tempfile.mkdtemp()
                    try:
                        a = os.path.join(td, 'e' + os.path.splitext(l)[1]); open(a, 'wb').write(z.read(n))
                        out.append(deep_text(a, depth=depth + 1))
                    except Exception:
                        pass
                    finally:
                        shutil.rmtree(td, ignore_errors=True)
        return '\n'.join(out)
    return V.file_text(path, ext) or ''


def text_hits(text, repl):
    global _SITE_PATS
    if _SITE_PATS is None:
        _SITE_PATS = V._site_pats()
    hits = set()
    for kind, found, rep in V.scan_text(text, repl, _SITE_PATS):
        hits.add((kind, found))
    for m in _CUSTOMER_RE.finditer(text):
        hits.add(('company', m.group(0)))
    gs = E.guid_spans(text)  # GUID 속 우연 일치는 식별정보가 아니다(치환과 같은 기준)
    for rx, lab in E.DEFAULT_REGEXES:
        for m in re.finditer(rx, text):
            if not (gs and E.in_spans(m.start(), m.end(), gs)):
                hits.add(('regex', m.group(0)))
    for m in re.finditer(r'(?<![A-Za-z0-9._%+\-])[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}', text):
        hits.add(('email', m.group(0)))
    for nm in D.en_person_names(text):  # 영문 서명·작성자 이름(치환표에 없으면 지적 → mapfix가 담당자로 추가)
        if not repl.find_spans(nm):
            hits.add(('person', nm))
    labels = getattr(repl, '_labels', None)
    if labels and any(h[0] in ('company', 'map') for h in hits) and any(p in text for p in E._LABEL_PREFIXES):
        ls = [m.span() for m in E._LABEL_TOK.finditer(text) if m.group(0) in labels]
        if ls:
            def _only_in_labels(f):
                if not f or len(f) > 6:
                    return False
                occ = [m.span() for m in re.finditer(re.escape(f), text, re.I)]
                return bool(occ) and all(any(a < s and e <= b for a, b in ls) for s, e in occ)
            hits = {h for h in hits if not (h[0] in ('company', 'map') and _only_in_labels(h[1]))}
    hits = {h for h in hits if not (h[0] == 'map' and re.search(r'\n[ \t]*\n', h[1]))}
    return sorted(hits)


# 2·3) 이미지 판단
def _black_ratio(im, box):
    x1, y1, x2, y2 = [int(v) for v in box]
    c = im.crop((max(0, x1), max(0, y1), max(x1 + 1, x2), max(y1 + 1, y2))).convert('L')
    h = c.histogram(); n = sum(h) or 1
    return sum(h[:40]) / n


def _substr_within_words(t, subs):
    low = t.lower()
    idx = [i for i, c in enumerate(low) if c != ' ']
    ns = ''.join(low[i] for i in idx)
    for k in subs:
        if k in ('http', 'www.'):
            continue
        s = ns.find(k)
        while s >= 0:
            a, b = idx[s], idx[s + len(k) - 1]
            if ' ' not in low[a:b + 1]:
                return True
            s = ns.find(k, s + 1)
    return False


def _substr_real(t, subs):
    low = t.lower()
    idx = [i for i, c in enumerate(low) if c != ' ']
    ns = ''.join(low[i] for i in idx)
    for k in subs:
        if k in ('http', 'www.'):
            continue
        s = ns.find(k)
        while s >= 0:
            a, b = idx[s], idx[s + len(k) - 1]
            if ' ' not in low[a:b + 1]:
                return True
            if not (a > 0 and low[a - 1].isalpha()):
                return True
            s = ns.find(k, s + 1)
    return False


def vis_flag(t, repl):
    r"""OCR 한 줄이 식별정보인지(검증용: 회사·로고 문구·치환표 값·사업장·IP·이메일·URL·전화)."""
    OM = _om()
    tl = t.lower().replace(' ', '')
    for _b in _ID_SUBSTR_BENIGN:
        tl = tl.replace(_b, '')
    if any(k in tl for k in OM._ID_SUBSTR_LOWER if k not in ('http', 'www.')):
        if t.count(' ') >= 2 and not _substr_within_words(t, OM._ID_SUBSTR_LOWER):
            pass
        elif t.count(' ') >= 1 and not _substr_real(t, OM._ID_SUBSTR_LOWER):
            pass
        else:
            return 'id-substr'
    if OM.RE_EMAIL.search(t) or D.find_internal_urls(t):
        return 'email/url'
    t_ip = re.sub(r'^\s*\d{1,3}(?:\.\d{1,3}){2,}\.(?=\s)', ' ', t)
    t_ip = re.sub(r'(?<![\d-])\d{2,7}-\d{2}-\d(?![\d-])', ' ', t_ip)
    if re.search(r'(?<![\d.])(?:10|172|192)\.\d{1,3}\.\d{1,3}\.\d{1,3}', t_ip):
        return 'ip'
    if _om().ip_nodot(t_ip):  # OCR이 점을 빼고 읽은 IP
        return 'ip'
    if OM.RE_PHONE.search(t):
        return 'phone'
    if OM.host_label_hit(t):
        return 'host'
    tn = t.replace(' ', '')
    if any((re.search(r'(?<![가-힣])' + re.escape(k) + _C.short_tail(k), tn) if re.fullmatch(r'[가-힣]+', k) else k in tn)
           for k in OM._LOGO_TERMS) or _CUSTOMER_RE.search(t):
        return 'logo-term'
    if D.find_org_mentions(t):
        return 'company'
    if t.isascii() and OM.ascii_org_fuzzy(re.sub(r'(?i)tin\s?silico', ' ', t)):
        return 'company-fuzzy'
    tm = t_ip
    for _w in _VIS_BENIGN_WORDS:
        tm = tm.replace(_w, ' ')
    tnm = tm.replace(' ', '')
    if [s_ for s_ in repl.find_spans(tm) if not (tm[s_[0]:s_[1]].isdigit() and ((s_[0] > 0 and tm[s_[0] - 1].isdigit())
                                                                              or (s_[1] < len(tm) and tm[s_[1]].isdigit())))]:
        return 'map-value'
    ns = getattr(repl, '_nospace', None)
    if ns is None:
        ns = repl._nospace = {re.sub(r'\s+', '', k) for k in repl.literals if len(re.sub(r'\s+', '', k)) >= 4}
    if any(k in tnm and (not k.isascii() or re.search((r'(?<![\d.])%s(?!\.?\d)' if re.fullmatch(r'\d+(?:\.\d+)+', k)
                                                      else r'(?<![A-Za-z0-9])%s(?![A-Za-z0-9])') % re.escape(k), tnm)) for k in ns):
        return 'map-value'
    cs = getattr(repl, '_conf_short', None)
    if cs is None:
        cs = repl._conf_short = OM.conf_short_keys(list(repl.literals))
    if OM.conf_hit(re.sub(r'(?<![A-Za-z0-9])[A-Z][a-z]{2,}(?![A-Za-z0-9])', ' ', t), cs):
        return 'map-value'
    if OM.RE_USER_LABEL.search(t):
        return 'user-id'
    ik = getattr(repl, '_id_norm', None)
    if ik is None:
        ik = repl._id_norm = OM.id_norm_set(list(repl.literals))
    if OM.ocr_id_hit_set(t, ik):
        return 'map-value'
    cw = getattr(repl, '_co_words', None)
    if cw is None:
        cw = repl._co_words = OM.company_words(repl.literals)
        if isinstance(cw, (set, frozenset)):
            cw = repl._co_words = type(cw)(w for w in cw if str(w).lower() not in ('solutio', 'syste', 'logis', 'electr', 'electro'))
        elif isinstance(cw, dict):
            cw = repl._co_words = {k: v for k, v in cw.items() if str(k).lower() not in ('solutio', 'syste', 'logis', 'electr', 'electro')}
        elif isinstance(cw, list):
            cw = repl._co_words = [w for w in cw if str(w).lower() not in ('solutio', 'syste', 'logis', 'electr', 'electro')]
    if OM.co_word_hit(t, cw):
        return 'company'
    if OM.RE_HOLDINGS.search(tn):
        return 'company'
    if re.search(r'(?<![\d-])\d{3}-\d{2}-\d{5}(?![\d-])', tn):
        return 'bizno'
    m = OM.RE_NAME_TITLE.search(t) or OM.RE_NAME_TITLE.search(tn)
    if m and not m.group(0).startswith(('담당', '회사', '사업')) and m.group(0) not in D.NAME_STOPWORDS:
        return 'name-title'
    global _SITE_PATS
    if _SITE_PATS is None:
        _SITE_PATS = V._site_pats()
    for s, pat in _SITE_PATS:
        if pat.search(t):
            return 'site'
    for s in OM._KNOWN_SURFACES:
        if len(s) >= 4 and not s.isascii() and len(tn) <= len(s) + 2:
            L = len(s)
            for i in range(0, max(0, len(tn) - L) + 1):
                w = tn[i:i + L]
                if len(w) == L and w not in _KR_FUZZY_BENIGN and sum(a != b for a, b in zip(w, s)) <= 1:
                    return 'company-fuzzy'
    return None


THUMB = {}
ORG_CANDS = collections.Counter(); ORG_SAMPLE = {}
_CUR = {'file': '', 'repl': None}
_ORG_KO = re.compile(r'(?:(?:주식회사|㈜|\(주\))\s?([가-힣A-Za-z][가-힣A-Za-z0-9&]{1,14})|([가-힣A-Za-z][가-힣A-Za-z0-9&]{1,14})\s?(?:㈜|\(주\)|주식회사)'
                     r'|(?<![가-힣])([가-힣]{2,8}(?:제약|(?<!의)약품|바이오로직스|바이오|파마|팜|테크|텍|시스템즈|솔루션즈|정보통신|인포메이션|네트웍스|산업|화학|전자|홀딩스|메디칼|헬스케어|사이언스))(?![가-힣]))')
_ORG_EN = re.compile(r'\b((?:[A-Z][A-Za-z0-9&\-]{1,20}\s){1,3})(?:Inc|Corp|Corporation|Co\.,?\s?Ltd|Ltd|LLC|GmbH|AG|S\.A|Pharma|Pharmaceuticals?|Biologics|Bio|Systems|Systemes|Solutions|Technologies|Holdings|Group|Labs?|Software|Consulting)\b')
_ORG_STOP = set('''시스템 솔루션 산업 전자 화학 그룹 정보 테크 바이오 제약 약품 팜 파마 품질시스템 관리시스템 정보시스템 전산시스템
운영시스템 백업시스템 검증시스템 생산시스템 문서관리시스템 교육시스템 경영정보시스템 기간시스템 전사시스템 통합시스템'''.split())


def _mine_org(t):
    r"""회사처럼 보이는데 치환표·알려진 회사 목록에 없는 표기를 후보로 센다."""
    if not t or len(t) > 20000:
        t = (t or '')[:20000]
    repl = _CUR.get('repl')
    for m in _ORG_KO.finditer(t):
        c = next((g for g in m.groups() if g), '').strip()
        if len(c) < 2 or c in _ORG_STOP or re.fullmatch(r'(?:회사|사업장|담당자|서버|장비|사용자)[A-Z0-9]*.*', c) \
                or re.search(r'(?:염|질|명|십|필)산업$', c):
            continue
        _cand(c, repl)
    for m in _ORG_EN.finditer(t):
        c = m.group(0).strip()
        if len(c) < 5:
            continue
        _cand(c, repl)


def _cand(c, repl):
    if D.find_org_mentions(c):
        return
    if repl is not None and repl.find_spans(c):
        return
    try:
        if repl is not None and vis_flag(c, repl):
            return  # 이미 규칙으로 잡히는 표기(…홀딩스 등)는 후보에서 뺀다
    except Exception:
        pass
    ORG_CANDS[c] += 1
    if c not in ORG_SAMPLE:
        ORG_SAMPLE[c] = os.path.basename(_CUR.get('file') or '')[:80]


def dump_org_candidates(json_path):
    r"""모은 후보를 프로젝트 파일에 합쳐 저장(검토용). 후보 수·예시 파일."""
    if not ORG_CANDS:
        return
    try:
        old = json.load(open(json_path, encoding='utf-8')) if os.path.exists(json_path) else {}
    except Exception:
        old = {}
    for c, n in ORG_CANDS.items():
        e = old.setdefault(c, {'n': 0, 'e.g.': ORG_SAMPLE.get(c, ''), 'reviewed': False})
        e['n'] += n
    json.dump(old, open(json_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    ORG_CANDS.clear()


_OCR_CACHE = {}  # 그림 키 → 치환표와 무관한 OCR·로고 결과(재검증 때 다시 OCR하지 않고 최신 치환표로 다시 판정)
_PAGE_CACHE = {}  # (파일, 크기, 수정시각) → [(쪽, 그림 키)]
_PDF_KEEP = collections.OrderedDict()  # (파일, 크기, 수정시각) → (렌더링 PDF, 지울 임시 폴더) — 작은 글씨 재확인용, 최근 3개만
SMALL_TXT_H = int(os.environ.get('DEID_SMALL_TXT_H', '16'))
NOISE = []


def _file_key(path):
    try:
        return (os.path.abspath(path), os.path.getsize(path), os.path.getmtime(path))
    except OSError:
        return None


def _keep_pdf(path, pdf, td):
    fk = _file_key(path)
    if fk is None or not pdf or not os.path.exists(pdf):
        if td:
            shutil.rmtree(td, ignore_errors=True)
        return
    old = _PDF_KEEP.pop(fk, None)
    if old and old[1] and old[1] != td:
        shutil.rmtree(old[1], ignore_errors=True)
    _PDF_KEEP[fk] = (pdf, td)
    while len(_PDF_KEEP) > 3:
        _, (_p, _t) = _PDF_KEEP.popitem(last=False)
        if _t:
            shutil.rmtree(_t, ignore_errors=True)


@atexit.register
def _drop_pdfs():
    for _p, _t in list(_PDF_KEEP.values()):
        if _t:
            shutil.rmtree(_t, ignore_errors=True)
    _PDF_KEEP.clear()


def _confirm_small(fk, hits, repl, dpi=110, scale=3):
    r"""[수정] 화면 렌더링(110dpi)에서 아주 작은 글씨(줄 높이 SMALL_TXT_H, 기본 16px 미만)로 읽혀 걸린 OCR 줄은 그 자리만 3배 해상도로 다시 그려 읽어 확인한다."""
    if not hits:
        return hits
    ent = _PDF_KEEP.get(fk)
    out, doc = [], None
    try:
        for h in hits:
            i, why, txt, b = h[0], h[1], h[2], h[3]
            if not txt or not b or why in ('logo', 'logo-bank') or (b[3] - b[1]) >= SMALL_TXT_H:
                out.append(h); continue
            key = ('z', fk, i, tuple(int(v) for v in b), scale)
            if key not in _OCR_CACHE:
                if ent is None or not os.path.exists(ent[0]):
                    out.append(h); continue
                try:
                    import pymupdf as fitz
                    if doc is None:
                        doc = fitz.open(ent[0])
                    pg = doc[i]
                    f = dpi / 72.0
                    w, hh = b[2] - b[0], b[3] - b[1]
                    px, py = max(40, w), max(12, 1.5 * hh)
                    clip = fitz.Rect((b[0] - px) / f, (b[1] - py) / f, (b[2] + px) / f, (b[3] + py) / f) & pg.rect
                    if clip.is_empty:
                        out.append(h); continue
                    pix = pg.get_pixmap(clip=clip, dpi=int(dpi * scale))
                    im = Image.open(io.BytesIO(pix.tobytes('png'))).convert('RGB')
                    _ocr_items(im, False, 3000, key)
                except Exception:
                    out.append(h); continue
            hi = [x for x in image_hits(None, repl, inverted=False, key=key) if x[0] not in ('logo', 'logo-bank')]
            if hi:
                out.append(h)
            else:
                NOISE.append((fk[0] if fk else '', i, why, txt[:40]))
                if len(NOISE) > 500:
                    del NOISE[:250]
    finally:
        if doc is not None:
            doc.close()
    return out


def _ocr_items(im, inverted, maxside, key):
    if key is not None and key in _OCR_CACHE:
        return _OCR_CACHE[key]
    OM = _om()
    W, H = im.size
    d = {'bank': OM.bank_match(im) and _black_ratio(im, (0, 0, W, H)) < 0.85, 'size': (W, H), 'variants': [], 'logos': []}
    raw = OM.RAW_UNCHANGED.get(key[2:]) if isinstance(key, str) and key.startswith('m:') else None
    if not d['bank'] and raw is not None and raw[3:] == (W, H):
        # 처리 때 가릴 것이 없어 바뀌지 않은 그림: 그때의 OCR 원자료를 최신 치환표·검증 기준으로 다시 판정(로고 대조는 새로)
        res, res_inv, sc, _, _ = raw
        for rr in (res, res_inv):
            if not rr:
                continue
            items = []
            for box, txt, score in rr:
                xs = [p[0] for p in box]; ys = [p[1] for p in box]
                b = (min(xs) / sc, min(ys) / sc, max(xs) / sc, max(ys) / sc)
                items.append((b, txt, score, _black_ratio(im, b)))
            groups = []
            for grp in OM._group_line([[i[0][0], i[0][1], i[0][2], i[0][3], i[1]] for i in items]):
                if len(grp) >= 2:
                    b = (min(g[0] for g in grp), min(g[1] for g in grp), max(g[2] for g in grp), max(g[3] for g in grp))
                    groups.append((b, ''.join(g[4] for g in grp), _black_ratio(im, b)))
            d['variants'].append((items, groups))
        try:
            import logo_mask as LOGO
            d['logos'] = [tuple(int(v) for v in b) for b in LOGO.find_logo_boxes(np.array(im.convert('L'))) if _black_ratio(im, b) < 0.5]
        except Exception:
            pass
        _OCR_CACHE[key] = d
        return d
    if not d['bank']:
        sc = min(1.0, maxside / max(W, H))
        small = im.resize((max(1, int(W * sc)), max(1, int(H * sc)))) if sc < 1 else im
        arr = np.array(small.convert('RGB'))
        ocr = OM._get_ocr()
        dark = float((arr.mean(axis=2) < 90).mean())
        for a in ([arr, 255 - arr] if inverted and dark > 0.02 else [arr]):
            try:
                res, _ = ocr(a)
                res = OM.ocr_rot(ocr, a, first=res or [])  # 돌린 쪽·세로 글자도 읽는다
            except Exception:
                f = 0.6
                h, w = a.shape[:2]
                try:
                    r2, _ = ocr(np.array(Image.fromarray(a).resize((max(1, int(w * f)), max(1, int(h * f))))))
                except Exception as ex:
                    raise RuntimeError('OCR 실패: %s' % str(ex)[:80])
                res = [([[p[0] / f, p[1] / f] for p in box], txt, score) for box, txt, score in (r2 or [])]
            items = []
            for box, txt, score in (res or []):
                xs = [p[0] for p in box]; ys = [p[1] for p in box]
                b = (min(xs) / sc, min(ys) / sc, max(xs) / sc, max(ys) / sc)
                items.append((b, txt, score, _black_ratio(im, b)))
            groups = []
            for grp in OM._group_line([[i[0][0], i[0][1], i[0][2], i[0][3], i[1]] for i in items
                                       if (i[0][2] - i[0][0]) >= 0.7 * (i[0][3] - i[0][1])]):
                if len(grp) >= 2:
                    b = (min(g[0] for g in grp), min(g[1] for g in grp), max(g[2] for g in grp), max(g[3] for g in grp))
                    groups.append((b, ''.join(g[4] for g in grp), _black_ratio(im, b)))
            d['variants'].append((items, groups))
        try:
            import logo_mask as LOGO
            d['logos'] = [tuple(int(v) for v in b) for b in LOGO.find_logo_boxes(np.array(im.convert('L'))) if _black_ratio(im, b) < 0.5]
        except Exception:
            pass
    if key is not None:
        _OCR_CACHE[key] = d
    return d


def image_hits(im, repl, inverted=True, maxside=2000, key=None):
    r"""PIL 이미지 → [(이유, 글자, 박스)]. 이미 검게 가린 곳은 제외. key가 있으면 OCR 결과를 캐시(im=None 허용)."""
    d = _ocr_items(im, inverted, maxside, key)
    if d['bank']:
        W, H = d['size']
        return [('logo-bank', '', (0, 0, W, H))]
    out = []
    for items, groups in d['variants']:
        for b, txt, score, br in items:
            if score < 0.6 or br >= 0.5:
                continue
            try:
                _mine_org(txt)
            except Exception:
                pass
            why = vis_flag(txt, repl)
            if why:
                out.append((why, txt, tuple(int(v) for v in b)))
        for b, j, br in groups:
            if br >= 0.5:
                continue
            why = vis_flag(j, repl)
            if why:
                out.append((why, j, tuple(int(v) for v in b)))
    OM_ = _om()
    for items, groups in d['variants']:
        for hb, htxt, hs_, hbr in items:
            if not OM_._RE_SAP_MENU.match(str(htxt)):
                continue
            reg = OM_.sap_menu_region(hb[0], hb[1], hb[2], hb[3], verify=True)
            if not reg:
                continue
            for b, txt, score, br in items:
                if br >= 0.5 or len(str(txt).strip()) < 2:
                    continue
                cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
                if reg[0] <= cx <= reg[2] and reg[1] <= cy <= reg[3]:
                    out.append(('sap-user', txt, tuple(int(v) for v in b)))
    for b in d['logos']:
        out.append(('logo', '', b))
    seen, uniq = {}, []
    for o in out:
        k = (o[0], o[1])
        b = o[2]
        dup = False
        for q in seen.get(k, []):
            if b and q and not (b[2] < q[0] or q[2] < b[0] or b[3] < q[1] or q[3] < b[1]):
                dup = True; break
            if not b or not q:
                dup = True; break
        if not dup:
            seen.setdefault(k, []).append(b); uniq.append(o)
    return uniq


def _render_vector(data):
    import processors as P
    png = P._render_vector(data)
    return Image.open(io.BytesIO(png)).convert('RGB') if png else None


def media_hits(path, repl):
    r"""문서 속 그림 검사. 머리글·바닥글·마스터·레이아웃에 쓰인 그림은 검게 가려져 있어야 한다."""
    out = []
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        hdr_targets, mst_targets = set(), set()
        for n in names:
            l = n.lower()
            if l.endswith('.rels') and re.search(r'((header|footer)\d*\.xml|vmldrawinghf\d*\.vml)\.rels$', l):
                for t in re.findall(r'Target="([^"]+)"', z.read(n).decode('utf-8', errors='replace')):
                    hdr_targets.add(t.rsplit('/', 1)[-1].lower())
            elif l.endswith('.rels') and re.search(r'(slidemaster|slidelayout)\d*\.xml\.rels$', l):
                for t in re.findall(r'Target="([^"]+)"', z.read(n).decode('utf-8', errors='replace')):
                    mst_targets.add(t.rsplit('/', 1)[-1].lower())
        for n in names:
            l = n.lower()
            if '/media/' not in l:
                continue
            e = l.rsplit('.', 1)[-1]
            data = z.read(n)
            import processors as _P
            if e not in ('emf', 'wmf') and not _P.is_raster(l, data):  # [수정] .tmp 등 확장자가 달라도 내용이 그림이면 검사
                continue
            h = 'm:' + hashlib.md5(data).hexdigest()
            info = _MEDIA_CACHE.get(h)
            if info is not None and not info.get('unreadable') and h not in _OCR_CACHE:
                info = None
            if info is None:
                try:
                    im = _render_vector(data) if e in ('emf', 'wmf') else _om().to_rgb(Image.open(io.BytesIO(data)))
                except Exception:
                    im = None
                if im is None:
                    info = {'unreadable': True}
                else:
                    _ocr_items(im, True, 2000, h)
                    info = {'unreadable': False, 'size': im.size, 'black': _black_ratio(im, (0, 0) + im.size)}
                _MEDIA_CACHE[h] = info
            if info['unreadable']:
                r = [('unreadable', e, ())]
            else:
                r = image_hits(None, repl, key=h)  # 캐시된 OCR을 최신 치환표로 판정
                W, H = info['size']
                bn = l.rsplit('/', 1)[-1]
                need_black = bn in hdr_targets or (bn in mst_targets and _om()._is_logo_sized(W, H))  # 마스터는 로고 크기만
                if need_black and W * H > 400 and info['black'] < 0.85:
                    if not (e in ('emf', 'wmf') and not r):  # 글자 없는 장식 벡터(선 등)는 제외
                        r = r + [('header-image-not-black', '', (0, 0, W, H))]
            for x in r:
                out.append((n,) + x)
    return out


def find_media_boxes(path, needles):
    r"""[수정용] 화면 검사에서만 잡힌 글자(needles)를 문서 속 그림들의 OCR 결과에서 찾아 {그림 파일명: [박스]}.
    (Office는 화면 좌표를 그림 좌표로 되돌릴 수 없으므로 글자로 찾는다)
    """
    out = {}
    nds = [re.sub(r'\s+', '', n) for n in needles if n and len(re.sub(r'\s+', '', n)) >= 2]
    if not nds:
        return out
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            l = n.lower()
            if '/media/' not in l:
                continue
            h = 'm:' + hashlib.md5(z.read(n)).hexdigest()
            d = _OCR_CACHE.get(h)
            if not d:
                continue
            for items, groups in d.get('variants', []):
                for b, txt, score, br in items:
                    tn = re.sub(r'\s+', '', txt)
                    if any(k in tn or (len(k) >= 3 and k[:3] in tn) for k in nds):
                        out.setdefault(n.rsplit('/', 1)[-1].lower(), []).append(tuple(int(v) for v in b))
    return out


def find_vector_media_boxes(path, needles, scale=2.5):
    r"""[수정용] 화면에서만 보이는 식별어가 EMF/WMF(벡터) 그림 안에 있을 때: 그 그림을 처리와 같은 방식으로 그린 뒤"""
    OM = _om()
    nds = [re.sub(r'\s+', '', n) for n in needles if n and len(re.sub(r'\s+', '', n)) >= 2]
    out = {}
    if not nds:
        return out
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            l = n.lower()
            if '/media/' not in l or not l.endswith(('.emf', '.wmf')):
                continue
            try:
                im = _render_vector(z.read(n))
            except Exception:
                im = None
            if im is None:
                continue
            W, H = im.size
            s = min(scale, 3000.0 / max(W, H))
            big = im.resize((max(1, int(W * s)), max(1, int(H * s))), Image.LANCZOS) if s > 1 else im
            try:
                res = OM._get_ocr()(np.array(big.convert('RGB')))[0] or []
            except Exception:
                continue
            for box, txt, score in res:
                tn = re.sub(r'\s+', '', txt)
                for k in nds:
                    i = tn.find(k)
                    if i < 0:
                        continue
                    xs = [p[0] for p in box]; ys = [p[1] for p in box]
                    x1, x2 = min(xs), max(xs)
                    a = x1 + (x2 - x1) * i / max(1, len(tn)); b = x1 + (x2 - x1) * (i + len(k)) / max(1, len(tn))
                    h = max(ys) - min(ys)
                    out.setdefault(n.rsplit('/', 1)[-1].lower(), []).append(
                        (max(0, int((a - h) / s)), max(0, int((min(ys) - 0.3 * h) / s)), int((b + h) / s) + 1, int((max(ys) + 0.3 * h) / s) + 1))
    return out


def map_page_hits_to_vectors(path, hits, dpi=110):
    r"""[수정용] 화면 검사에서 잡힌 로고·회사 표기가 그림이 아니라 벡터 도형(자유형 그룹)일 때"""
    import vecmask as VM
    f = 72.0 / dpi
    hp = [((h[3][2] - h[3][0]) * f, (h[3][3] - h[3][1]) * f) for h in hits
          if len(h) > 3 and h[3] and h[1] in ('logo-bank', 'logo', 'logo-term', 'company', 'company-fuzzy', 'id-substr')]
    out = {}
    if not hp:
        return out
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            l = n.lower()
            if not l.endswith('.xml') or not (l.startswith('word/') or l.startswith('ppt/slides/') or l.startswith('ppt/slidelayouts/')
                                              or l.startswith('ppt/slidemasters/')):
                continue
            try:
                pics = VM.find_vector_pics(z, n)
            except Exception:
                pics = []
            if pics:
                sel = VM.match_hits([('pic', i, w, h) for i, (nm, w, h) in enumerate(pics)], hp)
                for _, i in sel:
                    out['emf:' + pics[i][0]] = 'all'
            x = z.read(n).decode('utf-8', 'replace')
            if 'custGeom' not in x:
                continue
            sel = VM.match_hits(VM.find_vectors(x, n), hp)
            if sel:
                out['vec:' + l] = sorted(sel)
    return out


def _media_prep(media_full):
    out = []
    for name, mim in media_full:
        g = np.array(mim.convert('L'), dtype=np.uint8)
        tm = np.array(Image.fromarray(g).resize((64, 64)), dtype=np.float32)
        tm = (tm - tm.mean()) / (tm.std() + 1e-6)
        out.append((name, g, tm))
    return out


def _map_via_transform(doc, info, box, f, media_full, derot=None, cache=None):
    r"""쪽 픽셀 박스 → (문서 속 그림 이름, 그 그림 좌표 박스). 못 찾으면 None.
    media_full: [(이름, PIL)] 또는 _media_prep 결과. cache: 같은 쪽 그림(xref)의 후보·화소 재사용.
    """
    import pymupdf as fitz, cv2
    if derot is None:
        derot = fitz.Identity
    xref = info.get('xref') or 0
    if not xref or not media_full:
        return None
    if media_full and not isinstance(media_full[0][1], np.ndarray):
        media_full = _media_prep(media_full)
    if cache is None:
        cache = {}
    ent = cache.get(xref)
    if ent is None:
        pix = fitz.Pixmap(doc, xref)
        if pix.alpha:
            pix = fitz.Pixmap(pix, 0)
        if pix.n not in (1, 3):
            pix = fitz.Pixmap(fitz.csRGB, pix)
        pim_ = Image.frombytes('L' if pix.n == 1 else 'RGB', (pix.width, pix.height), pix.samples).convert('L')
        th_ = np.array(pim_.resize((64, 64)), dtype=np.float32)
        th_ = (th_ - th_.mean()) / (th_.std() + 1e-6)
        # [속도] 축소판 상관이 높은 그림 6장만 정밀 대조 후보로(잘린 그림도 대개 상위에 든다)
        ranked = sorted(media_full, key=lambda m: -float((th_ * m[2]).mean()))
        ent = cache[xref] = (pim_, th_, ranked[:6], ranked)
    pim, th_cached, cands, ranked_all = ent
    Wp, Hp = pim.size
    inv = ~fitz.Matrix(info['transform'])
    pts = [fitz.Point(x * f, y * f) * derot * inv for x, y in ((box[0], box[1]), (box[2], box[1]), (box[0], box[3]), (box[2], box[3]))]
    us = [min(1, max(0, p.x)) for p in pts]; vs = [min(1, max(0, p.y)) for p in pts]
    pb = (min(us) * Wp, min(vs) * Hp, max(us) * Wp, max(vs) * Hp)
    bw, bh = max(2, pb[2] - pb[0]), max(2, pb[3] - pb[1])
    # 주변을 포함한 조각(구별되게)으로 문서 속 그림에서 위치를 찾는다
    mx, my = max(25, bw), max(25, 2 * bh)
    cx0, cy0 = int(max(0, pb[0] - mx)), int(max(0, pb[1] - my))
    cx1, cy1 = int(min(Wp, pb[2] + mx)), int(min(Hp, pb[3] + my))
    patch = np.array(pim.crop((cx0, cy0, cx1, cy1)), dtype=np.uint8)
    if patch.size == 0 or patch.std() < 3:
        return None
    best = None
    for name, g, _tm in cands:
        mh, mw = g.shape[:2]
        if mw < 10 or mh < 10:
            continue
        for s in sorted({1.0, mw / Wp, mh / Hp, round(mw / Wp, 2) * 1.02, round(mw / Wp, 2) * 0.98}):
            if not (0.2 <= s <= 5):
                continue
            ph, pw = int(patch.shape[0] * s), int(patch.shape[1] * s)
            if ph < 8 or pw < 8 or ph > mh or pw > mw:
                continue
            t = cv2.resize(patch, (pw, ph), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
            res = cv2.matchTemplate(g, t, cv2.TM_CCOEFF_NORMED)
            _, sc, _, loc = cv2.minMaxLoc(res)
            if best is None or sc > best[0]:
                best = (sc, name, s, loc)
    if not best or best[0] < 0.8:
        for name, g, _tm in ranked_all:
            mh, mw = g.shape[:2]
            ph, pw = patch.shape[:2]
            if ph < 8 or pw < 8 or ph > mh or pw > mw:
                continue
            res = cv2.matchTemplate(g, patch, cv2.TM_CCOEFF_NORMED)
            _, sc, _, loc = cv2.minMaxLoc(res)
            if best is None or sc > best[0]:
                best = (sc, name, 1.0, loc)
            if sc >= 0.9:
                break
    if not best or best[0] < 0.8:
        for name, g, _tm in ranked_all[:10]:
            mh, mw = g.shape[:2]
            for s in np.geomspace(0.3, 4.0, 24):
                ph, pw = int(patch.shape[0] * s), int(patch.shape[1] * s)
                if ph < 8 or pw < 8 or ph > mh or pw > mw:
                    continue
                t = cv2.resize(patch, (pw, ph), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
                res = cv2.matchTemplate(g, t, cv2.TM_CCOEFF_NORMED)
                _, sc, _, loc = cv2.minMaxLoc(res)
                if best is None or sc > best[0]:
                    best = (sc, name, float(s), loc)
    if not best or best[0] < 0.8:
        # [보완] 아주 작은 조각(작은 글씨)은 대조가 안 된다 → 그림 전체가 같은 그림이면(축소판 상관 높고 가로세로 비율 같음) 비율로 옮긴다
        th = th_cached
        cand = None
        for name, g, tm in ranked_all:
            mh, mw = g.shape[:2]
            if abs((mw / mh) / (Wp / Hp) - 1) > 0.03:
                continue
            c = float((th * tm).mean())
            if c > 0.9 and (cand is None or c > cand[0]):
                cand = (c, name, mw / Wp, mh / Hp)
        if not cand:
            return None
        _, name, sx, sy = cand
        x1, y1, x2, y2 = pb[0] * sx, pb[1] * sy, pb[2] * sx, pb[3] * sy
        padx, pady = 0.3 * (x2 - x1) + 4, 0.5 * (y2 - y1) + 4
        return name, (max(0, int(x1 - padx)), max(0, int(y1 - pady)), int(x2 + padx), int(y2 + pady))
    sc, name, s, (lx, ly) = best
    x1 = lx + (pb[0] - cx0) * s; y1 = ly + (pb[1] - cy0) * s
    x2 = lx + (pb[2] - cx0) * s; y2 = ly + (pb[3] - cy0) * s
    padx, pady = 0.15 * (x2 - x1) + 3, 0.3 * (y2 - y1) + 3
    return name, (max(0, int(x1 - padx)), max(0, int(y1 - pady)), int(x2 + padx), int(y2 + pady))


def map_page_hits_to_media(path, hits, dpi=110):
    r"""[수정용] Office 화면 검사에서 잡힌 위치(쪽 픽셀) → 그 자리에 놓인 문서 속 그림의 좌표로 되돌린다.
    렌더링 PDF의 그림과 문서 속 그림을 지문(dhash)으로 짝지어 {그림 파일명: [그림 좌표 박스]}.
    """
    import pymupdf as fitz
    OM = _om()
    out = {}
    if not hits:
        return out
    # 문서 속 그림 지문
    media = []; media_full = []
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            l = n.lower()
            if '/media/' in l:
                try:
                    data = z.read(n)
                    import processors as _P
                    if not (l.endswith(('.emf', '.wmf')) or _P.is_raster(l, data)):
                        continue
                    im = _render_vector(data) if l.endswith(('emf', 'wmf')) else _om().to_rgb(Image.open(io.BytesIO(data)))
                    if im is not None:
                        media.append((n.rsplit('/', 1)[-1].lower(), OM.dhash(im), im.size))
                        if not l.endswith(('emf', 'wmf')):
                            media_full.append((n.rsplit('/', 1)[-1].lower(), im))
                except Exception:
                    pass
    if not media:
        return out
    td = tempfile.mkdtemp()
    try:
        import convert_office as CONV
        a = os.path.join(td, 'v' + os.path.splitext(path)[1]); shutil.copy2(path, a)
        pdf = os.path.join(td, 'v.pdf'); CONV.render_pdf(a, pdf)
        doc = fitz.open(pdf)
        f = 72.0 / dpi
        media_full = _media_prep(media_full) if media_full else media_full
        xcache = {}
        for h in hits:
            pno, box = h[0], h[3] if len(h) > 3 else None
            if not box or pno >= doc.page_count:
                continue
            pg = doc[pno]
            cx, cy = (box[0] + box[2]) / 2 * f, (box[1] + box[3]) / 2 * f
            pc = fitz.Point(cx, cy) * pg.derotation_matrix  # 화면(회전 후) → 그림 위치(회전 전) 좌표
            for info in pg.get_image_info(xrefs=True):
                bb = fitz.Rect(info['bbox'])
                if not bb.contains(pc) or bb.width < 5 or bb.height < 5:
                    continue
                # [수정] 그림 변환 행렬로 쪽 좌표 → PDF 속 그림 화소 좌표(늘림·회전 대응) → 문서 속 그림에서 같은 부분을 찾아 좌표 변환(자르기·축소 대응)
                try:
                    r2 = _map_via_transform(doc, info, box, f, media_full, pg.derotation_matrix, cache=xcache)
                except Exception:
                    r2 = None
                if r2:
                    out.setdefault(r2[0], []).append(r2[1])
                    break
                pix = pg.get_pixmap(clip=bb, dpi=72)
                pim = Image.open(io.BytesIO(pix.tobytes('png'))).convert('RGB')
                hp = OM.dhash(pim); ar = bb.width / bb.height
                best = None
                for name, hm, (mw, mh) in media:
                    d_ = bin(hp ^ hm).count('1')
                    if 0.8 <= ar / (mw / mh) <= 1.25 and (best is None or d_ < best[0]):
                        best = (d_, name, mw, mh)
                if best and best[0] <= 14:
                    _, name, mw, mh = best
                    sx, sy = mw / bb.width, mh / bb.height
                    x1 = (box[0] * f - bb.x0) * sx; y1 = (box[1] * f - bb.y0) * sy
                    x2 = (box[2] * f - bb.x0) * sx; y2 = (box[3] * f - bb.y0) * sy
                    padx, pady = 0.15 * (x2 - x1) + 3, 0.3 * (y2 - y1) + 3
                    out.setdefault(name, []).append((max(0, int(x1 - padx)), max(0, int(y1 - pady)), int(x2 + padx), int(y2 + pady)))
                    break
        doc.close()
    finally:
        shutil.rmtree(td, ignore_errors=True)
    return out


def page_hits(path, repl, max_pages=None):
    r"""결과 파일을 화면처럼 렌더링해 쪽마다 OCR. 같은 파일(크기·수정시각 동일)은 렌더링·OCR을 캐시하고 최신 치환표로 다시 판정."""
    try:
        fk = (os.path.abspath(path), os.path.getsize(path), os.path.getmtime(path))
    except OSError:
        fk = None
    if fk not in _PAGE_CACHE:
        if len(_OCR_CACHE) > 30000:  # 메모리 보호: 둘을 함께 비운다(쪽 캐시가 지워진 OCR 결과를 가리키지 않게)
            _OCR_CACHE.clear(); _PAGE_CACHE.clear()
        keys = []
        for i, im, meta in render_pages_meta(path):
            if meta['needs_ocr'] and meta.get('regions'):
                # 그림이 일부에만 있는 쪽: 글자층 줄 검사 + 그림 영역만 잘라 OCR(+로고 대조). 같은 그림 영역(머리글 로고 등)은 한 번만
                crops = []
                W_, H_ = im.size
                hi = {tuple(b): (img, s) for b, img, s in (meta.get('hi') or [])}
                for (x1, y1, x2, y2) in meta['regions']:
                    reg = (x1, y1, x2, y2)
                    x1, y1, x2, y2 = max(0, x1), max(0, y1), min(W_, x2), min(H_, y2)
                    if x2 - x1 < 4 or y2 - y1 < 4:
                        continue
                    cr = im.crop((x1, y1, x2, y2))
                    k = ('c', hashlib.md5(cr.tobytes()).hexdigest(), cr.size)
                    _ocr_items(cr, False, 2000, k)
                    crops.append((k, (x1, y1), 1.0))
                    if reg in hi:  # 작은 영역: 고해상도 판독도 함께(둘 중 하나라도 걸리면 지적)
                        img, s = hi[reg]
                        k2 = ('c', hashlib.md5(img.tobytes()).hexdigest(), img.size)
                        _ocr_items(img, False, 2000, k2)
                        crops.append((k2, (reg[0], reg[1]), s))
                keys.append((i, ('crops', crops), meta['lines']))
            elif meta['needs_ocr']:
                # 그림·벡터 그림이 있는 쪽: 화면 이미지를 OCR(+로고 대조)
                k = ('p', fk, i)
                _ocr_items(im, False, 2000, k)
                keys.append((i, k, None))
            else:
                # 그림이 없는 쪽: 렌더링된 PDF의 글자층 = 화면에 그려진 글자 그대로 → 줄 단위 검사(OCR보다 정확·빠름)
                keys.append((i, None, meta['lines']))
            if i == 0:  # 10개 단위 비교 이미지용 첫 쪽(다시 렌더링하지 않게)
                t = im.copy(); t.thumbnail((300, 600)); THUMB[os.path.abspath(path)] = t
                if len(THUMB) > 200:
                    THUMB.pop(next(iter(THUMB)))
        _PAGE_CACHE[fk] = keys
        if len(_PAGE_CACHE) > 400:  # 메모리 보호: 오래된 것부터 정리
            for old in list(_PAGE_CACHE)[:100]:
                for _, k, _l in _PAGE_CACHE.pop(old):
                    if k is not None and not (isinstance(k, tuple) and k[0] == 'crops'):
                        _OCR_CACHE.pop(k, None)
    out, ocr_out = [], []  # 글자층 지적 / OCR 지적(작은 글씨는 고해상도로 재확인)
    for i, k, lines in _PAGE_CACHE[fk]:
        if isinstance(k, tuple) and k[0] == 'crops':
            for ck, (ox, oy), sc in k[1]:
                if ck not in _OCR_CACHE:
                    _PAGE_CACHE.pop(fk, None)
                    return page_hits(path, repl, max_pages)  # 지워진 결과는 다시 계산(검사를 건너뛰지 않는다)
                for why, txt, b in image_hits(None, repl, inverted=False, key=ck):
                    ocr_out.append((i, why, txt, (int(b[0] / sc + ox), int(b[1] / sc + oy), int(b[2] / sc + ox) + 1, int(b[3] / sc + oy) + 1)))
            for txt, box in lines:
                why = vis_flag(txt, repl)
                if why and not _numbering_only(path, why, txt, repl):
                    out.append((i, why, txt[:500], box))
        elif k is not None:
            for x in image_hits(None, repl, inverted=False, key=k):
                ocr_out.append((i,) + x)
        else:
            for txt, box in lines:
                why = vis_flag(txt, repl)
                if why and not _numbering_only(path, why, txt, repl):
                    out.append((i, why, txt[:500], box))
    return out + _confirm_small(fk, ocr_out, repl)


_XT_CACHE = {}


def _numbering_only(path, why, txt, repl=None):
    if why not in ('ip', 'map-value') or os.path.splitext(path)[1].lower() not in OFFICE:
        return False
    m = re.search(r'(?<![\d.])\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}(?![\d.])', txt)
    if why == 'map-value' and m:
        # 줄에서 IP 모양을 뺀 나머지에 다른 식별정보가 없을 때만(번호 때문에만 걸린 경우)
        rest = txt[:m.start()] + ' ' + txt[m.end():]
        if repl is None or vis_flag(rest, repl):
            return False
    if not m:
        return False
    k = _file_key(path)
    if k not in _XT_CACHE:
        _XT_CACHE.clear()
        try:
            _XT_CACHE[k] = deep_text(path, os.path.splitext(path)[1].lower())
        except Exception:
            _XT_CACHE[k] = None
    xt = _XT_CACHE[k]
    if xt is None or m.group(0) in xt:
        return False
    NOISE.append((path, -1, 'numbering', txt[:40]))
    return True


def render_pages_meta(path, dpi=110):
    import pymupdf as fitz
    ext = os.path.splitext(path)[1].lower()
    td = None
    try:
        if ext == '.pdf':
            pdf = path
        else:
            import convert_office as CONV
            td = tempfile.mkdtemp()
            a = os.path.join(td, 'v' + ext); shutil.copy2(path, a)
            pdf = os.path.join(td, 'v.pdf')
            CONV.render_pdf(a, pdf)
        doc = fitz.open(pdf)
        f = dpi / 72.0
        for i in range(doc.page_count):
            pg = doc[i]
            has_img = bool(pg.get_images(full=False))
            curve_rects = []
            try:
                drs = pg.get_drawings()
                many_vec = len(drs) > 50  # 글자를 윤곽선으로 그린 표·도형 → 화면 OCR 필요
                # Office 렌더링본: 표 테두리(직선·사각형)와 곡선 도형(로고·윤곽선 글자·도형)을 구분한다
                curve_rects = [fitz.Rect(d['rect']) for d in drs if any(it[0] in ('c', 'qu') for it in d.get('items', []))]
            except Exception:
                many_vec = True; drs = None
            office_mode = ext != '.pdf' and drs is not None and os.environ.get('DEID_PAGE_CROPS', '1') == '1'
            lines = []
            rm = pg.rotation_matrix  # [수정] 글자층·그림 위치(회전 전 좌표) → 화면(회전 후) 좌표
            try:
                for b in pg.get_text('dict').get('blocks', []):
                    for ln in b.get('lines', []):
                        t = ''.join(s.get('text', '') for s in ln.get('spans', []))
                        if t.strip():
                            x0, y0, x1, y1 = fitz.Rect(ln['bbox']) * rm
                            lines.append((t, (int(x0 * f), int(y0 * f), int(x1 * f), int(y1 * f))))
            except Exception:
                has_img = True
            needs = needs_full = has_img or many_vec or not lines
            # [속도] Office 렌더링본(글자층 = Office가 그린 글자 그대로): 본문은 글자층으로 검사하고,
            # 그림 영역과 곡선 도형 영역(로고·윤곽선 글자·도형)만 잘라 OCR(+로고 대조)한다. 표 테두리선만 많은 쪽은 글자층만.
            # 글자층이 없거나 OCR할 영역이 쪽의 60% 이상이면 전체 쪽 OCR. 원본 PDF는 글자층을 믿을 수 없어 기존 방식(전체 OCR).
            regions = None; meta_hi = []
            if office_mode:
                needs = has_img or bool(curve_rects) or not lines
            if office_mode and needs and lines:
                try:
                    rs = []
                    srcs = [fitz.Rect(info['bbox']) * rm for info in pg.get_image_info()] + [r_ * rm for r_ in curve_rects]
                    for r0 in srcs:
                        r = r0 & pg.rect
                        if r.is_empty or r.width < 3 or r.height < 3:
                            continue
                        r = fitz.Rect(r.x0 - 4, r.y0 - 4, r.x1 + 4, r.y1 + 4) & pg.rect
                        for j, q in enumerate(rs):  # 겹치는 영역은 합친다
                            if q.intersects(r):
                                rs[j] = q | r; break
                        else:
                            rs.append(r)
                    for _ in range(3):
                        m = []
                        for r in rs:
                            for j, q in enumerate(m):
                                if q.intersects(r):
                                    m[j] = q | r; break
                            else:
                                m.append(r)
                        rs = m
                    area = sum(r.width * r.height for r in rs)
                    if rs and area < 0.6 * pg.rect.width * pg.rect.height:
                        regions = [(int(r.x0 * f), int(r.y0 * f), int(r.x1 * f) + 1, int(r.y1 * f) + 1) for r in rs]
                        # [보완] 작은 영역(바닥글 로고 등)은 그 부분만 더 높은 해상도로 다시 그려 OCR(작은 글자 판독)
                        hi = []
                        for r in rs:
                            hpx = r.height * f
                            s = min(3.0, max(1.0, 60.0 / max(1.0, hpx)))
                            if s > 1.2:
                                pix = pg.get_pixmap(clip=r, dpi=int(dpi * s))
                                hi.append(((int(r.x0 * f), int(r.y0 * f), int(r.x1 * f) + 1, int(r.y1 * f) + 1),
                                           Image.open(io.BytesIO(pix.tobytes('png'))).convert('RGB'), pix.width / max(1e-6, r.width * f)))
                        meta_hi = hi
                except Exception:
                    regions = None
            if needs or i == 0 or os.environ.get('DEID_RENDER_ALL') == '1':
                pix = pg.get_pixmap(dpi=dpi)
                im = Image.open(io.BytesIO(pix.tobytes('png'))).convert('RGB')
            else:
                im = None
            yield i, im, {'needs_ocr': needs, 'lines': lines, 'regions': regions, 'needs_full': needs_full, 'hi': meta_hi}
        doc.close()
        _keep_pdf(path, pdf, td); td = None  # 작은 글씨 재확인(_confirm_small)용으로 잠시 보관
    finally:
        if td:
            shutil.rmtree(td, ignore_errors=True)


# 2) 화면 렌더링
def render_pages(path, dpi=110, max_pages=60):
    import pymupdf as fitz
    ext = os.path.splitext(path)[1].lower()
    td = None
    try:
        if ext == '.pdf':
            pdf = path
        else:
            import convert_office as CONV
            td = tempfile.mkdtemp()
            a = os.path.join(td, 'v' + ext); shutil.copy2(path, a)
            pdf = os.path.join(td, 'v.pdf')
            CONV.render_pdf(a, pdf)
        doc = fitz.open(pdf)
        n = doc.page_count
        idx = list(range(n)) if n <= max_pages else sorted(set(list(range(max_pages // 2)) + list(range(n - max_pages // 2, n))))
        for i in idx:
            pix = doc[i].get_pixmap(dpi=dpi)
            yield i, Image.open(io.BytesIO(pix.tobytes('png'))).convert('RGB')
        doc.close()
    finally:
        if td:
            shutil.rmtree(td, ignore_errors=True)


_SKIP_PART = re.compile(r'(?i)^(?:docprops/|\[content_types\]\.xml$|.*\.rels$|customxml/|word/settings\.xml$|word/fonttable\.xml$|.*vbadata\.xml$|'
                        r'word/websettings\.xml$|word/styles(?:witheffects)?\.xml$|.*/theme/|word/numbering\.xml$)')


_LAB_CACHE = {}


def _label_rx(repl):
    vals = sorted({str(v) for v in (repl.literals or {}).values() if v} | {r for _, r in (repl.regexes or []) if r and '\\' not in r},
                  key=len, reverse=True)
    k = hash(tuple(vals))
    if k not in _LAB_CACHE:
        _LAB_CACHE.clear()
        _LAB_CACHE[k] = re.compile('|'.join(re.escape(v) for v in vals)) if vals else None
    return _LAB_CACHE[k]


def _only_key_deletions(orig_text, result_text, repl):
    import difflib
    oj = re.sub(r'\s+', '', orig_text); rj = re.sub(r'\s+', '', result_text)
    if not oj or len(oj) > 2000:
        return False
    sm2 = difflib.SequenceMatcher(None, oj, rj, autojunk=False)
    chunks = []
    for op, a1, a2, b1, b2 in sm2.get_opcodes():
        if op == 'equal':
            continue
        if op != 'delete':
            return False
        chunks.append(oj[a1:a2])
    if not chunks:
        return False
    joined = ''.join(chunks)
    lab_rx = _label_rx(repl)
    rest = repl.apply(joined)[0]
    rest = lab_rx.sub('', rest) if lab_rx is not None else rest
    if not re.sub(r'[\s\W_]+', '', rest):
        return True
    def _strip_hits(s):
        sp = repl.find_spans(s)
        return ''.join(ch for i, ch in enumerate(s) if not any(a <= i < b for a, b, _ in sp))
    rest2 = _strip_hits(_strip_hits(joined))
    if not re.sub(r'[\s\W_]+', '', rest2):
        return True
    keys = [re.sub(r'\s+', '', k).lower() for k in (repl.literals or {}) if k]
    for c in chunks:
        r_ = repl.apply(c)[0]
        r_ = lab_rx.sub('', r_) if lab_rx is not None else r_
        if not re.sub(r'[\s\W_]+', '', r_):
            continue
        cl = c.lower()
        if len(cl) >= 3 and any(cl in k and len(k) > len(cl) for k in keys):
            continue
        if _key_cover(c, repl):
            continue
        return False
    return True


def _key_cover(s, repl):
    nk = getattr(repl, '_nk_sorted', None)
    if nk is None:
        nk = sorted({re.sub(r'[\W_]+', '', str(k)).lower() for k in (repl.literals or {})}, key=len, reverse=True)
        nk = [k for k in nk if len(k) >= 2]
        try:
            repl._nk_sorted = nk
        except Exception:
            pass
    t = re.sub(r'[\W_]+', '', s).lower()
    if len(t) < 2 or len(t) > 400:
        return False
    for k in nk:
        if len(k) > len(t):
            continue
        if k in t:
            t = t.replace(k, '\x00')
            if not t.replace('\x00', ''):
                return True
    return not t.replace('\x00', '')


def _xl_num_norm(line, repl):
    v = line.strip()
    if not v or not re.fullmatch(r'[-+]?[\d.]+(?:[eE][-+]?\d+)?', v):
        return line
    try:
        from decimal import Decimal
        c = format(Decimal('%.15g' % float(v)).quantize(Decimal(1)), 'f')
    except Exception:
        return line
    return c if c in (repl.literals or {}) and len(c) >= 6 else line


_KW_CACHE = {}


def _key_words(repl):
    r"""여러 낱말로 된 치환 키의 낱말들(영문 3자+, 한글 2자+) — 원본 대조에서 run 경계로 갈라진 키 조각을 인정할 때 쓴다."""
    k = id(repl.literals), len(repl.literals or {})
    if k not in _KW_CACHE:
        _KW_CACHE.clear()
        ws = set()
        for key in (repl.literals or {}):
            parts = str(key).split()
            if len(parts) > 1:
                ws.update(p for p in parts if (p.isascii() and len(p) >= 3 and p.isalpha()) or (not p.isascii() and len(p) >= 2))
        _KW_CACHE[k] = sorted(ws, key=len, reverse=True)
    return _KW_CACHE[k]


def _meta_norm(n, s):
    r"""원본 대조에서 숨은 사람 이름 자리(처리기가 작성자N·사용자N으로 바꾸는 곳)는 비교하지 않는다(meta_people_hits가 따로 검사)."""
    l = n.lower()
    # 처리기가 지우는 숨은 파일 경로(엑셀 저장 폴더·그림 원래 경로)는 비교하지 않는다
    s = re.sub(r'<x15ac:absPath\b[^>]*/>', '', s)
    s = re.sub(r'(\s(?:descr|title)=")(?:[A-Za-z]:\\|\\\\|file:///)[^"]*(")', r'\1\2', s)
    s = re.sub(r'(<(?:vt:lpwstr|HyperlinkBase)>)(?:[A-Za-z]:\\|\\\\|file:///)[^<]*(<)', r'\1\2', s)
    if re.match(r'xl/comments\d*\.xml$', l):
        return re.sub(r'(<author>).*?(</author>)', r'\1\2', s, flags=re.S)
    if l.startswith(('xl/persons/', 'xl/revisions/')) or l in ('xl/workbook.xml', 'ppt/commentauthors.xml', 'ppt/authors.xml', 'word/people.xml'):
        s = re.sub(r'(\s(?:displayName|userName|userId|w15:author|w15:userId|initials)=")[^"]*(")', r'\1\2', s)
        s = re.sub(r'(<(?:userInfo|customWorkbookView|p:cmAuthor|p188:author)\b[^>]*\sname=")[^"]*(")', r'\1\2', s)
        s = re.sub(r'(<[A-Za-z]+\b[^>]*\sauthor=")[^"]*(")', r'\1\2', s)
    return s


def compare_original(orig, result, repl, max_report=8):
    eo, er = os.path.splitext(orig)[1].lower(), os.path.splitext(result)[1].lower()
    out = []
    if eo in OFFICE and er in OFFICE:
        with zipfile.ZipFile(orig) as zo, zipfile.ZipFile(result) as zr:
            rn = set(zr.namelist())
            for n in zo.namelist():
                if not n.lower().endswith('.xml') or _SKIP_PART.match(n):
                    continue
                if n not in rn:
                    out.append((n, 'part present', 'part missing')); continue
                lo = [l for l in html.unescape(_xml_lines(_meta_norm(n, zo.read(n).decode('utf-8', errors='replace')))).split('\n') if l.strip()]
                lr = [l for l in html.unescape(_xml_lines(_meta_norm(n, zr.read(n).decode('utf-8', errors='replace')))).split('\n') if l.strip()]
                exp = [repl.apply(_xl_num_norm(l, repl) if n.startswith('xl/worksheets/') else l)[0] for l in lo]
                if exp == lr:
                    continue
                import difflib
                sm = difflib.SequenceMatcher(None, exp, lr, autojunk=False)
                ops = []
                for o in sm.get_opcodes():
                    if ops and o[0] != 'equal' and ops[-1][0] != 'equal' and ops[-1][2] == o[1] and ops[-1][4] == o[3]:
                        p = ops.pop(); ops.append(('replace', p[1], o[2], p[3], o[4]))
                    elif (o[0] != 'equal' and len(ops) >= 2 and ops[-1][0] == 'equal' and ops[-2][0] != 'equal'
                          and ops[-1][2] - ops[-1][1] <= 2 and len(''.join(exp[ops[-1][1]:ops[-1][2]]).strip()) <= 4):
                        ops.pop(); p = ops.pop(); ops.append(('replace', p[1], o[2], p[3], o[4]))
                    else:
                        ops.append(o)
                for op, i1, i2, j1, j2 in ops:
                    if op == 'equal':
                        continue
                    a = ' / '.join(exp[i1:i2])[:160]; b = ' / '.join(lr[j1:j2])[:160]
                    if re.sub(r'\s+', '', a) == re.sub(r'\s+', '', b):
                        continue
                    lab_rx = _label_rx(repl)
                    if lab_rx is not None and re.sub(r'\s+|/', '', lab_rx.sub('', ' / '.join(exp[i1:i2]))) == \
                            re.sub(r'\s+|/', '', lab_rx.sub('', ' / '.join(lr[j1:j2]))):
                        continue
                    ej = repl.apply(''.join(lo[i1:i2]))[0]
                    if re.sub(r'\s+', '', ej) == re.sub(r'\s+', '', ''.join(lr[j1:j2])):
                        continue
                    _com = set(lo[i1:i2]) & set(lr[j1:j2])
                    if _com:
                        ej2 = repl.apply(''.join(l for l in lo[i1:i2] if l not in _com))[0]
                        if re.sub(r'\s+', '', ej2) == re.sub(r'\s+', '', ''.join(l for l in lr[j1:j2] if l not in _com)):
                            continue
                    _lrx = re.compile(r'(?:회사|사업장|담당자|사용자|서버|장비)[A-Z]{0,4}\d*')
                    if re.sub(r'\s+|/', '', _lrx.sub('', ' / '.join(exp[i1:i2]))) == re.sub(r'\s+|/', '', _lrx.sub('', ' / '.join(lr[j1:j2]))):
                        continue
                    if lab_rx is not None:
                        core_r = re.sub(r'[\W_]+', '', lab_rx.sub('', ''.join(lr[j1:j2])))
                        core_o = re.sub(r'[\W_]+', '', ''.join(lo[i1:i2]))
                        if not core_r and len(core_o) >= 2 and any(core_o.lower() in re.sub(r'[\W_]+', '', k).lower()
                                                                   for k in (repl.literals or {}) if len(k) > len(core_o)):
                            continue
                    if lab_rx is not None and _only_key_deletions(''.join(lo[i1:i2]), lab_rx.sub('', ''.join(lr[j1:j2])), repl):
                        continue
                    kw = _key_words(repl)
                    if kw and lab_rx is not None:
                        ea = re.sub(r'\s+|/', '', lab_rx.sub('', ' / '.join(exp[i1:i2])))
                        ra = re.sub(r'\s+|/', '', lab_rx.sub('', ' / '.join(lr[j1:j2])))
                        for w in kw:
                            ea = re.sub(re.escape(w), '', ea, flags=re.I)
                        if ea == ra:
                            continue
                    out.append((n, a, b))
                    if len(out) >= max_report:
                        return out
    elif eo == '.pdf' and er == '.pdf':
        import pymupdf as fitz
        try:
            a, b = fitz.open(orig), fitz.open(result)
            if a.page_count != b.page_count:
                out.append(('pages', str(a.page_count), str(b.page_count)))
        except Exception as ex:
            out.append(('open', '', str(ex)[:80]))
    elif eo in V.TXT and er in V.TXT:
        # 텍스트 파일: 원본에 치환표를 적용한 결과와 줄 단위로 같아야 한다(인코딩 손상·누락 검출)
        import run_project as _R
        try:
            to, _ = _R.read_text_any(orig); tr, _ = _R.read_text_any(result)
        except Exception as ex:
            return [('decode', '', str(ex)[:80])]
        lo, lr = repl.apply(to)[0].splitlines(), tr.splitlines()
        if lo != lr:
            import difflib
            for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, lo, lr, autojunk=False).get_opcodes():
                if op != 'equal':
                    out.append(('text', ' / '.join(lo[i1:i2])[:160], ' / '.join(lr[j1:j2])[:160]))
                    if len(out) >= max_report:
                        break
    elif eo in IMG and er in IMG:
        try:
            if Image.open(orig).size != Image.open(result).size:
                out.append(('size', str(Image.open(orig).size), str(Image.open(result).size)))
        except Exception as ex:
            out.append(('open', '', str(ex)[:80]))
    return out


_UNRENDER = {}


def _orig_unrenderable(orig):
    try:
        k = (os.path.abspath(orig), os.path.getsize(orig), os.path.getmtime(orig))
    except OSError:
        return False
    if k not in _UNRENDER:
        import convert_office as CONV
        td = tempfile.mkdtemp()
        try:
            a = os.path.join(td, 'o' + os.path.splitext(orig)[1].lower()); shutil.copy2(orig, a)
            CONV.render_pdf(a, os.path.join(td, 'o.pdf'))
            _UNRENDER[k] = False
        except Exception as ex:
            _UNRENDER[k] = 'convert-failed' in str(ex) or 'convert-timeout' in str(ex)
        finally:
            shutil.rmtree(td, ignore_errors=True)
    return _UNRENDER[k]


def _has_vector_art(path):
    r"""자유형 벡터 도형(custGeom·VML 경로)이 있으면 True — 화면 렌더링 없이는 로고 여부를 확인할 수 없다."""
    try:
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                l = n.lower()
                if l.endswith(('.xml', '.vml')) and ('drawing' in l or 'slide' in l or 'document' in l or 'header' in l or 'footer' in l):
                    d = z.read(n)
                    if b'<a:custGeom' in d or re.search(rb'<v:shape\b[^>]*\bpath=', d):
                        return True
    except Exception:
        return True
    return False


_META_OK = re.compile(r'^(작성자\d*|사용자\d*|담당자[A-Z]{1,3}\d*|X|)$')


def meta_people_hits(path):
    out = []
    try:
        z = zipfile.ZipFile(path)
    except Exception:
        return out
    with z:
        for n in z.namelist():
            l = n.lower()
            pat = None
            if re.match(r'xl/comments\d*\.xml$', l):
                pat = r'<author>(.*?)</author>'
            elif l.startswith('xl/persons/') and l.endswith('.xml'):
                pat = r'displayName="([^"]*)"'
            elif l == 'xl/revisions/usernames.xml':
                pat = r'<userInfo\b[^>]*\sname="([^"]*)"'
            elif l.startswith('xl/revisions/') and l.endswith('.xml'):
                pat = r'<header\b[^>]*\suserName="([^"]*)"'
            elif l == 'xl/workbook.xml':
                pat = r'<customWorkbookView\b[^>]*\sname="([^"]*)"'
            elif l in ('ppt/commentauthors.xml', 'ppt/authors.xml'):
                pat = r'<p(?:188)?:(?:cmAuthor|author)\b[^>]*\sname="([^"]*)"'
            elif l == 'word/people.xml':
                pat = r'w15:author="([^"]*)"'
            elif l.startswith('word/') and l.endswith('.xml'):
                pat = r'\sw:author="([^"]*)"'
            if (l.endswith('.rels') and l.startswith(('word/', 'xl/', 'ppt/'))) or l == 'docprops/app.xml':
                try:
                    s_ = z.read(n).decode('utf-8', 'replace')
                    if re.search(r'Target="(?:file:///|[A-Za-z]:\\|\\\\)[^"]*[\\/][^"]*"[^>]*TargetMode="External"|'
                                 r'TargetMode="External"[^>]*Target="(?:file:///|[A-Za-z]:\\|\\\\)[^"]*[\\/][^"]*"|'
                                 r'<(?:vt:lpwstr|HyperlinkBase)>(?:[A-Za-z]:\\|\\\\|file:///)', s_):
                        out.append((n, 'local-path'))
                except Exception:
                    pass
            if l.endswith('.xml') and (l == 'xl/workbook.xml' or '/drawings/' in l or l.startswith(('word/', 'ppt/slide', 'ppt/notes'))):
                try:
                    s_ = z.read(n).decode('utf-8', 'replace')
                    # 숨은 파일 경로(엑셀 저장 폴더·그림 원래 경로) — 처리기(_strip_path_meta)가 지우므로 남으면 예전 결과
                    if '<x15ac:absPath' in s_:
                        out.append((n, 'absPath'))
                    if re.search(r'\s(?:descr|title)="(?:[A-Za-z]:\\|\\\\|file:///)', s_):
                        out.append((n, 'path-descr'))
                except Exception:
                    pass
            if not pat:
                continue
            try:
                s = z.read(n).decode('utf-8', 'replace')
            except Exception:
                continue
            for v in re.findall(pat, s, re.S):
                who = v.partition(' - ')[0].strip() if l == 'xl/workbook.xml' else v.strip()
                if not _META_OK.match(who):
                    out.append((n, who[:40]))
    return out


LINEBREAK_SAFE_EXT = ('.docx', '.docm', '.xlsx', '.xlsm', '.pptx', '.pptm')


def _drop_linebreak_fixed(hits, repl, ext):
    if not hits or ext not in LINEBREAK_SAFE_EXT:
        return hits
    norm = getattr(repl, '_nl_norm', None)
    if norm is None:
        norm = {}
        for kk, lb in (getattr(repl, 'literals', None) or {}).items():
            norm.setdefault(re.sub(r'\s+', '', str(kk)).lower(), lb)
        try:
            repl._nl_norm = norm
        except Exception:
            pass
    out = []
    for h in hits:
        k_, f_ = h[0], h[1]
        if k_ in ('map', 'secret') and re.search(r'[\n\r\t\v]', f_ or ''):
            lab_ = norm.get(re.sub(r'\s+', '', f_).lower())
            if (k_ == 'secret' and lab_ is None) or (lab_ is not None and str(lab_).startswith('[')):
                continue
        out.append(h)
    return out


def verify(path, repl, visual=True, media=True, orig=None):
    ext = os.path.splitext(path)[1].lower()
    res = {'file': path, 'text': [], 'visual': [], 'media': [], 'errors': [], 'orig': [], 'meta': []}
    _need = {'.docx': 'word', '.docm': 'word', '.xlsx': 'xl', '.xlsm': 'xl', '.pptx': 'ppt', '.pptm': 'ppt'}.get(ext)
    if _need:
        try:
            with zipfile.ZipFile(path) as _z:
                _rels = _z.read('_rels/.rels').decode('utf-8', 'replace') if '_rels/.rels' in _z.namelist() else ''
                _m = re.search(r'<Relationship\b[^>]*Type="[^"]*/officeDocument"[^>]*>', _rels)
                _t = re.search(r'Target="/?([^"]+)"', _m.group(0)) if _m else None
                _top = _t.group(1).split('/')[0].lower() if _t else None
                if _top is None:
                    _bad = not any(n.lower().startswith(_need + '/') for n in _z.namelist())
                else:
                    _bad = _top != _need
                if _bad:
                    res['errors'].append('type-mismatch: %s 본문이 %s/에 없음' % (ext, _need))
        except Exception:
            pass
    if ext in OFFICE:
        try:
            res['meta'] = meta_people_hits(path)
        except Exception as ex:
            res['errors'].append('meta: %s' % str(ex)[:120])
    if orig:
        try:
            res['orig'] = compare_original(orig, path, repl)
        except Exception as ex:
            res['errors'].append('orig-compare: %s' % str(ex)[:120])
    _CUR['file'] = path; _CUR['repl'] = repl
    try:
        t = deep_text(path, ext) + '\n' + os.path.basename(path)
        res['text'] = _drop_linebreak_fixed(text_hits(t, repl), repl, ext)
        try:
            _mine_org(t)
        except Exception:
            pass
    except Exception as ex:
        res['errors'].append('text: %s' % str(ex)[:120])
    if ext in OFFICE and media:
        try:
            res['media'] = media_hits(path, repl)
        except Exception as ex:
            res['errors'].append('media: %s' % str(ex)[:120])
    if ext in IMG:
        try:
            k = ('i', os.path.abspath(path), os.path.getsize(path), os.path.getmtime(path))
            im = None if k in _OCR_CACHE else _om().to_rgb(Image.open(path))
            res['visual'] = [(0,) + x for x in image_hits(im, repl, key=k)]
        except Exception as ex:
            res['errors'].append('image: %s' % str(ex)[:120])
    elif visual and (ext in OFFICE[:6] or ext == '.pdf'):
        # 그림·도형·차트가 없는 순수 셀 데이터 엑셀은 화면 = 셀 글자 → 텍스트 전수 검사·원본 대조로 충분(수백 쪽 인쇄 렌더링 생략)
        skip = False
        if ext in ('.xlsx', '.xlsm'):
            try:
                with zipfile.ZipFile(path) as z:
                    skip = not any(n.lower().startswith(('xl/drawings/', 'xl/media/', 'xl/charts/', 'xl/embeddings/')) for n in z.namelist())
            except Exception:
                skip = False
        if not skip:
            try:
                res['visual'] = page_hits(path, repl)
            except Exception as ex:
                if ('convert-failed' in str(ex) or 'convert-timeout' in str(ex)) and ext in OFFICE and orig and _orig_unrenderable(orig) \
                        and not _has_vector_art(path):
                    res['notes'] = ['render-na: 원본도 Office에서 열리지 않음 → 글자·그림 전수 검사로 대체']
                else:
                    res['errors'].append('render: %s' % str(ex)[:120])
    res['ok'] = not (res['text'] or res['visual'] or res['media'] or res['errors'] or res['orig'] or res['meta'])
    return res


if __name__ == '__main__':
    mp = json.load(open(sys.argv[2], encoding='utf-8'))
    r = verify(sys.argv[1], E.ReplMap(mp, E.DEFAULT_REGEXES), visual='--no-visual' not in sys.argv)
    print(json.dumps(r, ensure_ascii=False, indent=1)[:4000])
