"""공개 전에 저장소에 실제 식별정보가 들어 있지 않은지 검사한다.

실제 설정 파일(deid_config.json)의 회사·사업장·별칭·이름과 이메일·IP 모양을 저장소의 텍스트 파일에서 찾는다.
설정 파일 자체와 .git 폴더는 검사하지 않는다.

사용: python scripts/scan_identifiers.py --config <실제 deid_config.json> [--extra 낱말1,낱말2]
찾으면 종료 코드 1.
"""
import os
import re
import sys
import json
import argparse

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
TEXT_EXT = {'.py', '.md', '.json', '.txt', '.ps1', '.toml', '.cfg', '.yml', '.yaml', '.ini', ''}
SKIP_FILES = {'en_words.txt'}  # 공개 문서에서 만든 일반 영어 낱말 목록


def terms_from_config(cfg):
    out = set()
    for key in ('known_org_groups', 'third_party_orgs'):
        for rep, aliases in cfg.get(key, []):
            out.add(rep); out.update(aliases)
    out.update(cfg.get('known_sites', []))
    for k, v in cfg.get('site_aliases', {}).items():
        out.add(k); out.update(v)
    out.update(cfg.get('confirmed_names', []))
    for k, v in cfg.get('partner_brands', {}).items():
        out.add(k); out.update(v)
    out.update(cfg.get('customer_substr', []))
    out.update(cfg.get('id_substrings', []))
    out.update(cfg.get('logo_terms', []))
    out.update(cfg.get('extra_id_terms', []))
    return {t for t in out if isinstance(t, str) and len(t.strip()) >= 2}


def compile_terms(terms):
    pats = []
    for t in sorted(terms, key=len, reverse=True):
        e = re.escape(t)
        if t.isascii() and len(t) <= 4:
            e = r'(?<![A-Za-z0-9])' + e + r'(?![A-Za-z0-9])'
        pats.append((t, re.compile(e, re.I if t.isascii() else 0)))
    return pats


SHAPES = [
    ('email', re.compile(r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}')),
    ('ipv4', re.compile(r'\b(?!127\.0\.0\.1\b)(?:\d{1,3}\.){3}\d{1,3}\b')),
    ('phone', re.compile(r'\b0\d{1,2}-\d{3,4}-\d{4}\b')),
]
ALLOW_SHAPES = re.compile(r'example|192\.168\.10\.25|hong\.gd@|11\.2\.0\.4')
ALLOW_LINE = 'scan:allow'  # 일반 지명 목록처럼 검토 후 허용한 줄에 붙이는 표시


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', required=True)
    ap.add_argument('--extra', default='')
    a = ap.parse_args()
    cfg_path = os.path.abspath(a.config)
    cfg = json.load(open(cfg_path, encoding='utf-8'))
    terms = terms_from_config(cfg) | {x for x in a.extra.split(',') if x.strip()}
    pats = compile_terms(terms)
    hits = 0
    for r, ds, fs in os.walk(ROOT):
        ds[:] = [d for d in ds if d not in ('.git', '__pycache__', '.venv')]
        for f in fs:
            p = os.path.join(r, f)
            if os.path.abspath(p) == cfg_path or f in SKIP_FILES or os.path.splitext(f)[1].lower() not in TEXT_EXT:
                continue
            try:
                lines = open(p, encoding='utf-8').read().splitlines()
            except UnicodeDecodeError:
                print('[바이너리?] %s' % os.path.relpath(p, ROOT)); continue
            for i, ln in enumerate(lines, 1):
                if ALLOW_LINE in ln:
                    continue
                for t, x in pats:
                    if x.search(ln):
                        hits += 1
                        print('%s:%d  [%s]' % (os.path.relpath(p, ROOT), i, t))
                for name, x in SHAPES:
                    m = x.search(ln)
                    if m and not ALLOW_SHAPES.search(m.group(0)):
                        hits += 1
                        print('%s:%d  [%s] %s' % (os.path.relpath(p, ROOT), i, name, m.group(0)))
    print('검사 낱말 %d개, 찾은 곳 %d' % (len(terms), hits))
    sys.exit(1 if hits else 0)


if __name__ == '__main__':
    main()
