"""[치환 엔진] 치환표(고정 값) + 정규식 규칙(이메일·IP·전화 등)으로 글자를 바꾼다.

- Office XML: 한 문단이 여러 run(<w:r>)으로 갈라져 있어도 이어 붙여 찾고 원래 run 구조를 유지한 채 바꾼다.
- 경계 규칙: 짧은 영문 키는 단어 경계, 한글 이름 키는 조사·호칭 문맥, GUID 안은 건드리지 않음 등.
- 빠른 후보 거르기(bigram 사전 필터 + 부분 정규식)로 수천 개 키도 빠르게 처리.
"""
import os, re, io, json, zipfile, shutil, hashlib, sys
import deid_config as _C

try:
    import pymupdf as fitz  # PyMuPDF
except Exception:
    fitz = None
try:
    from PIL import Image, ImageDraw
except Exception:
    Image = None

_SUBSET_RX = {}
_NORM_TR = str.maketrans({'İ': 'i', 'ı': 'i', 'ſ': 's', 'K': 'k'})
_NORM_RM = re.compile(r'[\s\-_]+')


def _norm_sig(s):
    return _NORM_RM.sub('', s.translate(_NORM_TR).casefold())


_LABEL_IN_KEY = re.compile(r'(?:회사|담당자|사업장|사용자|서버|장비)(?:[A-Z]{1,3}(?![a-z])|Z\d+_\d+|\d+)')
_LABEL_PREFIXES = ('회사', '담당자', '사업장', '사용자', '서버', '장비', '인물')
_KR_AFTER_OK = re.compile(r'(?:님|씨|의|은|는|이|가|을|를|과|와|께|에|도|만|로|랑|하고|외|등|및|과장|차장|부장|대리|사원|주임|선임|책임|수석|'
                          r'팀장|팀원|실장|이사|상무|전무|사장|대표|본부장|센터장|파트장|연구원|매니저|박사|교수|위원|담당|작성|검토|승인|확인|서명)')


def _kr_name_ctx_ok(text, s, e):
    r"""사람 이름 3글자 키 일치가 이름으로 볼 만한 자리인지."""
    b = text[s - 1] if s > 0 else ''
    hb = '가' <= b <= '힣'
    a = text[e:e + 3]
    ha = bool(a) and '가' <= a[0] <= '힣'
    if any(c.isspace() for c in text[s:e]):
        if hb:
            return False
        return not ha or bool(_KR_AFTER_OK.match(a))
    if hb and ha:
        return bool(_KR_AFTER_OK.match(a))
    return True
_LABEL_TOK = re.compile(r'(?:회사|담당자|사업장|사용자|서버|장비|인물)(?:Z\d+_\d+|Z\d+|[A-Z]{1,4}\d*|\d+)(?![a-z])')
_GUID_RX = re.compile(r'(?<![0-9A-Fa-f])[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}(?![0-9A-Fa-f])')


def guid_spans(text):
    return [m.span() for m in _GUID_RX.finditer(text)] if '-' in text else []


def in_spans(s, e, spans):
    return any(s < b and a < e for a, b in spans)


class ReplMap:
    r"""일관 치환 맵. literal 문자열 -> 대체명.
    regex 패턴도 지원(이메일/IP/전화 등 범용 패턴).
    """
    def __init__(self, literals=None, regexes=None):
        # literals: dict original -> replacement (긴 것부터 치환)
        self.literals = literals or {}
        if any(not isinstance(v, str) or not v for v in self.literals.values()):
            self.literals = {k: v for k, v in self.literals.items() if isinstance(k, str) and k and isinstance(v, str) and v}
        if any(_LABEL_IN_KEY.search(k) for k in self.literals if isinstance(k, str)):
            self.literals = {k: v for k, v in self.literals.items() if not _LABEL_IN_KEY.search(k)}
        # regexes: list of (pattern, replacement)
        self.regexes = regexes or []
        self._compiled = [(re.compile(p), r) for p, r in self.regexes]
        self._rebuild()

    def _rebuild(self):
        # 긴 문자열부터 치환해야 부분일치 문제 방지
        self._ordered = sorted(self.literals.items(), key=lambda kv: -len(kv[0]))
        self._keys = [k for k, _ in self._ordered if k]
        self._big_cached = None
        self._sig = [_norm_sig(k) for k in self._keys]
        self._labels = {str(v).split(' ')[0] for v in self.literals.values()}
        self._kr3 = {k for k, v in self.literals.items()
                     if str(v).startswith(('담당자', '인물')) and re.fullmatch(r'[가-힣]{3}', re.sub(r'\s+', '', str(k)))}
        self._kr3n = {re.sub(r'\s+', '', str(k)) for k in self._kr3}
        self._krsp = {k for k in self.literals if k not in self._kr3 and re.fullmatch(r'[가-힣]{3,}', re.sub(r'\s+', '', str(k)))}
        k2 = sorted(k for k, v in self.literals.items() if re.fullmatch(r'[가-힣]{2}', str(k)) and str(v).startswith(('사업장', '회사')))
        self._kr2_rx = re.compile('|'.join('%s%s' % (re.escape(k), _C.short_tail(k))
                                           for k in k2)) if k2 else None
        self._bi, self._short = {}, []
        for j, s in enumerate(self._sig):
            if len(s) >= 2:
                self._bi.setdefault(s[:2], []).append(j)
            else:
                self._short.append(j)

    @property
    def _big(self):
        if self._big_cached is None and self._keys:
            self._big_cached = re.compile('|'.join('(%s)' % _lit_regex(k) for k in self._keys))
        return self._big_cached

    def add(self, original, replacement):
        if original and original not in self.literals:
            self.literals[original] = replacement
            self._rebuild()

    def _cands(self, text):
        nt = _norm_sig(text)
        out = set()
        bi = self._bi
        if len(nt) > 8 * len(bi):
            grams = [g for g in bi if g in nt]
        else:
            grams = {nt[i:i + 2] for i in range(len(nt) - 1)}
        for g in grams:
            lst = bi.get(g)
            if lst:
                for j in lst:
                    if self._sig[j] in nt:
                        out.add(j)
        for j in self._short:
            if self._sig[j] in nt:
                out.add(j)
        return sorted(out)

    def find_spans(self, text):
        r"""치환할 구간 [(시작, 끝, 대체문자열)] (겹치지 않게, 앞에서부터·긴 키 우선)."""
        spans = []
        if not text:
            return spans
        if self._keys:
            cand = self._cands(text)
            if cand:
                ks = tuple(self._keys[j] for j in cand)
                rx = _SUBSET_RX.get(ks)
                if rx is None:
                    if len(_SUBSET_RX) > 20000:
                        _SUBSET_RX.clear()
                    rx = _SUBSET_RX[ks] = re.compile('|'.join('(%s)' % _lit_regex(k) for k in ks))
                kr3 = getattr(self, '_kr3', None)
                for m in rx.finditer(text):
                    if m.end() > m.start():
                        k_ = ks[m.lastindex - 1]
                        if kr3 and k_ in kr3 and not _kr_name_ctx_ok(text, m.start(), m.end()):
                            continue
                        if k_ in getattr(self, '_krsp', ()) and any(c.isspace() for c in m.group(0)) \
                                and not _kr_name_ctx_ok(text, m.start(), m.end()):
                            continue
                        spans.append((m.start(), m.end(), self.literals[k_]))
                k2rx = getattr(self, '_kr2_rx', None)
                if spans and k2rx is not None:
                    for _ in range(3):
                        st_ = {a for a, b, _r in spans}
                        add = []
                        for a, b, _r in spans:
                            if b in st_:
                                continue
                            mm = k2rx.match(text, b)
                            if mm and not any(x < mm.end() and mm.start() < y for x, y, _z in spans + add):
                                add.append((mm.start(), mm.end(), self.literals[mm.group(0)]))
                        if not add:
                            break
                        spans = sorted(spans + add)
        if spans and any(p in text for p in _LABEL_PREFIXES):
            ls = [m.span() for m in _LABEL_TOK.finditer(text) if m.group(0) in self._labels]
            if ls:
                spans = [sp for sp in spans if not any(a < sp[0] and sp[1] <= b for a, b in ls)]
        gs = None
        for pat, repl in self._compiled:
            for m in pat.finditer(text):
                s, e = m.start(), m.end()
                if e <= s:
                    continue
                ov = [sp for sp in spans if s < sp[1] and sp[0] < e]
                if ov and (not all(s <= a and b <= e for a, b, _ in ov) or any(a == s and b == e for a, b, _ in ov)):
                    continue
                if '-' in text[s:e]:
                    if gs is None:
                        gs = guid_spans(text)
                    if in_spans(s, e, gs):
                        continue
                if ov:
                    spans = [sp for sp in spans if sp not in ov]
                spans.append((s, e, m.expand(repl)))
        spans.sort()
        return spans

    def apply(self, text):
        if not text:
            return text, 0
        spans = self.find_spans(text)
        if not spans:
            return text, 0
        out, pos = [], 0
        for s, e, r in spans:
            out.append(text[pos:s]); out.append(r); pos = e
        out.append(text[pos:])
        return ''.join(out), len(spans)

    def apply_isolated(self, text):
        if not text:
            return text, 0
        spans = self.find_spans(text)
        kn = getattr(self, '_kr3n', None)
        if spans and kn:
            spans = [sp for sp in spans if not ((sp[0] == 0 or sp[1] == len(text)) and re.sub(r'\s+', '', text[sp[0]:sp[1]]) in kn)]
        if not spans:
            return text, 0
        out, pos = [], 0
        for s, e, r in spans:
            out.append(text[pos:s]); out.append(r); pos = e
        out.append(text[pos:])
        return ''.join(out), len(spans)

    def apply_runs(self, texts):
        r"""[보완] 여러 run으로 나뉜 텍스트를 이어 붙인 상태에서 찾아 바꾸되, 서식(run 구분)은 유지한다."""
        combined = ''.join(texts)
        spans = self.find_spans(combined)
        if not spans:
            return list(texts), 0
        starts, acc = [], 0
        for t in texts:
            starts.append(acc); acc += len(t)
        def run_of(p):
            for j, s0 in enumerate(starts):
                if s0 <= p < s0 + len(texts[j]):
                    return j
            return len(texts) - 1
        new = [[] for _ in texts]
        def copy(a, b):
            for j, t in enumerate(texts):
                s0, e0 = starts[j], starts[j] + len(t)
                x, y = max(a, s0), min(b, e0)
                if x < y:
                    new[j].append(combined[x:y])
        pos = 0
        for s, e, r in spans:
            copy(pos, s); new[run_of(s)].append(r); pos = e
        copy(pos, len(combined))
        return [''.join(x) for x in new], len(spans)

    def to_json(self):
        return {'literals': self.literals, 'regexes': self.regexes}

    @classmethod
    def from_json(cls, d):
        return cls(d.get('literals', {}), d.get('regexes', []))


DEFAULT_REGEXES = [
    (r'(?<![A-Za-z0-9._%+\-])[A-Za-z0-9._%+\-]+@(?!\d+x\.(?:png|jpe?g|gif|svg|webp)\b)[A-Za-z0-9.\-]+\.[A-Za-z]{2,}', '[이메일삭제]'),
    (r'(?<![\d\-])\(?0\d{1,2}(?:\)\s?|[-\. ])\d{3,4}[-\. ]\d{4}(?!\d)(?![\-.]\d)', '[전화번호삭제]'),
    (r'(?<![\d+])\+[ \xa0]?82[ \xa0\-.]?(?:\(0\)[ \xa0\-.]?)?\(?0?\d{1,2}\)?[ \xa0\-.]?\d{3,4}[ \xa0\-.]?\d{4}(?!\d)', '[전화번호삭제]'),
    (r'(?<![\d.vV])(?:(?:10|172|192)(?:\.(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3})(?!\.?\d)', '[내부IP삭제]'),
    (r'(?<![\d.vV])(?!127\.)'
     r'(?:(?:3[2-9]|[4-9]\d|1\d\d|2[01]\d|22[0-3])'
     r'(?:\.(?:25[0-5]|2[0-4]\d|1\d\d|[2-9]\d|1[6-9])\.(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)'
     r'|\.(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.(?:25[0-5]|2[0-4]\d|1\d\d|[2-9]\d|1[6-9])\.(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)'
     r'|\.(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.(?:25[0-5]|2[0-4]\d|1\d\d|[2-9]\d|1[6-9]))'
     r'|(?:1[1-9]|2\d|3[01])\.(?:25[0-5]|2[0-4]\d|1\d\d|[2-9]\d|1[6-9])\.(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d))'
     r'(?!\.?\d)', '[IP삭제]'),
    # MAC 주소
    (r'(?<![0-9A-Fa-f])(?:[0-9A-Fa-f]{2}[:\-]){5}[0-9A-Fa-f]{2}(?![0-9A-Fa-f])', '[MAC삭제]'),
    (r'(?<![\d\-])\d{3}-\d{2}-\d{5}(?![\d\-])', '[사업자번호삭제]'),
    (r'(?<![\d\-])\d{6}-[0-9]\d{6}(?![\d\-])', '[등록번호삭제]'),
]

# XML 텍스트 치환 (run 분할 대응)
from xml.sax.saxutils import escape as _sx_esc
_XENT = {'amp': '&', 'lt': '<', 'gt': '>', 'quot': '"', 'apos': "'"}
_XENT_RX = re.compile(r'&(#[xX][0-9a-fA-F]+|#[0-9]+|amp|lt|gt|quot|apos);')
_XCTL_RX = re.compile('[\U000F0000-\U000F001F]')


def _xunesc_ent(m):
    g = m.group(1)
    if g[0] != '#':
        return _XENT[g]
    try:
        cp = int(g[2:], 16) if g[1] in 'xX' else int(g[1:])
        return chr(0xF0000 + cp) if cp < 0x20 else chr(cp)
    except (ValueError, OverflowError):
        return m.group(0)


def _xunesc(s, entities=None):
    return _XENT_RX.sub(_xunesc_ent, s) if '&' in s else s


def _xesc(s, entities={}):
    s = _sx_esc(s, entities)
    return _XCTL_RX.sub(lambda m: '&#%d;' % (ord(m.group(0)) - 0xF0000), s) if _XCTL_RX.search(s) else s
_UNESC = {'&quot;': '"', '&apos;': "'"}


def _has_nested(text, tag):
    depth = 0
    for m in re.finditer(r'<(/?)%s(?=[\s>/])([^>]*)>' % re.escape(tag), text):
        if m.group(1):
            depth -= 1
        elif not m.group(2).rstrip().endswith('/'):
            depth += 1
            if depth >= 2:
                return True
    return False


_BR_RX = re.compile(r'<(?:w:br|w:cr|a:br)\b')


def _replace_runs_xml(xml_bytes, repl_map, p_tag, t_tag):
    r"""[보완] 문단(p_tag) 단위로 텍스트 run(t_tag)을 이어 붙여 찾고, 글자 위치 기준으로 run마다 되돌려 넣는다."""
    text = xml_bytes.decode('utf-8', errors='replace')
    total = 0
    p_pat = re.compile(r'(<%s(?:\s[^>]*?)?(?<!/)>)(.*?)(</%s>)' % (re.escape(p_tag), re.escape(p_tag)), re.DOTALL)
    t_pat = re.compile(r'(<%s(?:\s[^>]*?)?(?<!/)>)(.*?)(</%s>)' % (re.escape(t_tag), re.escape(t_tag)), re.DOTALL)

    def fix_open(tag_open, s):
        if (s[:1].isspace() or s[-1:].isspace()) and 'xml:space' not in tag_open:
            return tag_open[:-1] + ' xml:space="preserve">'
        return tag_open

    def handle_p(pm):
        nonlocal total
        body = pm.group(2)
        ts = list(t_pat.finditer(body))
        if not ts:
            return pm.group(0)
        texts = [_xunesc(t.group(2), _UNESC) for t in ts]
        groups, cur = [], [0]
        for i in range(1, len(ts)):
            if _BR_RX.search(body, ts[i - 1].end(), ts[i].start()):
                groups.append(cur); cur = [i]
            else:
                cur.append(i)
        groups.append(cur)
        if len(groups) == 1:
            new, n = repl_map.apply_runs(texts)
        else:
            new, n = list(texts), 0
            for g in groups:
                ng, k = repl_map.apply_runs([texts[i] for i in g])
                for i, x in zip(g, ng):
                    new[i] = x
                n += k
        if n == 0:
            return pm.group(0)
        total += n
        out, pos = [], 0
        for t, nt in zip(ts, new):
            out.append(body[pos:t.start()])
            out.append(fix_open(t.group(1), nt) + _xesc(nt) + t.group(3))
            pos = t.end()
        out.append(body[pos:])
        return pm.group(1) + ''.join(out) + pm.group(3)

    if re.search(r'<%s[\s>]' % re.escape(p_tag), text) and _has_nested(text, p_tag):
        p_in = re.compile(r'(<%s(?:\s[^>]*)?(?<!/)>)((?:(?!<%s[\s>]).)*?)(</%s>)' % (re.escape(p_tag), re.escape(p_tag), re.escape(p_tag)), re.DOTALL)
        store = []

        def stash(pm):
            store.append(handle_p(pm))
            return '\x00P%d\x00' % (len(store) - 1)
        for _ in range(20):
            t2 = p_in.sub(stash, text)
            if t2 == text:
                break
            text = t2
        for _ in range(25):
            if '\x00P' not in text:
                break
            text = re.sub(r'\x00P(\d+)\x00', lambda m: store[int(m.group(1))], text)
    else:
        text = p_pat.sub(handle_p, text)

    # 문단 밖·남은 run 단독 패스
    def one(m):
        nonlocal total
        s = _xunesc(m.group(2), _UNESC)
        ns, n = (repl_map.apply_isolated if hasattr(repl_map, 'apply_isolated') else repl_map.apply)(s)
        if not n:
            return m.group(0)
        total += n
        return fix_open(m.group(1), ns) + _xesc(ns) + m.group(3)
    text = t_pat.sub(one, text)
    return text, total


def _replace_in_wt_runs(xml_bytes, repl_map, tag_open='<w:t', tag_close='</w:t>'):
    r"""DOCX 본문·머리글·바닥글·각주·주석: 문단 단위 run 결합 치환 + 변경이력 텍스트 + 작성자 익명화."""
    text, total = _replace_runs_xml(xml_bytes, repl_map, 'w:p', 'w:t')
    if '<w:delText' in text:
        text, n2 = _replace_runs_xml(text.encode('utf-8'), repl_map, 'w:p', 'w:delText')
        total += n2
    for tag in ('w:delText', 'w:insText', 'w:instrText', 'w:delInstrText'):
        pat2 = re.compile(r'(<%s(?:\s[^>]*?)?(?<!/)>)(.*?)(</%s>)' % (tag, tag), re.DOTALL)
        def repl_wt(m):
            nonlocal total
            new, n = repl_map.apply(_xunesc(m.group(2), _UNESC))
            if not n:
                return m.group(0)
            total += n
            return m.group(1) + _xesc(new) + m.group(3)
        text = pat2.sub(repl_wt, text)
    # 변경이력/주석의 작성자(w:author) 익명화, 이니셜도
    text = re.sub(r'(\bw:author=")[^"]*(")', r'\g<1>작성자\g<2>', text)
    text = re.sub(r'(\bw:initials=")[^"]*(")', r'\g<1>X\g<2>', text)
    return text.encode('utf-8'), total


def _replace_runs_merged(xml_bytes, repl_map):
    r"""(호환용) _replace_in_wt_runs가 문단 결합까지 처리하므로 추가 작업 없음."""
    return xml_bytes, 0


def _replace_runs_merged_generic(xml_bytes, repl_map, p_tag, t_tag):
    r"""PPTX(<a:p>/<a:t>), XLSX(<si>/<t>, <is>/<t>) 문단 단위 run 결합 치환."""
    text, total = _replace_runs_xml(xml_bytes, repl_map, p_tag, t_tag)
    return text.encode('utf-8'), total


_RUN_T_RX = re.compile(r'<(?:w:t|a:t|t)(?:\s[^>]*)?>$')
_LAYOUT_TAG_RX = re.compile(r'(<(?:wp:posOffset|wp:align|wp14:pct[A-Za-z]+)>)([^<]*)')


def _replace_generic_xml(xml_bytes, repl_map):
    r"""pptx/xlsx 등: XML 텍스트 노드 전반에 치환. 태그 사이 텍스트 + 흔한 텍스트
    속성값(name=, title= 등 sheet 이름/제목)도 literal 치환.
    """
    text = xml_bytes.decode('utf-8', errors='replace')
    total = 0
    # 태그 사이 텍스트
    def repl_between(m):
        nonlocal total
        tag, inner = m.group(1), m.group(2)
        if not inner.strip():
            return m.group(0)
        ap = repl_map.apply_isolated if (_RUN_T_RX.match(tag) and hasattr(repl_map, 'apply_isolated')) else repl_map.apply
        if '&' in inner and '&#' not in inner:
            u = _xunesc(inner, _UNESC)
            new, n = ap(u)
            if n:
                total += n
                return tag + _xesc(new)
            return m.group(0)
        new, n = ap(inner)
        total += n
        return tag + new
    _lay = []

    def _stash(mm):
        _lay.append(mm.group(2))
        return mm.group(1) + '\x00' + ''.join(chr(2 + int(c)) for c in str(len(_lay) - 1)) + '\x01'
    text = _LAYOUT_TAG_RX.sub(_stash, text)
    text = re.sub(r'(<[^<>]*>)([^<>]+)(?=<)', repl_between, text)
    if _lay:
        text = re.sub('\x00([\x02-\x0b]+)\x01', lambda mm: _lay[int(''.join(str(ord(c) - 2) for c in mm.group(1)))], text)
    t2, n2 = _replace_attrs_xml(text.encode('utf-8'), repl_map)
    return t2, total + n2


def _replace_attrs_xml(xml_bytes, repl_map):
    r"""[보완] 사람에게 보이는 속성값만 치환(그림 대체 텍스트 alt/descr/title, 이름, 툴팁, 하이퍼링크 주소, 작성자 등).
    Word 본문·머리글(document.xml·header.xml)에도 적용한다. ID·서식 속성은 건드리지 않는다(문서 손상 방지).
    """
    text = xml_bytes.decode('utf-8', errors='replace') if isinstance(xml_bytes, bytes) else xml_bytes
    total = 0

    def repl_attr(mm):
        nonlocal total
        val = mm.group(2)
        if not val:
            return mm.group(0)
        new, n = repl_map.apply(_xunesc(val, _UNESC))
        if not n:
            return mm.group(0)
        total += n
        return mm.group(1) + '="' + _xesc(new, {'"': '&quot;'}) + '"'
    text = re.sub(r'(\s(?:descr|title|name|tooltip|alt|o:title|w:author|author|displayName|'
                  r'userName|caption|label|NameU|Prompt|Subject|Description|w:instr))="([^"]*)"', repl_attr, text)
    if 'Target="' in text:
        def _rel(mm):
            el = mm.group(0)
            if 'TargetMode="External"' not in el:
                return el
            return re.sub(r'(\sTarget)="([^"]*)"', repl_attr, el)
        text = re.sub(r'<Relationship\b[^>]*>', _rel, text)
    return text.encode('utf-8'), total


# 문서 속성 정리
def _clean_core_xml(xml_bytes, repl_map=None):
    text = xml_bytes.decode('utf-8', errors='replace')
    # 작성자/최종수정자 비식별
    text = re.sub(r'(<dc:creator>)(.*?)(</dc:creator>)', r'\g<1>작성자\g<3>', text, flags=re.DOTALL)
    text = re.sub(r'(<cp:lastModifiedBy>)(.*?)(</cp:lastModifiedBy>)', r'\g<1>작성자\g<3>', text, flags=re.DOTALL)
    text = re.sub(r'(<dc:creator/>)', r'<dc:creator>작성자</dc:creator>', text)
    # 제목/주제/키워드/설명 등 문서 속성 안의 식별정보도 치환(파일명·슬라이드 제목 유래)
    if repl_map is not None:
        def _repl_prop(m):
            inner = m.group(2)
            new, _ = repl_map.apply(inner)
            return m.group(1) + new + m.group(3)
        for tag in ('dc:title', 'dc:subject', 'dc:description', 'cp:keywords', 'cp:category', 'cp:lastPrinted'):
            text = re.sub(r'(<%s>)(.*?)(</%s>)' % (tag, tag), _repl_prop, text, flags=re.DOTALL)
    return text.encode('utf-8')

def _clean_app_xml(xml_bytes, repl_map):
    text = xml_bytes.decode('utf-8', errors='replace')
    text = re.sub(r'(<Company>)(.*?)(</Company>)', r'\g<1>회사\g<3>', text, flags=re.DOTALL)
    text = re.sub(r'(<Manager>)(.*?)(</Manager>)', r'\g<1>담당자\g<3>', text, flags=re.DOTALL)
    new = re.sub(r'>([^<>]+)<', lambda m: '>' + _xesc(repl_map.apply(_xunesc(m.group(1), _UNESC))[0]) + '<', text)
    new = re.sub(r'(<vt:lpwstr>|<HyperlinkBase>)((?:[A-Za-z]:\\|\\\\|file:///)[^<]*)(<)',
                 lambda m: m.group(1) + re.split(r'[\\/]', m.group(2).rstrip('\\/'))[-1] + m.group(3), new)
    return new.encode('utf-8')


# 이미지 마스킹
def mask_image_bytes(img_bytes, boxes, fill=(0, 0, 0)):
    r"""boxes: [(x1,y1,x2,y2), ...] 비율(0~1) 또는 절대좌표.
    여기서는 절대좌표(px) 리스트를 받아 불투명 박스로 덮은 새 이미지 bytes 반환.
    """
    if Image is None:
        return img_bytes, 0
    try:
        im = Image.open(io.BytesIO(img_bytes))
    except Exception:
        return img_bytes, 0
    fmt = im.format or 'PNG'
    im = im.convert('RGB') if im.mode in ('P', 'RGBA', 'LA') and fmt in ('JPEG', 'JPG') else im.copy()
    draw = ImageDraw.Draw(im)
    n = 0
    for b in boxes:
        draw.rectangle(b, fill=fill)
        n += 1
    out = io.BytesIO()
    save_fmt = 'PNG' if fmt not in ('JPEG', 'JPG', 'PNG', 'BMP') else fmt
    try:
        im.save(out, format=save_fmt)
    except Exception:
        im.convert('RGB').save(out, format='PNG')
    return out.getvalue(), n


# 식별정보 스캔(검증/탐지용)
def scan_text_for_identifiers(text, repl_map):
    r"""치환 후 남은 식별정보 후보 탐지(검증용). 원본 literal이 남아있는지 확인."""
    hits = []
    for orig in repl_map.literals.keys():
        if orig and orig in text:
            bp = _short_ascii_pat(orig)
            if bp is not None and not bp.search(text):
                continue
            hits.append(orig)
    return hits


_INWORD = {}
_EN_BLOB = None
_CLIENT_PREFIX = re.compile(r'(?i)' + _C.regex('client_prefix_regex'))
_SHORT_FOLLOWERS = '|'.join(['공장', '캠퍼스', '사업장', '센터', '시청', r'시(?![가-힣])', r'군(?![가-힣])', r'구(?![가-힣])',
                             'IDC', 'Plant', 'Campus', 'Site', 'site'] + [re.escape(x) for x in _C.get('short_key_followers', [])])


def _inword_risky(kl):
    r = _INWORD.get(kl)
    if r is None:
        global _EN_BLOB
        if _EN_BLOB is None:
            try:
                _EN_BLOB = '\n' + '\n'.join(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'en_words.txt'),
                                                 encoding='utf-8').read().split()) + '\n'
            except OSError:
                _EN_BLOB = '\n'
        r = False
        if not _CLIENT_PREFIX.match(kl):
            i = _EN_BLOB.find(kl)
            while i >= 0:
                if not (_EN_BLOB[i - 1] == '\n' and _EN_BLOB[i + len(kl)] == '\n'):
                    r = True
                    break
                i = _EN_BLOB.find(kl, i + 1)
        _INWORD[kl] = r
    return r


def _lit_regex(k):
    sp = _short_ascii_pat(k)
    if sp is not None:
        return '(?:%s)' % sp.pattern if not k.isascii() else '(?i:%s)' % sp.pattern
    if k.isascii() and re.search(r'[A-Za-z]', k):
        if re.fullmatch(r'[A-Za-z]{5,}', k) and _inword_risky(k.lower()):
            return r'(?<![A-Za-z])(?i:%s)(?![A-Za-z])' % re.escape(k)
        mid = re.fullmatch(r'([A-Za-z]{1,4})(\d{4,})', k)
        if mid:
            return r'(?i:%s[ \t\xa0\-_]?%s)(?!\d)' % (re.escape(mid.group(1)), re.escape(mid.group(2)))
        parts = re.split(r'[\s\-_]+', k)
        if len(parts) > 1 and all(parts) and all(len(p) <= 2 for p in parts):
            return r'(?<![A-Za-z])(?i:%s)(?![A-Za-z])' % r'[ \-_]?'.join(re.escape(p) for p in parts)
        if len(parts) > 1 and all(parts):
            body = r'[\s\-_]{0,3}'.join(re.escape(p) for p in parts)
            if not _CLIENT_PREFIX.match(k.lower()):
                body = ('(?<![A-Za-z])' if parts[0][0].isalpha() else '') + '(?i:%s)' % body + ('(?![A-Za-z])' if parts[-1][-1].isalpha() else '')
                return ('(?<!\\d)' if k[0].isdigit() else '') + body + ('(?!\\d)' if k[-1].isdigit() else '')
        else:
            body = re.escape(k)
        return ('(?<!\\d)' if k[0].isdigit() else '') + '(?i:%s)' % body + ('(?!\\d)' if k[-1].isdigit() else '')
    if re.fullmatch(r'\d+(?:\.\d+)+', k):
        return r'(?<![\d.])%s(?!\.?\d)' % re.escape(k)
    lb = r'(?<![가-힣])'
    parts = k.split()
    if len(parts) > 1 and all(re.fullmatch(r'[가-힣]+', p) for p in parts):
        body = r'[ \t\xa0　]{0,3}'.join(re.escape(p) for p in parts) if len(''.join(parts)) >= 3 else re.escape(k)
        return (lb + body) if len(''.join(parts)) <= 2 else body
    if len(k) >= 3 and re.fullmatch(r'[가-힣]+', k):
        return r'[ \t\xa0　]{0,2}'.join(re.escape(c) for c in k)
    if len(k) == 2 and re.fullmatch(r'[가-힣]+', k):
        tail = _C.short_tail(k)
        return '(?:%s%s%s|%s(?=%s))' % (lb, re.escape(k), tail, re.escape(k), _SHORT_FOLLOWERS)
    kk = re.sub(r'\s+', '', k)
    if len(kk) >= 5 and re.fullmatch(r'[A-Za-z0-9&가-힣]+', kk) and re.search(r'[가-힣]', kk) and re.search(r'[A-Za-z]', kk):
        return r'[ \t\xa0　]{0,2}'.join(re.escape(c) for c in kk)
    mm = re.fullmatch(r'([A-Za-z][A-Za-z0-9&]*)\s?([가-힣]{2,})', k)
    if mm:
        return r'%s[ \t\xa0]?%s' % (re.escape(mm.group(1)), re.escape(mm.group(2)))
    mm = re.fullmatch(r'([가-힣]{2,})\s?([A-Za-z][A-Za-z0-9&]*)', k)
    if mm:
        return r'%s[ \t\xa0]?%s' % (re.escape(mm.group(1)), re.escape(mm.group(2)))
    return re.escape(k)


_SHORT_PAT_CACHE = {}
def _short_ascii_pat(orig):
    r"""4자 이하 영문(숫자 포함) 키는 앞뒤가 영문자가 아닐 때만 일치하는 패턴을 돌려준다. 그 외 None."""
    if orig in _SHORT_PAT_CACHE:
        return _SHORT_PAT_CACHE[orig]
    p = None
    if _C.short_pattern(orig):
        p = re.compile(_C.short_pattern(orig))
    elif len(orig) <= 4 and re.fullmatch(r'[A-Za-z][A-Za-z0-9]*', orig):
        p = re.compile(r'(?<![A-Za-z0-9])' + re.escape(orig) + r'(?![A-Za-z0-9])')
    _SHORT_PAT_CACHE[orig] = p
    return p
