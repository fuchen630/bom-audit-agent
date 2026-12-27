# 嘉立创EDA BOM审查与国产替代助手

> 面向 AI Agent 赛道的对话式 BOM 可采购性审查 Agent
>
> **参赛话题：#嘉立创EDA AI生态热身赛**
> **仓库地址：https://github.com/fuchen630/bom-audit-agent**

## 一句话介绍

一个能听懂你目标的 BOM 审查 Agent：载入嘉立创EDA 工程（`.eprj3`）后，你可以用自然语言连续追问"这块板能不能直接下单""哪些料有断供风险""帮 U1 找国产替代""导出报告"，它自主规划、按需调用工具、带着上下文多轮回答。

## 立项目标

本项目面向使用嘉立创EDA 做硬件开发的个人开发者与学生群体，解决 BOM 整理耗时、料号缺失、进口料/冷门料难采购、国产替代筛选困难等痛点。

通过调用嘉立创EDA 专业版 CLI 读取 `.eprj3` 工程中的原理图元件数据，结合大模型实现：

1. **工程数据接入**：通过 CLI 打开 `.eprj3` 工程，读取原理图全部元件的位号、名称、立创编号、封装等属性，作为审查数据源；
2. **可采购性检查**：自动识别料号缺失、封装缺失、同值多料号等风险；
3. **风险解释与建议**：对每类风险给出通俗解释与具体修复建议；
4. **国产替代建议**：对进口/冷门器件给出国产替代候选并说明依据；
5. **报告输出**：输出中文审查报告（Markdown）与结构化结果（CSV/JSON）。

**赛道定位**：AI Agent 赛道（须接入大模型）。
**灵感库对应**：参考官方灵感库 #11「供应链断供替代与同源多变体工程自动重构」方向，做轻量化实现，面向个人开发者与学生场景。

## 为什么要做这个

- 学生和小团队做板子，BOM 整理、找料号、怕买到停产料，是最烦又最容易出错的环节
- 嘉立创EDA 能导出 BOM，但不做"可采购性审查"和"替代决策"
- 本项目补上这一段：从"有什么料"到"这些料能不能买、怎么买更稳"

## 技术路线

```
.eprj3 工程
    │
    ├─ 嘉立创EDA CLI (lceda-pro)
    │      ├─ openProject(uuid)        切换工程上下文
    │      ├─ getAllSchematicPagesInfo 获取图页
    │      ├─ openDocument(pageUuid)   激活图页
    │      └─ sch_PrimitiveComponent.getAll()  读取全部元件
    │
    ├─ 规则检查层（确定性）
    │      ├─ 料号缺失 / 封装缺失
    │      ├─ 同值多料号
    │      └─ 单源风险
    │
    ├─ 大模型层（AI Agent）
    │      ├─ 风险通俗解释
    │      └─ 国产替代建议（注明模型名称与版本）
    │
    └─ 输出
           ├─ 审查报告.md
           └─ 结果.csv / result.json
```

> 为何不用"导出 BOM"：实测当前 CLI 的 `getBomFile` / `getNetlistFile` 对元件未连线的工程不产出文件；直接读取元件属性（`getAll`）更稳定，也更贴合"审查"需求。

## 目录结构

```
bom-audit-agent/
├── README.md              # 本文件
├── LICENSE                # 开源许可证
├── .gitignore
├── src/                   # 核心代码
│   ├── chat.py            # 对话式 Agent 主入口（意图驱动+多轮）
│   ├── conversational_agent.py  # 意图识别/自主规划/决策分叉/上下文记忆
│   ├── agent.py           # 工具注册表 + 观察决策行动记忆循环
│   ├── ai_advisor.py      # 大模型解释与国产替代建议
│   ├── esch2_parser.py    # .esch2 源文件解析
│   ├── checker.py         # 确定性规则检查
│   └── reporter.py        # 报告输出
├── tests/                 # 测试案例（5 个可运行）
├── docs/                  # 文档
│   ├── 目标验收表.md
│   ├── 测试案例说明.md
│   ├── 立项文案.md
│   ├── Agent设计.md        # Agent 形态设计 + DSH 移植策略
│   ├── 模型验证记录.md      # 腾讯混元 Hy4.1 flash 实测记录
│   └── 演示视频分镜脚本.md  # 视频录制分镜与操作指引
└── examples/              # 演示工程（demo_ok / demo_missing）
```

## 快速开始

### 环境要求

- Python 3.10+（核心功能无需 EDA 客户端，直接解析 `.esch2` 明文）
- 如需通过 CLI 读取工程：嘉立创EDA 专业版桌面客户端 v4.1.70+，**半离线模式**
- 一个可用的大模型 API（用于后续风险解释与替代建议）

### 启动对话式 Agent（主入口）

```bash
python src/chat.py path/to/P1.esch2
# 载入后可连续追问：能不能下单 / 有哪些风险 / 找国产替代 / 导出报告 / 退出
# 或单次目标：python src/chat.py path/to/P1.esch2 --goal "哪些料要换国产？"
```

### 其他入口

```bash
# Agent 循环模式（观察→决策→行动→记忆）
python src/main.py path/to/P1.esch2 --agent --auto --md 报告.md --log 决策日志.md

# 确定性核心模式（无需 API Key，输出报告与 CSV）
python src/main.py path/to/P1.esch2 --md 报告.md --csv 清单.csv
```

### 配置大模型（AI Agent 赛道要求至少实测 1 家厂商）

**推荐项目级 `.env` 文件**（只对本项目的程序生效，不改系统环境变量、不影响其他项目、不会上传 GitHub）：

```bash
copy .env.example .env      # Windows，然后编辑 .env 填入密钥
```

`.env` 填一行即可用 DeepSeek（注册即送 500 万 token）：

```dotenv
DEEPSEEK_API_KEY=sk-xxx
```

若要实测第二家厂商（如腾讯混元 Hy4 via TokenHub，用于兼容性加分），改用：

```dotenv
LLM_BASE_URL=https://tokenhub.tencentmaas.com/v1
LLM_MODEL=hy4
LLM_API_KEY=你的TokenHub密钥
```

也兼容系统环境变量（优先级：显式入参 > 环境变量 > `.env`）。未配置时自动降级为意图→计划映射 + 本地规则，对话式 Agent 形态仍完整可跑。模型名称、版本与实测记录见 `docs/模型验证记录.md`。

### 运行全部测试案例

```bash
python tests/run_all.py
```

## 当前完成度

- ✅ `.esch2` 源文件解析器（含最终一致性判优、COMPONENT→DEVICE→META 关联）
- ✅ 确定性规则检查（料号缺失、封装缺失、非 LCSC 供应商、同值多料号）
- ✅ Markdown 报告 + CSV 输出
- ✅ **对话式 Agent**（意图驱动 + 自主规划 + 决策分叉 + 多轮上下文记忆），见 `src/chat.py`
- ✅ **Agent 循环**（7 工具注册表 + 观察/决策/行动/记忆 + 人机交互 + 决策日志）
- ✅ 大模型风险解释 + 国产替代建议（OpenAI 兼容 API，本地对照表优先，无 Key 降级）
- ✅ 5 个可运行测试案例全部通过
- ✅ 真实模型调用验证：腾讯混元 Hy4.1 flash（`hy4-flash`），见 `docs/模型验证记录.md`
- ⏳ 待开发：演示视频、多模型横向验证（兼容性加分）、DSH 插件移植评估

## 测试案例

项目须包含至少 3 个可运行的测试案例，详见 [docs/测试案例说明.md](docs/测试案例说明.md)。

## Agent 形态

项目按 AI Agent 赛道设计，核心是**对话式 Agent**：用户用自然语言提目标，Agent 识别意图、自主规划工具组合、按问题分叉决策，并带着同一份工程上下文多轮对话，而非一次性脚本。详见 [docs/Agent设计.md](docs/Agent设计.md)。

未来视完成度与时间，评估是否移植为 DSH（DeepSeek Harness）插件——DSH 是赛事认可的 Agent 平台之一。

## 开发记录

真实、连续的开发记录是本赛事的硬性要求。本仓库的 [commit 历史](https://github.com/fuchen630/bom-audit-agent/commits/main) 即为开发过程证据，以下为对应摘要：

| 日期 | Commit | 进展 |
|---|---|---|
| 2026-12-18 | `fed9eb2` | 初始化仓库，确立立项目标、验收表与测试规划 |
| 2026-12-19 | `698fc4b` | 补充 Agent 设计：四步循环、工具注册表、DSH 移植双轨策略 |
| 2026-12-23 | `b7c13d0` | 实现核心功能：`.esch2` 解析器、规则检查、报告输出与 3 个测试案例 |
| 2026-12-26 | `875f225` | 补充公开仓库地址到立项文案与 README |
| 2026-12-27 | `f017707` | 实现 Agent 模式：大模型解释、国产替代建议、观察-决策-行动-记忆循环与决策日志 |
| 2026-12-27 | `19d8021` | 按赛事要求将项目名称精简至 19 字符（≤30 上限） |
| 2026-12-27 | `1d5bfb3` | 补全 README 开发记录，与 commit 历史一一对应 |
| 2026-12-27 | `3bd530c` | 向 AI Agent 赛道靠拢：意图驱动 + 决策分叉 + 多轮对话 Agent，测试案例增至 5 个 |
| 2026-12-27 | `39c1c12` | 支持项目级 `.env` 配置密钥，避免污染系统环境变量 |
| 2026-12-27 | `b7e42ca` | 收紧 `.env*` 忽略规则，兼容自定义密钥文件名 |
| 2026-12-27 | `829ef04` | `load_dotenv` 跳过占位符值，避免模板内容误触发 API 调用 |
| 2026-12-27 | `0d779b1` | 完成腾讯混元 Hy4.1 flash 真实模型验证，新增 `docs/模型验证记录.md` 与 `tests/verify_model.py` |
| 2026-12-27 | `0db266f` | `AIAdvisor` 新增 offline 开关，保证单元测试确定性不依赖密钥 |
| 2026-12-27 | `bc5982c` | 新增演示视频分镜脚本与两个可复现演示工程 |
| 2026-12-27 | `c055076` | 放行 `examples/` 演示工程入库 |

后续开发将持续在此追加，并与 commit 历史保持同步。

## 许可证

见 [LICENSE](LICENSE)。参赛作品知识产权归创作者所有，授权主办方按赛事规则用于宣传展示。
