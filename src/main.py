"""BOM 可采购性审查助手 — 命令行入口。

两种模式：
  - 默认（确定性核心）：解析 .esch2 → 规则检查 → 报告，无需 API Key
  - --agent（Agent 模式）：观察→决策→行动→记忆循环，含大模型解释/替代建议与人机交互

用法:
  python src/main.py <file.esch2> [--md 报告.md] [--csv 清单.csv]
  python src/main.py <file.esch2> --agent [--auto] [--md 报告.md] [--log 决策日志.md]

大模型配置（仅 --agent 模式需要，绝不写入代码）：
  set DEEPSEEK_API_KEY=sk-xxx        # Windows
  # 可选：LLM_BASE_URL / LLM_MODEL（默认 DeepSeek）
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from esch2_parser import parse_esch2  # noqa: E402
from checker import check  # noqa: E402
from reporter import to_markdown, to_csv  # noqa: E402
from ai_advisor import AIAdvisor  # noqa: E402
from agent import ReviewAgent  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="BOM 可采购性审查助手")
    ap.add_argument("esch2", help=".esch2 原理图源文件路径")
    ap.add_argument("--agent", action="store_true", help="启用 Agent 循环模式")
    ap.add_argument("--auto", action="store_true", help="Agent 模式自动确认，不询问用户")
    ap.add_argument("--md", help="输出 Markdown 报告路径")
    ap.add_argument("--csv", help="输出 CSV 清单路径")
    ap.add_argument("--log", help="输出 Agent 决策日志路径（--agent 模式）")
    args = ap.parse_args()

    if args.agent:
        ag = ReviewAgent(AIAdvisor())
        state = ag.run(args.esch2, auto_confirm=args.auto)
        print(state.report_md)
        print("\n" + "=" * 50 + "\n")
        print(ag.decision_log())
        if args.md:
            Path(args.md).write_text(state.report_md, encoding="utf-8")
        if args.log:
            Path(args.log).write_text(ag.decision_log(), encoding="utf-8")
        return 0

    # 确定性核心模式
    comps = parse_esch2(args.esch2)
    result = check(comps)
    md = to_markdown(result, project_name=Path(args.esch2).parent.name)
    print(md)
    if args.md:
        Path(args.md).write_text(md, encoding="utf-8")
    if args.csv:
        to_csv(result, args.csv)
    return 0


if __name__ == "__main__":
    sys.exit(main())
