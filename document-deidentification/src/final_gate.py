"""[최종 관문] 완료로 넘기기 직전, 처리 때와 코드·치환표 판본이 다른 결과 파일을 현재 규칙으로 다시 검사하고, 걸리면 재처리한다.
실패가 남으면 프로젝트를 완료로 보내지 않는다(attention).
"""
import os, sys, json, hashlib, zipfile, tempfile, shutil, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

_VER_FILES = ('verify_file.py', 'ocr_mask.py', 'engine.py', 'detect.py', 'mapfix.py', 'perfile.py', 'processors.py',
              'logo_mask.py', 'vecmask.py', 'verify_existing.py', 'run_project.py', 'convert_office.py')


_BY = 'gate2' if __name__ == '__main__' else 'inproc'


def code_version():
    r"""처리·검증 결과에 영향을 주는 코드와 로고 목록의 지문."""
    h = hashlib.sha1()
    for f in _VER_FILES:
        p = os.path.join(HERE, f)
        if os.path.exists(p):
            h.update(open(p, 'rb').read())
    bank = os.path.join(HERE, '_logo_templates', 'bank.json')
    if os.path.exists(bank):
        h.update(open(bank, 'rb').read())
    return h.hexdigest()[:12]


def _check(path, repl, orig, VF):
    r"""반환 (ok, 남은 것 요약)."""
    e = os.path.splitext(path)[1].lower()
    if e == '.zip':
        bad = []
        td = tempfile.mkdtemp()
        try:
            with zipfile.ZipFile(path) as z:
                for n in z.namelist():
                    me = os.path.splitext(n)[1].lower()
                    if me not in VF.OFFICE + VF.IMG + ('.pdf',):
                        continue
                    a = os.path.join(td, 'm' + me)
                    with open(a, 'wb') as f:
                        f.write(z.read(n))
                    v = VF.verify(a, repl, visual=(me == '.pdf' or me in VF.IMG), media=True, orig=None)
                    if not v['ok']:
                        bad.append('%s: %s' % (n[-60:], _left(v)))
                    os.remove(a)
        finally:
            shutil.rmtree(td, ignore_errors=True)
        return not bad, '; '.join(bad)[:300]
    visual = e == '.pdf' or e in VF.IMG
    v = VF.verify(path, repl, visual=visual, media=True, orig=orig if orig and os.path.exists(orig) else None)
    return v['ok'], _left(v)


_W = {}


def _init_worker(mp):
    import engine as E, verify_file as VF
    _W['repl'] = E.ReplMap(literals=mp, regexes=E.DEFAULT_REGEXES); _W['VF'] = VF
    _install_cache()


def _install_cache():
    try:  # 로고 대조 결과 디스크 캐시(결과 동일)
        import _disk_cache
        _disk_cache.install()
    except Exception:
        pass


def _check_job(dst, orig):
    try:
        return _check(dst, _W['repl'], orig, _W['VF'])
    except Exception as ex:
        return False, 'error %s' % str(ex)[:120]


GATE_PAR_MIN = int(os.environ.get('DEID_GATE_PAR_MIN', '150'))
GATE_PAR_MAX = int(os.environ.get('DEID_GATE_PAR_MAX', '6'))


def _left(v):
    return '; '.join('%s %s' % (k, str(v[k][:2])[:120]) for k in ('text', 'visual', 'media', 'errors', 'orig', 'meta') if v.get(k))


def gate(proj, st=None, log=print):
    r"""재처리로 치환표가 또 늘면 앞서 통과한 파일도 다시 확인 — 재처리가 없을 때까지(최대 3회)."""
    import run_project as R
    _install_cache()
    st = st or R.load_state(proj)
    ef = [rp for rp, r in st.get('files', {}).items() if r.get('status') == 'error' and '검증' in (r.get('error') or '')]
    ef += [rp for rp, r in st.get('files', {}).items() if r.get('status') == 'unprocessed' and '미지원 형식' in (r.get('reason') or '')
           and os.path.splitext(rp)[1].lower() in R.OLD_OFFICE]
    if ef:
        log('[final-gate] 검증 실패 %d개를 현재 코드로 다시 처리' % len(ef))
        for rp in ef:
            st['files'].pop(rp, None)
        R.phase_process(proj, st)
        R.save_state(proj, st)
        log('[final-gate] 다시 처리 결과: 완료 %d / 실패 %d' % (sum(1 for rp in ef if (st['files'].get(rp) or {}).get('status') == 'done'),
                                                          sum(1 for rp in ef if (st['files'].get(rp) or {}).get('status') == 'error')))
    left = []
    for rnd in range(3):
        left, nre = _round(proj, st, log)
        if nre == 0:
            break
        log('[final-gate] round %d: 재처리 %d → 치환표 변경분까지 다시 확인' % (rnd + 1, nre))
    return left


def _round(proj, st, log):
    import run_project as R, engine as E, verify_file as VF
    ver = R._code_ver()
    repl = E.ReplMap(literals=st['map'], regexes=E.DEFAULT_REGEXES)
    files = st.get('files', {})
    msig = R.map_sig(st['map'])

    def _same(d, need_by=False):
        d = d or {}
        if need_by and not d.get('by'):
            return False
        return d.get('ver') == ver and d.get('map') == msig
    # 코드 판본 또는 치환표가 처리 때와 다르면 다시 검사(처리 뒤 늘어난 치환표 항목이 예전 파일에 남았는지까지)
    todo = [rp for rp, r in files.items() if r.get('status') == 'done' and not _same(r.get('verify')) and not _same(r.get('final'), True)]
    log('[final-gate] ver=%s map=%s done=%d recheck=%d' % (ver, msig, sum(1 for r in files.values() if r.get('status') == 'done'), len(todo)))
    bad = []
    t0 = time.time()
    jobs = []
    for rp in todo:
        rec = files[rp]
        dst = os.path.join(R.DEID, proj, rec.get('dst_rel') or rp)
        if not os.path.exists(dst):
            bad.append(rp); continue
        kind = rec.get('kind')
        if kind == 'convert_office':
            orig = R._conv_cache_path(proj, rp)
        elif rec.get('converted_from'):
            orig = None  # 비zip 압축·HEIC 변환본은 원본 대조 없음(안의 문서는 개별 검사)
        else:
            orig = os.path.join(R.ORIG, proj, rp)
        jobs.append((rp, dst, orig))

    def _done(i, rp, ok, why):
        rec = files[rp]
        if ok:
            rec['final'] = {'ver': ver, 'map': msig, 'ok': True, 'by': _BY}
        else:
            bad.append(rp); log('  [final-gate] 다시 처리: %s | %s' % (rp[-80:], why[:200]))
        if (i + 1) % 50 == 0:
            R.save_state(proj, st)
            log('  [final-gate] %d/%d (%.0f분)' % (i + 1, len(jobs), (time.time() - t0) / 60))

    nw = min(GATE_PAR_MAX, len(jobs) // 75) if len(jobs) >= GATE_PAR_MIN else 0
    if nw >= 2:
        from concurrent.futures import ProcessPoolExecutor, as_completed
        log('[final-gate] 병렬 재검사 %d개 프로세스' % nw)
        with ProcessPoolExecutor(max_workers=nw, initializer=_init_worker, initargs=(st['map'],)) as ex:
            futs = {ex.submit(_check_job, dst, orig): rp for rp, dst, orig in jobs}
            for i, f in enumerate(as_completed(futs)):
                try:
                    ok, why = f.result()
                except Exception as e2:
                    ok, why = False, 'error %s' % str(e2)[:120]
                _done(i, futs[f], ok, why)
    else:
        for i, (rp, dst, orig) in enumerate(jobs):
            try:
                ok, why = _check(dst, repl, orig, VF)
            except Exception as ex:
                ok, why = False, 'error %s' % str(ex)[:120]
            _done(i, rp, ok, why)
    R.save_state(proj, st)
    if bad:
        # 현재 코드로 다시 처리·검증(수정 루프·화면 렌더링 포함). 결과 파일은 같은 이름으로 덮어쓴다
        for rp in bad:
            files.pop(rp, None)
        R.phase_process(proj, st)
        for rp in bad:
            r = st['files'].get(rp) or {}
            if r.get('status') == 'done':
                r['final'] = {'ver': ver, 'map': R.map_sig(st['map']), 'ok': True, 'reprocessed': True, 'by': _BY}
            elif r.get('status') == 'error' and '검증' not in (r.get('error') or ''):
                r['error'] = '최종 재검증 실패: ' + (r.get('error') or '')[:150]
        R.save_state(proj, st)
    left = [rp for rp in bad if (st['files'].get(rp) or {}).get('status') != 'done']
    log('[final-gate] rechecked=%d reprocessed=%d still_failing=%d' % (len(todo), len(bad), len(left)))
    st.setdefault('final_gate', {}).update({'ver': ver, 'rechecked': len(todo), 'reprocessed': len(bad), 'failing': len(left),
                                             'at': time.strftime('%m-%d %H:%M')})
    R.save_state(proj, st)
    try:
        VF.dump_org_candidates(os.path.join(R.WORK, proj, '_org_candidates.json'))
    except Exception:
        pass
    return left, len(bad)


if __name__ == '__main__':
    # 따로 실행(orchestrate가 3.완료로 넘기기 직전): 이 시점 디스크의 최신 코드·규칙으로 검사. 실패가 남으면 종료 코드 2
    left = gate(sys.argv[1])
    sys.exit(2 if left else 0)
