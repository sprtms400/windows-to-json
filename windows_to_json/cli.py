import argparse
import json
import logging
import sys

from windows_to_json import extractor


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="windows-to-json",
        description="Windows 화면 캡처 이미지를 창·텍스트·버튼 구조의 JSON 으로 변환한다.",
    )
    parser.add_argument("image", help="입력 이미지 경로 (PNG/JPEG). '-' 이면 stdin 에서 읽는다.")
    parser.add_argument(
        "--mode",
        choices=["desktop", "windows", "buttons", "texts"],
        default="desktop",
        help="desktop: 창 단위 전체 구조(기본), windows/buttons: 영역 좌표만, texts: 텍스트+좌표",
    )
    parser.add_argument("-o", "--output", help="결과를 쓸 파일 경로 (기본: stdout)")
    parser.add_argument("-v", "--verbose", action="store_true", help="진행 로그를 stderr 로 출력")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.WARNING,
        stream=sys.stderr,
        format="%(levelname)s %(name)s %(message)s",
    )

    if args.image == "-":
        image_bytes = sys.stdin.buffer.read()
    else:
        with open(args.image, "rb") as f:
            image_bytes = f.read()

    if args.mode == "desktop":
        result = extractor.extract_desktop(image_bytes)
    elif args.mode == "windows":
        result = extractor.extract_windows(image_bytes)
    elif args.mode == "buttons":
        result = extractor.extract_buttons(image_bytes)
    else:
        result = extractor.extract_texts_with_coords(image_bytes)

    payload = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(payload + "\n")
    else:
        print(payload)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
