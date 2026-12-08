"""[치환표 보강 규칙] 검증에서 새로 찾은 표기를 치환표에 넣을 때: 같은 대상은 같은 가명, 영어 일반어·제거 목록은 거부,
조각 처리 중에는 조각별 라벨 번호대를 써서 충돌을 막는다.
"""
import os, re
import deid_config as _C
import detect as D
from engine import _LABEL_IN_KEY

_FIXED = {'address': '[주소삭제]', 'url': '[URL삭제]', 'email': '[이메일삭제]', 'secret': '[비밀정보 삭제]'}
_NOUN2 = set('문서 자료 화면 자재 회계 구매 생산 품질 시험 결과 관리 승인 검토 변경 사용 입력 출력 조회 등록 삭제 수정 전표 유형 '
             '정보 항목 기준 설정 공정 제품 원료 포장 출하 입고 재고 거래 고객 업체 부서 담당 결재 서명 기록 보고 계획 일정 '
             '장비 설비 시스 데이 프로 사항 내용 방법 절차 확인 처리 완료 진행 요청 대상 범위 목적 단계 구분 상태 번호 코드'.split())


_CORP_MARK = re.compile(r'(?i)\(주\)|㈜|주식회사|유한회사|\b(?:inc|co|corp|ltd|llc|gmbh)\b\.?|제약|바이오|파트너스|테크|시스템즈|솔루션|인포|소프트|'
                        r'네트웍스|컨설팅|홀딩스|약품|메디칼|헬스케어|[가-힣]{2,}팜$|[가-힣]{2,}앤코$')


def company_like(f):
    r"""회사 표시(주식회사·㈜·제약·…팜 등)가 있는 표기인지."""
    return bool(_CORP_MARK.search(f.strip()))


REMOVED = set()  # 현재 프로젝트의 _map_remove 키(run_project.merge_map_add가 채움)
_EN = None


def _en_word(w):
    global _EN
    if _EN is None:
        try:
            _EN = set(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'en_words.txt'), encoding='utf-8').read().split())
        except OSError:
            _EN = set()
    lw = w.lower()
    if re.match(r'(?i)' + _C.regex('client_prefix_regex'), lw):
        return False
    stem = re.sub(r'(?:s|es|ed|ing)$', '', lw)
    return lw in _EN or (len(stem) >= 4 and stem in _EN)


def _next_label(prefix, used):
    k, n = 0, 1
    try:
        if os.environ.get('DEID_SHARD'):
            k, n = (int(x) for x in os.environ['DEID_SHARD'].split('/'))
    except ValueError:
        k, n = 0, 1
    for i, lab in enumerate(D._label_seq(prefix, letters=(prefix not in ('서버', '사용자')))):
        if n > 1 and i % n != k:
            continue
        if lab not in used:
            used.add(lab)
            return lab
    i = 1
    while True:
        lab = '%s%s%d' % (prefix, 'Z' if n == 1 else 'Z%d_' % k, i)
        if lab not in used:
            used.add(lab)
            return lab
        i += 1


def add_terms(mp, hits):
    r"""hits: [(kind, found)] (verify_file text 결과). mp를 직접 고친다. 반환: {추가된 표기: 대체명}"""
    used = set(mp.values())
    rep_label = {}
    for k, v in mp.items():
        if str(v).startswith('회사'):
            for _, rep in D.find_org_mentions(k):
                rep_label.setdefault(rep, v)
    added = {}
    rm_low = {k.lower() for k in REMOVED}
    for kind, found in sorted(hits, key=lambda h: -len(h[1])):
        f = found.strip()
        if not f or f in mp or len(f) < 2:
            continue
        if f.lower() in rm_low or re.sub(r'\s+', '', f).lower() in rm_low:
            continue
        if _LABEL_IN_KEY.search(f):
            continue
        if kind == 'company':
            reps = D.find_org_mentions(f)
            if not reps and not company_like(f) and re.fullmatch(r'[가-힣]{2}', f):
                lab = rep_label.get(f) or _next_label('회사', used)
                rep_label[f] = lab
                for form in ('㈜%s', '㈜ %s', '(주)%s', '(주) %s', '%s(주)', '%s (주)', '%s㈜', '주식회사 %s', '주식회사%s', '(유)%s', '%s(유)'):
                    fk = form % f
                    if fk not in mp:
                        mp[fk] = lab; added[fk] = lab
                continue
            if not reps and not company_like(f) and not re.fullmatch(r'[A-Z][A-Z0-9&]{1,9}|[가-힣]{3,10}', f):
                continue
            if re.fullmatch(r'[A-Za-z]{4,}', f) and _en_word(f):
                continue
            rep = reps[0][1] if reps else f
            _ga = _C.get('group_alias') or {}
            if _ga and re.fullmatch(_ga['regex'], f):
                rep = _ga['rep']
            lab = rep_label.get(rep) or _next_label('회사', used)
            rep_label[rep] = lab
        elif kind == 'site':
            canon = D.site_canon(f)
            same = [v for s, v in mp.items() if str(v).startswith('사업장') and D.site_canon(s) == canon]
            lab = same[0] if same else _next_label('사업장', used)
        elif kind == 'person' and re.search(r'(구분|분류|여부|번호|코드|일자|기준|정보|등록|방법|항목|유형|단위|팀|관리)$', re.sub(r'\s+', '', f)):
            continue
        elif kind == 'person':
            core = re.sub(r'\s+', '', f)
            if core in D.NAME_STOPWORDS or (len(core) == 3 and re.fullmatch(r'\S{2}\s+\S', f.strip()) and core[:2] in _NOUN2):
                continue
            lab = mp.get(core) if str(mp.get(core, '')).startswith('담당자') else None
            lab = lab or _next_label('담당자', used)
            mp.setdefault(core, lab)
        elif kind in _FIXED:
            lab = _FIXED[kind]
        elif kind == 'server':
            if '.' in f.strip('.'):
                lab = _FIXED['url']
            else:
                same = mp.get(f.upper()) or mp.get(f.lower())
                lab = same if str(same or '').startswith('서버') else _next_label('서버', used)
        else:
            continue
        mp[f] = lab
        added[f] = lab
    return added
