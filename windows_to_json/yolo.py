import io
import logging
import os
import time
from typing import Dict, List, Optional, Tuple

from PIL import Image
from ultralytics import YOLO
from ultralytics.engine.results import Results

from windows_to_json.types import YoloModelVariant

logger = logging.getLogger(__name__)

MODELS_DIR = os.path.join(os.path.dirname(__file__), "models")

MODEL_FILES: Dict[YoloModelVariant, str] = {
    YoloModelVariant.TEXTBOX_SEGMENTATION: "textbox_segmentation_v2.pt",
    YoloModelVariant.BUTTON_SEGMENTATION: "button_segmentation_v3.pt",
    YoloModelVariant.WINDOW_SEGMENTATION: "windows_segmentation_v2.pt",
}

# 각 모델이 내놓는 클래스명. 모델이 학습 외 클래스를 내는 경우를 걸러내는 화이트리스트로 쓴다.
TEXTBOX_MODEL_CLASSES: List[str] = ['']
BUTTON_MODEL_CLASSES: List[str] = ['button', 'text_button']
WINDOW_MODEL_CLASSES: List[str] = ['active_window', 'window']

_LOADED_MODELS: Dict[YoloModelVariant, YOLO] = {}


def _get_yolo(variant: YoloModelVariant) -> YOLO:
    """모델을 프로세스당 1회만 로드해서 재사용한다."""
    variant = YoloModelVariant(variant)
    if variant in _LOADED_MODELS:
        return _LOADED_MODELS[variant]

    model_path = os.path.join(MODELS_DIR, MODEL_FILES[variant])
    started_at = time.perf_counter()
    model = YOLO(model_path)
    _LOADED_MODELS[variant] = model
    logger.info(
        "loaded %s pid=%s took=%.3fs", variant.value, os.getpid(), time.perf_counter() - started_at
    )
    return model


# =========================
# Bytes <-> PIL helpers
# =========================
def bytes_to_pil_rgb(image_bytes: bytes) -> Image.Image:
    if not isinstance(image_bytes, (bytes, bytearray)) or len(image_bytes) == 0:
        raise ValueError("image_bytes must be non-empty bytes.")
    return Image.open(io.BytesIO(image_bytes)).convert("RGB")


def pil_to_png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


# =========================
# YOLO inference (bytes input)
# =========================
def predict(
    image_bytes: bytes,
    variant: YoloModelVariant,
    conf: float = 0.5,
    iou: float = 0.5,
) -> Tuple[Results, Dict[int, str]]:
    """
    bytes -> PIL -> YOLO predict.
    반환: (단일 이미지 Results, model.names)

    Args:
        image_bytes: 추론할 이미지 바이트.
        variant: 사용할 번들 모델.
        conf: confidence threshold (0.0 ~ 1.0).
        iou: NMS 의 IoU threshold (0.0 ~ 1.0). 낮을수록 겹치는 박스 중 하나만 남긴다.
    """
    model = _get_yolo(variant)
    pil_img = bytes_to_pil_rgb(image_bytes)

    # ultralytics 는 여러 이미지 예측을 위해 List[Results] 를 주지만 여기선 단일 이미지만 다룬다.
    results: List[Results] = model.predict(
        source=pil_img,
        conf=conf,
        iou=iou,
        save=False,
        save_txt=False,
        verbose=False,
    )
    return results[0], model.names


def _boxes_to_regions(result: Results, model_names, image_size=None, pad: int = 0, min_box_size: int = 0) -> List[Dict]:
    """Results 의 박스를 {lt_x, lt_y, rb_x, rb_y, cls, conf} 목록으로 변환한다."""
    regions: List[Dict] = []
    for box in result.boxes:
        x1, y1, x2, y2 = (int(v) for v in box.xyxy[0].tolist())

        if pad:
            width, height = image_size
            x1 = max(0, x1 - pad)
            y1 = max(0, y1 - pad)
            x2 = min(width, x2 + pad)
            y2 = min(height, y2 + pad)

        if min_box_size and ((x2 - x1) < min_box_size or (y2 - y1) < min_box_size):
            continue

        cls_id = int(box.cls[0].item()) if hasattr(box.cls[0], "item") else int(box.cls[0])
        conf_score = float(box.conf[0].item()) if hasattr(box.conf[0], "item") else float(box.conf[0])
        cls_name = model_names.get(cls_id, str(cls_id)) if isinstance(model_names, dict) else model_names[cls_id]

        regions.append({
            "lt_x": x1,
            "lt_y": y1,
            "rb_x": x2,
            "rb_y": y2,
            "cls": cls_name,
            "conf": conf_score,
        })

    sort_regions_by_lefttop(regions)
    return regions


def segmentate_text_boxes(
    image_bytes: bytes,
    conf: float = 0.5,
    iou: float = 0.5,
    pad: int = 2,
    min_box_size: int = 4,
) -> List[Dict]:
    """전체 이미지에서 텍스트 박스 영역을 검출한다. 타이트한 crop 을 보정하려고 pad 만큼 박스를 넓힌다."""
    pil_img = bytes_to_pil_rgb(image_bytes)
    result, model_names = predict(
        image_bytes, variant=YoloModelVariant.TEXTBOX_SEGMENTATION, conf=conf, iou=iou
    )
    return _boxes_to_regions(
        result, model_names, image_size=pil_img.size, pad=pad, min_box_size=min_box_size
    )


def segmentate_buttons(image_bytes: bytes, conf: float = 0.4, iou: float = 0.2) -> List[Dict]:
    """
    버튼·입력창 영역을 검출한다.
    버튼은 서로 겹치는 경우가 거의 없으므로 iou 를 낮게 잡아 겹칠 때 하나만 남긴다.
    """
    result, model_names = predict(
        image_bytes, variant=YoloModelVariant.BUTTON_SEGMENTATION, conf=conf, iou=iou
    )
    return _boxes_to_regions(result, model_names)


def segmentate_windows(image_bytes: bytes, conf: float = 0.3, iou: float = 0.5) -> List[Dict]:
    """데스크탑 화면에서 창 영역을 검출한다."""
    result, model_names = predict(
        image_bytes, variant=YoloModelVariant.WINDOW_SEGMENTATION, conf=conf, iou=iou
    )
    return _boxes_to_regions(result, model_names)


def sort_regions_by_lefttop(regions: List[Dict], y_tol: int = 0) -> None:
    """
    regions 를 좌상단(lt_y, lt_x) 기준으로 in-place 정렬한다.

    - y_tol == 0: (lt_y, lt_x) 로 정확 정렬
    - y_tol  > 0: lt_y 차이가 y_tol 이내면 같은 '행'으로 묶어서 정렬
                  (텍스트 라인처럼 y 가 약간 흔들릴 때 유용)
    """
    def key_fn(region: Dict):
        x = int(region.get("lt_x", 0))
        y = int(region.get("lt_y", 0))
        if y_tol and y_tol > 0:
            row = (y + (y_tol // 2)) // y_tol
            return (row, x, y)
        return (y, x)

    regions.sort(key=key_fn)
