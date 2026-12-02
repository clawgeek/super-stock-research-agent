#!/usr/bin/env python3
"""合成 README 横版 Banner：背景图 + 清晰中文标题叠加。"""
from PIL import Image, ImageDraw, ImageFont
import os

BASE = os.path.dirname(os.path.abspath(__file__))
BG = os.path.join(BASE, "banner", "bg.png")
OUT = os.path.join(BASE, "banner", "banner.png")

W, H = 1600, 480

def _find_font(candidates):
    for p in candidates:
        if os.path.exists(p):
            return p
    return candidates[-1]

BOLD = _find_font([
    "/opt/vm/preinstall/npm-global/lib/node_modules/@larksuite/whiteboard-cli/dist/fonts/NotoSansSC-Bold.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "NotoSansCJK-Bold.ttc",
])
REG = _find_font([
    "/opt/vm/preinstall/npm-global/lib/node_modules/@larksuite/whiteboard-cli/dist/fonts/NotoSansSC-Regular.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "NotoSansCJK-Regular.ttc",
])

AMBER = (245, 166, 35)
WHITE = (245, 247, 250)
SUB = (214, 220, 230)
MUTED = (174, 189, 210)
LINE = (58, 67, 88)

# 背景裁剪铺满
bg = Image.open(BG).convert("RGB")
bw, bh = bg.size
scale = max(W / bw, H / bh)
bg = bg.resize((int(bw * scale), int(bh * scale)))
x0 = (bg.width - W) // 2
y0 = (bg.height - H) // 2
bg = bg.crop((x0, y0, x0 + W, y0 + H))

# 左侧暗色渐变罩，保证标题可读
scrim = Image.new("L", (W, H), 0)
sd = ImageDraw.Draw(scrim)
for x in range(860):
    a = int(190 * (1 - x / 860) ** 1.3)
    sd.line([(x, 0), (x, H)], fill=a)
bg = Image.composite(Image.new("RGB", (W, H), (10, 12, 17)), bg, scrim)

d = ImageDraw.Draw(bg)
f_title = ImageFont.truetype(BOLD, 66)
f_sub = ImageFont.truetype(REG, 30)
f_chip = ImageFont.truetype(REG, 20)

# 橙色竖条
d.rounded_rectangle([90, 158, 100, 236], radius=5, fill=AMBER)

# 标题分色：Vibe- 白，Research 橙
title_a, title_b = "Vibe-", "Research"
ta_w = d.textlength(title_a, font=f_title)
d.text((126, 150), title_a, font=f_title, fill=WHITE)
d.text((126 + ta_w, 150), title_b, font=f_title, fill=AMBER)

# 副标题
d.text((128, 250), "个人 AI 投研工作台 · A股 / 美股 / 港股", font=f_sub, fill=SUB)

# 标签胶囊
chips = ["本地运行", "接入你自己的 AI", "开源 MIT"]
cx = 128
cy = 330
for chip in chips:
    cw = d.textlength(chip, font=f_chip)
    pad_x, pad_y = 18, 10
    d.rounded_rectangle(
        [cx, cy, cx + cw + pad_x * 2, cy + 28], radius=14,
        outline=LINE, width=1, fill=(22, 26, 34)
    )
    d.text((cx + pad_x, cy + pad_y - 2), chip, font=f_chip, fill=MUTED)
    cx += cw + pad_x * 2 + 16

bg.save(OUT, quality=95)
print("saved", OUT, bg.size)
