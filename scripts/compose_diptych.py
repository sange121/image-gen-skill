#!/usr/bin/env python3
"""网点双联画合版：上幅原片裁 3:2 + 下幅网点画，拼成 3:4 竖版，排标题。

用法:
    # 只裁上幅，先看取景
    python3 compose_diptych.py --top photo.jpg --only-top top3x2.png [--focus 0.5]

    # 采样配色，供提示词里两个网点圆取色
    python3 compose_diptych.py --top photo.jpg --palette

    # 正式合版
    python3 compose_diptych.py --top top3x2.png --bottom art.png \
        --out diptych.png --title "FIRST SUMMER"

参数:
    --size      画布，默认 1800x2400（3:4）
    --focus     竖图裁 3:2 时的纵向重心，0=贴顶 1=贴底，默认 0.5
    --title     英文标题，不传则不排字
    --title-x / --title-y   标题左上角坐标（--title-y 默认 170，相对下幅顶边）
    --title-size / --tracking  字号与字距，默认 30 / 9
    --title-color  默认 #6C6E70
    --paper     纸色，默认 #F6F2E8
    --font      衬线字体路径，缺省自动在系统里找 Didot / Baskerville / Times

行为:
    - 上幅一律裁成 3:2 再缩放，绝不拉伸或补边
    - 上下各占画布 50%，等宽无缝，无描边、无圆角
    - 标题逐字排布以拉开字距，避免模型画字出错
"""
import argparse
import colorsys
import os
import sys

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    sys.exit("需要 Pillow：pip3 install pillow")

FONT_CANDIDATES = [
    "/System/Library/Fonts/Supplemental/Didot.ttc",
    "/System/Library/Fonts/Supplemental/Baskerville.ttc",
    "/System/Library/Fonts/Supplemental/Times New Roman.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    "/Library/Fonts/Times New Roman.ttf",
]


def hex2rgb(s):
    s = s.lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def find_font(explicit=""):
    if explicit:
        if not os.path.exists(explicit):
            sys.exit(f"字体不存在: {explicit}")
        return explicit
    for p in FONT_CANDIDATES:
        if os.path.exists(p):
            return p
    return ""


def crop_3x2(im, focus=0.5):
    """裁成 3:2 横向带；竖图按 focus 决定保留哪一段。"""
    w, h = im.size
    target = w / 1.5
    if abs(h - target) < 1:
        return im
    if h > target:                      # 竖图，裁高度
        y = int(round((h - target) * max(0.0, min(1.0, focus))))
        return im.crop((0, y, w, y + int(round(target))))
    new_w = int(round(h * 1.5))         # 横图，裁宽度，居中
    x = (w - new_w) // 2
    return im.crop((x, 0, x + new_w, h))


def palette(im, k=6):
    small = im.resize((160, 160))
    q = small.convert("P", palette=Image.ADAPTIVE, colors=k).convert("RGB")
    counts = {}
    for px in q.getdata():
        counts[px] = counts.get(px, 0) + 1
    total = sum(counts.values())
    rows = []
    for c, n in sorted(counts.items(), key=lambda kv: -kv[1]):
        r, g, b = [v / 255 for v in c]
        _, light, _ = colorsys.rgb_to_hls(r, g, b)
        rows.append((c, n / total, light))
    return rows


def draw_title(img, text, x, y, size, tracking, color, font_path):
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(font_path, size) if font_path else ImageFont.load_default()
    for ch in text:
        d.text((x, y), ch, font=font, fill=color)
        x += d.textlength(ch, font=font) + tracking


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", required=True)
    ap.add_argument("--bottom", default="")
    ap.add_argument("--out", default="diptych.png")
    ap.add_argument("--size", default="1800x2400")
    ap.add_argument("--focus", type=float, default=0.5)
    ap.add_argument("--only-top", default="")
    ap.add_argument("--palette", action="store_true")
    ap.add_argument("--title", default="")
    ap.add_argument("--title-x", type=int, default=120)
    ap.add_argument("--title-y", type=int, default=170)
    ap.add_argument("--title-size", type=int, default=30)
    ap.add_argument("--tracking", type=int, default=9)
    ap.add_argument("--title-color", default="#6C6E70")
    ap.add_argument("--paper", default="#F6F2E8")
    ap.add_argument("--font", default="")
    args = ap.parse_args()

    try:
        top_src = Image.open(args.top).convert("RGB")
    except Exception as exc:
        sys.exit(f"读不到上幅: {exc}")

    if args.palette:
        for c, ratio, light in palette(top_src):
            tag = "亮" if light > 0.6 else ("中" if light > 0.35 else "暗")
            print(f"#{c[0]:02X}{c[1]:02X}{c[2]:02X}  {ratio*100:4.1f}%  {tag}")
        return

    top = crop_3x2(top_src, args.focus)

    if args.only_top:
        top.save(args.only_top)
        print(f"OK {args.only_top} {top.size[0]}x{top.size[1]}")
        return

    if not args.bottom:
        sys.exit("缺少 --bottom（下幅网点画），或改用 --only-top / --palette")

    try:
        bottom_src = Image.open(args.bottom).convert("RGB")
    except Exception as exc:
        sys.exit(f"读不到下幅: {exc}")

    try:
        W, H = [int(v) for v in args.size.lower().split("x")]
    except ValueError:
        sys.exit("--size 格式应为 1800x2400")
    if W * 4 != H * 3:
        print(f"[warn] {W}x{H} 不是严格 3:4，仍按上下各半合成", file=sys.stderr)

    half = H // 2
    top_r = top.resize((W, half), Image.LANCZOS)
    bot_r = bottom_src.resize((W, half), Image.LANCZOS)

    canvas = Image.new("RGB", (W, H), hex2rgb(args.paper))
    canvas.paste(top_r, (0, 0))
    canvas.paste(bot_r, (0, half))

    if args.title:
        fp = find_font(args.font)
        if not fp:
            print("[warn] 没找到衬线字体，退回默认字体", file=sys.stderr)
        draw_title(canvas, args.title, args.title_x, half + args.title_y,
                   args.title_size, args.tracking,
                   hex2rgb(args.title_color), fp)

    out_dir = os.path.dirname(os.path.abspath(args.out))
    if not os.path.isdir(out_dir):
        sys.exit(f"输出目录不存在: {out_dir}")
    ext = os.path.splitext(args.out)[1].lower()
    if ext in (".jpg", ".jpeg"):
        canvas.save(args.out, "JPEG", quality=94)
    else:
        canvas.save(args.out, "PNG")
    print(f"OK {args.out} {canvas.size[0]}x{canvas.size[1]} 上幅={top_r.size} 下幅={bot_r.size}")


if __name__ == "__main__":
    main()