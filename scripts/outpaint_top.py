#!/usr/bin/env python3
"""把竖构图原片贴回扩图底片中央，做出「主体原样、两侧自然延展」的 3:2 上幅。

用法:
    python3 outpaint_top.py --original 原片.jpg --extended 扩图.jpg --out 上幅.png [--feather 40]

原理:
    模型扩图时经常把主体缩小来腾空间，所以不能让它的结果直接上屏。
    先用扩图结果做整张底片，再把原片按「高度占满」的原始尺寸贴回中央，
    边缘用羽化蒙版过渡，主体一个像素都没被动过，两侧则是模型延展的场景。

参数:
    --feather  羽化宽度像素，默认 40；接缝明显时加大，边缘发虚时减小
    --size     输出尺寸，默认 1800x1200
"""
import argparse
import sys

try:
    from PIL import Image, ImageDraw, ImageFilter
except ImportError:
    sys.exit("需要 Pillow：pip3 install pillow")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--original", required=True)
    ap.add_argument("--extended", required=True)
    ap.add_argument("--out", default="top_extended.png")
    ap.add_argument("--size", default="1800x1200")
    ap.add_argument("--feather", type=int, default=40)
    args = ap.parse_args()

    W, H = [int(v) for v in args.size.lower().split("x")]

    try:
        ext = Image.open(args.extended).convert("RGB").resize((W, H), Image.LANCZOS)
        orig = Image.open(args.original).convert("RGB")
    except Exception as exc:
        sys.exit(f"读图失败: {exc}")

    # 原片按高度占满，宽度等比，居中
    w, h = orig.size
    scale = H / h
    nw = max(1, int(round(w * scale)))
    if nw > W:                      # 原片本身比 3:2 还宽，先按宽缩小
        scale = W / w
        nw, nh = W, max(1, int(round(h * scale)))
    else:
        nh = H
    fg = orig.resize((nw, nh), Image.LANCZOS)
    x, y = (W - nw) // 2, (H - nh) // 2

    # 羽化蒙版：中间实白，左右边缘渐隐
    mask = Image.new("L", (nw, nh), 255)
    d = ImageDraw.Draw(mask)
    f = max(1, min(args.feather, nw // 3))
    for i in range(f):
        v = int(255 * (i / f))
        d.line([(i, 0), (i, nh)], fill=v)
        d.line([(nw - 1 - i, 0), (nw - 1 - i, nh)], fill=v)
    mask = mask.filter(ImageFilter.GaussianBlur(f / 3))

    out = ext.copy()
    out.paste(fg, (x, y), mask)
    out.save(args.out)
    print(f"OK {args.out} {W}x{H}  原片贴回 {nw}x{nh} @ ({x},{y})  羽化 {f}px")


if __name__ == "__main__":
    main()