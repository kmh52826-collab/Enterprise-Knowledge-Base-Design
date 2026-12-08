"""[결과요약.md] 원본·결과·제외·미처리 수와 사유를 코드로 작성한다. 원래 식별값은 쓰지 않고, 경로는 치환표를 적용한 형태로만 쓴다.
"""
import os, sys, json, collections, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E, run_project as R

proj = sys.argv[1]
st = R.load_state(proj)
mp = st.get('map') or {}
repl = E.ReplMap(literals=mp, regexes=E.DEFAULT_REGEXES)
files = st.get('files', {})
inv = st.get('inventory', [])
W = os.path.join(R.WORK, proj)
auto = {}
try:
    auto = json.load(open(os.path.join(W, '_auto_summary.json'), encoding='utf-8'))
except Exception:
    pass


def safe(p):
    return repl.apply(p)[0]


stc = collections.Counter(r.get('status') for r in files.values())
done = [k for k, r in files.items() if r.get('status') == 'done']
excl = [(k, r) for k, r in files.items() if r.get('status') == 'excluded']
unp = [(k, r) for k, r in files.items() if r.get('status') in ('error', 'unprocessed')]
missing = [i['rel'] for i in inv if i['rel'] not in files]
leftover = auto.get('leftover_terms_after', 0)
ver_fail = [k for k, r in unp if '검증' in (r.get('error') or '') or 'checkpoint' in (r.get('error') or '')]
if missing:
    status = '미완료'
elif unp or leftover:
    status = '일부 완료'
else:
    status = '완료'
def _cat(v):
    v = str(v)
    if v.startswith('['):
        return v
    return v.split(' ')[0].rstrip('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789')


labels = collections.Counter()
for k, v in mp.items():
    labels[_cat(v)] += 1
ents = collections.Counter()
for v in {str(x).split(' ')[0] for x in mp.values()}:
    if not v.startswith('['):
        ents[_cat(v)] += 1
vstat = collections.Counter()
for r in files.values():
    if r.get('status') == 'done':
        vstat['검증 통과'] += 1
        if (r.get('verify') or {}).get('tries'):
            vstat['검증 중 보완 후 통과'] += 1
img_m = sum(r.get('img_masked', 0) or 0 for r in files.values())
hdr = sum(r.get('hdr_img_black', 0) or 0 for r in files.values())
emb_empty = sum(r.get('embedded_emptied', 0) or 0 for r in files.values())
vec_un = sum(1 for r in files.values() if r.get('vector_img'))

L = []
L.append('# 결과요약 — %s' % safe(proj))
L.append('')
L.append('- 작성: %s (코드 자동 작성)' % time.strftime('%Y-%m-%d %H:%M'))
L.append('- 처리 상태: **%s**' % status)
L.append('- 원본 %d / 결과 %d / 제외 %d / 미처리 %d' % (len(inv), len(done), len(excl), len(unp) + len(missing)))
L.append('')
L.append('## 검증')
L.append('- 파일마다: 텍스트 전체(머리글·바닥글·도형·주석·속성·삽입 문서), 문서 속 그림 전부 OCR·로고 대조, 화면 렌더링 전 쪽 OCR·로고 대조, 원본 대조(치환 외 변경·누락 없음)')
L.append('- 5개마다 최신 치환표로 재검증, 10개마다 원본·결과 비교 이미지, 마지막에 결과 전체 재검사')
L.append('- 결과: %s' % ', '.join('%s %d' % kv for kv in vstat.items()))
L.append('- 프로젝트 전체 재검사 후 남은 표기: %d건' % leftover)
L.append('')
L.append('## 비식별화한 정보')
for k, n in labels.most_common():
    L.append('- %s: 표기 %d개%s' % (k, n, (' (대상 %d)' % ents[k]) if k in ents else ''))
L.append('- 그림: 식별정보·로고를 가린 그림 %d개, 머리글·바닥글 로고 전체 가림 %d개' % (img_m, hdr))
L.append('')
L.append('## 제외한 파일 (%d)' % len(excl))
byr = collections.Counter((r.get('reason') or '').split('(')[0] for _, r in excl)
for k, n in byr.most_common():
    L.append('- %s: %d개' % (k or '기타', n))
L.append('')
L.append('## 미처리 파일 (%d) — 결과에 넣지 않음' % (len(unp) + len(missing)))
bye = collections.defaultdict(list)
for k, r in unp:
    bye[(os.path.splitext(k)[1].lower(), (r.get('error') or r.get('reason') or '')[:60])].append(k)
for (e, why), ks in sorted(bye.items(), key=lambda x: -len(x[1])):
    L.append('- %s %s: %d개' % (e or '(확장자 없음)', why, len(ks)))
    for k in ks[:5]:
        L.append('  - %s' % safe(k))
    if len(ks) > 5:
        L.append('  - … 외 %d개' % (len(ks) - 5))
for k in missing[:10]:
    L.append('- 처리 안 됨: %s' % safe(k))
L.append('')
L.append('## 남은 식별정보와 검증하지 못한 부분')
L.append('- 문서 안 OLE 개체: 원본 데이터를 비우고 미리보기 그림만 남김 %d개(더블클릭 편집 불가)' % emb_empty)
vba_n = sum(1 for r in files.values() if (r.get('vba_removed') or 0))
if vba_n:
    L.append('- 매크로(VBA) 코드: 식별정보 검사 불가 영역이라 결과에서 제거한 파일 %d개(문서 내용은 그대로, 매크로 기능만 없음)' % vba_n)
L.append('- 렌더링할 수 없어 검사하지 못한 벡터 그림이 있는 파일: %d개' % vec_un)
zskip = sum(r.get('skipped_count', 0) or 0 for r in files.values())
zvf = sum(r.get('verify_failed_count', 0) or 0 for r in files.values())
rast = sum(r.get('raster_pages', 0) or 0 for r in files.values())
if zskip or zvf:
    L.append('- zip 안에서 결과에 넣지 않은 파일: 형식 미지원 %d개, 검증 미통과 %d개' % (zskip, zvf))
if rast:
    L.append('- 글꼴 문제로 텍스트 가림이 안 되는 PDF 쪽 %d개는 OCR로 가린 이미지 쪽으로 바꿈(해당 쪽 글자 검색 불가)' % rast)
L.append('- 손글씨 서명: 서명 라벨 옆 영역·도장(붉은색) 기준으로 가림. 라벨 없는 손글씨는 검출 한계')
if ver_fail:
    L.append('- 검증을 통과하지 못해 결과에서 뺀 파일: %d개(위 미처리 목록)' % len(ver_fail))
L.append('')
L.append('## 외부 전달 전 확인 사항')
L.append('- 최상위 폴더명은 지시에 따라 그대로 두었다. 회사명이 들어 있으면 **외부 노출 예외** — 전달 전 폴더명을 바꿀 것.')
L.append('- 공개 제품명(SAP, Oracle 등)과 시험값·설정값·날짜·문서번호는 보존했다.')
open(os.path.join(W, '결과요약.md'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
print('status', status, 'done', len(done), 'excl', len(excl), 'unp', len(unp) + len(missing))
