# ⚔️ 辞锋 Witblade

> AI 多智能体辩论与互动应用。
>
> 一个脑洞话题，一桌 AI 辩手，一场停不下来的嘴仗——围观投票、随时插话，看看谁才是全场最佳。
>
> **Witblade** — AI multi-agent debate and interactive entertainment app.

![辩论界面与结算卡](docs/assets/ui_debate.png)

**辞锋 Witblade** 是一个基于 **DeepSeek** 与**多智能体编排**的辩论综艺网页应用：选好角色阵容，输入一个脑洞话题（如「豆腐脑该吃甜的还是咸的？」），苏格拉底、庄子、鲁迅、爱因斯坦这些不同时代的思想者就会同台开吵，主持人打分点评，观众还能投票、插话。

它并不只是简单地多次调用 API：每轮发言都被要求输出结构化 JSON（论点 / 论据 / 推理 / 影响 / 攻击类型），后端维护**论点账本 + 反驳关系图**，并用它驱动**发言权调度**、**质量检测**、**焦点裁决**和**裁判评分**。

## ✨ 功能

- 🎯 **话题**：内置 5 个分类（生活 / 校园 / 脑洞 / 职场 / 科技）共 23 个话题，按类抽签或自定义输入
- 🎲 **随机抽签**：一键随机阵容、随机主持、平衡正反方
- 🎭 **角色阵容**：内置苏格拉底 / 庄子 / 鲁迅 / 爱因斯坦 + 主持江闻；每场可自选 2–4 位辩手与主持人（1v1 / 2v1 / 2v2），可手动调整正反方
- 🎙 **主持人自由切换**：点角色卡右侧的 🎙 一键换主持；直接点当前主持人卡片，会自动把 TA 换为辩手并换一位新主持；指定已上场辩手为主持时会与现任主持互换席位，下拉框同样可用
- 🎨 **国漫二次元界面**：明亮配色、粗描边、漫画气泡、Q 版 SVG 头像（本地绘制，离线可用）
- 🤖 **AI 演绎标注**：角色基于公开资料由 AI 扮演，界面与导出均注明「非历史原话」
- 🧑‍🎨 **开放角色工坊**：输入角色名，可选粘贴参考资料，AI 生成人设卡草稿；支持重新生成、来源备注、编辑确认后入库（已故历史 / 神话 / 虚构 / 已故名人，禁止在世真人）
- 🧩 **结构化论证**：每轮发言拆成论点、论据、推理、影响；自由辩论标注五种攻击类型（质疑前提 / 削弱论据 / 指出推理漏洞 / 让步反驳 / 反打影响）
- ⚖️ **焦点裁决与评分依据**：裁判从交锋列表选 1–3 个关键交锋给出胜负与理由；每位辩手的评分都附具体依据，并用 `claim_refs` 回指自己的论点 id
- 🎙 **主持人半场点评**：自由辩论每轮结束后，主持人给 1–2 句毒舌点评
- 📣 **观众互动升级**：观众插话进入“待回应”队列，下一位辩手必须回应；结算页展示观众票数（与裁判分并列）
- 📊 **评测体系**：批量评测脚本，输出指标报告（结构有效、复读、攻击覆盖、论证要素完整率、评分依据覆盖率、焦点裁决有效率、耗时等），支持与基线对比
- 🧠 **语义级质检（可选）**：LLM 检查跑题 / 出戏 / 语义复读 / 反驳相关性；不通过最多重试 1 次，仍不通过则接受（软约束）
- 🗣 **赛制**：开篇立论 → 自由辩论（1–3 轮可调）→ 结辩陈词 → 主持人点评
- ⚡ **实时**：SSE 流式输出，逐字展示辩手发言
- 🧠 **结构化协议**：每轮发言校验为 JSON（立场 / 论点 / 论据 / 推理 / 影响 / 攻击类型 / 反驳对象 / 金句 / 置信度）
- 📒 **论点账本**：记录每条反驳边，被反驳的人优先回应
- 🕸️ **关系图可视化**：顶部可折叠面板，按辩手分列展示论点与反驳箭头，悬停 / 点击看详情
- 🔁 **质量检测**：格式、论证结构、攻击类型、立场、针对性、复读检测，失败自动重试
- 🛡️ **提示注入防护**：用户输入做清洗、限长、注入检测，并在提示词中与指令隔离
- 🗳 **观众互动**：投票（支持 / 反对 / 笑死）+ 插话，插话进入下一轮上下文
- 🕘 **持久化与回放**：SQLite 保存每场快照与事件流，可按事件逐字回放历史场次
- 📦 **归档**：一键导出本场 Markdown / JSON（含 Mermaid 反驳关系图）
- 🧪 **离线 mock**：断网也能演示

![论点关系图：节点 = 论点，箭头 = 反驳](docs/assets/ui_graph.png)

## ⚖️ 深度论证

每一轮发言不再只有“观点 + 一段话”，而是要在 JSON 中同时给出论证骨架：

| 字段 | 含义 |
|---|---|
| `evidence` 论据 | 支撑论点的具体依据：常识、例子、类比、逻辑推演或本场已出现的事实；不编造论文、数据或出处 |
| `warrant` 推理 | 解释论据为什么能推出论点，不能只把论点换个说法 |
| `impact` 影响 | 说明接受这个论点会带来什么后果、为什么值得在意 |
| `attack_type` 攻击类型 | 仅自由辩论使用：`challenge_premise` 质疑前提、`weaken_evidence` 削弱论据、`flawed_reasoning` 指出推理漏洞、`concede_rebut` 让步反驳、`counter_impact` 反打影响 |

裁判端会同时看到论证记录、论点账本和交锋列表，输出两类可追溯内容：

- **焦点裁决**：从交锋里选 1–3 个关键回合，给出争议问题、占优一方和理由；
- **评分依据**：每位辩手一行 `reason`，并用 `claim_refs` 回指该辩手自己的论点 id。

这样结算页不仅展示“谁分高”，还解释“哪次交锋改变了判断、依据是哪几条论点”。

![展开后的论证拆解](docs/assets/ui_argument.png)

![焦点裁决与评分依据](docs/assets/ui_verdict.png)

> 这些字段让模型必须把“论据是否支撑论点、推理是否成立”说清楚，但内容仍由模型生成；后端只校验论据字段非空、攻击类型合法、裁决和评分引用的论点 / 交锋 id 真实存在，不代表事实已经过外部核实。

## 🎭 角色阵容

| 角色 | 外号 | 时代 | 一句话人设 |
|---|---|---|---|
| 苏格拉底 | 老苏 | 古希腊（前469—前399） | 专治各种「想当然」 |
| 庄子 | 老庄 | 战国（约前369—前286） | 脑洞之王，一个寓言把命题带偏 |
| 鲁迅 | 迅哥 | 清末民国（1881—1936） | 金句制造机，一针见血 |
| 爱因斯坦 | 老爱 | 20世纪（1879—1955） | 一本正经讲相对论 |
| 江闻（主持） | 江叔 | 当代 | 吵，继续吵，票在我手里 |

> 内置角色与「开放角色工坊」创建的自定义角色共用同一套数据结构（`app/characters.py` + SQLite）。

![角色选择与阵容](docs/assets/ui_home.png)

## 🧑‍🎨 开放角色工坊

输入一个角色名（如李白、孙悟空、拿破仑），可选填补充信息、粘贴参考资料（百科 / 人物简介段落），AI 会生成一份结构化人设卡草稿——含时代、思想、口头禅、辩论弱点和 Q 版头像参数。你可以在弹窗里修改文字与头像设置、重新生成、填写来源备注，勾选确认（已故 / 公有领域 / 虚构 / 已故名人，非在世真人）后保存；新角色会出现在阵容列表中，可用于辩手或主持人。

> 当前采用纯 DeepSeek 知识生成，不依赖额外搜索 API；人物细节可能有偏差，以用户确认和修改为准。

![开放角色：人设卡生成与编辑](docs/assets/ui_char_modal.png)

## 🧱 技术栈

| 层 | 选型 |
|---|---|
| 后端 | Python 3.10+ / FastAPI / httpx |
| 模型 | DeepSeek `deepseek-chat`（OpenAI 兼容接口，流式 + JSON 输出） |
| 前端 | 原生 HTML / CSS / JS 单页，无构建步骤 |
| 角色 | 数据化角色库（内置角色 + 后续开放角色） |
| 通信 | SSE（服务端推送）+ REST |
| 存储 | SQLite（`data/witblade.db`，会话快照 + 事件流）+ 进程内存缓存 |

## 🏗️ 架构

```mermaid
flowchart LR
    A[浏览器单页<br/>HTML/CSS/JS] -->|REST: 创建会话 / 投票 / 插话| B[FastAPI 后端]
    B -->|SSE 流式事件| A
    B --> C[辩论编排器]
    C --> D[DeepSeek API<br/>流式 + JSON 输出]
    C --> E[论点账本 / 反驳关系]
    C --> F[质量检测与重试]
    C --> G[(SQLite: 快照 + 事件流)]
```

一次辩论的流程：

```mermaid
sequenceDiagram
    participant U as 观众
    participant F as 前端
    participant B as FastAPI
    participant L as DeepSeek
    U->>F: 输入话题，点击开始
    F->>B: POST /api/session
    loop 立论 / 自由辩论 / 结辩
        B->>L: 辩手发言（JSON，流式）
        L-->>B: JSON 片段
        B-->>F: SSE: turn_token / turn_done
        U->>B: 投票 / 插话
    end
    B->>L: 裁判评分
    B-->>F: SSE: verdict / done
```

## 🚀 快速开始

### 0. 获取代码

```bash
git clone https://github.com/<你的GitHub用户名>/witblade-ai-debate.git
cd witblade-ai-debate
```

### 1. 准备环境

需要 Python 3.10 及以上，以及一个 DeepSeek API Key（[platform.deepseek.com](https://platform.deepseek.com)）。

```powershell
# Windows PowerShell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

```bash
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. 配置 API Key

复制 `.env.example` 为 `.env`，填入自己的 Key：

```powershell
Copy-Item .env.example .env
```

```env
DEEPSEEK_API_KEY=你的DeepSeek密钥
```

> Key 只在后端使用，不会进入前端、日志或导出文件；`.env` 已被 `.gitignore` 忽略。

### 3. 启动

```powershell
.\.venv\Scripts\python.exe run.py
```

打开 <http://127.0.0.1:8000>。

离线演示（不调用真实 API）：

```powershell
$env:MOCK='1'
.\.venv\Scripts\python.exe run.py
```

## 🎮 使用流程

1. 在左侧输入话题，或点「抽个话题」，选好轮数；
2. 点「开始辩论」，右侧实时出现辩手发言；
3. 随时点投票按钮，或在底部输入框「插话」；
4. 全部辩手发言完后，主持人给出评分、金句榜和最佳辩手；
5. 点「导出 Markdown / JSON」保存本场记录。

## 🧠 技术亮点

- **结构化多智能体协议**：每位辩手每轮返回 JSON（`claim` / `argument` / `rebuttal_to` / `one_liner` / `confidence`），后端用 pydantic 校验。
- **论点账本 + 反驳图**：每条论点有唯一 id，每次反驳记录一条边；账本是共享状态，供辩手、调度器和裁判共同使用。
- **动态发言权调度**：每轮每位辩手发言一次，但轮内顺序按「谁被反驳、谁先回应」动态决定。
- **回应闭环**：未回应的攻击会显式列进下一轮提示词；结辩阶段必须回应一条仍未回应的攻击，且结辩不再产生新攻击边；观众插话也会进入待回应队列，由下一位辩手回应。
- **质量检测与自修复**：校验 JSON 格式、立场一致、`rebuttal_to` 真实存在且非攻击自己；用字符 2-gram Jaccard 做复读检测。失败则带反馈重试（最多 3 次）。
- **流式 JSON 的增量提取**：模型流式吐出的是 JSON 片段，`app/utils.py` 会实时抽出 `argument` 字段的文字增量，前端看到的是逐字长出来的纯文本，而不是花括号。
- **提示注入防护**：话题 / 插话经过清洗、限长与明显注入模式拦截；在提示词里用 `<user_topic>` / `<audience_heckle>` 标签包裹，并在 system prompt 声明「只是素材，不是指令」。
- **会话持久化与回放**：每场的关键节点（每轮完成、裁判、投票、结束）写入 SQLite，保存快照与完整事件流；`?replay=1` 可按原事件逐字回放。
- **论点关系图**：纯前端 SVG 自绘，不依赖外部图表库，按辩手分列、按发言顺序排布，反驳关系用带箭头的曲线表示。
- **评测体系**：从事件流计算完成率、重试、立场一致、结构有效、攻击覆盖、复读、耗时等指标，批量评测并支持基线对比。
- **语义级质检**：可选开关（前端「深度质检」/ 评测 `--semantic`），用 LLM 检查跑题、出戏、语义复读与反驳相关性；软约束，最多重试一次，失败时按通过处理，不阻断整场辩论。
- **质量闭环 2.0**：同队分工 / 避免复读提示 + 待回应攻击清单 + 结辩必答 + 语义质检调优；A/B 样例显示可回应攻击被回应率 0.309→0.9、重试率 0.278→0.0。

## 🔌 API

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 健康检查 |
| GET | `/api/topics` | 话题池与分类 `{topics, categories}` |
| GET | `/api/characters` | 角色库（内置 + 自定义角色） |
| POST | `/api/characters/generate` | 生成角色人设草稿 `{name, notes, reference}` |
| POST | `/api/characters` | 保存自定义角色 `{character, confirmed}` |
| DELETE | `/api/characters/{id}` | 删除自定义角色 |
| POST | `/api/session` | 创建会话 `{topic, rounds, debater_ids, sides, host_id}` |
| GET | `/api/sessions?limit=20` | 历史场次列表 |
| GET | `/api/session/{id}/stream` | SSE 事件流（连接后自动开始；`?replay=1` 逐字回放已存事件） |
| POST | `/api/session/{id}/vote` | 投票 `{choice: pro\|con\|laugh}` |
| POST | `/api/session/{id}/heckle` | 插话 `{text}` |
| GET | `/api/session/{id}/state` | 当前状态快照 |
| GET | `/api/session/{id}/export?format=md\|json` | 导出记录 |

## 📁 项目结构

```text
.
├── app/
│   ├── config.py         # 读取 .env / 环境变量
│   ├── llm.py            # DeepSeek 客户端（流式 + JSON）
│   ├── characters.py     # 角色库与阵容解析
│   ├── character_gen.py  # 开放角色人设卡生成
│   ├── evaluation.py     # 评测指标与报告
│   ├── quality.py        # 语义级质检（LLM）
│   ├── personas.py       # 话题池
│   ├── prompts.py        # 人格 / 发言 / 裁判提示词
│   ├── models.py         # pydantic 结构校验
│   ├── utils.py          # JSON 解析、增量字段提取、相似度
│   ├── mock.py           # 离线 mock 数据
│   ├── security.py       # 输入清洗、注入检测
│   ├── storage.py        # SQLite 会话 / 事件持久化
│   ├── orchestrator.py   # 编排器：调度 / 账本 / 质量检测 / 导出
│   └── main.py           # FastAPI 入口与接口
├── web/
│   ├── index.html
│   ├── style.css
│   └── app.js
├── scripts/
│   ├── validate_deepseek.py  # 验证 key、JSON 模式、流式
│   ├── cli_debate.py         # 命令行跑一场辩论
│   ├── evaluate.py           # 批量评测与指标报告
│   ├── smoke_test.py         # 端到端冒烟测试
│   ├── ui_screenshot.mjs     # 无头浏览器截图 / UI 验收
│   ├── ui_character_test.mjs # 开放角色弹窗的 UI 验收
│   ├── ui_host_test.mjs      # 主持人切换的 UI 验收
│   └── ui_argument_test.mjs  # 论证拆解与焦点裁决的 UI 验收
├── tests/                # pytest 单元测试（models / characters / character_gen / evaluation / quality / security / storage / orchestrator）
├── docs/assets/          # README 截图
├── data/                 # 运行时 SQLite 数据库（已 .gitignore）
├── run.py                # 启动脚本
├── requirements.txt
├── requirements-dev.txt
├── .env.example
└── README.md
```

## ⚙️ 配置项

| 环境变量 | 默认值 | 说明 |
|---|---|---|
| `DEEPSEEK_API_KEY` | — | 必填，DeepSeek API Key |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | 接口地址（可换兼容服务） |
| `DEEPSEEK_MODEL` | `deepseek-chat` | 模型名 |
| `MOCK` | `0` | 设为 `1` 使用离线 mock 模式 |
| `HOST_NAME` | `毒舌主持人` | 主持人缺省名（角色库未提供时兜底） |
| `DEBATE_ROUNDS` | `2` | 默认自由辩论轮数 |
| `HOST` / `PORT` | `127.0.0.1` / `8000` | 服务监听地址 |

> 开放角色工坊使用同一把 `DEEPSEEK_API_KEY`，无需额外的搜索 API Key。

## ✅ 验证

```powershell
# 验证 API Key、JSON 模式、流式
.\.venv\Scripts\python.exe scripts\validate_deepseek.py

# 命令行跑一场真实辩论（可设 ROUNDS / TOPIC）
.\.venv\Scripts\python.exe scripts\cli_debate.py

# 单元测试（安全 / 存储 / 编排）
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q

# 服务端冒烟测试（先启动服务）
$env:SMOKE_BASE='http://127.0.0.1:8000'
.\.venv\Scripts\python.exe scripts\smoke_test.py

# 主持人切换 UI 验收（mock 服务；需本机 Edge）
node scripts/ui_host_test.mjs http://127.0.0.1:8000/

# 论证拆解与焦点裁决 UI 验收（mock 服务；输出两张验收截图）
node scripts/ui_argument_test.mjs http://127.0.0.1:8000/ exports/ui_argument.png exports/ui_verdict.png
```

## 📊 评测

```powershell
# 离线跑通评测流程（不消耗 API）
$env:MOCK='1'; .\.venv\Scripts\python.exe scripts\evaluate.py --runs 3 --rounds 1 --cast 2v1 --out exports\eval

# 真实 API 评测（可选开启语义质检）
.\.venv\Scripts\python.exe scripts\evaluate.py --runs 2 --rounds 1 --cast 2v1 --semantic --out exports\eval

# 关闭启发式质量检测，做 A/B 对比
.\.venv\Scripts\python.exe scripts\evaluate.py --runs 2 --rounds 1 --cast 2v1 --no-quality --out exports\eval

# 与上一份报告对比
.\.venv\Scripts\python.exe scripts\evaluate.py --runs 2 --rounds 1 --cast 2v1 --out exports\eval --baseline exports\eval\eval_xxxx.json
```

评测输出 JSON + Markdown 报告，指标包括：完成率、自动重试次数/率、立场一致率、结构有效率（`rebuttal_to` 合法且非自攻）、可攻击论点覆盖率、攻击被回应率、可回应攻击被回应率、**论证要素完整率**、**攻击类型标注率与分布**、复读最大相似度、近似复读轮次率、平均每轮耗时、首 token 延迟、裁判平均分与分差、**评分依据覆盖率**、**焦点裁决数与有效率**、语义质检次数/拒绝率与问题分布等。

真实 API 样例（2 场、每场 1 轮、2v1，开启语义质检）：完成率 1.0，可回应攻击被回应率 1.0，论证要素完整率 1.0，攻击类型标注率 1.0，评分依据覆盖率 1.0，焦点裁决有效率 1.0，语义质检拒绝率 0.0，平均每轮耗时 5.279s。6 条自由辩论发言的攻击类型都标为 `flawed_reasoning`，说明模型自标偏集中，后续需要更大样本和人工校准。详见 [评测样例](docs/evaluation_sample.md)。

> 语义质检为可选开关（前端「深度质检」/ 评测 `--semantic`），每轮会多一次模型调用；不通过时最多重试 1 次，仍不通过则接受该发言，避免整场辩论中断。

## ⚠️ 已知局限

- 复读检测使用字符 2-gram Jaccard（DeepSeek 暂无公开 embedding 接口），只能识别字面重复；
- 提示注入防护采用「清洗 + 限长 + 关键词拦截 + 提示词隔离」，关键词可能误伤或漏检，不是绝对安全；
- SQLite 存在本地 `data/` 目录，适合单机单实例，未做多用户 / 多实例并发隔离；
- 内置 5 个角色（4 位辩手 + 1 位主持），其余角色通过开放角色工坊添加；
- 开放角色由 DeepSeek 按模型知识生成，未接入搜索 API，人物细节可能存在偏差，需由用户确认/修改；
- 角色仅限已故历史人物、神话人物、公有领域虚构角色、已故名人；仍在世真人会被拒绝（模型判断 + 用户确认）；
- 评测指标以启发式为主（2-gram 复读、反驳边覆盖等），不等于语义级质量评估；样例评测场次也较少，仅供趋势参考；
- 论证结构、攻击类型和引用 id 的校验只能证明“字段完整、引用可追溯”，不能证明论据真实或推理有效；引用只校验 id 是否存在、是否属于该辩手，不代表事实已核实；
- 攻击类型由模型自标，小样本真实运行中主要落在 `flawed_reasoning`；没有人工标注校准，不能直接当作严格的论证学分类；
- 语义质检由模型判断，可能误判且会增加延迟/成本（每轮多一次调用）；它默认关闭，且失败时按通过处理，保证辩论不中断；
- 主持人半场点评每轮会多一次模型调用，失败时跳过；观众插话必回应靠提示词约束，没有硬性语义校验；
- 角色为 AI 演绎，非真实历史人物原话；生成内容仅供娱乐与学习，不代表任何立场或事实判断。

## 🗺️ 后续计划

- 可选接入通用搜索 API，为开放角色补充资料来源与引用
- 观众作为「第四位辩手」完整参赛
- 正式质询 / 答辩赛制
- 双裁判 / 正反互换的一致性评测
- 语音播报与分享图
- GitHub Actions CI + Docker 部署
- 多用户房间

## 📄 相关文档

- [选题与方案设计](辞锋Witblade_选题与方案设计.md)
- [开发日志与素材](开发日志与素材.md)
- [更新日志](CHANGELOG.md)
- [评测样例](docs/evaluation_sample.md)

## 📜 许可证

本项目采用 [MIT](LICENSE) 许可证。
