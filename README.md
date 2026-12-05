# Image Gen Skill｜图像生成玩法工作台

把一句「想做点什么图」的模糊想法，变成一套能反复复用的成图流水线。

![效果示例](examples/demo-diptych.png)

MIT 许可 · 可商用 · 适用于任何支持 Skill 目录的 AI Agent

---

## 一、玩法介绍

大多数出图需求失败不是因为模型不行，而是**玩法没定清**：想换风格又想换主体，想做成系列又没有固定变量，最后得到一堆互不相干的图。

本技能用三件事把玩法钉死：

- **钩子** —— 观众一眼看懂的反差
- **变量轴** —— 系列图之间唯一变化的那一维，且必须可枚举
- **结果形态** —— 张数、排列、比例

定完这三件，再按「主体 → 状态 → 场景 → 质感 → 负向」五段式装配提示词。顺序即权重，是不跑偏的关键。

### 内置玩法

| 玩法 | 一句话 | 规则 |
| --- | --- | --- |
| 网点双联画 | 上幅原片，下幅网点艺术，3:4 上下各半 | [halftone-diptych.md](references/halftone-diptych.md) |
| 宠物手办化 | 活物装进透明包装盒 | play-cases #1 |
| 逐帧吃掉 | 一整块食物被一口口吃完 | play-cases #2 |
| 职业换装 | 同一只猫 × 6 种职业装 | play-cases #3 |
| 年代迁移 | 同一街景被 4 个年代拍到 | play-cases #4 |
| 分屏食物巧合 | 宠物色块与真实食物天然对上 | play-cases #5 |
| 渐变崩解 | 物件 5 帧内从完好到碎尽 | play-cases #6 |

### 网点双联画是什么

一张 3:4 竖版，沿水平中线一分为二：上半幅是原片，下半幅是同一张照片的网点艺术改造。下半幅 90% 留白，主体缩成小小一块，用深色油墨的半调网点塑形，压两个从原片取色的网点渐变圆，一根极细线条顺势延伸，留白处排一行衬线英文标题。

上面那张示例：上幅是木桌上的白瓷杯，下幅只剩网点、两个圆和一行 `SLOW MORNING`。

> 示例图为追求网点精度使用 Seedream 5.5 生成；日常默认跑 5.0 Flash。

## 二、输入要求

| 槽位 | 必填 | 要求 |
| --- | --- | --- |
| 玩法创意 | 是 | 一句话即可，允许口语化；能抽出钩子与变量轴就行 |
| 参考图 | 否 | 0–10 张，每张必须标角色：`风格` / `构图` / `材质` / `主体` / `文字` |
| 效果要求 | 否 | 必须出现的元素、绝不能出现的元素、画面文字 |
| 规格 | 否 | 张数、比例、是否序列；缺省按比例表默认 |

几条硬要求：

- **变量轴必须可枚举**。说「换风格」不行，要说「同一只猫 × 6 种职业装」。技能会帮你改写，但写得清省一轮。
- **参考图角色不能混**。一张图同时当「风格」和「主体」，结果一定两头不靠。
- **要同一主体就得给主体图**。缺主体图时不会用文字硬编。
- **画面文字 ≤8 字**。超过必乱码，这是模型的硬边界。

## 三、效果示例

`examples/demo-diptych.png` 由本仓库脚本跑出，可复现：

```bash
# 1. 取色
python3 scripts/compose_diptych.py --top photo.jpg --palette

# 2. 定上幅（原片接近 3:2，直接裁切）
python3 scripts/compose_diptych.py --top photo.jpg --fit-top auto --only-top top.png

# 3. 生成下幅（image_edit，参考图给 top.png，1800×1200）

# 4. 合版排标题
python3 scripts/compose_diptych.py --top top.png --bottom art.png \
    --out diptych.png --title "SLOW MORNING"

# 5. 交付门禁
python3 scripts/compose_diptych.py --verify diptych.png
```

`--verify` 会输出：

```text
尺寸 1800x2400  比例 0.750
分界位置 50.0%  （横向亮度跳变 123.4）
上半色块数 51  下半色块数 27
结论：合格
```

## 四、依赖配置

| 项 | 要求 |
| --- | --- |
| Python | 3.8+ |
| Pillow | `pip3 install pillow` |
| 字体 | macOS 自带 Didot / Baskerville 会被自动找到；Linux 缺衬线字体时用 `--font` 指定路径 |
| 图片模型 | 默认 `seedream_5.0_flash`；精度场景切 `seedream_5.5` |
| 网络 | 脚本纯本地运行，不需要联网；出图依赖模型接口 |
| 环境变量 | 无。不需要任何 API Key 写进本仓库 |

模型调用口径写在 [SKILL.md 的「模型调用」一节](SKILL.md)：默认 5.0 Flash，只有在客户明确要求更高质量、或 5.0 Flash 连续两次没做出要求的网点/文字精度时才升级 5.5，并在交付时说明原因。

## 五、使用方法

### 5.1 安装

把整个目录放进你的 Skill 根目录，目录名保持 `image-gen-skill`：

```bash
git clone https://github.com/sange121/image-gen-skill.git
cp -r image-gen-skill ~/.claude/skills/      # 换成你自己的 Skill 目录
```

只给某个项目用就放到项目下 `.claude/skills/`。没有 Skill 机制的工具，把 `SKILL.md` 连同 `references/`、`scripts/` 一起丢给模型当上下文读，一样能用。

### 5.2 用自然语言触发

装好之后直接说话，技能会自动接住：

> 用 image-gen-skill 给我这张照片做网点双联画
>
> 同一只猫做成 6 张职业装，竖版 4:5
>
> 照这张参考图的感觉，出一组街景

技能内部会走：提炼玩法卡 → 盘点素材 → 定规格 → 装配提示词 → 首图打样 → 批量出图 → 核对交付。

### 5.3 用脚本批量

变量多的时候别手写提示词，写个 spec 交给脚本：

```bash
python3 scripts/assemble_prompts.py examples/prompt-spec.json --pretty
```

输出每条都有 `image_name` 和完整 `prompt`，直接喂给 `image_gen` / `image_edit`。

### 5.4 双联画的竖构图处理

原片是竖构图时，上半幅固定 3:2 塞不进去，要左右扩图而不是裁切：

```bash
# 1. 让模型左右扩图成 3:2（它常会把主体缩小，正常）
# 2. 把原片按原尺寸贴回中央，边缘羽化
python3 scripts/outpaint_top.py --original photo.jpg --extended extended.jpg \
    --out top.png --feather 46
```

这一步不能省，省了主体就比原片小一圈。

### 5.5 目录结构

```text
image-gen-skill/
├── SKILL.md                      # 核心规则（入口，必读）
├── README.md                     # 本文件
├── LICENSE                       # MIT
├── references/
│   ├── play-card.md              # 玩法卡字段、变量轴枚举写法
│   ├── prompt-assembly.md        # 五段式模板、变量锚点、色块映射
│   ├── visual-spec.md            # 比例表、构图/光影/材质、负向库、验收清单
│   ├── play-cases.md             # 7 个成品玩法案例
│   └── halftone-diptych.md       # 网点双联画全套规则
├── scripts/
│   ├── assemble_prompts.py       # 变量表 → 批量提示词
│   ├── compose_diptych.py        # 裁上幅、合版、排标题、--verify 验版
│   ├── outpaint_top.py           # 竖构图扩图后贴回中央
│   └── build_contact_sheet.py    # 多图拼选片图
├── examples/
│   ├── demo-diptych.png          # 效果示例
│   └── prompt-spec.json          # 提示词装配示例
└── assets/                       # 放你自己的视觉基准图
```

## 六、常见坑

| 现象 | 原因 | 做法 |
| --- | --- | --- |
| 出图没有分屏 | 只生成了下幅就交付 | 走合版或一次成图，`--verify` 过了再交 |
| 主体被拉宽 / 压扁 | 竖构图原片被拉伸填 3:2 | 先扩图 + 贴回，或 `--only-top --fit-top contain` |
| 一套图不像一套 | 每张各自文生图 | 首图定稿后，逐张参考首图 |
| 风格说变就变 | 风格词写在段尾 | 风格词提到第 1 句最前 |
| 提示词越长越崩 | 主体段被稀释 | 主体段砍到 40 字内 |
| 文字总是错 | 字数多、背景花 | 缩到 4 字内，留干净背景 |
| 变量没变 | 变量没落进模板 | 用 `assemble_prompts.py` 生成，不手写 |

## 七、边界

- 真人人像二创、名人形象、他人摄影作品的主体元素需先确认授权；未确认改虚构同类主体。
- 不生成平台水印、影视 logo、品牌商标仿制品。
- 不在图内写真实姓名、联系方式、证件信息。
- 本仓库不含任何用户照片素材，示例图由模型生成。

## 八、许可

[MIT License](LICENSE) © 2026 sange121

你可以自由地：商用、修改、再分发、私有化部署、并入自己的产品或 Skill 集合。唯一要求是在副本中保留版权声明与许可声明。

本技能只包含流程规则与提示词方法，不含任何第三方图片素材，权重与费用由你所使用的模型服务商提供。