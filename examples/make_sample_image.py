"""데모용 합성 윈도우 데스크탑 이미지를 만든다.

실제 사용 환경의 화면을 리포에 넣지 않으려고 쓰는 대역이다.
바탕화면 아이콘 / 작업표시줄 / 명령 프롬프트 / 실행창을 그려서
창 검출과 창 유형 판별(run_window, cmd_window)을 함께 보여준다.

    python3 examples/make_sample_image.py -o examples/desktop_sample.png
"""
import argparse

from PIL import Image, ImageDraw, ImageFont

W, H = 1366, 768
TASKBAR_H = 44

SANS_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
]
MONO_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
]


def _font(candidates, size):
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _desktop_background(draw):
    # 위에서 아래로 어두워지는 단색 그라데이션
    for y in range(H):
        t = y / H
        draw.line([(0, y), (W, y)], fill=(int(18 + 22 * t), int(62 + 30 * t), int(110 + 30 * t)))


def _desktop_icons(draw, font):
    labels = ["Recycle Bin", "This PC", "Network"]
    for i, label in enumerate(labels):
        x, y = 34, 30 + i * 92
        draw.rectangle([x, y, x + 40, y + 34], fill=(215, 222, 232), outline=(150, 160, 175))
        draw.rectangle([x + 6, y + 6, x + 34, y + 12], fill=(160, 172, 190))
        draw.text((x - 12, y + 42), label, fill=(255, 255, 255), font=font)


def _taskbar(draw, font):
    top = H - TASKBAR_H
    draw.rectangle([0, top, W, H], fill=(28, 28, 32))
    # 시작 버튼
    for row in range(2):
        for col in range(2):
            draw.rectangle(
                [16 + col * 13, top + 13 + row * 13, 16 + col * 13 + 10, top + 13 + row * 13 + 10],
                fill=(230, 230, 235),
            )
    # 고정된 아이콘 4개
    for i in range(4):
        x = 70 + i * 46
        draw.rectangle([x, top + 11, x + 30, top + 33], fill=(58, 62, 70), outline=(84, 90, 100))
    draw.text((W - 92, top + 14), "3:24 PM", fill=(235, 235, 240), font=font)


def _cmd_window(draw, title_font, mono_font):
    x0, y0, x1, y1 = 620, 96, 1300, 446
    draw.rectangle([x0, y0, x1, y1], fill=(12, 12, 12), outline=(70, 70, 70))
    draw.rectangle([x0, y0, x1, y0 + 30], fill=(58, 58, 62))
    draw.text((x0 + 12, y0 + 7), "Command Prompt", fill=(240, 240, 240), font=title_font)
    # 창 조작 버튼
    for i, mark in enumerate(["\u2014", "\u25a1", "\u2715"]):
        draw.text((x1 - 96 + i * 32, y0 + 7), mark, fill=(230, 230, 230), font=title_font)

    lines = [
        "Microsoft Windows [Version 10.0.19045.3803]",
        "(c) Microsoft Corporation. All rights reserved.",
        "",
        "C:\\Users\\Administrator>",
    ]
    for i, line in enumerate(lines):
        draw.text((x0 + 14, y0 + 46 + i * 26), line, fill=(235, 235, 235), font=mono_font)


def _run_dialog(draw, title_font, font):
    x0, y0, x1, y1 = 150, 470, 570, 682
    draw.rectangle([x0, y0, x1, y1], fill=(240, 240, 240), outline=(120, 120, 120))
    draw.rectangle([x0, y0, x1, y0 + 30], fill=(203, 219, 238))
    draw.text((x0 + 12, y0 + 7), "Run", fill=(20, 20, 20), font=title_font)
    draw.text((x1 - 26, y0 + 7), "\u2715", fill=(40, 40, 40), font=title_font)

    # 안내 아이콘
    draw.ellipse([x0 + 14, y0 + 48, x0 + 46, y0 + 80], fill=(86, 140, 210))

    body = [
        "Type the name of a program, folder, document,",
        "or Internet resource, and Windows will open it",
        "for you.",
    ]
    for i, line in enumerate(body):
        draw.text((x0 + 56, y0 + 48 + i * 21), line, fill=(20, 20, 20), font=font)

    draw.text((x0 + 16, y0 + 122), "Open:", fill=(20, 20, 20), font=font)
    draw.rectangle([x0 + 70, y0 + 118, x1 - 20, y0 + 144], fill=(255, 255, 255), outline=(120, 120, 120))
    draw.text((x0 + 78, y0 + 122), "cmd", fill=(20, 20, 20), font=font)

    for i, label in enumerate(["OK", "Cancel", "Browse..."]):
        bx, by = x0 + 96 + i * 108, y1 - 46
        draw.rectangle([bx, by, bx + 96, by + 30], fill=(228, 228, 228), outline=(110, 110, 110))
        left, top, right, bottom = draw.textbbox((0, 0), label, font=font)
        draw.text((bx + (96 - (right - left)) // 2, by + 6), label, fill=(20, 20, 20), font=font)


def build(output_path: str) -> None:
    img = Image.new("RGB", (W, H))
    draw = ImageDraw.Draw(img)

    icon_font = _font(SANS_CANDIDATES, 12)
    body_font = _font(SANS_CANDIDATES, 14)
    title_font = _font(SANS_CANDIDATES, 14)
    mono_font = _font(MONO_CANDIDATES, 15)

    _desktop_background(draw)
    _desktop_icons(draw, icon_font)
    _cmd_window(draw, title_font, mono_font)
    _run_dialog(draw, title_font, body_font)
    _taskbar(draw, body_font)

    img.save(output_path)
    print(f"saved {output_path} ({W}x{H})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="데모용 합성 윈도우 데스크탑 이미지 생성")
    parser.add_argument("-o", "--output", default="examples/desktop_sample.png")
    args = parser.parse_args()
    build(args.output)
