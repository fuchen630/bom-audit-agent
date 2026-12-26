"""对话式 Agent 交互入口（AI Agent 赛道主入口）。

用法:
  # 交互式多轮对话
  python src/chat.py path/to/P1.esch2

  # 单次目标
  python src/chat.py path/to/P1.esch2 --goal "这块板能不能直接下单？哪些料要换国产？"

对话示例:
  你: 这块板能不能直接下单？
  你: 有哪些风险？怎么修？
  你: 给缺料号的元件找国产替代
  你: 导出报告
  you: quit

模型配置（可选，用于让大模型主导规划与回答）：
  LLM_BASE_URL / LLM_API_KEY / LLM_MODEL（如腾讯混元 Hy4 via TokenHub）
  未配置时以意图→计划映射降级运行，形态仍为对话式 Agent。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_advisor import AIAdvisor  # noqa: E402
from conversational_agent import ConversationalAgent  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="BOM 审查对话式 Agent")
    ap.add_argument("esch2", help=".esch2 原理图源文件路径")
    ap.add_argument("--goal", help="单次目标；不传则进入多轮对话")
    ap.add_argument("--log", help="输出决策日志路径")
    args = ap.parse_args()

    ag = ConversationalAgent(AIAdvisor())
    print(ag.load(args.esch2))
    print("-" * 50)
    print("模型：", ag.advisor.model if ag.advisor.available else "本地降级模式（未配置 LLM_API_KEY）")
    print("可问：能不能下单 / 有哪些风险 / 找国产替代 / 导出报告 / 退出")
    print("-" * 50)

    if args.goal:
        print("你:", args.goal)
        print("Agent:", ag.ask(args.goal))
    else:
        while True:
            try:
                goal = input("你: ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not goal or goal.lower() in ("quit", "exit", "退出", "q"):
                break
            print("Agent:", ag.ask(goal))
            print("-" * 50)

    if args.log:
        Path(args.log).write_text(ag.decision_log(), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
