from PIL import Image, ImageDraw, ImageFont
W, H = 1280, 800
img = Image.new("RGB", (W, H), (12, 60, 110))          # 데스크탑 배경
d = ImageDraw.Draw(img)
# 작업줄
d.rectangle([0, H-40, W, H], fill=(30, 30, 30))
# 실행 대화상자
x0, y0, x1, y1 = 120, 480, 540, 690
d.rectangle([x0, y0, x1, y1], fill=(240, 240, 240), outline=(120, 120, 120))
d.rectangle([x0, y0, x1, y0+28], fill=(200, 215, 235))
try:
    f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
    fs = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
except OSError:
    f = fs = ImageFont.load_default()
d.text((x0+10, y0+6), "Run", fill=(0, 0, 0), font=f)
d.text((x0+16, y0+48), "Type the name of a program, folder, document,", fill=(0,0,0), font=fs)
d.text((x0+16, y0+68), "or Internet resource, and Windows will open it", fill=(0,0,0), font=fs)
d.text((x0+16, y0+88), "for you.", fill=(0,0,0), font=fs)
d.text((x0+16, y0+120), "Open:", fill=(0,0,0), font=fs)
d.rectangle([x0+70, y0+116, x1-20, y0+140], fill=(255,255,255), outline=(90,90,90))
d.text((x0+76, y0+120), "cmd", fill=(0,0,0), font=fs)
for i, label in enumerate(["OK", "Cancel", "Browse..."]):
    bx = x0 + 90 + i*110
    by = y1 - 44
    d.rectangle([bx, by, bx+95, by+28], fill=(225,225,225), outline=(80,80,80))
    d.text((bx+22, by+6), label, fill=(0,0,0), font=fs)
img.save("run_dialog.png")
print("saved", img.size)
