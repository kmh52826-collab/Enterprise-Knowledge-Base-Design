"""[식별정보 감지] 회사·사업장·사람 이름·서버명·계정·IP·이메일·전화·주소·비밀번호·영문/로마자 이름 규칙과
일관된 가명 라벨(회사A, 담당자A, 사업장A, 서버1, 사용자1 …)을 붙이는 MapBuilder.
고객사·사업장 목록 등 프로젝트 고유 값은 deid_config(설정 파일)에서 읽는다.
"""
import re, collections

import deid_config as _C

_CUSTOMER_ORGS = [(r, list(a)) for r, a in _C.get('known_org_groups', [])]
_THIRD_PARTY_ORGS = [(r, list(a)) for r, a in _C.get('third_party_orgs', [])]
_SAME_GROUP = dict(_C.get('same_group', {}))
_merged = {}
for _rep, _al in _CUSTOMER_ORGS + _THIRD_PARTY_ORGS:
    _r = _SAME_GROUP.get(_rep, _rep)
    _merged.setdefault(_r, [])
    _merged[_r] += _al
KNOWN_ORG_GROUPS = [(r, a) for r, a in _merged.items()]
_N_CUSTOMER = len({_SAME_GROUP.get(r, r) for r, _ in _CUSTOMER_ORGS})

KNOWN_SITES = list(_C.get('known_sites', []))
SITE_ALIASES = dict(_C.get('site_aliases', {}))


def _site_key(s):
    return re.sub(r'[\s\-_.]', '', s.lower())


_SITE_CANON = {a: k for k, v in SITE_ALIASES.items() for a in v}
_SITE_CANON_N = {_site_key(a): k for a, k in _SITE_CANON.items()}
_SITE_CANON_N.update({_site_key(k): k for k in SITE_ALIASES})


def site_canon(s):
    return _SITE_CANON.get(s) or _SITE_CANON_N.get(_site_key(s), s)
KNOWN_SITES = KNOWN_SITES + [k for k in SITE_ALIASES if k not in KNOWN_SITES] + [a for v in SITE_ALIASES.values() for a in v]

KOREAN_SURNAMES = (
    "김이박최정강조윤장임한오서신권황안송류전홍고문양손배백허유남심노정하곽성차주우구"
    "신임나전민유진지엄채원천방공강현함변염양변여추노도소신석선설마길위표명기반라왕금옥"
    "육인맹제모남탁국여진어은편구용"
)
_NAME_CTX_RE = re.compile(
    r'(?:성명|작성자|검토자|승인자|확인자|책임자|담당자|수행자|이름|Name|NAME|[Ee]xecuted [Bb]y|[Rr]eviewed [Bb]y|[Aa]pproved [Bb]y|[Pp]erformed [Bb]y)\s*[\(:：]\s*'
    r'([' + KOREAN_SURNAMES + r'][가-힣]{1,3})(?![가-힣])'
)

# 흔한 비인명(직책/부서/일반어) 제외
NAME_STOPWORDS = set("""
부서 팀장 사원 과장 차장 부장 대리 주임 이사 상무 전무 사장 대표 공장 품질 생산 관리
시스템 서버 장비 설비 설치 확인 결과 보고 계획 절차 승인 검토 작성 담당 책임 실무
없음 해당 참조 별첨 첨부 기타 이상 이하 완료 진행 예정 미정 공란 공백 날짜 서명 성명
사용자 운영 개발 테스트 검증 교육 변경 등록 삭제 추가 수정 조회 입력 출력 저장 백업
한다는 해야 하는 한다 역할로 여부 하고 하며 되기 일지에 자의 자는 프로젝트 방법 과정에서
일자 절차에 되었다는 지원 일지 에게 서의 자가 명칭 정보 내용 항목 구분 비고 담당자명
권한별 부서별 단계별 항목별 장비별 업체별 기간별 연도별 등급별 유형별 공정별 제품별 담당별 분기별 품목별 계정별
화면별 메뉴별 역할별 기능별 모듈별 지역별 지점별 사업별 회사별 공장별 기관별 시스템별 사용자별 일자별 월별 주별
주소록 전화번호부 문서유 문서형 자재문 문자열 지우기 심각도 현미경 우선도 중요도 난이도 신뢰도 완성도 만족도 숙련도 진행도 민감도 해상도 온습도 습도계 온도계
안정성 안전성 유효성 정확성 정밀성 직선성 특이성 재현성 견고성 완전성 무결성 적합성 타당성 일관성 추적성 가용성 보안성
전문성 편의성 효율성 방향성 필요성 중요성 가능성 연속성 호환성 확장성 이동성 정합성 동등성 공정성 안정화 표준화 최적화
자동화 전산화 정상화 구조화 체계화 문서화 가스실 전산실 공조실 기계실 전기실 조제실 시험실 분석실 사무실 보관실 세척실
준비실 회의실 무균실 배양실 칭량실 갱의실 창고실 서버실 기록실 자료실 간호사 지하수 서비스 부동산 정제수 주사제 이화학
기기실 도태실 동물실 반입실 반출실 시약실 검체실 배지실 장비실 보존실 냉장실 냉동실 기계실 공조실 전기실 조제실 가스실 전산실 품질실
지구분 제작사 백분율 서보안 최종아 이중한 공급사 고객사 제조사 판매사 협력사 수정본 정기적 주기적 일반적
지원팀 제조팀 기술팀 생산팀 품질팀 영업팀 구매팀 인사팀 총무팀 관리팀 개발팀 설비팀 공무팀 보안팀 운영팀 고관리
강원도 경기도 충청도 전라도 경상도 제주도 성남시 수원시 인천시 기숙사 신규건 용해도 조제량 허가량 허가서 고형제 액제류 주사제
공급자 구매자 판매자 수요자 신청자 의뢰자 발주자 계약자 참석자 참여자 교육자 입회자 감사자 평가자 수행자 발행자 수신자 발신자
요청자 접수자 처리자 등록자 변경자 시험자 제조자 포장자 판정자 출고자 입고자 운영자 개발자 책임자 확인자 승인자 검토자 작성자
공장장 본부장 센터장 파트장 그룹장 연구소장 사업부장 부문장 실장님 팀장님 부장님 과장님 대리님 공장장님 소장님 원장님 사장님
배양기 교반기 건조기 원심기 분쇄기 측정기 분석기 세척기 멸균기 혼합기 충전기 타정기 포장기 계량기 냉각기 가열기 반응기 증발기 여과기 진탕기
유효한 유일한 정확한 적절한 충분한 필요한 중요한 안전한 동일한 유사한 상이한 명확한 정당한 원활한 신속한 정밀한 엄격한 적합한 완전한
양호한 편리한 간단한 복잡한 다양한 일정한 특정한 해당한 관련한 지정한 설정한 수행한 확인한 검토한 작성한 승인한 변경한 등록한 배전반
정보로 자료로 문서로 기준으로 목적으로 결과로 내용로 방법로 형태로 방식로
조작법 조제법 조건표 함량법 성상법 장치법 조성표 조정법 조작자 조회법 강열법 반복성 정량한 조작부 조작반 정량법 정성법 진탕법 조작키 조작창
기능아 대상아 해당아 사항아 문서아 요건아 항목아
제조부 제조팀 제조소 제조사 제조원 품질부 생산부 관리부 연구소 연구부 정보로 정보부 기술부 영업부 구매부 설비부 공무부
양식명 문서명 파일명 제품명 품목명 시험명 업체명 회사명 장비명 설비명 성분명 원료명 자재명 항목명 부서명 직책명 화면명 메뉴명 필드명
그룹명 역할명 과제명 공정명 검체명 시약명 기기명 모델명 규격명 단위명 코드명 분류명 상품명 지점명 시설명 보고명 서식명 양식번
함유량 함유율 함량비 함량값 표준량 사용량 소요량 전체량 정량값 표준값 평균값 측정값 기준량 최대량 최소량 안정성 용해량 반응량
현재고 현재량 현재값 현재일 현장명 전재고 기재고 안전재고 재고량
""".split())
NAME_STOPWORDS |= {'정의된'}
NAME_STOPWORDS |= set('공정검 제품검 수입검 최종검 출하검 원료검 자재검 품질검 완제검 반제검 시험검'.split())
NAME_STOPWORDS |= set('공작실 기관실 변전실 정수실 고정형 원인이 설치일 기록지 조제자 인사부 문서의 이화학 함유량'.split())

# [수정] 인명 정밀도: 이름에 쓰이는 음절인지 + 끝 글자가 조사·어미가 아닌지 + 흔한 성씨인지
_NAME_SYL = set("""가 각 간 갑 강 개 건 걸 겸 경 계 고 곤 관 광 교 구 국 군 권 규 균 근 금 기 길 나 낙 난 남 녕 다 단 달 담
대 덕 도 돈 동 두 득 라 란 람 래 량 려 련 렬 령 례 로 록 룡 루 류 륜 률 륭 름 리 린 림 마 만 명 모 목 무 문 미 민 반 배 백
범 법 벽 별 병 보 복 본 봉 부 분 빈 빛 사 산 삼 상 새 서 석 선 설 섭 성 세 소 솔 송 수 숙 순 숭 슬 승 시 식 신 실 심 아 안
애 양 언 엽 여 연 열 염 영 예 오 옥 온 완 왕 요 용 우 욱 운 웅 원 월 위 유 윤 율 은 음 응 의 이 익 인 일 임 자 작 장 재 전
정 제 조 종 주 준 중 지 진 찬 창 채 천 철 청 초 총 춘 충 치 탁 태 택 판 평 표 필 하 학 한 해 행 향 헌 혁 현 형 혜 호 홍 화
환 활 황 회 효 후 훈 휘 흠 흥 희""".split())
_BAD_LAST = set('을를에와과할된될적며면요게께니다라듯의가')
_COMMON_SURN = set('김이박최정강조윤장임한오서신권황안송류전홍고문양손배백허유남심노하곽성차주우구민진지엄채원천방공현함변염')
_ROLE_RE = re.compile(r'팀장|팀원|실장|파트장|본부장|센터장|부장|과장|차장|대리|사원|주임|책임|선임|수석|연구원|매니저|프로|'
                      r'작성자|검토자|승인자|확인자|시험자|수행자|입회자|책임자|담당자|관리자|성명|이름|서명|'
                      r'Leader|Member|Manager|Clerk|Owner|Engineer|Director|Head|Staff|Specialist|Analyst|Consultant|'
                      r'Name|Prepared|Reviewed|Approved|Written|Checked|Verified|Performed|Executed|Signature|'
                      r'(?:팀|실|부|센터|본부|파트|Part|Team|Group|Dept)\s*$')


_CONFIRMED_NAMES = set(_C.get('confirmed_names', []))


def is_name(c, strict=False):
    r"""3글자 한글 인명 후보 판정. strict=True면 흔한 성씨만."""
    if not re.fullmatch(r'[가-힣]{3}', c or ''):
        return False
    if c in _CONFIRMED_NAMES:
        return True
    if c[0] not in KOREAN_SURNAMES or (strict and c[0] not in _COMMON_SURN):
        return False
    if c[1] not in _NAME_SYL or c[2] not in _NAME_SYL or c[2] in _BAD_LAST:
        return False
    if c in NAME_STOPWORDS or c in _NAME_TITLE_STOP or c in _SPACED_STOP or c in _CELL_STOP:
        return False
    if c[1:] in _GENERIC_TAIL2:
        return False
    if c.endswith('산염'):
        return False
    return True


_GENERIC_TAIL2 = {'구분', '분류', '여부', '번호', '코드', '일자', '기준', '정보', '항목', '유형', '단위', '방법', '등록', '목록', '현황', '결과'}


def _near_lines(text, s, e, n=2):
    before = [l.strip() for l in text[max(0, s - 400):s].split('\n')]
    after = [l.strip() for l in text[e:e + 400].split('\n')]
    before = [l for l in before if l][-n:]
    after = [l for l in after if l][:n]
    return before, after


def _label_seq(prefix, letters=True):
    import string
    if letters:
        for c in string.ascii_uppercase:
            yield prefix + c
        for a in string.ascii_uppercase:
            for b in string.ascii_uppercase:
                yield prefix + a + b
        # 조각 처리(번호대 나눔)로 두 글자 대체명이 모자라지 않게 세 글자까지
        for a in string.ascii_uppercase:
            for b in string.ascii_uppercase:
                for c in string.ascii_uppercase:
                    yield prefix + a + b + c
    else:
        i = 1
        while True:
            yield prefix + str(i); i += 1


class MapBuilder:
    def __init__(self):
        self.company_iter = _label_seq("회사")
        self.person_iter = _label_seq("담당자")
        self.site_iter = _label_seq("사업장")
        self.server_iter = _label_seq("서버", letters=False)
        self.account_iter = _label_seq("사용자", letters=False)
        self.equip_iter = _label_seq("장비", letters=True)
        self.literals = {}  # original -> replacement
        self._company_label = {}  # group rep -> label
        self._by_alias = {}  # alias -> group rep

        for rep, aliases in KNOWN_ORG_GROUPS:
            self._by_alias[rep] = rep
            for a in aliases:
                self._by_alias[a] = rep

    def assign_company(self, surface):
        rep = self._by_alias.get(surface)
        if rep is None:
            # 미지의 회사 표면형 → 새 그룹으로
            rep = surface
        if rep not in self._company_label:
            self._company_label[rep] = next(self.company_iter)
        label = self._company_label[rep]
        self.literals[surface] = label
        return label

    def assign_person(self, name):
        if name not in self.literals:
            self.literals[name] = next(self.person_iter)
        return self.literals[name]

    def assign_site(self, site):
        if site not in self.literals:
            canon = site_canon(site)
            same = [v for s, v in self.literals.items()
                    if str(v).startswith('사업장') and site_canon(s) == canon]
            self.literals[site] = same[0] if same else next(self.site_iter)
        return self.literals[site]

    def assign_server(self, host):
        if host not in self.literals:
            self.literals[host] = next(self.server_iter)
        return self.literals[host]

    def assign_account(self, acc):
        if acc not in self.literals:
            self.literals[acc] = next(self.account_iter)
        return self.literals[acc]


RE_EMAIL = re.compile(r'(?<![A-Za-z0-9._%+\-])[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}')
RE_HOST = re.compile(r'\b([A-Za-z][A-Za-z0-9\-]{2,80}(?:srv|svr|server|db|was|web|app|host|node)\d{0,6})\b', re.I)  # 길이 상한=선형 시간
RE_WINPATH = re.compile(r'[A-Za-z]:\\[^\s"<>|]+')
RE_EN_PERSON = re.compile(r'(?:(?:[Pp]repared|[Rr]eviewed|[Aa]pproved|[Aa]uthored|[Ww]ritten|[Vv]erified|[Ee]xecuted|[Pp]erformed|[Cc]hecked|'
                          r'[Ss]igned|[Tt]ested|[Cc]ompleted)\s+[Bb]y|(?:Author|Reviewer|Approver|Tester|Executor|Performer|Signer))'
                          r'[ \t]*[:：]?[ \t]*([A-Z][a-z]{1,15}(?:[ ][A-Z]\.)?(?:[ ][A-Z][a-z]{1,15}){1,2})\b')  # 이름 단어 사이는 같은 줄 띄어쓰기만
_EN_TITLE_WORDS = set('''quality assurance control manager management administrator admin system systems engineer engineering department
team group lead leader director analyst owner user users test testing validation project business process technical document
review approval approver reviewer author date signature title name operator supervisor head officer specialist consultant
vendor customer client company site plant lab laboratory production development support service services the and of for qa qc
it csv gmp sop master data application software hardware network server database security information compliance regulatory
study numbering number numbers plan report record records form forms type status version change changes training audit batch
product products sample samples document documents module modules configuration setting settings rule rules template templates
workflow workflows field fields list lists log logs event events task tasks issue issues request requests item items page pages
section sections table tables report reports summary detail details result results attachment appendix none other not applicable
reader readers microplate plate plates meter meters analyzer analyzers analyser instrument instruments equipment device devices
machine machines scanner scanners printer printers balance balances sensor sensors detector detectors controller controllers
computer computers workstation client clients tool tools robot robots camera cameras chromatograph spectrometer spectrophotometer
program programs script scripts function functions procedure procedures method methods protocol protocols interface interfaces
thermo fisher scientific waters agilent shimadzu perkinelmer sartorius mettler toledo bruker beckman coulter millipore merck
sigma aldrich eppendorf molecular devices biotek tecan labware labvantage starlims oracle microsoft corporation inc ltd gmbh'''.split())


_EN_TITLE_WORDS |= {'add', 'token', 'tokens'}


def en_person_names(text):
    out = []
    for m in RE_EN_PERSON.finditer(text or ''):
        nm = m.group(1).strip()
        ws = [w.strip('.').lower() for w in nm.split()]
        if any(w in _EN_TITLE_WORDS for w in ws):
            continue
        out.append(nm)
    return out


_SIBLING_STOP = set('serv wind orac linu mssq mysq data test prod devs node host clie prin labe scan swit rout stor back '
                    'clus syst inte xeon powe desk lapt vers vmwa citr micr intr virt user admi page item step case'.split())  # 일반어 앞 4글자
RE_PRIV_IP = re.compile(r'\b(?:10|172|192)\.\d{1,3}\.\d{1,3}\.\d{1,3}\b')


_HOST_STOP = set("""localhost sqlserver mssqlserver fileserver mailserver timeserver ntpserver reportserver reportservertempdb
webmessengerserver netapp mariadb maxdb mongo-db mongodb oracle-db oracledb sql-db sqldb xenapp xenserver svchost miniapp testdb
demodb admindb ssisdb msdb copyofmsdb userviewerapp workflownode scheduleplannode corecodeserver softmax-server snmp-server
nbtprintserver prunsrv trackwiseweb umeadminapp database webserver appserver dbserver webapp myapp mydb
sqlexpress mysql postgresql sapdb hanadb dbhost apphost webhost hostname servername dbname tempdb masterdb modeldb
three-server multi-web wow6432node s4hana-server hana-server sap-server
catsdb ntsipv6nameserver nameserver oledb odbc jdbc adodb
databaseserver superserver classicserver superclassic applicationserver httpserver sql-server sqlserver2 webappserver
createdb dropdb restoredb backupdb
systemdb msgserver contentserver enrepserver sapdbhost sapglobalhost certhost docdb sapmsgserver gatewayserver""".split())


def _is_hostname(m):
    ml = m.lower()
    if ml in _HOST_STOP or re.sub(r'\d+$', '', ml) in _HOST_STOP or len(m) < 4:
        return False
    if re.fullmatch(r'[0-9a-fA-F\-]+', m) or 'howto' in ml:
        return False
    if re.search(r'\d', m):
        return True
    if m.isupper() and len(m.replace('-', '')) >= 5:
        return True
    if m.islower() and '-' not in m and len(m) >= 5 and re.search(r'(?:db|was|web|app|srv|svr|server|host)$', m) \
            and not re.search(r'^(?:my|xxx|test|sample|example|apache|backup|job|jobs|lims|mail|smtp|screen|peer|heroku|base|win|inet)', m):
        return True
    return False


def detect_identifiers(text, builder, known_company_surfaces):
    counts = collections.Counter()

    for found, rep in find_org_mentions(text):
        builder._by_alias.setdefault(found, rep)
        builder.assign_company(found)
        counts['company'] += 1

    # 1-1) [보완] 사업장명(본문·파일명에 나오면 처리 전에 치환표에 넣는다. 이미지 가림에도 쓰임)
    for s in KNOWN_SITES:
        if s.isascii():
            for m in set(m.group(0) for m in _org_regex(s).finditer(text)):
                if m not in builder.literals:
                    builder.assign_site(m); counts['site'] += 1
        elif s in text and s not in builder.literals:
            builder.assign_site(s)
            counts['site'] += 1

    # 2) 이메일
    for m in set(RE_EMAIL.findall(text)):
        builder.literals.setdefault(m, '[이메일삭제]')
        counts['email'] += 1

    # 3) 사설 IP
    for m in set(RE_PRIV_IP.findall(text)):
        builder.literals.setdefault(m, '[내부IP삭제]')
        counts['ip'] += 1

    # 4) 서버/호스트명
    for mm in RE_HOST.finditer(text):
        m = mm.group(1)
        if m in builder.literals or not _is_hostname(m):
            continue
        if not re.search(r'[a-z]', m) or not re.search(r'\d', m):
            ctx = text[max(0, mm.start() - 80):mm.end() + 40]
            if not re.search(r'(?i)host|server|서버|computer|컴퓨터|machine|instance|인스턴스|\bvm\b|가상|node|노드|DB\s*명|'
                             r'(?:10|172|192)\.\d+\.\d+\.\d+|\\\\', ctx):
                continue
        builder.assign_server(m)
        counts['host'] += 1
    try:
        import ocr_mask as _OM
        for mm in _OM.RE_HOST_LABEL.finditer(text):
            v = mm.group(1).strip('.')
            if v in builder.literals or not _OM.host_label_hit(mm.group(0)) or v.lower() in _HOST_STOP:
                continue
            if '.' in v:
                builder.literals.setdefault(v, '[URL삭제]')
            else:
                builder.assign_server(v)
            counts['host'] += 1
    except Exception:
        pass
    try:
        prefs = set()
        for k, v in list(builder.literals.items()):
            if str(v).startswith('서버'):
                m = re.match(r'([A-Za-z]{4})[A-Za-z]*\d+$', k)
                if m and m.group(1).lower() not in _SIBLING_STOP:
                    prefs.add(m.group(1))
        for pf in prefs:
            for m in re.finditer(r'(?<![A-Za-z0-9])(' + re.escape(pf) + r'[A-Za-z_\-]*\d{1,4})(?![A-Za-z0-9])', text):
                h = m.group(1)
                if len(h) >= 6 and h not in builder.literals and h.lower() not in _HOST_STOP:
                    builder.assign_server(h)
                    counts['host'] += 1
    except Exception:
        pass

    # 4-2) 영문 사람 이름(서명·작성자 표지 뒤)
    try:
        for nm in set(en_person_names(text)):
            if nm not in builder.literals:
                builder.assign_person(nm)
                counts['person_en'] += 1
    except Exception:
        pass

    # 5) 인명(컨텍스트 기반)
    for m in set(_NAME_CTX_RE.findall(text)):
        if m in NAME_STOPWORDS or not (is_name(m) or (len(m) == 4 and m[:2] in ('남궁', '황보', '선우', '독고', '제갈', '사공'))):
            continue
        # 회사 레이블/일반어 아닌 경우만
        if m in known_company_surfaces:
            continue
        builder.assign_person(m)
        counts['person'] += 1

    for m in set(_NAME_TITLE_RE.findall(text)):
        if m in NAME_STOPWORDS or m in _NAME_TITLE_STOP or m in known_company_surfaces or m[-1] in '팀실부과소장청국단' \
                or not is_name(m):
            continue
        builder.assign_person(m)
        counts['person'] += 1

    for spaced, core in find_spaced_names(text):
        if core in known_company_surfaces:
            continue
        lab = builder.assign_person(core)
        builder.literals.setdefault(spaced, lab)
        counts['person'] += 1

    for c in find_cell_names(text):
        if c in known_company_surfaces:
            continue
        builder.assign_person(c)
        counts['person'] += 1

    # 5-4) [보완] 주소 → [주소삭제]
    for a in find_addresses(text):
        builder.literals.setdefault(a, '[주소삭제]')
        counts['address'] += 1

    # 5-6) [보완] 장비 고유값(시리얼·자산번호) → 장비A…
    for m in _SERIAL_RE.finditer(text):
        v = m.group(1).strip('.-')
        ok = (v.isdigit() and len(v) >= 9) or (not v.isdigit() and len(v) >= 6 and re.search(r'[A-Za-z]', v) and len(re.findall(r'\d', v)) >= 3)
        if ok and re.fullmatch(r'[A-Za-z]{1,6}(?:-[A-Za-z0-9]{1,8}){2,}', v):
            ok = False
        if ok and not re.fullmatch(r'(?i)AB12345|ABC\d+|XXX+\d*|123456\w*', v):
            if v not in builder.literals:
                builder.literals[v] = next(builder.equip_iter)
                counts['equip'] += 1

    for u in find_internal_urls(text):
        builder.literals.setdefault(u, '[URL삭제]')
        counts['url'] += 1

    for m in set(_EN_NAME_RE.findall(text)):
        if m.split()[0].upper() in _EN_NAME_STOP or m.split()[-1].upper() in _EN_NAME_STOP:
            continue
        if not is_roman_korean_name(m):
            continue
        builder.assign_person(m)
        counts['person'] += 1

    for m in set(_ACCOUNT_RE.findall(text)):
        if m.lower() in _GENERIC_ACCOUNTS or m.upper() in _EN_NAME_STOP or len(m) < 3:
            continue
        if re.fullmatch(r'[A-Z]?[a-z]+', m) and not re.search(r'\d', m):
            continue
        if re.fullmatch(r'[A-Za-z_]+', m) or re.fullmatch(r'(?i)(?:csv|sys|sub|super|qa|qc|it|test|oq|pq|iq)?admin\d*', m):
            continue
        if not (re.search(r'[a-z]', m) or re.fullmatch(r'[A-Z]{1,4}\d{4,}', m)):
            continue
        if re.fullmatch(r'[ZY][A-Za-z0-9_]{3,}', m) or re.fullmatch(r'[A-Za-z]{1,4}[-_]\d{1,4}', m) or '_IF_' in m.upper():
            continue
        if re.fullmatch(r'(?i)user\d{0,2}|test\d{0,2}', m) or _RECORD_ID.match(m) or re.fullmatch(r'[A-Z]{3,6}\d{1,2}(?:On|ON|Off)?', m):
            continue
        if re.fullmatch(r'[A-Za-z]+-?\d{1,4}', m) and m.split('-')[0].upper() in _DOC_PREFIX:
            continue
        builder.literals.setdefault(m, builder.assign_account(m))
        counts['account'] += 1

    # 8) [보완 6b] 비밀번호 값 → [비밀정보 삭제]
    for m in set(_PW_RE.findall(text)):
        v = m.split(';')[0].strip('.,')
        if _looks_like_secret(v):
            builder.literals.setdefault(v, '[비밀정보 삭제]')
            counts['secret'] += 1

    return counts


# [보완] 회사명 탐지(검증·보강에서도 같은 함수 사용)
_ORG_PATS = None
_CORP_STOP = set("""회사 당사 귀사 자사 본사 해당 협력 협력사 고객 고객사 공급 공급사 관계 관계사 계열 계열사 그룹 업체 제조
제조사 판매 판매사 대행 유통 유통사 원청 하청 법인 동사 상기 아래 위 및 등 각 모든 신규 기존 국내 해외 외부 내부
통합 에서 내부적 시스템 회사명 업체명 기업 기업명 상호 상호명 귀하 당사의 해당사 이하 이상 대표 대표이사 담당 담당자
솔루션 서비스 컨설팅 소프트웨어 하드웨어 장비 공장 연구소 센터 지점 지사 사업부 사업장
테스트 시험 샘플 예시 예제 가상 임시 시너지 고객사명 거래처 거래처명 공급업체 협력업체 제조업체 판매업체 업체명 회사이름
운영 관리 구축 개발 유지보수 프로젝트 인사 재무 회계 영업 생산 구매 물류 품질 설계 분석 지원 기획 교육 검증""".split())
_CORP_STOP |= {'Not', 'NOT', 'not'}
_CORP_RE = [
    re.compile(r'(?<![가-힣A-Za-z0-9)])(?:주식회사[ \t]?|㈜|\(주\)|（주）)([가-힣A-Za-z][가-힣A-Za-z0-9&]{1,14})'),
    re.compile(r'(?<![가-힣A-Za-z0-9])([가-힣A-Za-z][가-힣A-Za-z0-9&]{1,14})(?:㈜|\(주\)|（주）)'),
]
_SYS_WORDS = set('LIMS ERP MES QMS EQMS SAP WMS SDMS EDMS LMS ELN CDS LES RWS IPMS EMS BMS SCADA PLC HMI DMS QA QC IT CSV GMP '
                  'MASTERCONTROL ORACLE MSSQL SQL WINDOWS BIOVIA VEEAM STARLIMS LABVANTAGE BATCHMASTER EMPOWER '
                  'CHROMELEON WATERS AGILENT THERMO DELL HP IBM CISCO VMWARE MICROSOFT NETAPP'.split())
_PARTICLE = re.compile(r'(?<=[가-힣]{2})(?:과의|와의|에서|에게|으로|과|와|의|은|는|이|가|을|를|에|로|측)$')
_LABEL_PREFIX = ('회사', '사업장', '담당자', '서버', '사용자')


_ORG_NOSPACE = None


def _org_regex(s):
    global _ORG_NOSPACE
    if _ORG_NOSPACE is None:
        i0 = _N_CUSTOMER
        _ORG_NOSPACE = {x for r, a in (KNOWN_ORG_GROUPS[i0:] if i0 is not None else []) for x in [r] + a if not x.isascii()}
    if s in _ORG_NOSPACE:
        return re.compile(r'(?<![가-힣])' + re.escape(s))
    if s.isascii():
        parts = [p for p in re.split(r'[\s\-_.]+', s) if p]
        body = r'[\s\-_.]{0,2}'.join(re.escape(p) for p in parts)
        return re.compile(r'(?i)(?<![A-Za-z0-9])' + body + r'(?![a-z])')
    if len(s.replace(' ', '')) >= 4:
        chars = [c for c in s if not c.isspace()]
        return re.compile(r'\s?'.join(re.escape(c) for c in chars))
    if re.fullmatch(r'[가-힣]{2}', s):
        return re.compile(r'(?<![가-힣])' + re.escape(s) + _C.short_tail(s))
    return re.compile(re.escape(s))


def find_org_mentions(text):
    r"""텍스트 속 회사명 [(실제 표기, 그룹 대표)]. 이미 대체명(회사A 등)인 것은 제외."""
    global _ORG_PATS
    if _ORG_PATS is None:
        _ORG_PATS = []
        for rep, aliases in KNOWN_ORG_GROUPS:
            for s in sorted(set([rep] + aliases), key=len, reverse=True):
                if s.endswith('_띄어쓰기'):
                    continue
                _ORG_PATS.append((_org_regex(s), rep))
    out = {}
    if not text:
        return []
    for pat, rep in _ORG_PATS:
        for m in pat.finditer(text):
            f = m.group(0).strip()
            if f and f not in out:
                out[f] = rep
    for cr in _CORP_RE:
        for m in cr.finditer(text):
            name = _PARTICLE.sub('', m.group(1))
            name = re.sub(r'(?<=[A-Za-z0-9])(?:과의|와의|에서|에게|으로|과|와|의|은|는|이|가|을|를|에|로|측)$', '', name)
            name = re.sub(r'(?:법인설립|설립|합병|사명변경|자회사로편입|로사명변경|인수|분할|&)+$', '', name)
            name = re.sub(r'로$', '', name) if name.endswith('코로') else name
            if name in _CORP_STOP or name.startswith(_LABEL_PREFIX) or len(name) < 2:
                continue
            # [수정] 사람 이름·시스템명·사업장명은 회사로 보지 않는다
            if is_name(name) or name.upper() in _SYS_WORDS or any(s in name for s in KNOWN_SITES if not s.isascii() and len(s) >= 2) \
                    or name.startswith(('디자인', 'Site', 'site')):
                continue
            name = _PARTICLE.sub('', name)
            if name in _CORP_STOP or re.search(r'\d$', name) or re.search(r'[가-힣](?:ERP|MES|LIMS|[A-Z]{3,})$', name):
                continue
            if re.search(r'\d{3,}', name) or re.search(r'(?:팀|부서|사업장|공장|센터|실|본부)$', name) \
                    or (re.search(r'[a-z]{4,}', name) and re.search(r'[가-힣]', name)) or 'false' in name.lower() \
                    or name in ('프레젠테이션', '디자인', '산출물'):
                continue
            if re.fullmatch(r'[a-z]{3,}', name):
                continue
            if name not in out:
                out[name] = name
    return list(out.items())


# [보완 6b] 추가 라벨 탐지
_NAME_TITLE_RE = re.compile(
    r'(?<![가-힣])([' + KOREAN_SURNAMES + r'][가-힣]{2})\s?[\(/]?\s?'
    r'(?:과장|대리|차장|부장|팀장|사원|주임|책임|선임|수석|이사|상무|전무|매니저|연구원|파트장|그룹장|실장|센터장|프로|님)(?![가-힣])')
_NAME_TITLE_STOP = set("""
전산실 공정팀 기술팀 생산팀 품질팀 정보팀 관리팀 운영팀 개발팀 영업팀 구매팀 보안팀 시스템 프로젝트 담당자
최종적 전산팀 공장장 연구소 연구실 사업부 사업장 본부장 신규로 기존의 정보화 전략팀 장비별 시험자 확인자 검토자
승인자 작성자 수행자 책임자 관리자 사용자 운영자 담당의 부서별 해당일 공정별 공급사 고객사 협력사
""".split())
_SPACED_RUN_RE = re.compile(r'(?<![가-힣])[가-힣](?:[ 　][가-힣](?![가-힣]))+(?![가-힣])')
_SPACED_STOP = set("""작성자 검토자 승인자 확인자 시험자 수행자 책임자 관리자 사용자 운영자 담당자 입회자 서명란 이상무 이력서
정의서 계획서 보고서 결과서 기록서 지시서 신청서 확인서 이중화 정상적 정보팀 조회수 조건부 안전성 안정성 신뢰성 최종본
문서명 문서번 부서명 회사명 장비명 제품명 성명란 직위명 서명일 승인일 작성일 검토일 시험일 수행일 확인일 개정일 시행일
문서함 문서수 정보명 공정명 공장명 유형명 항목명 단계명 결과값 기준값 목적및 범위및 개요및
선택한 진행한 수행한 확인한 작성한 승인한 검토한 변경한 등록한 삭제한 추가한 입력한 출력한 저장한 설정한 지정한 적용한
문제가 마무리 기록수 전사원 서명자 작성자 검토자 승인자 확인자 담당자 관리자 사용자 수행자 시험자 신청자 요청자 처리자
전체합 권한명 기기명 방번호 장비명 모델명 제조원 공급원 시험명 시험법 기준서 지침서 절차서 성적서 시방서 명세서
서명인 조회용 국가명 지원자 조회시 고도화 모나미 기준일 전기일 조회일 생성일 마감일 입고일 출고일 지급일 결재인 확인인
정제수 주성분 전도도 변경도 주석은 기기실 구성원 반려자 소유자 현장화 이이이 정확도 정밀도 직선성 특이성 회수율 안정도
유효성 적합성 안전성 함량값 순도값 수분값 용출률 붕해도 경도값 마손도 표준액 시험액 검액값 이동상 정지상 주입량 유속값
정량법 정성법 표준화 고문단 이두개 이세개 이네개 한두개 고정식 이동식 전처리 후처리 주기적 정기적 부적합 적합성
배치도 구조도 구성도 흐름도 설계도 배선도 평면도 계통도 조직도 연혁표 일정표 기능도""".split()) | set("""
주문서 거래명 거래처 고객명 고객사 품목군 자재명 계정명 부서명 직급명 직책명 사원명 성명란 이름란 전표일 회계일 증빙일""".split())
_CELL_STOP = set("""원천세 부가세 법인세 제조사 제조원 제조일 제조처 모델명 인계자 인수자 공급가 공급자 기준량 변경전 변경후 이메일
인건비 안정화 고정값 하우리 대상자 요청자 요청일 처리자 처리일 등록자 등록일 수정자 수정일 결재자 결재일 참조자 수신자 발신자
이력서 성명란 서명란 이상무 해당무 정상품 반제품 완제품 원자재 부자재 이동중 진행중 완료됨 미완료 미사용 사용중 유효성 정확성
신규등 정산서 고객사 협력사 공급사 위탁사 수탁사 장비명 제품명 품목명 품목군 공정명 공장명 설비명 시스템 소프트 하드웨
정보팀 전산팀 기술팀 품질팀 생산팀 관리팀 영업팀 구매팀 개발팀 운영팀 보안팀 정상적 비정상 임시저 장기간 단기간 기간별
이중화 이관시 이상치 이행중 이미지 이용률 정합성 정상화 조회일 조건값 장애율 임시값 한도액 오류건 서버군 권한자 최초값
최종일 최종본 박스수 조직도 정보화 정의서 계획서 보고서 결과서 기록서 지시서 신청서 확인서 송장번 유의사 주의사 고려사""".split())
_PERSON_CTX = re.compile(r'팀장|팀원|실장|파트장|책임자|담당자|작성|검토|승인|확인자|개정|제정|Approved|Reviewed|Prepared|Written|Name|성명|이름|서명|[Ss]ign|Member|Leader|Clerk|Manager|Owner|사원|대리|과장|차장|부장|수석|선임|책임')
_CELL_NAME_RE = re.compile(r'(?m)^[ \t　]*([' + KOREAN_SURNAMES + r'][가-힣]{2})[ \t　]*$')
_HANJA_NAME_RE = re.compile(r'(?m)^[ \t　]*([一-鿿]{3})[ \t　]*$')
_EN_SURN = ('Kim|Lee|Yi|Park|Pak|Choi|Choe|Jung|Jeong|Chung|Kang|Cho|Jo|Yoon|Yun|Jang|Chang|Lim|Im|Han|Oh|Seo|Suh|Shin|Sin|Kwon|'
            'Hwang|Ahn|An|Song|Ryu|Yoo|Yu|Hong|Jeon|Jun|Ko|Koh|Moon|Mun|Yang|Son|Bae|Baek|Paik|Heo|Hur|Nam|Sim|Shim|Noh|Roh|Ha|'
            'Kwak|Sung|Seong|Cha|Joo|Ju|Woo|Koo|Ku|Min|Jin|Ji|Eom|Um|Chae|Won|Cheon|Chun|Bang|Kong|Gong|Hyun|Ham|Byun|Byeon|Yeom|'
            'Yeo|Choo|Chu|Do|So|Seok|Suk|Sun|Seol|Ma|Gil|Yeon|Wi|Pyo|Myung|Ki|Ban|Wang|Geum|Ok|Yook|In|Maeng|Je|Mo|Tak|Kook|Eo')
_EN_CELL_NAME_RE = re.compile(r'(?m)^[ \t　]*((?:' + _EN_SURN + r')[ ][A-Z][a-z]{1,8}(?:[ \-][A-Z]?[a-z]{1,8})?)[ \t　]*$')


_EN_COMMON = set("""production planning audit trail quality assurance control system validation team department manager
management process engineering data group project test review approval approved reviewed document user admin operation
operations service services support it qa qc lab laboratory research development manufacturing plant site in on of the and
for by with as at to from""".split())
_ROMA_SYL = re.compile(r'(?i)^(?:(?:kk|tt|pp|ss|jj|ch|sh|g|k|n|d|t|r|l|m|b|p|s|j|h|y|w|c)?'
                       r'(?:yae|yeo|wae|ae|ya|eo|ye|wa|oe|yo|wo|we|wi|yu|eu|ui|oo|ee|ou|ei|ai|a|e|o|u|i)'
                       r'(?:ng|n|m|l|k|p|t|g|b)?-?)+$')


def is_roman_korean_name(s):
    toks = [t for t in re.split(r'[\s]+', s.strip()) if t]
    if len(toks) < 2 or len(toks) > 3:
        return False
    sur = set(_EN_SURN.split('|')) - {'In', 'An', 'Im', 'Ha', 'Ma', 'Do', 'So', 'Ji', 'Ki', 'Je', 'Mo', 'Ju', 'Yu', 'Ko', 'Ku',
                                       'Um', 'Eo', 'Ok', 'Wi', 'Ban', 'Sun', 'Son', 'Song', 'Bang', 'Gil', 'Won'}  # 영단어와 겹치는 것 제외
    if toks[0] in sur:
        rest = toks[1:]
    elif toks[-1] in sur:
        rest = toks[:-1]
    else:
        return False
    return all(_ROMA_SYL.match(t) and t.upper() not in _EN_NAME_STOP for t in rest)


def find_cell_names(text):
    out = []
    if not text:
        return out
    for rx in (_CELL_NAME_RE, _HANJA_NAME_RE, _EN_CELL_NAME_RE):
        for m in rx.finditer(text):
            c = m.group(1)
            if rx is _CELL_NAME_RE and not is_name(c):
                continue
            if rx is _EN_CELL_NAME_RE and not is_roman_korean_name(c):
                continue
            # [수정] 바로 앞뒤 칸(줄)에 직책·부서·서명 라벨이 있을 때만(서명·결재 표), 또는 개정 이력 행(뒤에 날짜·버전)
            before, after = _near_lines(text, m.start(), m.end(), 2)
            ctx = any(_ROLE_RE.search(l) for l in before + after[:1])
            if not ctx:
                b8, a4 = _near_lines(text, m.start(), m.end(), 8)
                rev = any(re.search(r'개정|제정|Revision|Rev\.|History|이력', l) for l in b8 + a4[:4]) or \
                    re.search(r'개정|제정|Revision|History', text[max(0, m.start() - 1500):m.start()])
                dated = any(re.search(r'\d{4}[.\-/]\s?\d{1,2}[.\-/]\s?\d{1,2}', l) for l in b8[-3:] + a4[:3])
                ctx = bool(rev and dated)
            if not ctx:
                continue
            if rx is _CELL_NAME_RE and c[0] not in _COMMON_SURN and not any(_ROLE_RE.search(l) for l in before[-1:] + after[:1]):
                continue  # 드문 성씨(기·제·도…)는 바로 옆 칸이 직책일 때만
            out.append(c)
    return out


# [보완] 주소(시·도 + 시·군·구 + 로·길·동 + 번지)와 사업자등록번호
_ADDR_RE = re.compile(
    r'(?:서울|부산|대구|인천|광주|대전|울산|세종|경기|강원|충청북|충청남|충북|충남|전라북|전라남|전북|전남|경상북|경상남|경북|경남|제주)'  # scan:allow 광역 행정구역
    r'[가-힣]{0,5}(?:특별시|광역시|특별자치시|특별자치도|도|시)?[ \t]+'
    r'(?:[가-힣]{1,6}(?:시|군|구)[ \t]+){1,2}'
    r'[가-힣0-9]{1,12}(?:로|길|동|읍|면|가)[ \t]*[0-9\-]*(?:[ \t]*(?:번길|번지|가)?[ \t]*[0-9\-]*)?(?:[ \t]*\([^)\n]{1,30}\))?'
    r'(?:[ \t,]*[가-힣A-Za-z0-9]{1,20}(?:빌딩|타워|센터|오피스텔|아파트|프라자|플라자|스퀘어|빌|관|동)(?:[ \t]*\d{1,3}층)?(?:[ \t]*\d{1,4}호)?)?'
    r'(?:[ \t,]*\d{1,3}층)?(?:[ \t]*\d{1,4}호)?')


_SERIAL_RE = re.compile(r'(?i)(?:S/N|SN\s*:|Serial\s*(?:No\.?|Number|#)?|시리얼\s*(?:번호|넘버)?|'
                        r'Asset\s*(?:No\.?|Tag|Number)|자산\s*번호|Service\s*Tag)\s*[:：#]?\s*([A-Za-z0-9][A-Za-z0-9\-]{4,24})')
PARTNER_BRANDS = dict(_C.get('partner_brands', {}))
CUSTOMER_SUBSTR = list(_C.get('customer_substr', []))
_URL_RE = re.compile(r'(?i)(?:(?:https?|ftp)://[^\s"<>\'\])]+|\\\\[A-Za-z0-9_.\-]+(?:\\[^\s"<>|\\]+)*|'
                     r'\b(?:[a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?\.){1,10}(?:com|net|org|co\.kr|or\.kr|kr|local|corp|internal|lan)\b(?:[/:][^\s"<>\']*)?)')


_UNC_NOT_HOST = set("""program private eclipse windows users user temp tmp appdata programdata system32 syswow64 bin lib etc
documents desktop downloads files data logs log config conf backup common shared public local roaming microsoft oracle sap
jdk jre java python node apache tomcat inetpub wwwroot""".split())


def find_internal_urls(text):
    out = []
    for m in _URL_RE.finditer(text or ''):
        u = m.group(0).rstrip('.,;:)')
        ul = u.lower()
        if re.match(r'(?:jdk|javax?|sun|com\.sun)\.internal\b', ul):
            continue  # 자바 패키지명(jdk.internal...)은 주소가 아니다
        if u.startswith('\\\\'):
            host = re.split(r'[\\/]', u[2:])[0].lower()
            if host in _UNC_NOT_HOST or re.match(r'(?:jdk|jre|java|python|node|program|windows|users?|temp|tmp|appdata)[\-_.\d]*', host):
                continue
            is_ip = re.fullmatch(r'\d{1,3}(?:\.\d{1,3}){3}', host)
            has_share = bool(re.match(r'\\\\[^\\/]+[\\/][^\\/\s]+', u))
            hostlike = re.search(r'[a-z]', host) and (re.search(r'\d{2,}', host) or re.search(r'(?:srv|svr|server|nas|db|was|web|app|fs)\d*$', host))
            if not is_ip and (len(host) < 3 or not re.search(r'[a-z]', host) or not (has_share or hostlike)
                              or re.search(r'\.(?:png|jpe?g|gif|bmp|btw|txt|xml|htm|html|docx?|xlsx?|pdf)$', host)):
                continue
        if any(s in ul for s in CUSTOMER_SUBSTR) or u.startswith('\\\\') or re.search(r'\.(?:local|corp|internal|lan)\b', ul) \
                or RE_PRIV_IP.search(u):
            out.append(u)
    return out


def find_addresses(text):
    return [m.group(0).strip() for m in _ADDR_RE.finditer(text or '')]


def find_spaced_names(text):
    out = []
    for run in _SPACED_RUN_RE.finditer(text or ''):
        syl = run.group(0).split()
        if len(syl) != 3:
            continue
        core = ''.join(syl)
        if not is_name(core, strict=True):
            continue
        ls = text.rfind('\n', 0, run.start()) + 1
        le = text.find('\n', run.end()); le = len(text) if le < 0 else le
        alone = not text[ls:run.start()].strip() and not text[run.end():le].strip()
        if not alone and not _PERSON_CTX.search(text, max(0, run.start() - 200), run.end() + 200):
            continue
        out.append((run.group(0), core))
    return out


_EN_NAME_RE = re.compile(
    r'(?:[Ee]xecuted|[Rr]eviewed|[Aa]pproved|[Pp]erformed|[Vv]erified|[Cc]hecked|[Pp]repared)\s+[Bb]y\s*[:：]?\s*'
    r'([A-Z][a-z]{1,14}(?: [A-Z]\.)? [A-Z][a-z]{1,14})\b')
_EN_NAME_STOP = set("""
THE AND DATE SIGNATURE SIGN NAME TITLE ROLE SYSTEM USER ADMIN ADMINISTRATOR QA QC IT TEAM MANAGER
OWNER VENDOR SUPPLIER TEST TESTER REVIEWER APPROVER N/A NA NONE YES NO PASS FAIL OK
""".split())
_ACCOUNT_RE = re.compile(
    r'(?:(?<![A-Za-z가-힣])(?<![A-Za-z가-힣] )(?:User\s*ID|Login\s*ID|Logon\s*ID|Account|ID|Login|Logon|User(?:\s*name)?|계정|아이디|사용자\s*ID)'
    r')\s*[:：=]\s*([A-Za-z][A-Za-z0-9._\-]{2,30})(?![A-Za-z0-9@])')
_GENERIC_ACCOUNTS = set("""
admin administrator root guest user users test system sa sys dba operator service everyone
none null n/a na yes no ok pass fail local domain default public anonymous master manager
supervisor engineer analyst reviewer approver qa qc it windows new old name id password pw login logon account
""".split())
_DOC_PREFIX = set('OQ IQ PQ DQ IOQ URS FRS FDS DDS VP VSR RTM TC TS REQ SOP FRA IRA CC DEV CAPA DOC NO OOS MOC NONC CR CCR '
                  'DR NC OOT LIR INV ECR ECO WO PO SO LOT BATCH REC RECORD FORM TEMP TMP'.split())
_RECORD_ID = re.compile(r'(?i)^(?:' + '|'.join(sorted(_DOC_PREFIX, key=len, reverse=True)) + r')[-_]?\d+(?:on|off)?$')
_PW_RE = re.compile(
    r'(?:(?<![A-Za-z])(?:Password|Passwd|PassWord|PASSWORD|password|PW|Pw|pw|P/W|비밀번호|패스워드|암호))'
    r'\s*[:：=]\s*(\S{4,40})')

def _looks_like_secret(v):
    if len(v) < 6 or len(set(v)) <= 2 or set(v) <= set('*●•xX#'):
        return False
    if re.fullmatch(r'\d{1,4}[/.\-]\d{1,2}[/.\-]\d{1,4}[,.]?', v) or re.fullmatch(r'\d{1,2}:\d{2}(?::\d{2})?[,.]?', v) or v.endswith('='):
        return False
    if len(v) >= 8 and re.fullmatch(r'[A-Za-z0-9]{4,}[$#@%^&]{2,}', v):
        return True
    if re.fullmatch(r'[\W_]*[A-Za-z가-힣 ]+[\W_]*', v) or re.fullmatch(r'[\W_]*\d+[\W_]*', v):
        return False
    if re.fullmatch(r'[가-힣]+', v) or re.fullmatch(r'[A-Za-z]+', v) or re.fullmatch(r'\d+', v):
        return False  # 일반어·숫자만(오탐·수치 훼손 방지)
    if re.search(r'[가-힣]', v) or re.fullmatch(r'<[^>]+>', v) or re.match(r'(?i)TC[\s:_\-]?\d', v) \
            or re.fullmatch(r'[A-Za-z]+-[a-z]+', v) or re.fullmatch(r'[A-Z][a-z]+_[A-Z][a-z]+\d*', v):
        return False
    classes = sum(bool(re.search(p, v)) for p in (r'[A-Za-z]', r'\d', r'[^A-Za-z0-9]'))
    return classes >= 2
