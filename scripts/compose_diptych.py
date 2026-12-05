#!/usr/bin/env python3
"""网点双联画合版：上幅原片裁 3:2 + 下幅网点画，拼成 3:4 竖版，排标题。

用法:
    # 只裁上幅，先看取景
    python3 compose_diptych.py --top photo.jpg --only-top top3x2.png [--focus 0.5]

    # 采样配色，供提示词里两个网点圆取色
    python3 compose_diptych.py --top photo.jpg --palette

    # 已合成的双联画补排标题（单轮单图直出后用）
    python3 compose_diptych.py --title-on diptych.jpg --title "FIRST SUMMER" --out titled.jpg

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
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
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


def fit_3x2(im, mode="cover", paper=(246, 242, 232), focus=0.5):
    """把图处理成 3:2。

    auto    轻微裁切（损失 ≤20%）时走 cover，否则走 blur 完整保留（默认）
    cover   等比放大后裁切铺满（会切边，主体可能被切到）
    contain 等比缩小后完整放入，四周补纸色（不裁、不变形，主体完整）
    blur    主体完整放入，两侧用同一张图的模糊放大版延展（满幅观感，不裁主体）
    """
    if mode == "auto":
        w, h = im.size
        ratio = w / h
        # 需要裁掉的边不足 20% 才算「轻微裁切」，否则改走完整保留
        loss = 1 - min(ratio, 1.5) / max(ratio, 1.5)
        mode = "cover" if loss <= 0.20 else "blur"
        print(f"[fit-top] 原图比例 {ratio:.2f}，需裁 {loss*100:.0f}% → 走 {mode}")

    if mode == "blur":
        w, h = im.size
        bg = crop_3x2(im, focus).resize((1200, 800), Image.LANCZOS)
        bg = bg.filter(ImageFilter.GaussianBlur(26))
        scale = min(1200 / w, 800 / h)
        nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
        bg.paste(im.resize((nw, nh), Image.LANCZOS), ((1200 - nw) // 2, (800 - nh) // 2))
        return bg
    if mode == "contain":
        w, h = im.size
        scale = min(1200 / w, 800 / h)
        nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
        canvas = Image.new("RGB", (1200, 800), paper)
        canvas.paste(im.resize((nw, nh), Image.LANCZOS),
                     ((1200 - nw) // 2, (800 - nh) // 2))
        return canvas
    return crop_3x2(im, focus)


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


def detect_seam(img):
    """返回分界线的纵向比例（0-1），用于给已合成的双联画补排标题。"""
    SW, SH = 200, 300
    px = img.resize((SW, SH)).load()

    def row_diff(y):
        s = 0
        for x in range(0, SW, 2):
            a, b = px[x, y], px[x, y - 1]
            s += abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[2] - b[2])
        return s / ((SW / 2) * 3)

    band = [(row_diff(y), y) for y in range(int(SH * 0.25), int(SH * 0.75))]
    return max(band)[1] / SH


def title_on(img_path, out_path, text, seam, x, y, size, tracking, color, font_path,
             auto_size=True):
    """给一张已经分好屏的双联画，在下半幅留白处补排标题。"""
    img = Image.open(img_path).convert("RGB")
    W, H = img.size
    seam_y = int(H * (seam if seam else detect_seam(img)))
    if auto_size:
        size = max(14, round(30 * W / 1800))
    draw_title(img, text, x, seam_y + y, size, tracking, hex2rgb(color), font_path)
    img.save(out_path, "JPEG", quality=95) if out_path.lower().endswith((".jpg", ".jpeg")) \
        else img.save(out_path)
    print(f"OK {out_path} {W}x{H} 分界={seam_y/H*100:.1f}% 标题={text}")


def verify_split(path, tol=0.03):
    """检查一张图是不是合格的双联画：有无横向分界、是否在 50%、上下两半是否同质。"""
    try:
        im = Image.open(path).convert("RGB")
    except Exception as exc:
        sys.exit(f"读不到文件: {exc}")
    w, h = im.size
    SW, SH = 200, 300
    small = im.resize((SW, SH))
    px = small.load()

    def row_diff(y):
        s = 0
        for x in range(0, SW, 2):
            a, b = px[x, y], px[x, y - 1]
            s += abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[2] - b[2])
        return s / ((SW / 2) * 3)

    band = [(row_diff(y), y) for y in range(int(SH * 0.25), int(SH * 0.75))]
    peak, seam_y = max(band)
    seam = seam_y / SH

    def richness(y0, y1):
        seen = set()
        for y in range(y0, y1, 2):
            for x in range(0, SW, 2):
                r, g, b = px[x, y]
                seen.add((r // 32, g // 32, b // 32))
        return len(seen)

    top_rich = richness(0, max(2, seam_y - 2))
    bot_rich = richness(min(SH - 2, seam_y + 2), SH)

    print(f"尺寸 {w}x{h}  比例 {w/h:.3f}")
    print(f"分界位置 {seam*100:.1f}%  （横向亮度跳变 {peak:.1f}）")
    print(f"上半色块数 {top_rich}  下半色块数 {bot_rich}")

    ok = True
    if abs(w / h - 0.75) > 0.02:
        print(f"[FAIL] 比例 {w/h:.3f} 不是 3:4，不是双联画规格")
        ok = False
    if peak < 8:
        print("[FAIL] 几乎看不到横向分界，这张图没有分屏")
        ok = False
    elif abs(seam - 0.5) > tol:
        print(f"[FAIL] 分界不在 50%，偏了 {(seam-0.5)*100:+.1f}%")
        ok = False
    if ok and bot_rich > top_rich * 2:
        print("[WARN] 下半比上半更丰富，两半可能接反了（网点应在下）")
    print("结论：" + ("合格" if ok else "不合格，需重做"))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", default="")
    ap.add_argument("--verify", default="", help="验版：检查指定图是否为合格双联画")
    ap.add_argument("--title-on", default="",
                    help="给已合成的双联画补排标题（单轮单图直出后的后补路径）")
    ap.add_argument("--seam", type=float, default=0.0,
                    help="分界线纵向比例，0=自动检测")
    ap.add_argument("--bottom", default="")
    ap.add_argument("--out", default="diptych.png")
    ap.add_argument("--size", default="1800x2400")
    ap.add_argument("--focus", type=float, default=0.5)
    ap.add_argument("--only-top", default="")
    ap.add_argument("--fit-top", default="auto", choices=["auto", "cover", "contain", "blur"],
                    help="上幅：auto 轻微裁切或完整保留（默认），cover 裁切铺满，contain 补纸色，blur 模糊延展")
    ap.add_argument("--fit-bottom", default="cover", choices=["cover", "contain"],
                    help="下幅：cover 等比裁切（默认，防变形），contain 完整放入")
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

    if args.title_on:
        if not args.title:
            sys.exit("--title-on 需要同时给 --title")
        fp = find_font(args.font)
        title_on(args.title_on, args.out, args.title, args.seam,
                 args.title_x, args.title_y, args.title_size, args.tracking,
                 args.title_color, fp)
        sys.exit(0)

    if args.verify:
        sys.exit(verify_split(args.verify))

    if not args.top:
        sys.exit("缺少 --top（上幅原片），或改用 --verify / --palette")

    try:
        top_src = Image.open(args.top).convert("RGB")
    except Exception as exc:
        sys.exit(f"读不到上幅: {exc}")

    if args.palette:
        for c, ratio, light in palette(top_src):
            tag = "亮" if light > 0.6 else ("中" if light > 0.35 else "暗")
            print(f"#{c[0]:02X}{c[1]:02X}{c[2]:02X}  {ratio*100:4.1f}%  {tag}")
        return

    top = fit_3x2(top_src, args.fit_top, hex2rgb(args.paper), args.focus)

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
    # 下幅先按 3:2 处理再缩放，避免比例不符时被拉伸变形
    bot_r = fit_3x2(bottom_src, args.fit_bottom, hex2rgb(args.paper)).resize((W, half), Image.LANCZOS)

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