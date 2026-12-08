"""[결과 전수 점검] 결과 전체(Office 글자·PDF 글자층·텍스트·파일/폴더 이름)에 치환표 원래 값·회사·사업장·이메일·IP 등이 남았는지 본다.
"""
import os, sys, json, re, zipfile, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import processors as P
import detect as D
import engine as E

BASE = os.environ.get('DEID_BASE', r'C:\deid_workspace')

def _res_root(proj):
    r"""결과 폴더: 끝난 프로젝트는 3.완료, 진행 중은 2.작업중."""
    for d in ('3.완료', '2.작업중'):
        p_ = os.path.join(BASE, d, proj)
        if os.path.isdir(p_):
            return p_
    return os.path.join(BASE, '2.작업중', proj)

OFFICE = {'.docx', '.xlsx', '.pptx', '.docm', '.xlsm', '.pptm'}
PDF = {'.pdf'}
TXT = {'.txt', '.csv', '.html', '.htm', '.xml', '.json', '.md', '.log'}


def _site_pats():
    out = []
    for s in D.KNOWN_SITES:
        if E._short_ascii_pat(s) is not None and not s.isascii():
            out.append((s, E._short_ascii_pat(s)))
        elif s.isascii():
            out.append((s, D._org_regex(s)))
        else:
            out.append((s, re.compile((r'(?<![가-힣])' if len(s) <= 3 else '') + re.escape(s))))
    return out


def file_text(fp, ext):
    if ext in OFFICE:
        return P.extract_office_text(fp)
    if ext in PDF:
        return P.extract_pdf_text(fp, max_pages=5000)
    if ext in TXT:
        try:
            b = open(fp, 'rb').read(20_000_000)
        except OSError:
            return ''
        try:
            import run_project as _R
            return _R.decode_text_bytes(b)[0]
        except Exception:
            pass
        for enc in ('utf-8', 'cp949', 'utf-16'):
            try:
                return b.decode(enc)
            except Exception:
                pass
        return b.decode('utf-8', errors='replace')
    if ext == '.zip':
        import tempfile, shutil
        parts = []
        try:
            with zipfile.ZipFile(fp) as z:
                for zi in z.infolist():
                    parts.append(zi.filename)
                    e = os.path.splitext(zi.filename)[1].lower()
                    if e in OFFICE | PDF | TXT and zi.file_size < 200_000_000:
                        td = tempfile.mkdtemp()
                        try:
                            a = os.path.join(td, 'm' + e)
                            open(a, 'wb').write(z.read(zi))
                            parts.append(file_text(a, e))
                        finally:
                            shutil.rmtree(td, ignore_errors=True)
        except Exception:
            pass
        return '\n'.join(parts)
    return ''


def scan_text(hay, repl, site_pats):
    r"""반환: [(종류, 남은 표기, 그룹대표)]"""
    hits = []
    for found, rep in D.find_org_mentions(hay):
        hits.append(('company', found, rep))
    for s, pat in site_pats:
        for m in set(pat.findall(hay)):
            hits.append(('site', m, s))
    for s, e, r in repl.find_spans(hay):
        hits.append(('map', hay[s:e], r))
    for spaced, core in D.find_spaced_names(hay):
        hits.append(('person', spaced, core))
    for c in D.find_cell_names(hay):
        hits.append(('person', c, c))
    for a in D.find_addresses(hay):
        hits.append(('address', a, a))
    for u in D.find_internal_urls(hay):
        hits.append(('url', u, u))
    for m in set(D._PW_RE.findall(hay)):
        v = m.split(';')[0].strip('.,')
        if D._looks_like_secret(v):
            hits.append(('secret', v, v))
    sec = [k for k, v in (getattr(repl, 'literals', None) or {}).items() if str(v).startswith('[비밀') and len(k) >= 6]
    if sec:
        hs = re.sub(r'\s+', '', hay)
        for k in sec:
            if k in hs:
                for f in set(re.findall(r'\s*'.join(map(re.escape, k)), hay)):
                    if f != k and f.strip() == f:
                        hits.append(('secret', f, k))
    return hits


def scan_results(proj, mp):
    outroot = _res_root(proj)
    repl = E.ReplMap(literals=mp, regexes=E.DEFAULT_REGEXES)
    site_pats = _site_pats()
    by_term = collections.defaultdict(set)
    kinds = {}
    failed = []
    scanned = opened = 0
    for dp, dn, fn in os.walk(outroot):
        for f in fn:
            fp = os.path.join(dp, f); ext = os.path.splitext(f)[1].lower()
            rel = os.path.relpath(fp, outroot)
            try:
                if ext in OFFICE and not zipfile.is_zipfile(fp):
                    failed.append(rel + ' (not zip)'); continue
                txt = file_text(fp, ext)
                if ext in OFFICE | PDF:
                    opened += 1
            except Exception as e:
                failed.append('%s (%s)' % (rel, str(e)[:80])); continue
            scanned += 1
            for kind, found, rep in scan_text(txt + '\n' + rel, repl, site_pats):
                by_term[found].add(rel)
                kinds[found] = (kind, rep)
    return by_term, kinds, failed, scanned, opened


def verify(proj):
    st_p = os.path.join(BASE, '작업기록', proj, '_repl_map.json')
    mp = json.load(open(st_p, encoding='utf-8')) if os.path.exists(st_p) else {}
    by_term, kinds, failed, scanned, opened = scan_results(proj, mp)
    outroot = _res_root(proj)
    origroot = os.path.join(BASE, '1.원본', proj)
    on = sum(len(fn) for _, _, fn in os.walk(origroot)) if os.path.isdir(origroot) else -1
    rn = sum(len(fn) for _, _, fn in os.walk(outroot))
    files = sorted({r for v in by_term.values() for r in v})
    res = {'proj': proj, 'orig_files': on, 'result_files': rn, 'scanned': scanned,
           'format_opened': opened, 'format_failed': failed[:50],
           'leftover_terms': {k: len(v) for k, v in sorted(by_term.items(), key=lambda x: -len(x[1]))},
           'leftover_kinds': {k: kinds[k][0] for k in by_term},
           'leftover_files': len(files),
           'leftover_samples': {k: sorted(v)[:3] for k, v in list(by_term.items())[:40]}}
    outp = os.path.join(BASE, '작업기록', proj, '_verify_existing.json')
    os.makedirs(os.path.dirname(outp), exist_ok=True)
    json.dump(res, open(outp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    lt = res['leftover_terms']
    print(json.dumps({'proj': proj, 'orig_files': on, 'result_files': rn, 'scanned': scanned,
                      'format_opened': opened, 'leftover_files': len(files),
                      'leftover_terms': dict(list(lt.items())[:30])}, ensure_ascii=False))
    if failed:
        print('FAILED(sample):', failed[:5])


if __name__ == '__main__':
    verify(sys.argv[1])
