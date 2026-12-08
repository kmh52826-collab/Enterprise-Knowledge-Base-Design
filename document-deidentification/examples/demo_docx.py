"""가상의 Word 문서 한 개로 핵심 흐름(식별정보 감지 → 치환표 → 치환 → 검증)을 보여 주는 예제.

  python examples/demo_docx.py

- 문서 내용은 모두 가상의 값(config/deid_config.example.json 의 예시 회사·사업장)이다.
- Word/Excel이 없어도 돌도록 렌더링 검증(visual)과 그림 OCR 검사(media)는 끈다.
"""
import os
import sys
import json
import zipfile
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'src'))

import detect as D            # noqa: E402
import engine as E            # noqa: E402
import processors as P        # noqa: E402
import verify_file as VF      # noqa: E402

# 문단 하나가 여러 run(<w:r>)으로 갈라진 경우: '가나다' + '제약' 처럼 Word가 글자를 나눠 저장해도 치환되어야 한다.
PARAS = [
    ['시스템 밸리데이션 보고서'],
    ['고객사: ', '가나다', '제약㈜ 보람 공장'],
    ['작성자: 홍길동 과장 / 검토자: 김철수 부장'],
    ['DB 서버: ganadadb01 (IP 192.168.10.25), 담당 이메일 hong.gd@ganada-pharm.example'],
    ['시험 결과: 적합 (pH 7.2, 25℃, 2024-03-15) — 문서번호 VAL-2024-001'],
]


def make_docx(path):
    body = ''.join('<w:p>%s</w:p>' % ''.join('<w:r><w:t xml:space="preserve">%s</w:t></w:r>' % t for t in runs)
                   for runs in PARAS)
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
           '<w:body>%s</w:body></w:document>' % body)
    ct = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/word/document.xml" '
          'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="word/document.xml"/></Relationships>')
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', ct)
        z.writestr('_rels/.rels', rels)
        z.writestr('word/document.xml', doc)


def main():
    tmp = tempfile.mkdtemp(prefix='deid_demo_')
    src, dst = os.path.join(tmp, 'sample.docx'), os.path.join(tmp, 'sample_deid.docx')
    make_docx(src)

    # 1) 감지: 문서 글자에서 회사·사업장·사람·서버 등을 찾아 일관된 가명(회사A, 담당자A, 서버1 …)을 붙인다
    text = P.extract_office_text(src)
    builder = D.MapBuilder()
    known = {s for rep, al in D.KNOWN_ORG_GROUPS for s in [rep] + al}
    D.detect_identifiers(text, builder, known)
    print('[치환표]')
    print(json.dumps(builder.literals, ensure_ascii=False, indent=1))

    # 2) 치환: 치환표(고정 값) + 정규식 규칙(이메일·IP·전화 등)으로 Office XML을 직접 고친다
    repl = E.ReplMap(literals=builder.literals, regexes=E.DEFAULT_REGEXES)
    P.process_office(src, dst, repl)
    print('\n[결과 문서 글자]')
    print(P.extract_office_text(dst))

    # 3) 검증: 결과에 식별정보가 남았는지 + 원본과 대조해 치환 외의 변화(손상·과잉 치환)가 없는지
    res = VF.verify(dst, repl, visual=False, media=False, orig=src)
    left = {k: v for k, v in res.items() if k in ('text', 'orig', 'meta', 'errors') and v}
    print('\n[검증]', '통과' if not left else left)


if __name__ == '__main__':
    main()
