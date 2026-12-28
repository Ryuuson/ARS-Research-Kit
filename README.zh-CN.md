# ARS Research Kit v1.0

[English](README.md) · [安装与更新](docs/installation.md) · [引擎命令](执行说明.md) · [第三方许可](NOTICE.md)

![Node.js 20+](https://img.shields.io/badge/Node.js-20%2B-317447) ![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-35668c) ![SQLite](https://img.shields.io/badge/Storage-SQLite-35566b)

**面向 IEEE 风格工程论文的 Codex 科研工具集，重点支持电子信息、通信与信号处理实验。**

ARS Research Kit 将 [ARS-Codex](https://github.com/Imbad0202/academic-research-skills-codex) 的研究流程与 20 个专业技能接入同一入口。Kit 的本地引擎记录每次实验的输入、代码版本和输出，把稿件中的定量结论关联到可重算的指标。

> **仓库包含什么？** Git 仓库和 npm 包提供 Kit 的技能入口、命令行工具、Python 引擎、安装器和[依赖清单](skills.lock.json)。**不内置 ARS-Codex 或 20 个专业技能的源码。** 首次完整安装（`--full` 或 `--stats`）会联网从 9 个上游仓库按锁定提交获取这些组件和共享资源。仅克隆、使用 Skills CLI 或执行 `--minimal` 都不会下载这套依赖。

假设摘要写着「误码率降低了 **23.6%**」。如果改进算法要重跑，Kit 会标出失效的指标和引用它的结论，保留仍然有效的基线实验。[可运行示例](#可运行示例)展示了这个判断如何产生。

[IEEE 适配](#ieee-工程论文适配) · [安装](#安装) · [系统架构](#系统架构) · [专业技能目录](#专业技能目录) · [可运行示例](#可运行示例) · [维护](#维护)

## IEEE 工程论文适配

20 个专业技能中有 10 个来自 [IEEE Skills](https://github.com/CloudWave818/ieee-skills)。适配主要体现在[任务与技能的默认映射](ars.py)和[技能交接规则](SKILL.md)。例如，工程论文的 `write`、`figure` 和 `review` 任务分别推荐 `ieee-writing`、`ieee-figure-table` 和 `ieee-reviewer`。

| 工程论文任务 | 默认技能 | 主要交付 |
| --- | --- | --- |
| 梳理项目与精读论文 | `ieee-summarize`、`ieee-paper-reader` | 整理已有代码、模型假设和基线复现条件 |
| 设计实验与制图 | `ieee-experiment`、`ieee-figure-table` | 确定控制变量与评价指标，制作适合双栏的性能曲线和表格 |
| 写作与排版 | `ieee-writing`、`ieee-polishing`、`ieee-citation`、`ieee-latex` | 组织技术贡献，统一术语、编号引用及 LaTeX 版式 |
| 预审与返修 | `ieee-reviewer`、`ieee-response` | 检查基线公平性与论证缺口，把回复对应到具体改动 |

面向其他投稿目标时，`ml` 可选用机器学习论文写作技能，`science`、`panel` 和 `referee` 分别对应 Nature 系列的写作、绘图与评审技能。项目独立于 IEEE，投稿前仍需核对目标期刊或会议的最新模板与要求。

## 项目组成与分工

| 组件 | 负责什么 | 对应实现 |
| --- | --- | --- |
| Kit 统一入口 | 判断任务范围、恢复课题进度、选取需要读取的技能 | [SKILL.md](SKILL.md) |
| 上游 ARS-Codex | 提供深度研究、系统综述筛选、实验、写作、评审及全流程规则 | [锁定版本的上游套件](https://github.com/Imbad0202/academic-research-skills-codex/tree/39d047c8d671970c560029b7a4c8b69b75efc1ea/skills/academic-research-suite) |
| 外部专业技能 | 为具体任务提供专业方法和交付规范 | [来自另外 8 个仓库的 20 个技能](#专业技能目录) |
| Kit 本地引擎 | 计算任务依赖、记录版本、运行脚本、检查证据、重算指标 | [ars.py](ars.py) · [records.py](records.py) |
| 安装与更新 | 注册 CLI，按档位安装组件，保护本地修改 | [Node 入口](bin/cli.cjs) · [Python 安装器](install.py) · [版本清单](skills.lock.json) |

## 安装

需要 Node.js 20+、npm、Python 3.10+ 和 Git。当前仓库为私有仓库，请先确保 Git 能访问该仓库。以下命令直接从源码安装，无需 npm 账号。

```sh
git clone https://github.com/Ryuuson/ARS-Research-Kit.git
cd ARS-Research-Kit
npm install --global .
ars-research-kit install --full
ars-research-kit doctor
```

npm 注册命令行工具，随后由 `install --full` 联网将 Kit、上游技能与独立 Python 环境安装到 `CODEX_HOME`，默认位置为 `~/.codex`。全局命令可能链接到源码目录，请保留该目录。在课题目录新开 Codex 会话即可使用。

> $ars-research-kit 初始化一个完整模式课题，列出当前目录已有材料。先不要运行代码。

| 安装命令 | 安装内容 |
| --- | --- |
| `install --minimal` | 仅安装入口和引擎，安装阶段不下载第三方组件 |
| `install --full` | 默认。包含 ARS-Codex、20 个专业技能、共享资料和独立 Python 环境 |
| `install --stats` | 在完整安装基础上增加统计环境，需要 Python 3.12+ |

安装档位决定可用组件。课题的 `lite` 和 `full` 模式独立控制待办范围。一次简单润色无需建库。

## 系统架构

```mermaid
flowchart TD
  A["Codex 读取 ars-research-kit / SKILL.md"]
  A -->|完整科研任务| B["ARS-Codex · 阶段规则"]
  A -->|当前专项任务| C["按需读取 20 个专业技能中的一个"]
  A -->|需要持久记录| D["ars.py · 任务依赖与状态管理"]
  CLI["终端 ars-research-kit engine"] --> D
  D -->|next 返回可做的任务和技能名| A
  D -->|读写事件与决策| DB[(".research/research.db")]
  D -->|run · metric · source| R["records.py · 实验执行与证据检查"]
  R -->|每次新建工作目录| W[".research/runs · 代码、输出和日志"]
  R -->|读取核验| F["课题文件 · CSV、PDF、文本"]
```

图中的箭头表示调用与数据访问。**Codex** 阅读指令，选择并执行当前任务。**Python 引擎** 根据登记的依赖限制状态转换，返回任务编号和建议技能名。任务变为可执行时，程序不会自行启动智能体。**终端用户**也能绕过对话，直接调用同一个引擎检查项目。

### 重新打开课题时发生了什么

1. `status` 读取任务的最新版本和近期决策。`next` 列出前置条件已满足的未完成任务。
2. Codex 按需读取专业技能。例如，`plan` 推荐 `ieee-experiment` 来确定控制变量。真正运行脚本时，另用 `experiment` 记录经授权的实验。
3. `run` 将声明的输入复制进新目录，检查退出码和本轮输出。外部数据使用 `import` 和 `accept`。实验、原文、指标和结论均不能用通用的 `done` 签收。
4. `trace` 同时查询上游依据和下游影响。`engine check` 重新计算已登记文件的指纹，只要有未完成项就返回非零。日常的 `status` 和 `next` 使用元数据缓存，可能漏掉大小和时间戳均未变化的修改。

### 专业技能目录

下表链接直达版本清单中锁定的源码。前 10 项在两种模式中均可推荐，后 10 项默认只在完整模式中推荐。ARS-Codex 本身和两份共享资源不计入 20 个专业技能。

| 任务类型 | 专业技能 | 预期交付 |
| --- | --- | --- |
| `topic` | [clarify-research-idea](https://github.com/cpt13-g/clarify-research-idea/tree/1f8334d144b39f9fb029293d26e1dc16196212d2/.agents/skills/clarify-research-idea) | 可证伪假设与判断标准 |
| `summary` | [ieee-summarize](https://github.com/CloudWave818/ieee-skills/tree/ee30fda73e76b93ede86c07b90bcd09319a50f16/skills/ieee-summarize) | 代码、实验与草稿的材料索引 |
| `search` | [nature-academic-search](https://github.com/wp-a/nature-academic-search/tree/b1159bf4db385b066aa9c53130e6710c12d42a59/plugins/nature-academic-search/skills/nature-academic-search) | 带检索条件与标识符的文献表 |
| `note` | [deeppapernote](https://github.com/917Dhj/DeepPaperNote/tree/a4ed73cb7940a67c0c2a4e60022ffc798fe22fc3/skills/deeppapernote) | 单篇论文的复现笔记与图表定位 |
| `verify` | [nature-ref-verifier](https://github.com/Yuan1z0825/nature-skills/tree/f8896bc3cd762aedb1cd5297174574ea9e36da18/skills/nature-ref-verifier) | 作者、年份、DOI 等题录冲突清单 |
| `plan` | [ieee-experiment](https://github.com/CloudWave818/ieee-skills/tree/ee30fda73e76b93ede86c07b90bcd09319a50f16/skills/ieee-experiment) | 基线、控制变量和评价方案 |
| `figure` | [ieee-figure-table](https://github.com/CloudWave818/ieee-skills/tree/ee30fda73e76b93ede86c07b90bcd09319a50f16/skills/ieee-figure-table) | 工程性能曲线与双栏图表 |
| `panel` | [nature-figure](https://github.com/Yuan1z0825/nature-skills/tree/f8896bc3cd762aedb1cd5297174574ea9e36da18/skills/nature-figure) | 多面板科研图与绘图脚本 |
| `write` | [ieee-writing](https://github.com/CloudWave818/ieee-skills/tree/ee30fda73e76b93ede86c07b90bcd09319a50f16/skills/ieee-writing) | 工程论文方法与结果初稿 |
| `review` | [ieee-reviewer](https://github.com/CloudWave818/ieee-skills/tree/ee30fda73e76b93ede86c07b90bcd09319a50f16/skills/ieee-reviewer) | 对照公平性和技术论证问题清单 |
| `read` | [ieee-paper-reader](https://github.com/CloudWave818/ieee-skills/tree/ee30fda73e76b93ede86c07b90bcd09319a50f16/skills/ieee-paper-reader) | 工程论文的模型假设和复现条件 |
| `stats` | [statistical-analysis](https://github.com/K-Dense-AI/scientific-agent-skills/tree/e4e38c16181e688f379e7fbe287a9fae882b447d/skills/statistical-analysis) | 统计方法、效应量与不确定性 |
| `ml` | [research-paper-writing](https://github.com/Master-cai/Research-Paper-Writing-Skills/tree/77e7c2c1ba06f7d71844873147665437a03aac1b/research-paper-writing) | 机器学习论文的贡献与实验叙事 |
| `science` | [nature-writing](https://github.com/Yuan1z0825/nature-skills/tree/f8896bc3cd762aedb1cd5297174574ea9e36da18/skills/nature-writing) | 面向跨学科读者的科学论证 |
| `cite` | [ieee-citation](https://github.com/CloudWave818/ieee-skills/tree/ee30fda73e76b93ede86c07b90bcd09319a50f16/skills/ieee-citation) | 正文引用与参考文献的对应关系 |
| `referee` | [nature-reviewer](https://github.com/Yuan1z0825/nature-skills/tree/f8896bc3cd762aedb1cd5297174574ea9e36da18/skills/nature-reviewer) | 研究意义、证据范围与局限评估 |
| `reply` | [ieee-response](https://github.com/CloudWave818/ieee-skills/tree/ee30fda73e76b93ede86c07b90bcd09319a50f16/skills/ieee-response) | 审稿意见与改动位置逐条对应 |
| `polish` | [ieee-polishing](https://github.com/CloudWave818/ieee-skills/tree/ee30fda73e76b93ede86c07b90bcd09319a50f16/skills/ieee-polishing) | 工程英语与技术术语校订 |
| `edit` | [anti-defensive-writing](https://github.com/Kiterlin/anti-defensive-writing/tree/f516147d017a3fe43ae99192cb89d8261b0c8679/skill/anti-defensive-writing) | 删减冗余辩解，保留必要限定 |
| `latex` | [ieee-latex](https://github.com/CloudWave818/ieee-skills/tree/ee30fda73e76b93ede86c07b90bcd09319a50f16/skills/ieee-latex) | IEEE 模板、公式与引用排版 |

这些交付物是协作约定。引擎只检查已登记的文件和关系，不会自动评定稿件质量。`lite` 的 `next` 每次最多显示两项，可用 `next --include S1` 临时纳入任务。它不限制 Codex 实际读取的技能数量。

**按交付目标选择入口**

- 已有三篇论文，只做方法对比表：`$ars-research-kit 轻量模式，直接使用附件，标注原文页码。不联网，不建库。`
- 已有实验，要准备投稿：`$ars-research-kit 完整模式，先核对实验配置与主要指标，再按 IEEE 双栏要求出图。不要重做已核实的文献表。`

## 可运行示例

从仓库根目录进入尚未运行过的[示例目录](examples/ber)。脚本生成两行**演示数据**，没有进行实际信道仿真。

```sh
cd examples/ber
ars-research-kit init full
ars-research-kit engine task E1 experiment baseline --input compare.py --out baseline.csv
ars-research-kit engine task E2 experiment candidate --input compare.py --out candidate.csv
ars-research-kit engine run E1 baseline.json
ars-research-kit engine run E2 candidate.json
ars-research-kit engine metric M1 metric.json
ars-research-kit engine trace M1
```

在 15 dB 条件下，误码率从 0.1000 降至 0.0764，相对下降 **23.6%**，绝对下降 **2.36 个百分点**。[指标定义](examples/ber/metric.json)指定筛选条件、计算方式和引用位置。追溯结果列出两组实验的版本和原始 CSV 行列。

### 让引擎找出过期结论

继续在同一目录运行。用 `{M1}` 将摘要中的数字绑定到指标，然后把改进实验重新打开。

```sh
ars-research-kit engine task C1 claim "At 15 dB, BER fell by {M1}" --needs M1
ars-research-kit engine assess C1 verified --at Abstract --reason "Checked both synthetic rows at 15 dB"
ars-research-kit engine reopen E2 review
ars-research-kit engine check
ars-research-kit next
```

此处 `engine check` **预期返回 1**。下表是本例运行后的状态摘要。

| 编号 | 状态 | 依据 |
| --- | --- | --- |
| E1 基线 | `done` | 输入和运行记录未变 |
| E2 改进实验 | `ready` | 已明确要求重新检查 |
| M1 相对降幅 | `stale` | E2 的版本已变，原来的 23.6% 不能继续引用 |
| C1 摘要结论 | `stale` | 直接依赖 M1 |

`next` 只返回 **E2**。重跑 E2 后，用 `engine metric M1` 重新计算，再复核 C1。即使数值相同，新一轮实验也有独立的版本。图表若需要一起追踪，也必须登记对 M1 的依赖。

### 文献证据走另一条路径

`source` 在指定 PDF 页或文本里匹配原文。`assess` 要求结论直接关联原文或计算指标，写作草稿本身不够。用 `--against` 登记的反证会持续保留，只有明确给出 `--resolve` 与处理依据后才能核实结论。引文存在不代表它支持你的论点。

## 维护

| 命令 | 行为 |
| --- | --- |
| `ars-research-kit doctor` | 离线对比本机安装与当前 CLI 随附版本 |
| `ars-research-kit check` | 对比 GitHub 主分支，不执行安装 |
| `ars-research-kit update` | 按已保存的档位应用主分支安装器与锁定组件 |
| `ars-research-kit uninstall` | 预览可归档的受管技能，跳过本地修改 |

以上命令管理 Codex 安装内容。更新 npm 命令本身请看[升级说明](docs/installation.md)。检查课题完整性请用 `ars-research-kit engine check`。

## 数据与边界

实验工作目录不提供安全隔离，请只运行可信脚本。分享课题前请检查日志、输入副本和原始输出。外部文献检索服务可能接收查询词。程序只追踪已登记的关联，无法自动发现稿件中的全部数字，也不能独立判断论证是否成立或脚本是否使用了所有声明参数。

[贡献指南](CONTRIBUTING.md) · [版本记录](CHANGELOG.md) · [分发及许可](NOTICE.md)
