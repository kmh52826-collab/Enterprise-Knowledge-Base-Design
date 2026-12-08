"""[파일마다 검증·수정] 처리 직후 verify_file로 검사하고, 남은 것이 있으면 치환표 보강·그림 강제 가림·PDF 위치 가림 후 다시 처리.
진전이 없으면 결과를 지우고 "검증 실패"(미처리)로 기록한다 — 검증을 통과하지 못한 파일은 결과에 남기지 않는다.
"""
import os, io, re, json, collections
import engine as E, verify_file as VF, mapfix

FULL_N, STREAK_N, SAMPLE_EVERY = 20, 20, 4


_SURN = set('김이박최정강조윤장임한오서신권황안송류전홍고문양손배백허유남심노하곽성차주우구나민진지엄채원천방공현함변염여추도소석선설마길연위표명기반왕금옥육인맹제모탁국어은편용예경봉부가복태목형피두감음빈동온호범좌팽간상갈시')
_NOT_NAME = set('관리자 사용자 담당자 작성자 검토자 승인자 확인자 수행자 책임자 운영자 개발자 관리팀 품질팀 생산팀 연구소 부서장 대표자 '
                '시스템 해당없음 미사용 사용중 정상임 이상무 진행중 완료됨 검토중 승인됨 반려됨 조회만 수정만 삭제만 전체권 읽기만 '
                '기본값 설정값 입력값 결과값 측정값 기준값 시험자 제조자 포장자 판정자 출고자 입고자 요청자 접수자 처리자 등록자 변경자'.split())


def xlsx_name_columns(path, names):
    import zipfile, html as _html
    z = zipfile.ZipFile(path)
    ss = []
    if 'xl/sharedStrings.xml' in z.namelist():
        x = z.read('xl/sharedStrings.xml').decode('utf-8', 'ignore')
        for si in re.findall(r'<si>(.*?)</si>', x, re.S):
            ss.append(_html.unescape(''.join(re.findall(r'<t[^>]*>([^<]*)</t>', si))))
    out = set()
    for n in z.namelist():
        if not re.match(r'xl/worksheets/sheet\d+\.xml$', n):
            continue
        x = z.read(n).decode('utf-8', 'ignore')
        cols = collections.defaultdict(list)
        for m in re.finditer(r'<c r="([A-Z]+)\d+"([^>]*?)(?<!/)>(.*?)</c>', x, re.S):
            col, attrs, body = m.groups()
            t = None
            vm = re.search(r'<v>([^<]*)</v>', body)
            if 't="s"' in attrs and vm:
                try:
                    t = ss[int(vm.group(1))]
                except (ValueError, IndexError):
                    t = None
            else:
                tt = re.findall(r'<t[^>]*>([^<]*)</t>', body)
                t = _html.unescape(''.join(tt)) if tt else None
            if t:
                cols[col].append(t.strip())
        from detect import NAME_STOPWORDS as _NSW
        for col, vals in cols.items():
            vals = [v_ for v_ in vals if v_ not in _NSW]
            known = sum(1 for v_ in set(vals) if v_ in names)
            if not known:
                continue
            shaped = {v_ for v_ in vals if re.fullmatch(r'[가-힣]{3}', v_) and v_[0] in _SURN and v_ not in _NOT_NAME
                      and v_[-1] not in '실팀팜청과'}
            if len(shaped) > 300 or len(shaped) < 0.5 * len(set(vals)):
                continue
            if known < max(1 if len(shaped) <= 10 else 2, 0.1 * len(shaped)):
                continue
            out |= shaped
    return out - set(names)


_T_OPEN = r'<(?:a|w):t(?:\s[^>]*)?>'
_T_CLOSE = r'</(?:a|w):t>'
_BETWEEN = r'(?:(?!<(?:a|w):t[\s>/])[\s\S]){0,800}?'
_WS_NODE = _T_OPEN + r'\s*' + _T_CLOSE


def fix_split_xml(path, found, lab):
    import zipfile, shutil, tempfile
    parts = [p for p in re.split(r'\s*[\n\r\t\v]+\s*', (found or '').strip()) if p]
    if len(parts) != 2 or os.path.splitext(path)[1].lower() not in ('.docx', '.pptx', '.docm', '.pptm'):
        return 0
    b1 = r'(?<![A-Za-z0-9])' if re.match(r'[A-Za-z0-9]', parts[0]) else ''
    b2 = r'(?![A-Za-z0-9])' if re.search(r'[A-Za-z0-9]$', parts[1]) else ''
    pat = re.compile('(?P<o1>' + _T_OPEN + r')(?P<pre>[^<]*?)' + b1 + re.escape(parts[0]) + r'\s*(?P<c1>' + _T_CLOSE + ')'
                     + '(?P<mid>(?:' + _BETWEEN + _WS_NODE + ')*' + _BETWEEN + ')'
                     + '(?P<o2>' + _T_OPEN + r')\s*' + re.escape(parts[1]) + b2 + r'(?P<post>[^<]*)(?P<c2>' + _T_CLOSE + ')')
    n = 0
    td = tempfile.mkdtemp()
    try:
        tmp = os.path.join(td, 'x' + os.path.splitext(path)[1])
        with zipfile.ZipFile(path) as zi, zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as zo:
            for it in zi.infolist():
                data = zi.read(it.filename)
                if it.filename.endswith('.xml') and parts[0].encode('utf-8') in data and parts[1].encode('utf-8') in data:
                    t = data.decode('utf-8')
                    t2, k = pat.subn(lambda m: m.group('o1') + m.group('pre') + lab + m.group('c1') + m.group('mid') + m.group('o2')
                                     + m.group('post') + m.group('c2'), t)
                    if k:
                        n += k; data = t2.encode('utf-8')
                zo.writestr(it, data)
        if n:
            shutil.copyfile(tmp, path)
    finally:
        shutil.rmtree(td, ignore_errors=True)
    return n
_SPLIT_GENERIC = set('information informations system systems technology technologies solution solutions group bio biotech pharma '
                     'pharmaceutical pharmaceuticals korea company corporation corp inc ltd limited team holdings global international '
                     'services service software data center enter reenter 주식회사 제약 바이오 그룹 시스템 솔루션 정보 기술'.split())
ALWAYS_VISUAL = os.environ.get('DEID_ALWAYS_VISUAL', '1') == '1'
GROUP = {'.docx': 'word', '.docm': 'word', '.doc': 'word', '.xlsx': 'excel', '.xlsm': 'excel', '.xls': 'excel',
         '.pptx': 'ppt', '.pptm': 'ppt', '.ppt': 'ppt', '.pdf': 'pdf'}


class Policy:
    def __init__(self, state=None):
        s = state or {}
        self.n = collections.Counter(s.get('n', {})); self.streak = collections.Counter(s.get('streak', {}))
        self.fails = collections.Counter(s.get('fails', {}))

    def group(self, ext):
        return GROUP.get(ext, 'image' if ext in VF.IMG else 'other')

    def want_visual(self, ext):
        g = self.group(ext)
        if self.n[g] < FULL_N or self.streak[g] < STREAK_N:
            return True
        return self.n[g] % SAMPLE_EVERY == 0

    def record(self, ext, ok):
        g = self.group(ext); self.n[g] += 1
        if ok:
            self.streak[g] += 1
        else:
            self.streak[g] = 0; self.fails[g] += 1

    def state(self):
        return {'n': dict(self.n), 'streak': dict(self.streak), 'fails': dict(self.fails)}


def _redact_pdf(dst, hits, dpi=110):
    import pymupdf as fitz
    doc = fitz.open(dst)
    sc = 72.0 / dpi
    by = collections.defaultdict(list)
    for h in hits:
        by[h[0]].append(h[3])
    for pno, boxes in by.items():
        if pno >= doc.page_count:
            continue
        page = doc[pno]
        for (x1, y1, x2, y2) in boxes:
            # [수정] 화면(렌더링) 좌표는 회전된 쪽 기준 → 가림 표시는 회전 전 좌표로(270° 회전 스캔에서 엉뚱한 곳을 가리던 문제)
            r = fitz.Rect(x1 * sc - 1, y1 * sc - 1, x2 * sc + 1, y2 * sc + 1) * page.derotation_matrix
            page.add_redact_annot(r, fill=(0, 0, 0))
        try:
            page.apply_redactions(images=getattr(fitz, 'PDF_REDACT_IMAGE_PIXELS', 2))
        except TypeError:
            page.apply_redactions()
    tmp = dst + '.tmp.pdf'
    doc.save(tmp, garbage=3, deflate=True); doc.close()
    os.replace(tmp, dst)


def _mask_image(dst, hits):
    from PIL import Image, ImageDraw
    im = Image.open(dst); fmt = im.format; im = im.convert('RGB'); d = ImageDraw.Draw(im)
    for h in hits:
        b = h[3]
        if b:
            d.rectangle([b[0] - 2, b[1] - 2, b[2] + 2, b[3] + 2], fill=(0, 0, 0))
    im.save(dst, format=fmt or 'PNG')


def _narrow_box(txt, box, mp):
    r"""[수정] 화면 검사에서 걸린 OCR 줄 박스 → 줄 안에서 식별어가 있는 부분만(가로 비례 추정 + 글자 1개 여유).
    줄 전체를 칠하면 회사명 옆 일반 문장·표 내용까지 사라진다. 모르면 원래 박스(안전).
    덜 가려져 남으면 다음 검증에서 다시 걸려 그 부분을 또 가린다(최대 3회).
    """
    try:
        import ocr_mask as OM
        x1, y1, x2, y2 = box
        w, h = x2 - x1, y2 - y1
        if not txt or len(txt) >= 500 or h <= 0 or w < 2.5 * h:
            return box
        surf = OM.img_surfaces(mp)
        tn = txt.replace(' ', '')
        sp = OM._id_span(tn, surf)
        if not sp:
            return box
        s, e = sp
        if e - s >= 0.8 * len(tn):
            return box
        # 공백 뺀 위치 → 원래 글자 위치, 글자 폭 가중(한글 1, 영문·숫자 0.55, 공백 0.35)
        idx = [i for i, c in enumerate(txt) if c != ' ']
        a_i, b_i = idx[s], idx[e - 1] + 1
        wt = [1.0 if ord(c) > 0x2E80 else (0.35 if c == ' ' else 0.55) for c in txt]
        tot = sum(wt) or 1.0
        a = x1 + w * sum(wt[:a_i]) / tot; b = x1 + w * sum(wt[:b_i]) / tot
        m = 0.9 * h
        return (max(x1, int(a - m)), y1, min(x2, int(b + m)), y2)
    except Exception:
        return box


def verify_and_fix(dst, st, reprocess, policy, ext, log=None, orig=None):
    r"""reprocess(repl, force_mask) → 결과 파일을 다시 만든다(dst 덮어씀). 반환 (ok, 마지막 검증 결과, 시도 횟수)."""
    force = {}
    _doc_text = None
    want_vis = True if ALWAYS_VISUAL else policy.want_visual(ext)
    v = None
    post = []  # 문단으로 갈라진 키 보정 — 재처리할 때마다 결과에 다시 적용
    _reprocess0 = reprocess

    def reprocess(r, f, _rp=_reprocess0):
        _rp(r, f)
        for fnd, lb in post:
            try:
                fix_split_xml(dst, fnd, lb)
            except Exception:
                pass
    _progress = False
    _seen_vis = set()
    for attempt in range(8):
        repl = E.ReplMap(literals=st['map'], regexes=E.DEFAULT_REGEXES)
        v = VF.verify(dst, repl, visual=want_vis, orig=orig)
        if not v['ok'] and v.get('visual') and os.path.splitext(dst)[1].lower() in VF.OFFICE:
            keep = []
            for h in v['visual']:
                if len(h) > 3 and h[1] == 'name-title' and h[3] and (h[3][3] - h[3][1]) < 10:
                    core = re.sub(r'\s+', '', h[2])[:3]
                    if _doc_text is None:
                        try:
                            import processors as _P
                            _doc_text = re.sub(r'\s+', '', _P.extract_office_text(orig or dst) or '')
                        except Exception:
                            _doc_text = ''
                    if core not in _doc_text and not VF.find_media_boxes(dst, [core]):
                        if log:
                            log('  ocr-noise ignored: %s' % h[2][:20])
                        continue
                keep.append(h)
            if len(keep) != len(v['visual']):
                v = dict(v); v['visual'] = keep
                v['ok'] = not any(v.get(k) for k in ('text', 'visual', 'media', 'errors', 'orig'))
        if v.get('text') and os.path.splitext(dst)[1].lower() in VF.LINEBREAK_SAFE_EXT:
            keep_t, drop_t = [], []
            for k_, f_ in v['text']:
                if k_ in ('map', 'secret') and re.search(r'[\n\r\t\v]', f_ or ''):
                    core = re.sub(r'\s+', '', f_).lower()
                    lab_ = next((lb for kk, lb in st['map'].items() if re.sub(r'\s+', '', kk).lower() == core), None)
                    if (k_ == 'secret' and lab_ is None) or (lab_ is not None and str(lab_).startswith('[')):
                        drop_t.append(f_); continue
                keep_t.append((k_, f_))
            if drop_t:
                v = dict(v); v['text'] = keep_t
                v['notes'] = (v.get('notes') or []) + ['줄 경계 우연 일치 제외: %s' % ', '.join(repr(x)[:30] for x in drop_t[:3])]
                v['ok'] = not any(v.get(k) for k in ('text', 'visual', 'media', 'errors', 'orig'))
        if v['ok']:
            policy.record(ext, True)
            return True, v, attempt
        if attempt >= 7 or (attempt >= 3 and not _progress):
            break
        if v.get('visual'):
            v = dict(v)
            v['visual'] = [tuple(h[:3]) + ((_narrow_box(h[2], h[3], st['map']) if (h[0], h[2]) not in _seen_vis else h[3]),) + tuple(h[4:])
                           if len(h) > 3 and h[3] else h for h in v['visual']]
            _seen_vis.update((h[0], h[2]) for h in v['visual'] if len(h) > 2)
        added = mapfix.add_terms(st['map'], [(k, f) for k, f in v['text']])
        if ext in ('.xlsx', '.xlsm') and any(k == 'person' for k, _ in v['text']):
            try:
                known = {f.strip() for k, f in v['text'] if k == 'person'} | {k2 for k2, lb in st['map'].items() if str(lb).startswith('담당자')}
                more = xlsx_name_columns(orig if orig and os.path.splitext(orig)[1].lower() in ('.xlsx', '.xlsm') else dst, known)
                if more:
                    added.update(mapfix.add_terms(st['map'], [('person', x) for x in sorted(more)]) or {})
            except Exception:
                pass
        for k_, f_ in v['text']:
            if k_ != 'map' or not re.search(r'[\n\r\t\v]', f_ or ''):
                continue
            core = re.sub(r'\s+', '', f_).lower()
            lab = next((lb for kk, lb in st['map'].items() if re.sub(r'\s+', '', kk).lower() == core), None)
            if not lab or not str(lab).startswith(('담당자', '회사', '인물', '[')):
                continue
            n_add = 0
            if str(lab).startswith('['):
                if (f_, str(lab)) not in post:
                    post.append((f_, str(lab)))
                    added['(split)' + re.sub(r'\s+', ' ', f_)[:30]] = lab
                continue
            import detect as _Dsp
            _rmn = {re.sub(r'\s+', '', x).lower() for x in mapfix.REMOVED}
            for part in re.split(r'\s*[\n\r\t\v]+\s*', f_.strip()):
                if part and part not in st['map'] and part.lower() not in _SPLIT_GENERIC and \
                        (re.fullmatch(r'[A-Za-z][A-Za-z.\-]{3,}', part) or re.fullmatch(r'[가-힣]{2,}', part)):
                    pl = part.lower()
                    if pl in _rmn or (part.isascii() and (pl in _Dsp._EN_TITLE_WORDS or (str(lab).startswith('회사') and mapfix._en_word(part)))) \
                            or (not part.isascii() and part in _Dsp.NAME_STOPWORDS):
                        continue
                    st['map'][part] = lab; added[part] = lab; n_add += 1
            if not n_add and (f_, lab) not in post:
                post.append((f_, str(lab).split(' ')[0]))
                added['(split)' + re.sub(r'\s+', ' ', f_)[:30]] = lab
        # [수정] 이미 치환표에 있는 항목이 남았으면(처리 때 쓴 표가 예전 것) 최신 표로 한 번 더 처리한다
        changed = bool(added) or (bool(v['text']) and attempt == 0)
        _progress = any(not str(k).startswith('(split)') for k in added)
        _prev_forced = {k for k, val in force.items() if val and val != 'all'}
        for part, why, txt, box in v['media']:
            b = part.rsplit('/', 1)[-1].lower()
            # [수정] 그림 전체를 검게 하는 것은 로고 목록·머리글 그림·읽을 수 없는 그림, 또는 로고 크기 그림일 때만.
            # 큰 그림(화면 캡처·배경 사진)은 잡힌 영역만(로고 기호가 옆에 있을 수 있어 조금 넓혀서)
            small_img = False
            try:
                import zipfile as _zf, io as _io
                from PIL import Image as _Im
                import ocr_mask as _OM2
                with _zf.ZipFile(dst) as _z:
                    _w, _h = _Im.open(_io.BytesIO(_z.read(part))).size
                small_img = _OM2._is_logo_sized(_w, _h)
            except Exception:
                small_img = True
            if why in ('logo-bank', 'header-image-not-black', 'unreadable') or \
                    (small_img and why in ('logo', 'logo-term', 'company', 'company-fuzzy', 'id-substr')):
                spec = 'all'
            elif box:
                x1, y1, x2, y2 = box; e = max(4, int(0.6 * (y2 - y1)))
                spec = [(x1 - (2 * e if why in ('logo-term', 'company', 'company-fuzzy', 'logo') else e), y1 - e, x2 + e, y2 + e)]
            else:
                spec = 'all'
            if spec == 'all' or force.get(b) == 'all':
                force[b] = 'all'
            elif attempt >= 2 and b in _prev_forced:
                force[b] = 'all'
                if log:
                    log('  media escalate → all: %s' % b)
            else:
                force.setdefault(b, []).extend(spec)
            changed = True
        rext = os.path.splitext(dst)[1].lower()
        if v['visual'] and rext in VF.OFFICE:
            # Office 화면에서만 보이는 것: 걸린 글자를 문서 속 그림 OCR에서 찾아 그 그림의 해당 위치를 가린다
            import re as _re, detect as _D, ocr_mask as _OM
            needles = []
            for h in v['visual']:
                txt = h[2] if len(h) > 2 else ''
                rp = E.ReplMap(literals=st['map'], regexes=E.DEFAULT_REGEXES)
                needles += [txt[s:e] for s, e, _ in rp.find_spans(txt)]
                m = _OM.RE_NAME_TITLE.search(txt) or _OM.RE_NAME_TITLE.search(txt.replace(' ', ''))
                if m:
                    needles.append(m.group(0))
                    if _doc_text is None:
                        try:
                            import processors as _P
                            _doc_text = _re.sub(r'\s+', '', _P.extract_office_text(orig or dst) or '')
                        except Exception:
                            _doc_text = ''
                    nm_core = _re.sub(r'\s+', '', m.group(0))
                    if any(nm_core[:k] in _doc_text for k in (3, 2) if len(nm_core) >= k) and \
                            mapfix.add_terms(st['map'], [('person', m.group(0))]):
                        changed = True
                needles += [f for f, _ in _D.find_org_mentions(txt)]
                if len(h) > 1 and h[1] == 'company':
                    cw = _OM.company_words(st['map'])
                    _rmw = {x.lower() for x in mapfix.REMOVED}
                    for w in _re.findall(r'[A-Za-z]{5,}', txt):
                        lab = cw.get(w.lower())
                        if lab and w not in st['map'] and w.lower() not in _rmw and not mapfix._en_word(w):
                            st['map'][w] = lab; changed = True
                            needles.append(w)
                if len(h) > 1 and h[1] == 'host':
                    for mm in _OM.RE_HOST_LABEL.finditer(txt):
                        val = mm.group(1).strip('.')
                        needles.append(val)
                        if mapfix.add_terms(st['map'], [('server', val)]):
                            changed = True
                if len(h) > 1 and h[1] in ('company', 'company-fuzzy'):
                    for tok in _re.findall(r'[가-힣A-Za-z0-9㈜()&.\-]{3,}', txt):
                        if mapfix.company_like(tok) and mapfix.add_terms(st['map'], [('company', tok)]):
                            changed = True
                if not needles:
                    needles.append(txt)
            for b, boxes in VF.find_media_boxes(dst, needles).items():
                if force.get(b) != 'all':
                    force.setdefault(b, []).extend(boxes)
                    changed = True
            mapped = VF.map_page_hits_to_media(dst, v['visual'])
            for b, boxes in mapped.items():
                if force.get(b) != 'all':
                    force.setdefault(b, []).extend(boxes)
                    changed = True
            # 그림이 아닌 벡터 도형 로고(자유형 그룹): 크기가 맞는 도형을 검은 사각형으로
            # [보완] PowerPoint: 한 번 고쳐도 화면에 남으면(슬라이드 전체 벡터 그룹 속 로고 등) 그 위치에 검은 사각형을 덧씌운다
            if rext in ('.pptx', '.pptm') and (attempt >= 1 or not changed):
                try:
                    import zipfile as _zf, vecmask as _VM
                    with _zf.ZipFile(dst) as _z:
                        order = _VM.pptx_page_slides(_z)
                    f_ = 72.0 / 110 * 12700
                    for h in v['visual']:
                        if len(h) > 3 and h[3] and h[0] < len(order):
                            x1, y1, x2, y2 = h[3]
                            box = (int((x1 - 4) * f_), int((y1 - 4) * f_), int((x2 - x1 + 8) * f_), int((y2 - y1 + 8) * f_))
                            k = 'ovl:' + order[h[0]].lower()
                            if box not in force.get(k, []):
                                force.setdefault(k, []).append(box); changed = True
                except Exception:
                    pass
            if True:  # [수정] 일부 지적이 그림으로 연결돼도 나머지(벡터·EMF 로고)는 따로 찾는다
                vec_found = False
                for k, sel in VF.map_page_hits_to_vectors(dst, v['visual']).items():
                    vec_found = True
                    if k.startswith('emf:'):  # 그림으로 놓인 EMF/WMF 로고 → 그 그림 전체를 검게
                        nm = k[4:]
                        if force.get(nm) != 'all':
                            force[nm] = 'all'; changed = True
                        continue
                    cur = {tuple(x) for x in force.get(k, [])}
                    if not set(map(tuple, sel)) <= cur:
                        force[k] = sorted(cur | set(map(tuple, sel)))
                        changed = True
                # EMF/WMF 그림 속 작은 글자: 그림을 크게 그려 OCR로 위치를 찾아 가린다(그림 좌표)
                if not vec_found:
                    nd2 = [n for n in needles if n and len(n) <= 40]
                    for b, boxes in VF.find_vector_media_boxes(dst, nd2).items():
                        if force.get(b) != 'all':
                            before = len(force.get(b, []))
                            force.setdefault(b, []).extend(x for x in boxes if x not in force.get(b, []))
                            if len(force[b]) > before:
                                changed = True
        if v['visual'] and rext == '.pdf':
            _redact_pdf(dst, v['visual']); changed = True
            if not added and not v['media']:
                continue  # 결과 파일을 직접 고쳤으니 재처리 없이 다시 검사
        elif v['visual'] and rext in VF.IMG:
            _mask_image(dst, v['visual']); changed = True
            if not added:
                continue
        if log:
            log('  fix#%d added=%s force=%s vis=%d' % (attempt + 1, list(added.items())[:5], {k: (v2 if v2 == 'all' else len(v2)) for k, v2 in force.items()},
                                                   len(v['visual'])))
        if not changed:
            break
        reprocess(E.ReplMap(literals=st['map'], regexes=E.DEFAULT_REGEXES), force)
    policy.record(ext, False)
    return False, v, attempt
