# Agent 设计：从"脚本感"到真正的 Agent

> 赛事是 AI Agent 赛道。本文定义如何让项目具备 Agent 形态，而非一次性脚本。
> 同时记录"未来移植到 DSH（DeepSeek Harness）"的双轨策略。

## 一、为什么需要专门设计

AI Agent 赛道接受三种形态：**独立 Agent / Agent Skill / Workflow 工作流**。
一个纯线性脚本（读工程→检查→出报告）虽然能跑，但更像工具生态赛道的"转换器"，在 Agent 赛道会显得"不够 Agent"。

官方教程明确列 DSH（DeepSeek Harness）为认可的 Agent 平台，且声明"选用任意第三方平台完全一视同仁"。

## 二、Agent 化核心：观察→决策→行动→记忆循环

不是堆框架，而是在关键环节注入"智能决策 + 人机交互"：

```
① 观察 Observe    读取工程 + 当前上下文状态
        ↓
② 决策 Decide     大模型判断下一步：调工具 / 问用户 / 结束
        ↓
③ 行动 Act        调用检查工具 / 向用户确认关键选择
        ↓
④ 记忆 Memory     结果写回上下文，进入下一轮（回到①）
        ↓
   ⑤ 结束          导出审查报告
```

**工具注册表**（Agent 可自主选择调用，而非写死流程）：

| 工具 | 作用 | 实现层级 |
|---|---|---|
| `read_bom` | 解析 .esch2 读出元件清单 | 本地代码 |
| `check_supplier` | 检查料号完整性 | 本地代码 |
| `check_footprint` | 检查封装规范性 | 本地代码 |
| `check_duplicate` | 检查同值多料号 | 本地代码 |
| `find_alternative` | 国产替代建议 | 本地对照表 + 大模型 |
| `explain_risk` | 风险大白话解释 | 大模型 |
| `export_report` | 导出 Markdown/CSV | 本地代码 |

## 三、让评审一眼看出是 Agent 的四个抓手

1. ✅ **工具注册表**：`src/agent.py` 的 `TOOLS` 字典含 7 个工具，Agent 能"选择"调用，而非写死顺序
2. ✅ **多轮决策日志**：`ReviewAgent.decision_log()` 输出每轮观察/决策/理由/结果（有 API Key 时由大模型决策）
3. ✅ **人机交互**：`run(auto_confirm=False)` 在发现风险时主动询问用户；对话式入口见 `src/chat.py`（演示视频分镜见 `docs/演示视频分镜脚本.md`）
   - "发现 N 项风险，是否继续生成 AI 解释与替代建议？"
4. ✅ **对话式 Agent 形态**：`src/conversational_agent.py` 实现意图驱动、决策分叉与多轮上下文记忆，技术路线图见 README

> 实现状态：轨道 A（自研轻量 Agent）已落地，见 `src/agent.py`、`src/conversational_agent.py`；测试案例 4、5、6 验证。

## 四、双轨策略：自研轻量 Agent vs DSH 插件

### 轨道 A：自研轻量 Agent（默认，先做）

- 一个 `while` 循环 + 工具字典 + 大模型输出"下一步调哪个工具"
- 不引入重型框架，核心代码仍是本来就要写的检查函数
- 优点：可控、起步快、不依赖外部框架
- 这是保底交付方案

### 轨道 B：移植为 DSH 插件（可选，视完成度与时间决定）

- DSH = DeepSeek Harness，DeepSeek 开源的 Agent 运行时框架，"一切皆插件"（Cordis 插件系统）
- 官方定义 `Model + Harness = Agent`，支持近 40 家模型提供方
- 赛事页把它列为认可的 Agent 平台，与 Claude Code、WorkBuddy 等一视同仁
- 做成 DSH 插件 = 天然 "Agent Skill" 形态，评审认知成本最低，还能借用 DSH 的模型生态

### 移植触发条件（满足才做，避免本末倒置）

**内核优先原则**：先把 BOM 审查逻辑跑通（.esch2 解析 + 规则检查），再考虑包装。内核没做好，外壳再漂亮也没用。

满足以下**全部**条件才移植：

- [ ] 核心功能已跑通：能读工程、能检查、能出报告
- [ ] 至少 2 个测试案例通过
- [ ] 剩余时间 > 30 小时
- [ ] DSH 插件开发文档已确认（Cordis 插件 API）

若不满足，用轨道 A 交付——完全够用，不扣分。

### 移植时的做法

- 把 `read_bom` / `check_*` / `find_alternative` 等函数注册为 DSH 工具/插件
- Agent 循环与调度交给 DSH，本项目只提供"领域能力"
- README 补充"作为 DSH 插件运行"的说明与演示

## 五、当前决策

- **现在**：按轨道 A 起步，先跑通核心逻辑
- **待定**：核心跑通后，按第四节触发条件评估是否移植 DSH
- 无论哪条轨道，Agent 化的四个抓手（工具注册表/决策日志/人机交互/架构图）都要具备
