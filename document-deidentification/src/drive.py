"""[프로젝트 1개] 목록 → 치환표 → 대체명 일관성 정리 → 치환표 점검 → 로마자 이름 보강 →
(남은 파일이 많으면 조각 병렬) 처리 → 검증 실패 재처리 → 최종 관문 → 전수 점검·보강 → 사후 점검.

사용: python drive.py "<프로젝트>"   (조각: --shard k/n)
"""
import os, re, sys, json, subprocess, collections, time
if '--shard' in sys.argv:
    os.environ['DEID_SHARD'] = sys.argv[sys.argv.index('--shard') + 1]
else:
    os.environ.pop('DEID_SHARD', None)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E, processors as P, detect as D, run_project as R
try:  # 로고 대조 결과 프로세스 공유 디스크 캐시(결과 동일, 검증 규칙 무관)
    import _disk_cache
    _disk_cache.install()
except Exception:
    pass

BASE = os.environ.get('DEID_BASE', r'C:\deid_workspace')
HERE = os.path.dirname(os.path.abspath(__file__))


def fix_map_consistency(proj, st):
    r"""[보완] 같은 회사(표기 변형 포함)·같은 사업장(국문/영문)은 같은 대체명, 서로 다른 대상은 다른 대체명.
    사람이 고친 대체명은 가능한 한 유지(그룹 안에서 가장 많이 쓰인 대체명을 대표로).
    """
    mp = dict(st['map'])
    changed = False
    for prefix, keyf in (('회사', lambda s: (D.find_org_mentions(s) or [(s, s)])[0][1]),
                         ('사업장', D.site_canon)):
        groups = collections.OrderedDict()
        for k, v in mp.items():
            if str(v).startswith(prefix) and not str(v).startswith(prefix + '('):
                groups.setdefault(keyf(k), []).append(k)
        used = set()
        for g, keys in groups.items():
            cnt = collections.Counter(str(mp[k]).split(' ')[0] for k in keys)
            lab = next((l for l, _ in cnt.most_common() if l not in used), None)
            if lab is None:
                lab = next(l for l in D._label_seq(prefix) if l not in used and l not in mp.values())
            used.add(lab)
            for k in keys:
                if str(mp[k]).split(' ')[0] != lab:
                    mp[k] = lab; changed = True
    for k, v in list(mp.items()):
        v = str(v)
        if not v.startswith('사업장') or v.startswith('사업장('):
            continue
        for suf in ('IDC센터', 'IDC', '캠퍼스', '공장', '센터', 'Plant', 'plant', 'PLANT', 'Campus', 'campus', 'Site', 'site'):
            m = re.fullmatch(r'(.+?)\s*' + re.escape(suf), k)
            if m and m.group(1).strip() and str(mp.get(m.group(1).strip(), '')) == v.split(' ')[0] and not v.endswith(suf):
                mp[k] = v.split(' ')[0] + ' ' + suf; changed = True
                break
    if changed:
        st['map'] = mp
        R.save_state(proj, st)
    return mp, changed


def run(script, *args, tail=None):
    r = subprocess.run([sys.executable, '-u', os.path.join(HERE, script)] + list(args),
                       capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=HERE)
    out = (r.stdout or '') + (r.stderr or '')
    print('[%s] exit=%d' % (script, r.returncode))
    print(out if tail is None else '\n'.join(out.splitlines()[-tail:]))
    return out


SHARD_MIN = int(os.environ.get('DEID_SHARD_MIN', '1000'))
SHARD_PER = int(os.environ.get('DEID_SHARD_PER', '350'))
SHARD_MAX = int(os.environ.get('DEID_SHARD_MAX', '6'))


def shard_main(proj):
    st = R.load_state(proj)  # 조각 상태(처음이면 본 상태 복사)
    print('[shard %s] start' % os.environ.get('DEID_SHARD'), flush=True)
    R.phase_process(proj, st)
    R.save_state(proj, st)
    print('[shard %s] done' % os.environ.get('DEID_SHARD'), flush=True)


def maybe_shard(proj, st):
    r"""남은 파일이 많은 프로젝트는 조각 프로세스 n개로 동시에 처리 → 합친 뒤 반환(나머지·재처리·관문은 본 처리가)."""
    wd = os.path.join(BASE, '작업기록', proj)
    if os.path.exists(os.path.join(wd, '_noshard')):
        return st
    selp = os.path.join(wd, '_select.json')
    sel = json.load(open(selp, encoding='utf-8')) if os.path.exists(selp) else {}
    files = st.get('files', {})
    rem = [it['rel'] for it in st.get('inventory') or [] if (files.get(it['rel']) or {}).get('status') != 'done' and it['rel'] not in sel]
    smax = SHARD_MAX
    try:  # 가장 오래 걸리는 프로젝트는 조각 수를 늘린다(작업기록\<proj>\_shard_max.txt)
        smax = max(1, min(16, int(open(os.path.join(wd, '_shard_max.txt'), encoding='utf-8').read().strip())))
    except Exception:
        pass
    n = min(smax, len(rem) // SHARD_PER)
    force_n = 0
    try:
        force_n = max(0, min(16, int(open(os.path.join(wd, '_shard_n.txt'), encoding='utf-8').read().strip())))
    except Exception:
        pass
    if force_n >= 2 and len(rem) >= 2 * force_n:
        n = force_n
    elif len(rem) < SHARD_MIN or n < 2:
        return st
    cnt = collections.Counter(R.shard_of(rp, n) for rp in rem)
    print('[shard] remaining %d → %d shards %s' % (len(rem), n, dict(sorted(cnt.items()))), flush=True)
    R.save_state(proj, st)  # 조각들이 이 상태를 복사해 시작
    procs = []
    for k in range(n):
        lg = open(os.path.join(wd, '_drive.s%d.log' % k), 'a', encoding='utf-8')
        env = dict(os.environ, DEID_SHARD='%d/%d' % (k, n))
        procs.append((subprocess.Popen([sys.executable, '-u', os.path.abspath(__file__), proj, '--shard', '%d/%d' % (k, n)],
                                       cwd=HERE, env=env, stdout=lg, stderr=subprocess.STDOUT), lg))
    rcs = [p.wait() for p, _ in procs]
    for _, lg in procs:
        lg.close()
    print('[shard] exit codes %s' % rcs, flush=True)
    st = R.load_state(proj)
    R.merge_shards(proj, st, log=lambda s: print(s, flush=True))
    if os.path.exists(os.path.join(BASE, '작업기록', '_stop')):
        print('[stop flag] 조각 처리 뒤 중단'); sys.exit(3)
    return st


def main():
    proj = sys.argv[1]
    if R.SHARD:
        return shard_main(proj)
    st = R.load_state(proj)
    if not st.get('inventory'):
        print('[inventory]'); R.phase_inventory(proj, st)
    if not st.get('map'):
        print('[map]'); R.phase_map(proj, st)
    R.merge_shards(proj, st, log=lambda s: print(s, flush=True))  # 지난 실행에서 남은 조각 결과(중단·재시작)
    mp, changed = fix_map_consistency(proj, st)
    print('[map] entries=%d%s' % (len(mp), ' (consistency fixed)' if changed else ''))
    run('_map_audit.py', proj, '--fix', tail=3)  # 과잉 치환 위험 키 자동 제거
    rflag = os.path.join(R.WORK, proj, '_roman_done')
    if not os.path.exists(rflag):
        try:
            import _roman_names as RN
            n = RN.apply(proj, RN.scan(proj, log=lambda s: print(s, flush=True)))
            print('[roman] _map_add +%d' % n, flush=True)
            open(rflag, 'w').write(time.strftime('%m-%d %H:%M'))
        except Exception as ex:
            print('[roman] 실패(계속 진행):', str(ex)[:200], flush=True)
    st = R.load_state(proj)
    # [수정] 예전 텍스트 처리기(UTF-8 고정)로 만든 텍스트 결과는 다시 처리(인코딩 손상 가능)
    redo = [rp for rp, r in st.get('files', {}).items() if r.get('type') == 'text' and 'enc' not in r and r.get('status') == 'done']
    for rp in redo:
        st['files'].pop(rp, None)
    if redo:
        print('[redo text files] %d' % len(redo))
    st = maybe_shard(proj, st)
    print('[process]'); R.phase_process(proj, st)
    # [검증 강화] 검증 실패로 빠진 파일은 그사이 늘어난 치환표로 한 번 더 처리·검증
    retry = [rp for rp, r in st['files'].items() if r.get('status') == 'error' and ('검증' in (r.get('error') or '') or 'checkpoint' in (r.get('error') or ''))]
    if retry:
        print('[retry verify-failed] %d' % len(retry))
        for rp in retry:
            st['files'].pop(rp, None)
        R.phase_process(proj, st)
    import final_gate as FG
    if os.path.exists(os.path.join(BASE, '작업기록', '_stop')):
        print('[stop flag] 최종 관문 전 중단'); sys.exit(3)
    FG.gate(proj, st, log=lambda s: print(s, flush=True))
    st = R.load_state(proj)
    run('state_summary.py', proj)
    vpath = os.path.join(BASE, '작업기록', proj, '_verify_existing.json')
    rounds = 0
    while True:
        run('verify_existing.py', proj, tail=3)
        v = json.load(open(vpath, encoding='utf-8'))
        if not v.get('leftover_terms') or rounds >= 2:
            break
        rounds += 1
        print('[augment round %d]' % rounds)
        run('augment_and_reprocess.py', proj, tail=4)
    run('account_missing.py', proj, tail=3)
    run('compare_images.py', proj, tail=2)
    run('_open_check.py', proj, tail=6)
    run('ocr_verify.py', proj, tail=8)
    st = R.load_state(proj)
    files = st['files']
    stc = collections.Counter(r.get('status') for r in files.values())
    err = collections.Counter((os.path.splitext(k)[1].lower(), (r.get('error') or '')[:60]) for k, r in files.items() if r.get('status') == 'error')
    emb = sum(r.get('embedded_unprocessed', 0) for r in files.values())
    vec = sum(1 for r in files.values() if r.get('vector_img'))  # 렌더링 실패로 검사 못 한 벡터 그림이 있는 파일
    vec_ok = sum(r.get('vector_checked', 0) for r in files.values())
    v = json.load(open(vpath, encoding='utf-8'))
    summ = {'status': dict(stc), 'errors': {'%s %s' % k: n for k, n in err.most_common(20)},
            'leftover_terms_after': len(v.get('leftover_terms', {})), 'leftover_files_after': v.get('leftover_files'),
            'augment_rounds': rounds, 'files_with_unprocessed_embedded_objects': emb, 'files_with_unchecked_vector_images': vec, 'vector_images_checked': vec_ok,
            'format_failed': v.get('format_failed', [])[:10]}
    json.dump(summ, open(os.path.join(BASE, '작업기록', proj, '_auto_summary.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('[summary]', json.dumps(summ, ensure_ascii=False))


if __name__ == '__main__':
    main()
