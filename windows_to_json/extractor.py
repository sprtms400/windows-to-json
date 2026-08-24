import logging
import time
from typing import Dict, List

from windows_to_json import ocr, yolo
from windows_to_json.window_classifier import classify_window

logger = logging.getLogger(__name__)


def crop_region(image_bytes: bytes, lt_x: int, lt_y: int, rb_x: int, rb_y: int) -> bytes:
    """이미지 bytes 에서 좌상(lt_x, lt_y)~우하(rb_x, rb_y) 영역을 잘라 PNG bytes 로 돌려준다."""
    pil_img = yolo.bytes_to_pil_rgb(image_bytes)
    w, h = pil_img.size

    lt_x = max(0, min(w, lt_x))
    lt_y = max(0, min(h, lt_y))
    rb_x = max(0, min(w, rb_x))
    rb_y = max(0, min(h, rb_y))

    return yolo.pil_to_png_bytes(pil_img.crop((lt_x, lt_y, rb_x, rb_y)))


def _ocr_region(image_bytes: bytes, region: Dict) -> str:
    cropped = crop_region(
        image_bytes,
        lt_x=region.get("lt_x"),
        lt_y=region.get("lt_y"),
        rb_x=region.get("rb_x"),
        rb_y=region.get("rb_y"),
    )
    return ocr.extract_text(
        cropped,
        lang="eng+kor",
        oem=1,
        psm=7,
        preprocess=True,
        scale=1.5,
        use_otsu=True,
        denoise=False,
    )


def extract_texts_with_coords(image_bytes: bytes) -> List[dict]:
    """
    이미지에서 텍스트와 좌표를 함께 추출한다.
    텍스트 박스 YOLO 로 영역을 나눈 뒤 영역별로 Tesseract OCR 을 돌린다.
    좌표는 입력 이미지 기준이다(창 crop 을 넣으면 창 기준 좌표가 된다).
    """
    started_at = time.perf_counter()
    regions = yolo.segmentate_text_boxes(image_bytes=image_bytes, conf=0.5, iou=0.3)

    texts_with_coords = []
    for region in regions:
        texts_with_coords.append({
            "text": _ocr_region(image_bytes, region),
            "lt_x": region.get("lt_x"),
            "lt_y": region.get("lt_y"),
            "rb_x": region.get("rb_x"),
            "rb_y": region.get("rb_y"),
        })

    logger.debug(
        "extract_texts_with_coords elapsed=%.2fms regions=%s",
        (time.perf_counter() - started_at) * 1000, len(regions),
    )
    return texts_with_coords


def extract_texts(image_bytes: bytes) -> List[str]:
    """이미지에서 텍스트만(좌표 없이) 추출한다."""
    regions = yolo.segmentate_text_boxes(image_bytes=image_bytes, conf=0.5, iou=0.3)
    return [_ocr_region(image_bytes, region) for region in regions]


def extract_windows(image_bytes: bytes) -> List[dict]:
    """데스크탑 이미지에서 창 영역 좌표만 추출한다."""
    regions = yolo.segmentate_windows(image_bytes=image_bytes, conf=0.4, iou=0.5)

    windows: List[dict] = []
    index = 0
    for region in regions:
        index += 1
        if region.get("cls") not in yolo.WINDOW_MODEL_CLASSES:
            continue
        windows.append({
            "index": index,
            "lt_x": region.get("lt_x"),
            "lt_y": region.get("lt_y"),
            "rb_x": region.get("rb_x"),
            "rb_y": region.get("rb_y"),
        })
    return windows


def extract_buttons(image_bytes: bytes) -> List[dict]:
    """이미지에서 버튼·입력창 영역 좌표를 추출한다."""
    regions = yolo.segmentate_buttons(image_bytes=image_bytes, conf=0.3, iou=0.2)

    buttons: List[dict] = []
    index = 0
    for region in regions:
        if region.get("cls") not in yolo.BUTTON_MODEL_CLASSES:
            continue
        index += 1
        buttons.append({
            "index": index,
            "lt_x": region.get("lt_x"),
            "lt_y": region.get("lt_y"),
            "rb_x": region.get("rb_x"),
            "rb_y": region.get("rb_y"),
        })
    return buttons


def extract_desktop(image_bytes: bytes) -> List[dict]:
    """
    데스크탑 화면 캡처를 창 단위 구조로 분해한다.
    창 세그멘테이션 -> 창별 crop -> 창 안의 텍스트/버튼 추출 -> 겹침으로 버튼 라벨 결합 -> 창 유형 판별.

    창 안의 좌표(texts/buttons)는 그 창 crop 기준이다. 화면 절대 좌표가 필요하면 창의 lt_x/lt_y 를 더하면 된다.

    반환 예:
        [
            {
                "index": 3,
                "lt_x": 14, "lt_y": 822, "rb_x": 415, "rb_y": 1029,
                "window_type": "run_window",
                "texts": [
                    {"lt_x": 26, "lt_y": 6, "rb_x": 56, "rb_y": 26, "text": "Run\n"},
                    {"lt_x": 56, "lt_y": 50, "rb_x": 321, "rb_y": 72,
                     "text": "Type the name of a program, folder, document,\n"},
                    {"lt_x": 8, "lt_y": 102, "rb_x": 48, "rb_y": 124, "text": "Open:\n"}
                ],
                "buttons": [
                    {"index": 1, "lt_x": 205, "lt_y": 163, "rb_x": 292, "rb_y": 189,
                     "texts": ["Cancel\n"]},
                    {"index": 2, "lt_x": 300, "lt_y": 163, "rb_x": 388, "rb_y": 188,
                     "texts": ["Browse...\n"]},
                    {"index": 3, "lt_x": 112, "lt_y": 164, "rb_x": 198, "rb_y": 188}
                ]
            }
        ]
    """
    regions = yolo.segmentate_windows(image_bytes=image_bytes, conf=0.4, iou=0.5)

    windows: List[dict] = []
    index = 0
    for region in regions:
        index += 1
        if region.get("cls") not in yolo.WINDOW_MODEL_CLASSES:
            continue

        lt_x, lt_y = region.get("lt_x"), region.get("lt_y")
        rb_x, rb_y = region.get("rb_x"), region.get("rb_y")

        cropped_window = crop_region(image_bytes, lt_x=lt_x, lt_y=lt_y, rb_x=rb_x, rb_y=rb_y)

        texts = extract_texts_with_coords(image_bytes=cropped_window)
        buttons = extract_buttons(image_bytes=cropped_window)

        # 버튼 영역과 겹치는 텍스트는 그 버튼의 라벨로 본다.
        # 버튼에 라벨을 붙이면서도 창의 texts 목록에서는 지우지 않는다
        # (창 유형 판별이 버튼 라벨까지 포함한 전체 문자 커버리지를 쓰기 때문).
        for button in buttons:
            for text in texts:
                overlaps = not (
                    text.get("rb_x") < button.get("lt_x")
                    or text.get("lt_x") > button.get("rb_x")
                    or text.get("rb_y") < button.get("lt_y")
                    or text.get("lt_y") > button.get("rb_y")
                )
                if overlaps:
                    button.setdefault("texts", []).append(text.get("text"))

        window_type = classify_window({"texts": texts, "buttons": buttons})

        windows.append({
            "index": index,
            "lt_x": lt_x,
            "lt_y": lt_y,
            "rb_x": rb_x,
            "rb_y": rb_y,
            "texts": texts,
            "window_type": window_type.get("type"),
            "buttons": buttons,
        })

    return windows
