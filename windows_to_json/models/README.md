# 모델 가중치 배치 위치

이 디렉터리에 YOLO 세그멘테이션 가중치 3개를 두면 `windows_to_json.yolo` 가 자동으로 찾습니다.
파일명은 `yolo.py` 의 `MODEL_FILES` 와 정확히 일치해야 합니다.

| 파일명 | 역할 | 클래스 |
| --- | --- | --- |
| `windows_segmentation_v2.pt` | 데스크탑에서 창 영역 검출 | `active_window`, `window` |
| `textbox_segmentation_v2.pt` | 창 안의 텍스트 박스 검출 | (단일 무명 클래스) |
| `button_segmentation_v3.pt` | 버튼·입력창 검출 | `button`, `text_button` |

가중치는 Windows 계열 UI 화면을 라벨링해 학습한 것이며 이 리포에 포함되지 않습니다.
다른 가중치로 대체하려면 위 클래스명 규약만 맞추면 됩니다 —
클래스명은 `yolo.py` 의 `WINDOW_MODEL_CLASSES` / `BUTTON_MODEL_CLASSES` 화이트리스트로 걸러집니다.
