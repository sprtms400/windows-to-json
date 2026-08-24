import logging
import os
import shutil
import time
from io import BytesIO

import cv2
import numpy as np
import pytesseract
from PIL import Image

logger = logging.getLogger(__name__)

_BASE = os.path.dirname(__file__)
_BUNDLED_TESSERACT = os.path.join(_BASE, "tesseract_runtime", "bin", "tesseract.AppImage")
_BUNDLED_TESSDATA = os.path.join(_BASE, "tesseract_runtime", "tessdata")

# 번들 런타임이 있으면 그걸 쓰고, 없으면 시스템에 설치된 tesseract 를 쓴다.
if os.path.exists(_BUNDLED_TESSERACT):
    os.environ["TESSDATA_PREFIX"] = _BUNDLED_TESSDATA
    os.environ.setdefault("APPIMAGE_EXTRACT_AND_RUN", "1")
    pytesseract.pytesseract.tesseract_cmd = _BUNDLED_TESSERACT
elif shutil.which("tesseract") is None:
    logger.warning(
        "번들 tesseract(%s)도 시스템 tesseract 도 없습니다. OCR 호출이 실패합니다.",
        _BUNDLED_TESSERACT,
    )


def preprocess_for_tesseract(
    pil_img: Image.Image,
    scale: float,
    use_otsu: bool,
    denoise: bool,
    white_border: int,
) -> Image.Image:
    """
    Tesseract 용 경량 전처리:
    - Grayscale (RGB -> 단일 채널)
    - White border(흰 여백) 추가: 너무 타이트한 crop 보정 / 가장자리 잡음 완화
    - Upscale: 작은 글자 ROI 에서 인식률 향상에 도움
    - (선택) Denoise: 배경/압축 노이즈가 심할 때만 권장(속도 영향)
    - Binarization: Otsu(일반적) 또는 adaptive(배경이 복잡하거나 그라데이션일 때)

    이미 선명한 ROI 에서는 과한 이진화가 오히려 손해일 수 있어 옵션으로 둔다.

    Otsu 란?
    - 히스토그램을 분석해 자동으로 최적 임계값을 찾아 이진화하는 방법.
    - 픽셀 값이 배경/전경 두 클래스로 나뉜다고 보고, 클래스 간 분산이 최대가 되는 임계값을 고른다.
    - 배경과 전경이 명확히 구분되는 이미지에 강하고, 조명이 불균일하면 adaptive 가 낫다.
    """
    img = np.array(pil_img.convert("L"))

    # 텍스트 박스가 너무 타이트하면 획이 잘리거나 테두리/그림자가 OCR 을 방해한다.
    # 여백을 약간 주면 Tesseract 가 텍스트 영역을 더 안정적으로 해석하는 경우가 많다.
    if white_border and white_border > 0:
        img = cv2.copyMakeBorder(
            img,
            top=white_border, bottom=white_border, left=white_border, right=white_border,
            borderType=cv2.BORDER_CONSTANT,
            value=255,  # 흰색
        )

    if scale and scale != 1.0:
        img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

    if denoise:
        img = cv2.fastNlMeansDenoising(img, None, h=10, templateWindowSize=7, searchWindowSize=21)

    if use_otsu:
        _, img = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    else:
        img = cv2.adaptiveThreshold(
            img, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            31,  # blockSize(홀수)
            2,
        )

    return Image.fromarray(img)


def shave_border(pil_img: Image.Image, border: int) -> Image.Image:
    """
    이미지 테두리를 border 픽셀만큼 잘라낸다.
    타이트한 crop 의 가장자리 잡음/테두리 때문에 Tesseract 가 오인식할 때 쓴다.
    너무 많이 자르면 글자 획이 잘리므로 크기 선택이 중요하다.
    """
    w, h = pil_img.size
    left = max(0, min(w, border))
    top = max(0, min(h, border))
    right = max(0, min(w, w - border))
    bottom = max(0, min(h, h - border))
    return pil_img.crop((left, top, right, bottom))


def extract_text(
    image_bytes: bytes,
    lang: str = "eng+kor",
    oem: int = 1,
    psm: int = 7,
    preprocess: bool = True,
    scale: float = 1.5,
    use_otsu: bool = True,
    denoise: bool = False,
) -> str:
    """
    bytes -> PIL -> (선택)전처리 -> Tesseract OCR

    [A] OEM(OCR Engine Mode)
    - 0: Legacy 엔진만. 최신 폰트/복잡한 환경에서 성능이 떨어질 수 있다.
    - 1: LSTM 엔진만. 한글/영문 혼합에서 보통 정확도 기본 추천.
    - 2: Legacy + LSTM 혼합. 케이스에 따라 이득이 있으나 일관된 개선은 아니다.
    - 3: 기본값. 내부적으로 자동 선택(사실상 1로 동작하는 경우가 많다).
    ROI(텍스트 박스 crop) 기반에서는 보통 oem=1 이 가장 무난하다.

    [B] PSM(Page Segmentation Mode) — 레이아웃을 어떻게 가정하고 읽을지
    YOLO 로 텍스트 박스를 잘라 넣는 구조라면 레이아웃 가정을 구체적으로 줄수록 정확도가 오른다.
    - 6: 단일 균일 텍스트 블록(여러 줄). 문단 ROI 에 적합
    - 7: 단일 행(한 줄). 라인 ROI 에 가장 자주 추천
    - 8: 단일 단어. 단어 단위로 타이트하게 crop 된 ROI
    - 10: 단일 문자
    - 11: sparse text. 흩어진 작은 텍스트에 유리하나 오탐도 늘어난다
    """
    started_at = time.perf_counter()
    try:
        img = Image.open(BytesIO(image_bytes)).convert("RGB")

        # 이미지 높이의 10% 를 상하좌우 여백으로 보고 절반씩 깎는다(최소 2px 보장).
        border = max(2, int(img.height * 0.1) // 2)
        img = shave_border(img, border)

        if preprocess:
            img = preprocess_for_tesseract(
                img,
                scale=scale,
                use_otsu=use_otsu,
                denoise=denoise,
                white_border=4,
            )

        config = f"--oem {oem} --psm {psm}"
        return pytesseract.image_to_string(img, lang=lang, config=config)
    finally:
        logger.debug(
            "extract_text elapsed=%.2fms bytes=%s lang=%s oem=%s psm=%s preprocess=%s",
            (time.perf_counter() - started_at) * 1000,
            len(image_bytes) if image_bytes else 0,
            lang, oem, psm, preprocess,
        )
