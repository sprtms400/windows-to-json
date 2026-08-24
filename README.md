# windows-to-json

Windows 원격 데스크탑 화면 캡처 이미지를 **창 / 텍스트 / 버튼 구조의 JSON** 으로 변환하는 라이브러리입니다.

에이전트를 설치할 수 없는 Windows 자산을 RDP 로만 원격 조작해야 할 때, "지금 화면에 무엇이 떠 있고 어디를 클릭해야 하는가" 를 코드가 판단할 수 있는 형태로 만드는 것이 목적입니다. Windows API·접근성 트리에 접근하지 않고 **화면 픽셀만** 입력으로 씁니다.

```
화면 캡처 bytes
   └─ 창 세그멘테이션 (YOLO)            → 창 영역 목록
        └─ 창 crop
             ├─ 텍스트 박스 세그멘테이션 (YOLO) → 박스별 Tesseract OCR → 텍스트 + 좌표
             ├─ 버튼 세그멘테이션 (YOLO)        → 버튼 영역
             ├─ 겹침 판정                       → 버튼에 라벨 텍스트 결합
             └─ 문자 커버리지 판정              → 창 유형 (run_window / cmd_window / unknown_window)
```

## 왜 OCR + 객체 검출인가

원격 화면에서 특정 창을 찾는 가장 단순한 방법은 템플릿 매칭이지만, 대상 자산마다 Windows 버전·표시 언어(한/영)·테마·해상도·DPI 배율이 달라서 픽셀 단위 비교가 쉽게 깨집니다. 그래서 두 단계로 나눴습니다.

- **어디에 무엇이 있는가** 는 화면 UI 로 학습한 YOLO 세그멘테이션 모델 3종(창 / 텍스트 박스 / 버튼)이 담당합니다. 테마·해상도가 달라도 "창처럼 생긴 것" 을 찾습니다.
- **그게 무슨 창인가** 는 창 안에서 읽어낸 텍스트를 기대 문구와 **문자 멀티셋 커버리지**로 비교해 판정합니다. 토큰(단어) 단위 매칭이 아니라 문자 단위라서, OCR 이 단어를 쪼개거나 붙이거나 몇 글자 틀려도 점수가 급락하지 않습니다. 한국어·영어 문구를 각각 채점해 높은 쪽을 택하므로 표시 언어를 몰라도 됩니다.

## 설치

Python 3.10 이상, Linux 기준입니다.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

`requirements.txt` 는 CPU 전용 torch 휠을 받습니다(GPU 불필요).

Tesseract 엔진은 별도로 설치합니다.

```bash
sudo apt install tesseract-ocr tesseract-ocr-kor tesseract-ocr-eng
```

### 리포에 없는 것

**YOLO 가중치 3개는 이 리포에 포함되지 않습니다.** 가중치 없이는 세그멘테이션이 동작하지 않습니다. 파일명·클래스명 규약은 [`windows_to_json/models/README.md`](windows_to_json/models/README.md) 에 정리해 두었고, 그 디렉터리에 파일을 놓으면 자동으로 인식합니다.

`windows_to_json/tesseract_runtime/` 도 비어 있습니다. 이 경로에 Tesseract AppImage(`bin/tesseract.AppImage`)와 언어 데이터(`tessdata/kor.traineddata`, `eng.traineddata`)를 넣어두면 시스템 설치 대신 그 번들을 씁니다(`ocr.py` 가 존재 여부로 판단). 폐쇄망에 옮길 때 쓰는 경로입니다. AppImage 는 FUSE 없이 돌도록 `APPIMAGE_EXTRACT_AND_RUN=1` 이 자동 설정됩니다.

## 사용

### CLI

```bash
# 창 단위 전체 구조
python3 -m windows_to_json.cli screen.png > screen.json

# 부분만
python3 -m windows_to_json.cli screen.png --mode windows   # 창 좌표만
python3 -m windows_to_json.cli screen.png --mode buttons   # 버튼 좌표만
python3 -m windows_to_json.cli screen.png --mode texts     # 텍스트 + 좌표

# stdin 입력 / 진행 로그
cat screen.png | python3 -m windows_to_json.cli - -v
```

### 라이브러리

```python
import json
from windows_to_json import extract_desktop, WindowType

with open("screen.png", "rb") as f:
    windows = extract_desktop(f.read())

print(json.dumps(windows, ensure_ascii=False, indent=2))

run_windows = [w for w in windows if w["window_type"] == WindowType.RUN_WINDOW]
```

## 출력 형식

`extract_desktop()` 은 창 하나를 원소로 하는 목록을 돌려줍니다.

```json
[
  {
    "index": 1,
    "lt_x": 120, "lt_y": 478, "rb_x": 540, "rb_y": 691,
    "window_type": "run_window",
    "texts": [
      { "text": "Open:\n", "lt_x": 11, "lt_y": 120, "rb_x": 58, "rb_y": 141 }
    ],
    "buttons": [
      { "index": 1, "lt_x": 89, "lt_y": 167, "rb_x": 186, "rb_y": 197 },
      { "index": 2, "lt_x": 199, "lt_y": 167, "rb_x": 296, "rb_y": 197, "texts": ["Cancel\n"] }
    ]
  }
]
```

- 좌표는 좌상단 `lt_x`/`lt_y`, 우하단 `rb_x`/`rb_y` 입니다.
- **창의 좌표는 화면 절대 좌표**, **창 안의 `texts`/`buttons` 좌표는 그 창 기준 상대 좌표**입니다. 클릭 좌표를 만들려면 창의 `lt_x`/`lt_y` 를 더하십시오.
- `window_type` 은 `run_window` / `cmd_window` / `unknown_window` 중 하나입니다.
- 버튼의 `texts` 는 그 버튼 영역과 겹친 OCR 텍스트입니다. 라벨을 못 읽은 버튼(아이콘 버튼, 빈 입력창)에는 `texts` 키가 아예 없습니다.
- 버튼 라벨로 쓰인 텍스트도 창의 `texts` 목록에 그대로 남습니다. 창 유형 판정이 버튼 라벨까지 포함한 전체 문자 커버리지를 쓰기 때문에 의도한 동작입니다.
- OCR 결과 문자열에는 Tesseract 가 붙이는 줄바꿈(`\n`)이 남아 있습니다. 비교할 때는 `strip()` 하십시오.

## 예제

`examples/run_dialog.png` 는 합성한 실행(Run) 대화상자 이미지이고, `examples/run_dialog.json` 은 그 출력입니다. 실제 자산 화면은 리포에 포함하지 않습니다. 출력 형식을 눈으로 확인하는 용도이며, 가중치를 배치한 뒤에는 회귀 테스트로도 쓸 수 있습니다.

```bash
python3 -m windows_to_json.cli examples/run_dialog.png | diff - examples/run_dialog.json
```

이미지는 `python3 examples/make_sample_image.py` 로 다시 만들 수 있습니다.

## 모듈 구성

| 파일 | 역할 |
| --- | --- |
| `windows_to_json/extractor.py` | 파이프라인. 창→텍스트/버튼→겹침 결합→유형 판정을 조립하는 공개 API |
| `windows_to_json/yolo.py` | YOLO 모델 3종 로딩(프로세스당 1회 캐시)과 세그멘테이션, 박스→dict 변환·정렬 |
| `windows_to_json/ocr.py` | Tesseract 호출과 ROI 전처리(테두리 제거, 흰 여백, 업스케일, Otsu 이진화) |
| `windows_to_json/window_classifier.py` | 기대 문구 대비 문자 커버리지로 창 유형 판정 |
| `windows_to_json/types.py` | `YoloModelVariant`, `WindowType` |
| `windows_to_json/cli.py` | CLI 진입점 |

## 튜닝 지점

- **검출이 안 될 때**: `extractor.py` 의 각 `segmentate_*` 호출 `conf` 를 낮춥니다. 창은 0.4, 버튼은 0.3, 텍스트는 0.5 가 기본값입니다. 버튼은 서로 겹치지 않으므로 `iou` 를 0.2 로 낮게 잡아 겹칠 때 하나만 남깁니다.
- **OCR 이 틀릴 때**: `ocr.extract_text()` 의 `psm` 을 ROI 모양에 맞춥니다 — 한 줄 7, 단어 8, 문단 6, 흩어진 텍스트 11. 작은 글자는 `scale` 을 올리고, 이미 선명한 ROI 라면 `preprocess=False` 가 더 나을 수 있습니다. 각 인자의 의미는 함수 docstring 에 정리해 두었습니다.
- **창 유형을 추가할 때**: `window_classifier.py` 에 기대 문구(ko/en) 상수를 추가하고 `is_*_window()` 를 하나 더 만든 뒤 `classify_window()` 의 분기에 넣습니다. 판정 문턱은 0.30 입니다.

## 알려진 한계

- 창 안의 창(모달 위의 모달)은 하나의 창으로 잡힐 수 있습니다. 창 세그멘테이션은 겹친 창의 z-order 를 구분하지 않습니다.
- 모델은 Windows 계열 UI 화면으로 학습했습니다. 다른 OS·비표준 테마에서는 검출률이 떨어집니다.
- 창 하나당 텍스트 박스 수만큼 Tesseract 프로세스를 띄웁니다. CPU 환경에서 전체 화면 1장 처리에 수 초가 걸립니다.
- OCR 텍스트를 그대로 클릭 대상 판단에 쓰면 오인식에 취약합니다. 정확한 문자열 일치보다 문자 커버리지 같은 관용적 비교를 쓰십시오.
