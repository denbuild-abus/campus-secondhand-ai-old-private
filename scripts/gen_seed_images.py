"""生成种子商品占位图（不依赖外网图床）：backend/uploads/products/p01.png ~ p24.png

运行：python scripts/gen_seed_images.py
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "backend" / "uploads" / "products"

# (编号, 主色, 辅色, 分类首字)
ITEMS = [
    (1, (48, 84, 190), (173, 196, 255), "Digital"),
    (2, (30, 144, 200), (186, 230, 253), "Digital"),
    (3, (52, 52, 58), (200, 200, 210), "Digital"),
    (4, (240, 180, 40), (253, 230, 138), "Digital"),
    (5, (60, 70, 80), (190, 200, 210), "Digital"),
    (6, (38, 132, 92), (187, 247, 208), "Digital"),
    (7, (230, 120, 60), (254, 215, 170), "Digital"),
    (8, (200, 50, 50), (254, 202, 202), "Book"),
    (9, (90, 110, 200), (199, 210, 254), "Book"),
    (10, (170, 120, 60), (253, 230, 180), "Book"),
    (11, (120, 80, 160), (233, 213, 255), "Book"),
    (12, (40, 110, 170), (191, 219, 254), "Cloth"),
    (13, (90, 90, 110), (209, 213, 219), "Cloth"),
    (14, (180, 70, 110), (251, 207, 232), "Cloth"),
    (15, (60, 140, 120), (204, 251, 241), "Cloth"),
    (16, (240, 200, 90), (254, 243, 199), "Home"),
    (17, (110, 160, 90), (220, 252, 231), "Home"),
    (18, (150, 110, 80), (245, 222, 179), "Home"),
    (19, (30, 150, 90), (187, 247, 208), "Sport"),
    (20, (70, 130, 180), (186, 230, 253), "Sport"),
    (21, (230, 110, 140), (252, 165, 165), "Beauty"),
    (22, (190, 90, 160), (245, 208, 254), "Beauty"),
    (23, (150, 100, 50), (250, 220, 170), "Music"),
    (24, (100, 100, 100), (220, 220, 220), "Other"),
]


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def make(idx: int, c1, c2, label: str) -> None:
    w, h = 640, 480
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        d.line([(0, y), (w, y)], fill=lerp((246, 247, 250), c2, y / h))
    # 中心卡片
    d.rounded_rectangle([70, 70, w - 70, h - 70], radius=28, fill=(255, 255, 255), outline=c1, width=4)
    # 装饰图形
    d.ellipse([110, 110, 250, 250], fill=c1)
    d.ellipse([150, 150, 210, 210], fill=(255, 255, 255))
    d.rounded_rectangle([290, 120, w - 110, 250], radius=18, fill=c2)
    d.rectangle([120, 300, w - 120, 316], fill=c1)
    d.rectangle([120, 336, w - 180, 348], fill=lerp(c1, (255, 255, 255), 0.45))
    d.rectangle([120, 364, w - 150, 376], fill=lerp(c1, (255, 255, 255), 0.65))
    # 编号 + 英文标签（默认字体仅支持 ASCII）
    d.text((300, 160), f"NO.{idx:02d}", fill=(60, 60, 70))
    d.text((300, 190), label, fill=(90, 90, 100))
    img.save(OUT / f"p{idx:02d}.png", format="PNG")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for idx, c1, c2, label in ITEMS:
        make(idx, c1, c2, label)
    print(f"generated {len(ITEMS)} images -> {OUT}")


if __name__ == "__main__":
    main()