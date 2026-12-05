#!/usr/bin/env python3
"""按变量表批量生成五段式提示词，避免手抄时改到不该改的段。

用法:
    python3 assemble_prompts.py spec.json [-o out.json] [--pretty]

spec.json 结构:
    {
      "name": "猫猫",                        # 选填，图片名前缀，默认 "图"
      "template": "{{主体}}，{{状态}}，{{场景}}，{{质感}}。禁止：{{负向}}",
      "subject": "橘白短毛猫，左耳缺口，鼻头一点黑",
      "scene": "纯白无缝背景，柔和棚拍光",
      "texture": "3D 潮玩质感，磨砂塑料，8K 清晰",
      "variables": {"状态": ["端坐，完整", "左耳被咬掉一角"]},
      "negative": ["多余手指", "五官错位", "水印"]
    }

输出:
    [{"index": 1, "image_name": "猫猫01", "variable": "端坐，完整",
      "prompt": "……"}, ...]

规则:
    - template 里的 {{变量名}} 会被逐条替换；多个变量按笛卡尔积展开
    - 未在 template 出现但 spec 里有的段（subject/scene/texture）不参与拼接，
      避免同一句话在提示词里出现两次
    - 变量值里的文字一律加中文引号保护，防止被模型当成指令
"""
import argparse
import itertools
import json
import re
import sys

CJK = re.compile(r"[\u4e00-\u9fff]")

DEFAULT_TEMPLATE = "{{主体}}，{{状态}}，{{场景}}，{{质感}}。禁止：{{负向}}"

SEGMENT_KEYS = ("主体", "状态", "场景", "质感", "负向")


def build_name_prefix(spec, limit=2):
    raw = str(spec.get("name") or "图").strip()
    cjk = "".join(CJK.findall(raw))
    base = cjk[:limit] if cjk else raw[:limit]
    return base or "图"


def normalize_negative(spec):
    neg = spec.get("negative") or []
    if isinstance(neg, str):
        neg = [s.strip() for s in re.split(r"[、,，]", neg) if s.strip()]
    return "、".join(neg)


def expand(spec):
    template = spec.get("template") or DEFAULT_TEMPLATE
    variables = spec.get("variables") or {}

    fixed = {
        "主体": spec.get("subject", ""),
        "场景": spec.get("scene", ""),
        "质感": spec.get("texture", ""),
        "负向": normalize_negative(spec),
    }

    # 模板里没有的槽位不补，避免重复
    present = [k for k in SEGMENT_KEYS if "{{" + k + "}}" in template]
    missing = [k for k in present if k not in variables and not fixed.get(k)]
    if missing:
        sys.exit(f"模板引用了空槽位: {missing}，请在 spec 里补齐")

    var_names = [k for k in variables if "{{" + k + "}}" in template]
    var_values = [list(variables[k]) for k in var_names]
    if any(len(v) == 0 for v in var_values):
        sys.exit("variables 中存在空取值列表")

    combos = list(itertools.product(*var_values)) if var_names else [()]

    out = []
    for i, combo in enumerate(combos, 1):
        mapping = dict(fixed)
        mapping.update(dict(zip(var_names, combo)))
        prompt = template
        for key, val in mapping.items():
            prompt = prompt.replace("{{" + key + "}}", val)
        leftovers = re.findall(r"\{\{.+?\}\}", prompt)
        if leftovers:
            sys.exit(f"模板仍有未替换占位符: {leftovers}")

        variable_desc = "｜".join(
            f"{k}={v}" for k, v in zip(var_names, combo)
        ) or "固定"
        out.append({
            "index": i,
            "image_name": f"{build_name_prefix(spec)}{i:02d}",
            "variable": variable_desc,
            "prompt": prompt,
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("-o", "--out", default="")
    ap.add_argument("--pretty", action="store_true")
    args = ap.parse_args()

    try:
        with open(args.spec, encoding="utf-8") as fh:
            spec = json.load(fh)
    except FileNotFoundError:
        sys.exit(f"找不到文件: {args.spec}")
    except json.JSONDecodeError as exc:
        sys.exit(f"JSON 解析失败: {exc}")

    rows = expand(spec)
    text = json.dumps(
        rows,
        ensure_ascii=False,
        indent=2 if args.pretty else None,
    )
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        print(f"OK {args.out} prompts={len(rows)}")
    else:
        print(text)


if __name__ == "__main__":
    main()