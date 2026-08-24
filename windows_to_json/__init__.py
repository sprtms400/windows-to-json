"""Windows 화면 캡처(PNG/JPEG bytes)를 창·텍스트·버튼 구조의 JSON으로 변환한다."""

from windows_to_json.types import WindowType, YoloModelVariant
from windows_to_json.extractor import (
    extract_desktop,
    extract_windows,
    extract_buttons,
    extract_texts,
    extract_texts_with_coords,
)

__all__ = [
    "WindowType",
    "YoloModelVariant",
    "extract_desktop",
    "extract_windows",
    "extract_buttons",
    "extract_texts",
    "extract_texts_with_coords",
]
