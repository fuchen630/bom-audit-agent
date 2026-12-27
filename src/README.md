# src — 核心代码

| 模块 | 职责 |
|---|---|
| `chat.py` | 对话式 Agent 主入口（支持多轮交互与 `--goal` 单次目标） |
| `conversational_agent.py` | 意图识别、自主规划、决策分叉、多轮上下文记忆 |
| `agent.py` | 7 工具注册表 + 观察-决策-行动-记忆循环 + 决策日志 |
| `teacher.py` | 教学向知识库：术语科普、学习提示、"边查边教"人设 |
| `ai_advisor.py` | 大模型接入（OpenAI 兼容、多厂商）、本地替代对照表、`.env` 读取 |
| `esch2_parser.py` | `.esch2` 原理图源文件解析（最终一致性判优 + COMPONENT→DEVICE→META 关联） |
| `checker.py` | 确定性规则检查（缺料号、缺封装、非 LCSC、同值多料号） |
| `reporter.py` | Markdown 审查报告 + CSV 清单输出 |
| `main.py` | 命令行入口（确定性核心模式 / `--agent` 循环模式） |

设计说明见 `docs/Agent设计.md`。
