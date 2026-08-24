import logging
import re
from collections import Counter
from typing import Dict, Tuple

from windows_to_json.types import WindowType

logger = logging.getLogger(__name__)

_DROP_RE = re.compile(r"[^0-9a-zA-Z가-힣]")

# 실행창 기대 문구(ko/en)
_RUN_SIGNATURE_KO = (
    "실행 "
    "프로그램, 폴더, 문서, 또는 인터넷 주소를 입력하여 해당 항목을 열 수 있습니다. "
    "열기 확인 취소 찾아보기"
)
_RUN_SIGNATURE_EN = (
    "Run "
    "Type the name of a program, folder, document, or Internet resource, and Windows will open it for you. "
    "Open OK Cancel Browse"
)

# 명령 프롬프트 기대 문구(ko/en)
_CMD_SIGNATURE_KO = (
    "Microsoft Windows 버전 Microsoft Corporation All rights reserved "
    "C Users Administrator C Windows System32 cmd 명령프롬프트"
)
_CMD_SIGNATURE_EN = (
    "Microsoft Windows Version Microsoft Corporation All rights reserved "
    "C Users Administrator C Windows System32 cmd Command Prompt"
)


def _normalize(text: str) -> str:
    text = (text or "").lower()
    text = re.sub(r"\s+", "", text)
    return _DROP_RE.sub("", text)


def _collect_window_texts(window: dict) -> str:
    """창 객체의 texts 를 하나의 정규화된 문자열로 합친다. 버튼 텍스트는 쓰지 않는다."""
    collected = []
    for item in (window or {}).get("texts", []) or []:
        if isinstance(item, dict):
            value = item.get("text", "")
            if isinstance(value, str) and value.strip():
                collected.append(value)
        elif isinstance(item, str) and item.strip():
            collected.append(item)
    return _normalize(" ".join(collected))


def _char_coverage(observed: str, reference: str) -> float:
    """기대 문구의 문자 멀티셋이 관측 문구에 얼마나 덮였는지(0~1). OCR 오인식에 관용적이다."""
    if not reference:
        return 0.0
    observed_counter = Counter(observed or "")
    reference_counter = Counter(reference)
    hit = sum(min(observed_counter[ch], reference_counter[ch]) for ch in reference_counter)
    total = sum(reference_counter.values())
    return hit / total if total else 0.0


def _score_against(window: dict, signature_ko: str, signature_en: str) -> Tuple[float, str, float, float]:
    observed = _collect_window_texts(window)
    score_ko = _char_coverage(observed, _normalize(signature_ko))
    score_en = _char_coverage(observed, _normalize(signature_en))

    if score_ko >= score_en:
        score, lang = score_ko, "ko"
    else:
        score, lang = score_en, "en"

    return max(0.0, min(1.0, score)), lang, score_ko, score_en


def is_run_window(window: dict, threshold: float = 0.30) -> Tuple[bool, float, str]:
    """
    실행창(Run 대화상자) 여부를 창 본문 OCR 텍스트의 문자 커버리지로 판정한다.
    - 버튼 정보는 쓰지 않는다
    - 토큰 단위 매칭은 쓰지 않는다(OCR 이 단어를 쪼개거나 붙이는 일이 많아서)
    반환: (판정, 점수, 판정언어)
    """
    score, lang, score_ko, score_en = _score_against(window, _RUN_SIGNATURE_KO, _RUN_SIGNATURE_EN)
    matched = score >= threshold
    logger.debug(
        "run_window matched=%s score=%.3f threshold=%.3f lang=%s coverage(ko=%.3f, en=%.3f)",
        matched, score, threshold, lang, score_ko, score_en,
    )
    return matched, score, lang


def is_cmd_window(window: dict, threshold: float = 0.30) -> Tuple[bool, float, str]:
    """
    명령 프롬프트 창 여부를 창 본문 OCR 텍스트의 문자 커버리지로 판정한다.
    반환: (판정, 점수, 판정언어)
    """
    score, lang, score_ko, score_en = _score_against(window, _CMD_SIGNATURE_KO, _CMD_SIGNATURE_EN)
    matched = score >= threshold
    logger.debug(
        "cmd_window matched=%s score=%.3f threshold=%.3f lang=%s coverage(ko=%.3f, en=%.3f)",
        matched, score, threshold, lang, score_ko, score_en,
    )
    return matched, score, lang


def classify_window(window: dict) -> Dict:
    """
    창의 OCR 텍스트로 실행창/명령프롬프트/기타를 판별한다.
    다른 유형의 창도 같은 방식(기대 문구 + 문자 커버리지)으로 추가할 수 있다.
    """
    run_matched, run_score, run_lang = is_run_window(window)
    cmd_matched, cmd_score, cmd_lang = is_cmd_window(window)

    # 하나만 통과하면 그대로 채택
    if run_matched and not cmd_matched:
        return {"type": WindowType.RUN_WINDOW, "score": run_score, "lang": run_lang}
    if cmd_matched and not run_matched:
        return {"type": WindowType.CMD_WINDOW, "score": cmd_score, "lang": cmd_lang}

    # 둘 다 문턱을 못 넘으면 점수 비교 없이 unknown (점수만 함께 돌려준다)
    if not run_matched and not cmd_matched:
        return {
            "type": WindowType.UNKNOWN_WINDOW,
            "run_score": run_score,
            "cmd_score": cmd_score,
            "run_lang": run_lang,
            "cmd_lang": cmd_lang,
        }

    # 둘 다 통과하면 점수가 높은 쪽
    if run_score >= cmd_score:
        return {"type": WindowType.RUN_WINDOW, "score": run_score, "lang": run_lang}
    return {"type": WindowType.CMD_WINDOW, "score": cmd_score, "lang": cmd_lang}
