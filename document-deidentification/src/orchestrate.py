"""[전체 자동 진행] 대상 목록의 프로젝트를 끝까지 처리한다.

- 준비 스레드: 원본 복사(읽기 전용 원본 → 1.원본) → 파일 목록 → 선별 → 치환표 → 검토 자료(_review_ready)
- 처리 워커: drive.py → 최종 관문(final_gate.py, 새 프로세스) → 결과요약 → 정리 → 3.완료로 이동
- 공유 GPU OCR 서버(ocr_server.py)를 띄우고 죽으면 다시 띄운다.

사용: python orchestrate.py [--workers N] [--skip 번호,번호]
"""
import os, sys, json, time, shutil, threading, subprocess, collections
HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.environ.get('DEID_BASE', r'C:\deid_workspace')
W = os.path.join(BASE, '작업기록'); ORIG = os.path.join(BASE, '1.원본'); DEID = os.path.join(BASE, '2.작업중')
DONE = os.path.join(BASE, '3.완료')  # 끝난 프로젝트 결과는 3.완료로 옮긴다(2.비식별화 → 2.작업중으로 이름 변경)
args = sys.argv[1:]
SKIP = set(args[args.index('--skip') + 1].split(',')) if '--skip' in args else set()
WORKERS = int(args[args.index('--workers') + 1]) if '--workers' in args else 3
REVIEW_WAIT = int(os.environ.get('DEID_REVIEW_WAIT_MIN', '60')) * 60
PREP_AHEAD = max(4, WORKERS)
tgt = json.load(open(os.path.join(W, '_대상목록.json'), encoding='utf-8'))
EXT = tgt['ext']
PROJECTS = [p['project'] for p in tgt['projects'] if str(p.get('num', '')) not in SKIP]
SP = os.path.join(W, '_orchestrator.json')
LOCK = threading.Lock()
ST = json.load(open(SP, encoding='utf-8')) if os.path.exists(SP) else {}


def save():
    with LOCK:
        json.dump(ST, open(SP, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def log(s):
    line = time.strftime('%m-%d %H:%M:%S ') + s
    with LOCK:
        with open(os.path.join(W, '_orchestrator.log'), 'a', encoding='utf-8') as f:
            f.write(line + '\n')
    print(line, flush=True)


def stage(p):
    return ST.get(p, {}).get('stage', 'queued')


def set_stage(p, s, **kw):
    with LOCK:
        d = ST.setdefault(p, {}); d['stage'] = s; d['t_' + s] = time.strftime('%m-%d %H:%M'); d.update(kw)
    save(); log('%s → %s %s' % (p[:50], s, kw if kw else ''))


def run(pyfile, *a, logname=None, timeout=None):
    env = dict(os.environ, DEID_BASE=BASE, PYTHONWARNINGS='ignore')
    out = open(logname, 'a', encoding='utf-8') if logname else subprocess.DEVNULL
    r = subprocess.run([sys.executable, '-u', os.path.join(HERE, pyfile)] + list(a), cwd=HERE, env=env,
                       stdout=out, stderr=subprocess.STDOUT, timeout=timeout)
    if logname:
        out.close()
    return r.returncode


def under(path, root):
    return os.path.abspath(path).lower().startswith(os.path.abspath(root).lower() + os.sep)


def prep(p):
    wd = os.path.join(W, p); os.makedirs(wd, exist_ok=True)
    free = shutil.disk_usage(BASE).free
    if free < 100 * 1024 ** 3:
        return False
    set_stage(p, 'copying')
    src = os.path.join(EXT, p); dst = os.path.join(ORIG, p)
    if os.path.exists(os.path.join(wd, '_copied_ok')):
        r = subprocess.CompletedProcess([], 0)
    else:
        r = subprocess.run(['robocopy', src, dst, '/E', '/R:1', '/W:1', '/NP', '/NFL', '/NDL', '/LOG:' + os.path.join(wd, '_copy.log')],
                       capture_output=True)
    if r.returncode >= 8:
        if not os.path.isdir(EXT) or not os.path.isdir(src):
            with LOCK:
                ST[p]['stage'] = 'queued'
            save(); log('%s 외장하드 없음 — 대기열로 되돌림' % p[:50]); time.sleep(60)
            return True
        set_stage(p, 'copy_failed', code=r.returncode); return True
    lg = os.path.join(wd, '_prep.log')
    if not os.path.exists(os.path.join(wd, '_state.json')) or not json.load(open(os.path.join(wd, '_state.json'), encoding='utf-8')).get('inventory'):
        run('run_project.py', p, 'inventory', logname=lg)
    run('select_files.py', p, logname=lg)
    stp = os.path.join(wd, '_state.json')
    s = json.load(open(stp, encoding='utf-8'))
    if not s.get('map'):
        run('run_project.py', p, 'map', logname=lg)
    run('_map_audit.py', p, '--fix', logname=os.path.join(wd, '_audit.log'))  # 과잉 치환 위험 키 자동 제거
    env_out = dict(os.environ, LOGO_OUT=wd, DEID_BASE=BASE, PYTHONWARNINGS='ignore')
    subprocess.run([sys.executable, os.path.join(HERE, '_logo_candidates.py'), dst, os.path.join(wd, '_conv')], cwd=HERE, env=env_out,
                   stdout=open(os.path.join(wd, '_logo.log'), 'w', encoding='utf-8'), stderr=subprocess.STDOUT)
    with open(os.path.join(wd, '_map_review.txt'), 'w', encoding='utf-8') as f:
        subprocess.run([sys.executable, os.path.join(HERE, '_show_map.py'), p, '120'], cwd=HERE, env=env_out, stdout=f, stderr=subprocess.DEVNULL)
    open(os.path.join(wd, '_review_ready'), 'w').close()
    set_stage(p, 'review')
    return True


def cleanup(p):
    wd = os.path.join(W, p); od = os.path.join(ORIG, p)
    if under(od, ORIG) and os.path.isdir(od):
        shutil.rmtree(od, ignore_errors=True)
    if under(wd, W) and os.path.isdir(wd):
        for n in os.listdir(wd):
            if n == '결과요약.md':
                continue
            fp = os.path.join(wd, n)
            (shutil.rmtree if os.path.isdir(fp) else os.remove)(fp)
    # 0.* 하위 프로젝트: 상위 임시 폴더는 비었을 때만
    par = os.path.dirname(od)
    if par != ORIG and under(par, ORIG) and os.path.isdir(par) and not os.listdir(par):
        os.rmdir(par)


def progress_line(p, t0):
    wd = os.path.join(W, p)
    st = json.load(open(os.path.join(wd, '_state.json'), encoding='utf-8'))
    files = st.get('files', {})
    c = collections.Counter(r.get('status') for r in files.values())
    n_inv = len(st.get('inventory', []))
    done = c.get('done', 0); ex = c.get('excluded', 0); un = c.get('error', 0) + c.get('unprocessed', 0) + (n_inv - len(files))
    hrs = max(1e-6, (time.time() - t0) / 3600)
    status = '완료' if un == 0 else '일부 완료'
    line = '| %s | %s | %d·%d·%d·%d | %s~%s | %.0f |\n' % (p, status, n_inv, done, ex, un, time.strftime('%m-%d %H:%M', time.localtime(t0)),
                                                         time.strftime('%m-%d %H:%M'), n_inv / hrs)
    with LOCK:
        with open(os.path.join(W, '_진행현황.md'), 'a', encoding='utf-8') as f:
            f.write(line)
    return status, un, files


def process(p):
    wd = os.path.join(W, p); t0 = time.time()
    set_stage(p, 'processing')
    rc = run('drive.py', p, logname=os.path.join(wd, '_drive.log'))
    if os.path.exists(os.path.join(W, '_stop')):
        set_stage(p, 'approved'); return  # 중지 요청: 다음 시작 때 이어서 처리
    try:
        st_ = json.load(open(os.path.join(wd, '_state.json'), encoding='utf-8'))
        missing = len(st_.get('inventory', [])) - len(st_.get('files', {}))
    except Exception:
        missing = -1
    if rc != 0 or missing != 0:
        set_stage(p, 'attention', drive_rc=rc, missing=missing)
        return
    if os.path.exists(os.path.join(W, '_stop')):
        set_stage(p, 'approved'); return
    set_stage(p, 'final_gate')
    grc = run('final_gate.py', p, logname=os.path.join(wd, '_final_gate.log'))
    if os.path.exists(os.path.join(W, '_stop')):
        set_stage(p, 'approved'); return
    if grc != 0:
        set_stage(p, 'attention', final_gate_rc=grc)
        return
    run('make_summary.py', p, logname=os.path.join(wd, '_summary.log'))
    status, un, files = progress_line(p, t0)
    vf = [k for k, r in files.items() if r.get('status') == 'error' and ('검증' in (r.get('error') or '') or 'checkpoint' in (r.get('error') or ''))]
    if vf:
        set_stage(p, 'attention', verify_failed=len(vf), unprocessed=un, rc=rc)  # 정리하지 않고 남김(코드 보완 후 재처리)
    else:
        cleanup(p)
        move_done(p)
        set_stage(p, 'finished', status=status, unprocessed=un, rc=rc)


def move_done(p):
    r"""끝난(검증 완료·정리된) 프로젝트 결과: 2.작업중/<proj> → 3.완료/<proj>."""
    src = os.path.join(DEID, p); dst = os.path.join(DONE, p)
    if not (under(src, DEID) and os.path.isdir(src) and under(dst, DONE)):
        return
    try:
        if os.path.isdir(dst):
            shutil.rmtree(dst)  # 다시 처리(redo)한 프로젝트의 예전 결과
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.move(src, dst)
        par = os.path.dirname(src)  # 0.* 하위 프로젝트: 상위 폴더는 비었을 때만
        if par != DEID and under(par, DEID) and os.path.isdir(par) and not os.listdir(par):
            os.rmdir(par)
        log('%s → 3.완료로 이동' % p[:50])
    except Exception as ex:
        log('%s 3.완료 이동 실패: %s' % (p[:50], str(ex)[:120]))


REDO_LOCK = threading.Lock()


def _check_redo():
    r"""[운영] 끝난 프로젝트를 처음부터 다시(규칙 보완 후): 작업기록/<proj>/_redo → 결과 폴더 삭제 후 대기열로."""
    with REDO_LOCK:  # 준비 스레드가 동시에 같은 프로젝트를 되돌리지 않게
        _check_redo_locked()


def _check_redo_locked():
    for p in PROJECTS:
        wd = os.path.join(W, p)
        if stage(p) in ('finished', 'attention') and os.path.exists(os.path.join(wd, '_redo')):
            for root_ in (DEID, DONE):
                od = os.path.join(root_, p)
                if under(od, root_) and os.path.isdir(od):
                    shutil.rmtree(od, ignore_errors=True)
            for n in ('_redo', '_state.json', '_repl_map.json', '_approved', '_review_ready'):
                try:
                    os.remove(os.path.join(wd, n))
                except OSError:
                    pass
            with LOCK:
                ST[p] = {'stage': 'queued', 'redo': time.strftime('%m-%d %H:%M')}
            save(); log('%s → 다시 처리(redo)' % p[:50])


def _claim_prep():
    _check_redo()
    with LOCK:
        pending = [p for p in PROJECTS if ST.get(p, {}).get('stage', 'queued') == 'queued']
        if not pending:
            return None, True
        ahead = [p for p in PROJECTS if ST.get(p, {}).get('stage') in ('copying', 'review', 'approved')]
        if len(ahead) >= PREP_AHEAD:
            return None, False
        ready = [q for q in pending if os.path.exists(os.path.join(W, q, '_copied_ok'))]
        if ready:
            p = ready[0]
        else:
            if os.path.exists(os.path.join(W, '_hold_ext')) or not os.path.isdir(EXT):
                return None, False
            p = pending[0]
        ST.setdefault(p, {})['stage'] = 'copying'
        return p, False


def prep_loop():
    while True:
        p, finished = _claim_prep()
        if finished:
            return
        if p is None:
            time.sleep(30); continue
        try:
            if not prep(p):
                with LOCK:
                    ST[p]['stage'] = 'queued'
                log('디스크 여유 부족 — 대기'); time.sleep(300)
        except Exception as ex:
            set_stage(p, 'prep_error', err=str(ex)[:200])


def next_ready():
    with LOCK:
        for p in PROJECTS:
            s = ST.get(p, {}).get('stage')
            wd = os.path.join(W, p)
            if s == 'attention' and os.path.exists(os.path.join(wd, '_retry')):
                try:
                    os.remove(os.path.join(wd, '_retry'))
                except OSError:
                    pass
                ST[p]['stage'] = 'approved'; s = 'approved'
            if s == 'review':
                t = os.path.getmtime(os.path.join(wd, '_review_ready')) if os.path.exists(os.path.join(wd, '_review_ready')) else 0
                if os.path.exists(os.path.join(wd, '_approved')) or time.time() - t > REVIEW_WAIT:
                    ST[p]['stage'] = 'approved'
            if ST.get(p, {}).get('stage') == 'approved':
                ST[p]['stage'] = 'claimed'
                return p
    return None


def worker(i):
    while True:
        if os.path.exists(os.path.join(W, '_stop')):
            log('stop flag — 워커 %d 종료' % i); return
        p = next_ready()
        if p is None:
            if all(stage(q) in ('finished', 'attention', 'copy_failed', 'prep_error') for q in PROJECTS):
                return
            time.sleep(20); continue
        try:
            process(p)
        except Exception as ex:
            set_stage(p, 'process_error', err=str(ex)[:200])


def _start_ocr_server(port, key):
    from multiprocessing.connection import Client
    env = dict(os.environ, DEID_BASE=BASE, PYTHONWARNINGS='ignore', DEID_OCR_AUTH=key)
    env.pop('DEID_OCR_SERVER', None)
    out = open(os.path.join(W, '_ocr_server.log'), 'a', encoding='utf-8')
    pr = subprocess.Popen([sys.executable, '-u', os.path.join(HERE, 'ocr_server.py'), str(port)], cwd=HERE, env=env,
                          stdout=out, stderr=subprocess.STDOUT)
    for _ in range(180):
        if pr.poll() is not None:
            raise RuntimeError('OCR 서버 시작 실패(로그 _ocr_server.log)')
        try:
            Client(('127.0.0.1', port), authkey=key.encode()).close()
            return pr
        except Exception:
            time.sleep(1)
    raise RuntimeError('OCR 서버 응답 없음')


def ocr_server_keeper():
    r"""OCR 서버가 죽으면 같은 포트·키로 다시 띄운다(워커는 최대 1분 재연결 대기)."""
    global OCR_PR
    while True:
        time.sleep(15)
        if OCR_PR is not None and OCR_PR.poll() is not None:
            log('OCR 서버 종료 감지(code %s) — 재시작' % OCR_PR.returncode)
            try:
                OCR_PR = _start_ocr_server(OCR_PORT, OCR_KEY)
                log('OCR 서버 재시작 완료')
            except Exception as ex:
                log('OCR 서버 재시작 실패: %s' % ex)


OCR_PR = None
if __name__ == '__main__':
    log('시작: 대상 %d개, 워커 %d, 검토 대기 %d분' % (len(PROJECTS), WORKERS, REVIEW_WAIT // 60))
    if os.environ.get('DEID_OCR_SHARED', '1') == '1':
        import secrets, socket
        OCR_PORT = int(os.environ.get('DEID_OCR_PORT', '47613'))
        for _ in range(20):  # 비어 있는 포트
            s_ = socket.socket()
            try:
                s_.bind(('127.0.0.1', OCR_PORT)); s_.close(); break
            except OSError:
                s_.close(); OCR_PORT += 1
        OCR_KEY = secrets.token_hex(16)
        OCR_PR = _start_ocr_server(OCR_PORT, OCR_KEY)
        os.environ['DEID_OCR_SERVER'] = '127.0.0.1:%d' % OCR_PORT
        os.environ['DEID_OCR_AUTH'] = OCR_KEY
        json.dump({'port': OCR_PORT, 'key': OCR_KEY}, open(os.path.join(HERE, '_ocr_server.json'), 'w', encoding='utf-8'))
        log('OCR 서버 준비: 127.0.0.1:%d 세션 %s개' % (OCR_PORT, os.environ.get('DEID_OCR_SESS', '3')))
        threading.Thread(target=ocr_server_keeper, daemon=True).start()
    for p in PROJECTS:  # 중단 후 재시작: 처리 중이던 것은 다시 처리(재개 가능)
        if stage(p) in ('claimed', 'processing', 'final_gate'):
            ST[p]['stage'] = 'approved'
        if stage(p) == 'copying':
            ST[p]['stage'] = 'queued'
    save()
    PREP_THREADS = 2
    th = [threading.Thread(target=prep_loop, daemon=True) for _ in range(PREP_THREADS)] + \
         [threading.Thread(target=worker, args=(i,), daemon=True) for i in range(WORKERS)]
    for t in th:
        t.start()
    for t in th[PREP_THREADS:]:
        t.join()
    log('모든 프로젝트 처리 끝')
