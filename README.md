# windows-to-json

윈도우 화면 이미지를 **창 / 텍스트 / 버튼 구조의 JSON** 으로 바꾸는 라이브러리다.

---

# 개요

## 1. 어떤 문제를 해결하려 했나요?

프로그램이 화면을 자동으로 다루려면 지금 뭐가 떠 있는지 알아야 한다. 보통은 운영체제에 물어본다. 윈도우에는 열린 창 목록을 알려주는 기능이 있으니까.

그걸 못 쓰는 경우가 있다. 대상 컴퓨터에 아무것도 설치할 수 없거나, 화면 영상만 받아올 수 있는 상황이다.

그래서 반대로 해봤다. 사람이 모니터를 보고 파악하듯, **사진 한 장만 보고** 알아내는 것이다. 어디까지 되는지 직접 만들어본 결과물이다.

## 2. 어떻게 되었나요

화면 사진을 넣으면 창이 몇 개 떠 있고, 그 안에 어떤 글자가 있고, 버튼이 어디 있는지가 좌표와 함께 JSON 으로 나온다.

```json
{
  "index": 2,
  "lt_x": 150, "lt_y": 470, "rb_x": 570, "rb_y": 683,
  "window_type": "run_window",
  "texts": [
    { "text": "Open:\n", "lt_x": 12, "lt_y": 118, "rb_x": 62, "rb_y": 141 }
  ],
  "buttons": [
    { "index": 2, "lt_x": 203, "lt_y": 165, "rb_x": 301, "rb_y": 198, "texts": ["Cancel\n"] }
  ]
}
```

Windows API 나 접근성 트리에 접근하지 않는다. 화면을 얻을 수만 있으면 출처를 가리지 않는다 — 스크린샷 파일, 가상 디스플레이 캡처, 화면 전송 스트림의 한 프레임 모두 같은 입력이다.

![검출 결과](examples/desktop_sample_annotated.png)

## 3. 향후 과제

**YOLO 가중치 3개는 이 저장소에 없다.** 없으면 검출이 동작하지 않는다. 파일명·클래스명 규약은 [`windows_to_json/models/README.md`](windows_to_json/models/README.md) 에 정리해뒀다.

판별할 수 있는 창 유형도 아직 셋뿐이다(`run_window`, `cmd_window`, `unknown_window`).

---

# 상세

## 1. 기존 문제 설정

화면에서 특정 창을 찾는 가장 단순한 방법은 템플릿 매칭이다. 미리 찍어둔 그림과 픽셀을 비교하는 방식이다.

이게 잘 깨진다. 대상 환경마다 Windows 버전, 표시 언어(한/영), 테마, 해상도, DPI 배율이 다르다. 하나만 달라도 픽셀 비교가 어긋난다.

OCR 도 완벽하지 않다. 실제로 이 저장소의 예제 이미지에서 읽어낸 결과가 이렇다.

```
"lype the name of a program, folder, docume\n"     <- Type -> lype, 뒷부분 잘림
"or Intemet resource, and Windows will open\n"     <- Internet -> Intemet
"oft Windows [Version 10.0.19045.3803]\n"          <- Micros 유실
```

글자가 틀리고 빠지는 걸 전제로 설계해야 한다.

## 2. 해결방안 제시

일을 둘로 나눴다.

**어디에 무엇이 있는가** 는 화면 UI 로 학습한 YOLO 세그멘테이션 모델 3종(창 / 텍스트 박스 / 버튼)이 맡는다. 테마나 해상도가 달라도 "창처럼 생긴 것" 을 찾아낸다.

**그게 무슨 창인가** 는 창 안에서 읽어낸 글자를 기대 문구와 비교해 판정한다. 이때 단어 단위로 맞춰보지 않고 **문자 멀티셋 커버리지**로 잰다. 어떤 글자가 몇 개씩 있는지를 세서 겹치는 비율을 보는 방식이다.

그래서 OCR 이 단어를 쪼개거나 붙이거나 몇 글자 틀려도 점수가 급락하지 않는다. 한국어·영어 문구를 각각 채점해 높은 쪽을 택하므로 표시 언어를 몰라도 된다.

위 예제에서 글자가 저렇게 깨졌는데도 두 창의 유형 판정은 성공한다.

## 3. 구현 상세

### 파이프라인

```
화면 캡처 bytes
   └─ 창 세그멘테이션 (YOLO)            → 창 영역 목록
        └─ 창 crop
             ├─ 텍스트 박스 세그멘테이션 (YOLO) → 박스별 Tesseract OCR → 텍스트 + 좌표
             ├─ 버튼 세그멘테이션 (YOLO)        → 버튼 영역
             ├─ 겹침 판정                       → 버튼에 라벨 텍스트 결합
             └─ 문자 커버리지 판정              → 창 유형
```

### 모듈 구성

| 파일 | 역할 |
| --- | --- |
| `windows_to_json/extractor.py` | 파이프라인. 창→텍스트/버튼→겹침 결합→유형 판정을 조립하는 공개 API |
| `windows_to_json/yolo.py` | YOLO 모델 3종 로딩(프로세스당 1회 캐시)과 세그멘테이션, 박스→dict 변환·정렬 |
| `windows_to_json/ocr.py` | Tesseract 호출과 ROI 전처리(테두리 제거, 흰 여백, 업스케일, Otsu 이진화) |
| `windows_to_json/window_classifier.py` | 기대 문구 대비 문자 커버리지로 창 유형 판정 |
| `windows_to_json/types.py` | `YoloModelVariant`, `WindowType` |
| `windows_to_json/cli.py` | CLI 진입점 |
| `examples/annotate.py` | 검출 결과를 원본 이미지 위에 박스로 그려주는 확인용 스크립트 |
| `examples/make_sample_image.py` | 데모용 합성 데스크탑 이미지 생성 |

### 설치

Python 3.10 이상, Linux 기준이다.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

`requirements.txt` 는 CPU 전용 torch 휠을 받는다(GPU 불필요). Tesseract 엔진은 따로 설치한다.

```bash
sudo apt install tesseract-ocr tesseract-ocr-kor tesseract-ocr-eng
```

`windows_to_json/tesseract_runtime/` 에 Tesseract AppImage(`bin/tesseract.AppImage`)와 언어 데이터(`tessdata/kor.traineddata`, `eng.traineddata`)를 넣어두면 시스템 설치 대신 그 번들을 쓴다(`ocr.py` 가 존재 여부로 판단). 폐쇄망에 옮길 때 쓰는 경로다. AppImage 는 FUSE 없이 돌도록 `APPIMAGE_EXTRACT_AND_RUN=1` 이 자동 설정된다.

### 사용 — CLI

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

### 사용 — 라이브러리

```python
import json
from windows_to_json import extract_desktop, WindowType

with open("screen.png", "rb") as f:
    windows = extract_desktop(f.read())

print(json.dumps(windows, ensure_ascii=False, indent=2))

run_windows = [w for w in windows if w["window_type"] == WindowType.RUN_WINDOW]
```

### 출력 형식

`extract_desktop()` 은 창 하나를 원소로 하는 목록을 돌려준다.

- 좌표는 좌상단 `lt_x`/`lt_y`, 우하단 `rb_x`/`rb_y` 다.
- **창의 좌표는 화면 절대 좌표**, **창 안의 `texts`/`buttons` 좌표는 그 창 기준 상대 좌표**다. 클릭 좌표를 만들려면 창의 `lt_x`/`lt_y` 를 더한다.
- `window_type` 은 `run_window` / `cmd_window` / `unknown_window` 중 하나다.
- 버튼의 `texts` 는 그 버튼 영역과 겹친 OCR 텍스트다. 라벨을 못 읽은 버튼(아이콘 버튼, 빈 입력창)에는 `texts` 키가 아예 없다.
- 버튼 라벨로 쓰인 텍스트도 창의 `texts` 목록에 그대로 남는다. 창 유형 판정이 버튼 라벨까지 포함한 전체 문자 커버리지를 쓰기 때문에 의도한 동작이다.
- OCR 결과 문자열에는 Tesseract 가 붙이는 줄바꿈(`\n`)이 남아 있다. 비교할 때는 `strip()` 한다.

### 예제

`examples/desktop_sample.png` 은 합성한 윈도우 데스크탑 화면이다(바탕화면 아이콘, 작업표시줄, 명령 프롬프트, 실행창). 실제 사용 환경의 화면은 저장소에 넣지 않았다.

```bash
python3 examples/annotate.py examples/desktop_sample.png -o annotated.png
```

파랑이 창, 초록이 텍스트 박스, 주황이 버튼이다. 창 2개를 잡아 각각 `cmd_window` / `run_window` 로 판별했고, 버튼에는 겹친 OCR 텍스트가 라벨로 붙었다.

`OK` 버튼은 영역은 잡혔지만 라벨 텍스트 박스가 검출되지 않아 `texts` 키가 없다(`btn ?` 로 표시). 버튼 식별을 라벨 텍스트에만 의존하면 안 되는 이유다.

```bash
python3 -m windows_to_json.cli examples/desktop_sample.png | diff - examples/desktop_sample.json
```

이미지는 `python3 examples/make_sample_image.py -o examples/desktop_sample.png` 로 다시 만들 수 있다.

### 튜닝 지점

- **검출이 안 될 때** — `extractor.py` 의 각 `segmentate_*` 호출 `conf` 를 낮춘다. 창은 0.4, 버튼은 0.3, 텍스트는 0.5 가 기본값이다. 버튼은 서로 겹치지 않으므로 `iou` 를 0.2 로 낮게 잡아 겹칠 때 하나만 남긴다.
- **OCR 이 틀릴 때** — `ocr.extract_text()` 의 `psm` 을 ROI 모양에 맞춘다(한 줄 7, 단어 8, 문단 6, 흩어진 텍스트 11). 작은 글자는 `scale` 을 올리고, 이미 선명한 ROI 라면 `preprocess=False` 가 더 나을 수 있다. 각 인자의 의미는 함수 docstring 에 있다.
- **창 유형을 추가할 때** — `window_classifier.py` 에 기대 문구(ko/en) 상수를 추가하고 `is_*_window()` 를 하나 더 만든 뒤 `classify_window()` 의 분기에 넣는다. 판정 문턱은 0.30 이다.

## 4. 한계점

- YOLO 가중치가 저장소에 없다. 따로 준비해야 한다.
- 창 안의 창(모달 위의 모달)은 하나로 잡힐 수 있다. 창 세그멘테이션은 겹친 창의 z-order 를 구분하지 않는다.
- 모델은 Windows 계열 UI 화면으로 학습했다. 다른 OS·비표준 테마에서는 검출률이 떨어진다.
- 창 하나당 텍스트 박스 수만큼 Tesseract 프로세스를 띄운다. CPU 환경에서 전체 화면 1장 처리에 수 초가 걸린다.
- OCR 텍스트를 그대로 클릭 대상 판단에 쓰면 오인식에 취약하다. 정확한 문자열 일치보다 문자 커버리지 같은 관용적 비교를 쓰는 편이 낫다.
