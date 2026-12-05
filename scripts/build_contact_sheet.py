#!/usr/bin/env python3
"""把一组图拼成选片图（contact sheet），用于序列/组图交付前的快速比对。

用法:
    python3 build_contact_sheet.py <out.png> <img1> <img2> ... [--cols 4] [--gap 12]
                                   [--bg "#ffffff"] [--cell 720] [--label]

参数:
    out           输出文件路径（.png/.jpg）
    img...        2 张以上的输入图片，按文件名顺序排列
    --cols        每行列数，默认按张数自动取近似正方（最多 4 列）
    --gap         格子间距像素，默认 12
    --bg          背景色，默认白色
    --cell        每格长边像素，默认 720；用于统一不同尺寸的图
    --label       在每格左下角烧入序号（01、02…），便于和提示词表对照

行为:
    - 按「等比缩放 + 居中留白」放入统一格子，不裁切、不变形
    - 尺寸异常或无法读取的文件会被跳过并在 stderr 提示，不中断整体流程
"""
import argparse
import os
import sys

try:
    from PIL import Image, ImageDraw
except ImportError:
    sys.exit("需要 Pillow：pip3 install pillow")


def load_images(paths, cell, bg):
    tiles = []
    for p in paths:
        try:
            im = Image.open(p)
            im.load()
        except Exception as exc:
            print(f"[skip] {p}: {exc}", file=sys.stderr)
            continue
        im = im.convert("RGB")
        w, h = im.size
        if w == 0 or h == 0:
            print(f"[skip] {p}: empty image", file=sys.stderr)
            continue
        scale = cell / max(w, h)
        nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
        im = im.resize((nw, nh), Image.LANCZOS)
        tile = Image.new("RGB", (cell, cell), bg)
        tile.paste(im, ((cell - nw) // 2, (cell - nh) // 2))
        tiles.append(tile)
    return tiles


def main():
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("out")
    ap.add_argument("images", nargs="+")
    ap.add_argument("--cols", type=int, default=0)
    ap.add_argument("--gap", type=int, default=12)
    ap.add_argument("--bg", default="#ffffff")
    ap.add_argument("--cell", type=int, default=720)
    ap.add_argument("--label", action="store_true")
    args = ap.parse_args()

    paths = args.images
    if not os.path.isdir(os.path.dirname(os.path.abspath(args.out)) or "."):
        sys.exit(f"输出目录不存在: {args.out}")

    tiles = load_images(paths, args.cell, args.bg)
    if len(tiles) < 1:
        sys.exit("没有可用图片")

    n = len(tiles)
    if args.cols and args.cols > 0:
        cols = args.cols
    else:
        cols = 1 if n == 1 else (2 if n <= 4 else (3 if n <= 9 else 4))
        cols = min(cols, 4)
    rows = (n + cols - 1) // cols

    if args.label:
        for i, t in enumerate(tiles):
            dr = ImageDraw.Draw(t)
            dr.text((8, args.cell - 22), f"{i + 1:02d}", fill=(0, 0, 0))

    gap = args.gap
    W = cols * args.cell + (cols + 1) * gap
    H = rows * args.cell + (rows + 1) * gap
    sheet = Image.new("RGB", (W, H), args.bg)
    for i, t in enumerate(tiles):
        r, c = divmod(i, cols)
        x = gap + c * (args.cell + gap)
        y = gap + r * (args.cell + gap)
        sheet.paste(t, (x, y))

    out = args.out
    ext = os.path.splitext(out)[1].lower()
    if ext in (".jpg", ".jpeg"):
        sheet.save(out, "JPEG", quality=92)
    else:
        sheet.save(out, "PNG")
    print(f"OK {out} {sheet.size[0]}x{sheet.size[1]} tiles={n} cols={cols}")


if __name__ == "__main__":
    main()
