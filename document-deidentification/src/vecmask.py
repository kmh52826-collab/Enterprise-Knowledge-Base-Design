"""[벡터 도형 로고] 그림 파일이 아니라 자유형 도형 그룹으로 그려진 로고를 화면 검사 결과와 크기로 짝지어 찾고 검은 사각형으로 바꾼다.
"""
import re

EMU_PT = 12700.0


def _elements(text, tag):
    out = []
    depth = 0; start = None
    for m in re.finditer(r'<(/?)%s(?=[\s>/])([^>]*)>' % re.escape(tag), text):
        closing, rest = m.group(1), m.group(2)
        if closing:
            if depth > 0:
                depth -= 1
                if depth == 0 and start is not None:
                    out.append((start, m.end())); start = None
        elif rest.rstrip().endswith('/'):
            continue
        else:
            if depth == 0:
                start = m.start()
            depth += 1
    return out


def _has_text(s):
    return bool(re.search(r'<(?:a|w):t(?:\s[^>]*)?>[^<]*\S[^<]*</(?:a|w):t>', s))


def find_vectors(xml, part):
    r"""[(종류, 번호, 너비pt, 높이pt)] — 자유형이 있고 글자·그림이 없는 도형(로고 후보)."""
    out = []
    pl = part.lower()
    if pl.startswith('word/'):
        for i, (a, b) in enumerate(_elements(xml, 'w:drawing')):
            s = xml[a:b]
            if 'custGeom' not in s or '<pic:pic' in s or 'wps:txbx' in s or _has_text(s):
                continue
            m = re.search(r'<wp:extent cx="(\d+)" cy="(\d+)"', s)
            if m:
                out.append(('wd', i, int(m.group(1)) / EMU_PT, int(m.group(2)) / EMU_PT))
    elif pl.startswith('ppt/'):
        for tag, kind in (('p:grpSp', 'pg'), ('p:sp', 'ps')):
            for i, (a, b) in enumerate(_elements(xml, tag)):
                s = xml[a:b]
                if kind == 'ps' and _inside_any(a, _elements(xml, 'p:grpSp')):
                    continue
                if 'custGeom' not in s or '<p:pic' in s or _has_text(s):
                    continue
                m = re.search(r'<a:xfrm[^>]*>\s*<a:off x="-?\d+" y="-?\d+"/>\s*<a:ext cx="(\d+)" cy="(\d+)"/>', s)
                if m:
                    out.append((kind, i, int(m.group(1)) / EMU_PT, int(m.group(2)) / EMU_PT))
    return out


def _inside_any(pos, spans):
    return any(a < pos < b for a, b in spans)


_BLACK = '<a:solidFill><a:srgbClr val="000000"/></a:solidFill>'
_FILLS = re.compile(r'<a:(?:solidFill|gradFill|pattFill|blipFill)\b.*?</a:(?:solidFill|gradFill|pattFill|blipFill)>|<a:noFill/>|<a:grpFill/>', re.S)


def _black_shape_props(sppr):
    sppr = re.sub(r'<a:custGeom>.*?</a:custGeom>|<a:prstGeom\b.*?</a:prstGeom>|<a:prstGeom\b[^>]*/>',
                  '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>', sppr, flags=re.S)
    ln = re.search(r'<a:ln\b.*?</a:ln>|<a:ln\b[^>]*/>', sppr, re.S)
    head, tail = (sppr[:ln.start()], sppr[ln.start():]) if ln else (sppr, '')
    head = _FILLS.sub('', head)
    head = head.replace('<a:avLst/></a:prstGeom>', '<a:avLst/></a:prstGeom>' + _BLACK, 1)
    return head + tail


def _mask_word_drawing(s):
    g = re.search(r'<wpg:grpSpPr\b.*?</wpg:grpSpPr>', s, re.S)
    if '<wpg:wgp' in s and g:
        x = re.search(r'<a:chOff x="(-?\d+)" y="(-?\d+)"/>\s*<a:chExt cx="(\d+)" cy="(\d+)"/>', g.group(0))
        if not x:
            x = re.search(r'<a:off x="(-?\d+)" y="(-?\d+)"/>\s*<a:ext cx="(\d+)" cy="(\d+)"/>', g.group(0))
        if not x:
            return None
        ox, oy, cx, cy = x.groups()
        idm = re.search(r'<wps:cNvPr id="(\d+)"', s)
        sid = idm.group(1) if idm else '9999'
        rect = ('<wps:wsp><wps:cNvPr id="%s" name="DEID_MASK"/><wps:cNvSpPr/><wps:spPr><a:xfrm><a:off x="%s" y="%s"/>'
                '<a:ext cx="%s" cy="%s"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>%s<a:ln><a:noFill/></a:ln>'
                '</wps:spPr><wps:bodyPr/></wps:wsp>') % (sid, ox, oy, cx, cy, _BLACK)
        e = s.find('</wpg:wgp>')
        return s[:g.end()] + rect + s[e:]
    if '<wps:wsp' in s:
        def fix(m):
            return _black_shape_props(m.group(0))
        s2 = re.sub(r'<wps:spPr\b.*?</wps:spPr>', fix, s, count=1, flags=re.S)
        s2 = re.sub(r'(<wps:cNvPr id="\d+") name="[^"]*"', r'\1 name="DEID_MASK"', s2, count=1)
        return s2
    return None


def _mask_vml_fallback(fb):
    r"""VML 대체본: 도형마다 같은 위치·크기의 검은 사각형으로."""
    def rep(m):
        st = re.search(r'\sstyle="([^"]*)"', m.group(0))
        return '<v:rect style="%s" fillcolor="black" stroked="f"/>' % (st.group(1) if st else '')
    return re.sub(r'<v:(?:shape|oval|roundrect|polyline|curve|rect)\b[^>]*?(?:/>|>.*?</v:(?:shape|oval|roundrect|polyline|curve|rect)>)',
                  rep, fb, flags=re.S)


def black_vectors(xml, part, targets):
    r"""targets: {(종류, 번호)} → 해당 도형을 검은 사각형으로 바꾼 XML, 바꾼 개수."""
    pl = part.lower(); n = 0
    if pl.startswith('word/'):
        spans = _elements(xml, 'w:drawing')
        for i in sorted({i for k, i in targets if k == 'wd'}, reverse=True):
            if i >= len(spans):
                continue
            a, b = spans[i]
            new = _mask_word_drawing(xml[a:b])
            if new:
                xml = xml[:a] + new + xml[b:]; n += 1
        if n:
            # 같은 개체의 VML 대체본도 검게
            for a, b in reversed(_elements(xml, 'mc:AlternateContent')):
                blk = xml[a:b]
                if 'DEID_MASK' in blk and '<mc:Fallback' in blk:
                    f0 = blk.find('<mc:Fallback')
                    blk = blk[:f0] + _mask_vml_fallback(blk[f0:])
                    xml = xml[:a] + blk + xml[b:]
    elif pl.startswith('ppt/'):
        for kind, tag in (('pg', 'p:grpSp'), ('ps', 'p:sp')):
            spans = _elements(xml, tag)
            for i in sorted({i for k, i in targets if k == kind}, reverse=True):
                if i >= len(spans):
                    continue
                a, b = spans[i]
                s = xml[a:b]
                if kind == 'pg':
                    g = re.search(r'<p:grpSpPr\b.*?</p:grpSpPr>', s, re.S)
                    x = g and re.search(r'<a:chOff x="(-?\d+)" y="(-?\d+)"/>\s*<a:chExt cx="(\d+)" cy="(\d+)"/>', g.group(0))
                    nv = re.search(r'<p:nvGrpSpPr\b.*?</p:nvGrpSpPr>', s, re.S)
                    if not (g and x and nv):
                        continue
                    idm = re.search(r'<p:cNvPr id="(\d+)"', s[nv.end():])
                    sid = idm.group(1) if idm else '9999'
                    rect = ('<p:sp><p:nvSpPr><p:cNvPr id="%s" name="DEID_MASK"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm>'
                            '<a:off x="%s" y="%s"/><a:ext cx="%s" cy="%s"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>%s'
                            '<a:ln><a:noFill/></a:ln></p:spPr></p:sp>') % ((sid,) + x.groups() + (_BLACK,))
                    new = s[:g.end()] + rect + '</p:grpSp>'
                else:
                    new = re.sub(r'<p:spPr\b.*?</p:spPr>', lambda m: _black_shape_props(m.group(0)), s, count=1, flags=re.S)
                xml = xml[:a] + new + xml[b:]; n += 1
    return xml, n


def pptx_page_slides(z):
    r"""렌더링된 쪽 번호 → 슬라이드 부분 이름(숨김 슬라이드는 PDF에 안 나오므로 건너뜀)."""
    pres = z.read('ppt/presentation.xml').decode('utf-8', 'replace')
    rels = z.read('ppt/_rels/presentation.xml.rels').decode('utf-8', 'replace')
    rid = {}
    for m in re.finditer(r'<Relationship\b[^>]*>', rels):
        r_ = m.group(0)
        i = re.search(r'\bId="([^"]+)"', r_); t = re.search(r'\bTarget="([^"]+)"', r_)
        if i and t:
            rid[i.group(1)] = 'ppt/' + t.group(1).lstrip('/').replace('ppt/', '', 1) if not t.group(1).startswith('/') else t.group(1).lstrip('/')
    out = []
    for m in re.finditer(r'<p:sldId\b[^>]*r:id="([^"]+)"', pres):
        part = rid.get(m.group(1))
        if not part:
            continue
        try:
            head = z.read(part)[:800].decode('utf-8', 'replace')
        except KeyError:
            continue
        if re.search(r'<p:sld\b[^>]*\sshow="0"', head):
            continue
        out.append(part)
    return out


def add_overlays(xml, boxes_emu):
    r"""슬라이드 맨 위에 검은 사각형(가림) 도형들을 덧붙인다."""
    ids = [int(x) for x in re.findall(r'<p:cNvPr id="(\d+)"', xml)] or [1000]
    nid = max(ids) + 1
    shapes = []
    for (x, y, w, h) in boxes_emu:
        shapes.append('<p:sp><p:nvSpPr><p:cNvPr id="%d" name="DEID_MASK"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm>'
                      '<a:off x="%d" y="%d"/><a:ext cx="%d" cy="%d"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>%s'
                      '<a:ln><a:noFill/></a:ln></p:spPr></p:sp>' % (nid, x, y, max(1, w), max(1, h), _BLACK))
        nid += 1
    i = xml.rfind('</p:spTree>')
    if i < 0:
        return xml, 0
    return xml[:i] + ''.join(shapes) + xml[i:], len(shapes)


def find_vector_pics(z, part):
    import posixpath
    out = []
    try:
        xml = z.read(part).decode('utf-8', 'replace')
    except KeyError:
        return out
    d, b = posixpath.split(part)
    relp = posixpath.join(d, '_rels', b + '.rels')
    try:
        rels = z.read(relp).decode('utf-8', 'replace')
    except KeyError:
        return out
    rid = {m.group(1): m.group(2) for m in re.finditer(r'<Relationship\b[^>]*\bId="([^"]+)"[^>]*\bTarget="([^"]+)"', rels)}
    rid.update({m.group(2): m.group(1) for m in re.finditer(r'<Relationship\b[^>]*\bTarget="([^"]+)"[^>]*\bId="([^"]+)"', rels)})
    tag = 'p:pic' if part.lower().startswith('ppt/') else 'w:drawing'
    for a, bb in _elements(xml, tag):
        s = xml[a:bb]
        m = re.search(r'<a:blip\b[^>]*r:embed="([^"]+)"', s)
        if not m:
            continue
        t = rid.get(m.group(1), '')
        if not t.lower().endswith(('.emf', '.wmf')):
            continue
        e = re.search(r'<a:ext cx="(\d+)" cy="(\d+)"', s) if tag == 'p:pic' else re.search(r'<wp:extent cx="(\d+)" cy="(\d+)"', s)
        if e:
            out.append((t.rsplit('/', 1)[-1].lower(), int(e.group(1)) / EMU_PT, int(e.group(2)) / EMU_PT))
    return out


def match_hits(vecs, hits_pt, tol=0.25):
    r"""화면 검사 박스(pt 크기) ↔ 도형 크기. 화면 박스는 잘라 낸 영역 여백(±4pt) 때문에 약간 크다."""
    sel = set()
    for (w, h) in hits_pt:
        for kind, i, vw, vh in vecs:
            if vw < 6 or vh < 6:
                continue
            # 잘라 낸 영역 전체(로고 목록 일치) 또는 그 안의 글자 박스(OCR)
            if (abs((w - 8) - vw) <= max(10, tol * vw) and abs((h - 8) - vh) <= max(10, tol * vh)) or \
                    (0.5 * vw <= w <= vw + 12 and 0.4 * vh <= h <= vh + 12):
                sel.add((kind, i))
    return sel
