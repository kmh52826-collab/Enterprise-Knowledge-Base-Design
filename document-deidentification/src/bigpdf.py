"""[큰 PDF] 쪽 수가 많은 PDF를 묶음으로 나눠 여러 프로세스가 동시에 처리·검증한 뒤 합친다(묶음 결과 재사용, 시스템 전체 동시 한도).
"""
import os, sys, json, hashlib, time, shutil, re

BIG_PAGES = int(os.environ.get('DEID_BIGPDF_PAGES', '120'))
CHUNK = int(os.environ.get('DEID_BIGPDF_CHUNK', '40'))
WORKERS = int(os.environ.get('DEID_BIGPDF_WORKERS', '3'))
MAX_CHUNKS = 40
MAX_CONC = int(os.environ.get('DEID_BIGPDF_CONC', '3'))


def _acquire_slot(log=print):
    r"""작업기록/_bigpdf_slots/s<i>.lock 중 하나를 잠근다(프로세스가 죽으면 잠금 자동 해제). 자리가 없으면 기다린다."""
    import msvcrt, run_project as R
    d = os.path.join(R.WORK, '_bigpdf_slots')
    os.makedirs(d, exist_ok=True)
    waited = 0
    while True:
        for i in range(MAX_CONC):
            f = open(os.path.join(d, 's%d.lock' % i), 'a+')
            try:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                if waited:
                    log('[bigpdf] 자리 얻음(%d분 대기)' % (waited // 60))
                return f
            except OSError:
                f.close()
        if waited == 0:
            log('[bigpdf] 동시 처리 한도 %d — 자리 기다림' % MAX_CONC)
        time.sleep(30); waited += 30


def _release_slot(f):
    try:
        import msvcrt
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
    except Exception:
        pass
    try:
        f.close()
    except Exception:
        pass


def pages_if_big(src):
    try:
        import pymupdf as fitz
        d = fitz.open(src)
        n = d.page_count
        d.close()
        return n if n >= BIG_PAGES else 0
    except Exception:
        return 0


_RM = set()  # 이 프로젝트의 _map_remove 키(묶음 작업 프로세스의 mapfix에 넘김)


def _work(args):
    i, csrc, cdst, mp, shard_env, pol_state = args[:6]
    os.environ['DEID_SHARD'] = shard_env
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import engine as E, processors as P, perfile as PF, mapfix as MF
    if len(args) > 6:
        MF.REMOVED = set(args[6])
    t0 = time.time()
    st = {'map': dict(mp)}
    repl = E.ReplMap(literals=st['map'], regexes=E.DEFAULT_REGEXES)
    stt = P.process_pdf(csrc, cdst, repl)
    pol = PF.Policy(pol_state)
    ok, v, tries = PF.verify_and_fix(cdst, st, lambda r, f, s=csrc, d=cdst: P.process_pdf(s, d, r), pol, '.pdf', orig=csrc)
    add = {k: val for k, val in st['map'].items() if k not in mp}
    left = None if ok else {k: [str(x)[:160] for x in v[k][:6]] for k in ('text', 'visual', 'media', 'errors', 'orig') if v and v.get(k)}
    keep = {k: stt.get(k) for k in ('text_repl', 'img_masked', 'scan_pages', 'raster_pages', 'sig_widgets', 'vector_ocr_pages') if stt.get(k)}
    return i, ok, tries, keep, add, left, int(time.time() - t0)


def process(proj, st, src, dst, rp, log=print):
    import pymupdf as fitz
    import run_project as R
    global _RM
    _RM = R.removed_keys(proj)
    doc = fitz.open(src)
    if doc.needs_pass:
        raise RuntimeError('pdf encrypted')
    n = doc.page_count
    chunk = max(CHUNK, -(-n // MAX_CHUNKS))
    ranges = [(a, min(n, a + chunk) - 1) for a in range(0, n, chunk)]
    key = hashlib.md5(('%s|%d|%d|%d' % (rp, os.path.getsize(src), n, chunk)).encode('utf-8')).hexdigest()[:16]
    wd = os.path.join(R.WORK, proj, '_bigpdf', key)
    os.makedirs(wd, exist_ok=True)
    meta_p = os.path.join(wd, 'done.json')
    try:
        done = json.load(open(meta_p, encoding='utf-8'))
    except Exception:
        done = {}
    for i, (a, b) in enumerate(ranges):
        cs = os.path.join(wd, 's%03d.pdf' % i)
        if str(i) not in done and not os.path.exists(cs):
            out = fitz.open()
            out.insert_pdf(doc, from_page=a, to_page=b)
            out.save(cs, garbage=1)
            out.close()
    doc.close()
    todo = [i for i in range(len(ranges)) if str(i) not in done or not os.path.exists(os.path.join(wd, 'c%03d.pdf' % i))]
    sh = os.environ.get('DEID_SHARD')
    try:
        k, nsh = (int(x) for x in sh.split('/')) if sh else (0, 1)
    except ValueError:
        k, nsh = 0, 1
    nslot = nsh * len(ranges)
    log('[bigpdf] %s: %d쪽 → %d묶음(%d쪽씩), 남은 %d묶음, 동시 %d' % (rp[-60:], n, len(ranges), chunk, len(todo), min(WORKERS, len(todo) or 1)))
    fails = []
    t0 = time.time()
    slot = _acquire_slot(log) if todo else None
    try:
        _run_chunks(todo, wd, ranges, st, k, nslot, meta_p, done, fails, t0, log)
    finally:
        if slot is not None:
            _release_slot(slot)
    if fails:
        raise RuntimeError('검증 실패: 큰 PDF 묶음 %d/%d 실패 %s' % (len(fails), len(ranges), str(fails[0])[:150]))
    for _again in range(2):
        try:
            return _merge(wd, ranges, st, dst, n, chunk, done)
        except _MergeLeft as ml:
            words = [str(x[1]) for x in ml.text if isinstance(x, (list, tuple)) and len(x) > 1 and str(x[1]).strip()]
            bad = _chunks_with(wd, ranges, words)
            log('  [bigpdf] 합친 검사 남은 글자 %s → 묶음 %s 다시 처리' % (str(ml.text)[:80], bad))
            if not bad:
                raise RuntimeError('검증 실패: 합친 큰 PDF 글자 검사 %s' % str(ml.text)[:150])
            for i in bad:
                done.pop(str(i), None)
                try:
                    os.remove(os.path.join(wd, 'c%03d.pdf' % i))
                except OSError:
                    pass
            fails = []
            slot = _acquire_slot(log)
            try:
                _run_chunks(bad, wd, ranges, st, k, nslot, meta_p, done, fails, t0, log)
            finally:
                _release_slot(slot)
            if fails:
                raise RuntimeError('검증 실패: 큰 PDF 묶음 %d/%d 실패 %s' % (len(fails), len(ranges), str(fails[0])[:150]))
    return _merge(wd, ranges, st, dst, n, chunk, done)


class _MergeLeft(RuntimeError):
    def __init__(self, text):
        super().__init__('검증 실패: 합친 큰 PDF 글자 검사 %s' % str(text)[:150])
        self.text = text or []


def _chunks_with(wd, ranges, words):
    r"""남은 글자(공백 무시)가 들어 있는 묶음 번호."""
    import pymupdf as fitz
    ws = [re.sub(r'\s+', '', w) for w in words if re.sub(r'\s+', '', w)]
    bad = []
    for i in range(len(ranges)):
        try:
            c = fitz.open(os.path.join(wd, 'c%03d.pdf' % i))
            t = re.sub(r'\s+', '', ''.join(pg.get_text() for pg in c))
            c.close()
        except Exception:
            continue
        if any(w in t for w in ws):
            bad.append(i)
    return bad


def _run_chunks(todo, wd, ranges, st, k, nslot, meta_p, done, fails, t0, log):
    if todo:
        from concurrent.futures import ProcessPoolExecutor, as_completed
        with ProcessPoolExecutor(max_workers=min(WORKERS, len(todo))) as ex:
            futs = [ex.submit(_work, (i, os.path.join(wd, 's%03d.pdf' % i), os.path.join(wd, 'c%03d.pdf' % i), st['map'],
                                      '%d/%d' % (k * len(ranges) + i, nslot), st.get('policy'), sorted(_RM))) for i in todo]
            for f in as_completed(futs):
                try:
                    i, ok, tries, keep, add, left, sec = f.result()
                except Exception as e:
                    fails.append(('?', 'error %s' % str(e)[:160]))
                    continue
                _rmn = {re.sub(r'\s+', '', x).lower() for x in _RM}
                for kk, vv in add.items():
                    if kk not in st['map'] and re.sub(r'\s+', '', kk).lower() not in _rmn:  # 뺀 키는 합치지 않음
                        st['map'][kk] = vv
                if ok:
                    done[str(i)] = {'tries': tries, 'stats': keep, 'sec': sec}
                    tmp = meta_p + '.tmp'
                    json.dump(done, open(tmp, 'w', encoding='utf-8'))
                    os.replace(tmp, meta_p)
                else:
                    fails.append((i, left))
                log('  [bigpdf] 묶음 %d %s tries=%s %ds (완료 %d/%d, %.0f분)' % (i, 'ok' if ok else 'FAIL', tries, sec, len(done), len(ranges), (time.time() - t0) / 60))


def _merge(wd, ranges, st, dst, n, chunk, done):
    import pymupdf as fitz
    res = fitz.open()
    for i in range(len(ranges)):
        c = fitz.open(os.path.join(wd, 'c%03d.pdf' % i))
        res.insert_pdf(c)
        c.close()
    try:
        res.set_metadata({})
    except Exception:
        pass
    res.save(dst, garbage=3, deflate=True)
    res.close()
    import engine as E, verify_file as VF
    repl = E.ReplMap(literals=st['map'], regexes=E.DEFAULT_REGEXES)
    v = VF.verify(dst, repl, visual=False, media=False)
    if not v['ok']:
        if v.get('text') and not v.get('errors'):
            raise _MergeLeft(v.get('text'))
        raise RuntimeError('검증 실패: 합친 큰 PDF 글자 검사 %s' % str(v.get('text') or v.get('errors'))[:150])
    stats = {'type': 'pdf', 'pages': n, 'chunked': len(ranges), 'chunk_pages': chunk,
             'max_tries': max([d.get('tries', 0) for d in done.values()] or [0])}
    for d in done.values():
        for kk, vv in (d.get('stats') or {}).items():
            if isinstance(vv, (int, float)):
                stats[kk] = stats.get(kk, 0) + vv
    shutil.rmtree(wd, ignore_errors=True)  # 원본에서 나온 묶음 파일 정리
    return stats
