"""가상 문서로 감지 → 치환 → 검증이 끝까지 도는지 확인한다(Office·GPU 불필요).  python -m pytest tests"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'examples'))
sys.path.insert(0, os.path.join(HERE, '..', 'src'))

import demo_docx                          # noqa: E402
import detect as D                        # noqa: E402
import engine as E                        # noqa: E402
import processors as P                    # noqa: E402
import verify_file as VF                  # noqa: E402

ORIGINALS = ['가나다', '홍길동', '김철수', '보람', 'ganadadb01', '192.168.10.25', 'hong.gd@ganada-pharm.example']
KEEP = ['pH 7.2', '25℃', '2024-03-15', 'VAL-2024-001']


def _run():
    tmp = tempfile.mkdtemp(prefix='deid_test_')
    src, dst = os.path.join(tmp, 'a.docx'), os.path.join(tmp, 'b.docx')
    demo_docx.make_docx(src)
    b = D.MapBuilder()
    D.detect_identifiers(P.extract_office_text(src), b, {s for r, al in D.KNOWN_ORG_GROUPS for s in [r] + al})
    repl = E.ReplMap(literals=b.literals, regexes=E.DEFAULT_REGEXES)
    P.process_office(src, dst, repl)
    return src, dst, repl


def test_identifiers_removed_and_values_kept():
    src, dst, repl = _run()
    out = P.extract_office_text(dst)
    for s in ORIGINALS:
        assert s not in out, s
    for s in KEEP:
        assert s in out, s


def test_verifier_passes():
    src, dst, repl = _run()
    res = VF.verify(dst, repl, visual=False, media=False, orig=src)
    assert not res['text'] and not res['orig'] and not res['meta'] and not res['errors'], res
