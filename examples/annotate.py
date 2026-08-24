"""검출 결과를 원본 이미지 위에 그려서 확인용 PNG 로 저장한다.

    python3 examples/annotate.py screen.png -o screen_annotated.png
"""
import argparse
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, ".")
from windows_to_json import extract_desktop  # noqa: E402

WINDOW_COLOR = (0, 122, 255)
TEXT_COLOR = (0, 176, 80)
BUTTON_COLOR = (255, 140, 0)


def _font(size: int):
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _label(draw: ImageDraw.ImageDraw, xy, text: str, color, font):
    x, y = xy
    left, top, right, bottom = draw.textbbox((x, y), text, font=font)
    draw.rectangle([left - 3, top - 2, right + 3, bottom + 2], fill=color)
    draw.text((x, y), text, fill=(255, 255, 255), font=font)


def annotate(image_path: str, output_path: str) -> None:
    with open(image_path, "rb") as f:
        image_bytes = f.read()

    windows = extract_desktop(image_bytes)

    img = Image.open(image_path).convert("RGB")
    draw = ImageDraw.Draw(img)
    window_font = _font(14)
    small_font = _font(11)

    for window in windows:
        wx, wy = window["lt_x"], window["lt_y"]
        draw.rectangle([wx, wy, window["rb_x"], window["rb_y"]], outline=WINDOW_COLOR, width=3)
        _label(draw, (wx + 4, wy - 18),
               f"window #{window['index']} · {window['window_type']}", WINDOW_COLOR, window_font)

        # 창 안의 좌표는 창 기준 상대 좌표라서 창의 좌상단을 더해 화면 좌표로 바꾼다.
        for text in window.get("texts", []):
            draw.rectangle(
                [wx + text["lt_x"], wy + text["lt_y"], wx + text["rb_x"], wy + text["rb_y"]],
                outline=TEXT_COLOR, width=1,
            )

        for button in window.get("buttons", []):
            draw.rectangle(
                [wx + button["lt_x"], wy + button["lt_y"], wx + button["rb_x"], wy + button["rb_y"]],
                outline=BUTTON_COLOR, width=2,
            )
            label = (button.get("texts") or [""])[0].strip() or "?"
            _label(draw, (wx + button["lt_x"] + 2, wy + button["lt_y"] - 14),
                   f"btn {label}", BUTTON_COLOR, small_font)

    # 범례
    legend = [("window", WINDOW_COLOR), ("text", TEXT_COLOR), ("button", BUTTON_COLOR)]
    for i, (name, color) in enumerate(legend):
        _label(draw, (12, 12 + i * 22), name, color, window_font)

    img.save(output_path)
    print(f"saved {output_path} (windows={len(windows)})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="검출 결과를 이미지 위에 그린다.")
    parser.add_argument("image")
    parser.add_argument("-o", "--output", required=True)
    args = parser.parse_args()
    annotate(args.image, args.output)
