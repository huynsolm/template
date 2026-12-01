"""Draw the fictional hand-cream photos with Pillow (no external images). Run once; output is committed."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).parent / 'files'
W, H = 860, 640
BG = (243, 234, 228)
TUBE = (214, 140, 128)
CAP = (250, 247, 242)
LABEL = (252, 246, 240)
INK = (120, 70, 62)


def shadow(img, box):
    layer = Image.new('RGBA', img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse(box, fill=(90, 60, 50, 70))
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(14)))


def tube(draw, x, y, scale=1.0, angle_note=None):
    w, h = int(150 * scale), int(360 * scale)
    draw.rounded_rectangle((x, y, x + w, y + h), radius=int(28 * scale), fill=TUBE)
    draw.polygon([(x, y + int(10 * scale)), (x + w, y + int(10 * scale)), (x + w - int(8 * scale), y - int(18 * scale)), (x + int(8 * scale), y - int(18 * scale))], fill=(200, 125, 114))
    draw.rounded_rectangle((x + int(35 * scale), y + h - 4, x + w - int(35 * scale), y + h + int(60 * scale)), radius=int(10 * scale), fill=CAP)
    draw.rounded_rectangle((x + int(22 * scale), y + int(110 * scale), x + w - int(22 * scale), y + int(230 * scale)), radius=int(10 * scale), fill=LABEL)
    draw.ellipse((x + w // 2 - int(16 * scale), y + int(140 * scale), x + w // 2 + int(16 * scale), y + int(172 * scale)), fill=INK)
    for i in range(3):
        top = y + int((185 + i * 12) * scale)
        draw.line((x + int(40 * scale), top, x + w - int(40 * scale), top), fill=(205, 175, 165), width=max(2, int(3 * scale)))


def hero():
    img = Image.new('RGBA', (W, H), BG + (255,))
    shadow(img, (300, 520, 560, 580))
    tube(ImageDraw.Draw(img), 355, 120, 1.0)
    return img


def texture():
    img = Image.new('RGBA', (W, H), (236, 224, 216, 255))
    draw = ImageDraw.Draw(img)
    for i, (x, y, r) in enumerate([(300, 300, 150), (520, 360, 110), (430, 230, 70)]):
        draw.ellipse((x - r, y - r * 0.7, x + r, y + r * 0.7), fill=(252, 248, 244))
        draw.arc((x - r + 20, y - r * 0.5, x + r - 20, y + r * 0.5), 200, 330, fill=(232, 220, 212), width=6)
    return img


def lifestyle():
    img = Image.new('RGBA', (W, H), (226, 214, 200, 255))
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 430, W, H), fill=(196, 172, 150))
    draw.rounded_rectangle((90, 120, 330, 400), radius=20, fill=(245, 240, 232))
    draw.ellipse((620, 300, 760, 440), fill=(140, 160, 128))
    shadow(img, (380, 400, 560, 450))
    tube(ImageDraw.Draw(img), 410, 140, 0.75)
    return img


def detail():
    img = Image.new('RGBA', (W, H), (247, 240, 236, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((250, 80, 610, 560), radius=60, fill=TUBE)
    draw.rounded_rectangle((300, 200, 560, 440), radius=24, fill=LABEL)
    draw.ellipse((395, 250, 465, 320), fill=INK)
    for i in range(4):
        draw.line((330, 350 + i * 20, 530, 350 + i * 20), fill=(205, 175, 165), width=5)
    return img


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    for name, make in [('cream-hero.png', hero), ('cream-texture.png', texture),
                       ('cream-lifestyle.png', lifestyle), ('cream-detail.png', detail)]:
        make().convert('RGB').save(OUT / name, optimize=True)
        print(OUT / name)
