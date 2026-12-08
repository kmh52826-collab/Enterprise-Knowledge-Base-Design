"""프로젝트별 식별 목록(고객사·협력사·사업장·별칭·OCR 오독형 등)을 코드 밖 JSON 설정에서 읽는다.

코드에는 실제 고객 정보를 두지 않는다. 설정 파일을 찾는 순서:
  1) 환경변수 DEID_CONFIG 가 가리키는 파일
  2) <저장소>/config/deid_config.json          (실제 값 — .gitignore 대상, 저장소에 올리지 않음)
  3) <저장소>/config/deid_config.example.json  (가상의 예시 값)
"""
import os
import json

HERE = os.path.dirname(os.path.abspath(__file__))
_CANDIDATES = [
    os.environ.get('DEID_CONFIG') or '',
    os.path.join(HERE, '..', 'config', 'deid_config.json'),
    os.path.join(HERE, '..', 'config', 'deid_config.example.json'),
]
PATH = next((p for p in _CANDIDATES if p and os.path.exists(p)), None)
CFG = json.load(open(PATH, encoding='utf-8')) if PATH else {}

NEVER = r'(?!)'


def get(key, default=None):
    v = CFG.get(key)
    return default if v is None else v


def regex(key):
    """설정에 든 정규식 문자열. 비어 있으면 어떤 글자에도 맞지 않는 식."""
    return CFG.get(key) or NEVER


def short_tail(key):
    """두 글자 한글 키 뒤에 오면 안 되는 글자(부정 전방 탐색). 예: 회사 약칭이 일반 낱말의 앞부분일 때."""
    return get('short_key_negative_tail', {}).get(key, '')


def short_pattern(key):
    """일반 낱말과 겹치는 짧은 키의 전용 정규식(없으면 None)."""
    return get('short_key_patterns', {}).get(key)
