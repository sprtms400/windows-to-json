from enum import Enum


class YoloModelVariant(str, Enum):
    """번들된 YOLO 세그멘테이션 모델 식별자."""
    TEXTBOX_SEGMENTATION = 'textbox_segmentation'
    BUTTON_SEGMENTATION = 'button_segmentation'
    WINDOW_SEGMENTATION = 'window_segmentation'


class WindowType(str, Enum):
    """OCR 텍스트로 판별한 창 유형."""
    RUN_WINDOW = 'run_window'
    CMD_WINDOW = 'cmd_window'
    UNKNOWN_WINDOW = 'unknown_window'
