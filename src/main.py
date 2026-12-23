"""BOM 可采购性审查助手 — 命令行入口（轨道 A：确定性核心）。

用法:
  python src/main.py <file.esch2> [--md 报告.md] [--csv 清单.csv]

后续将接入 Agent 循环与大模型解释/替代建议（见 docs/Agent设计.md）。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from esch2_parser import parse_esch2  # noqa: E402
from checker import check  # noqa: E402
from reporter import to_markdown, to_csv  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="BOM 可采购性审查")
    ap.add_argument("esch2", help=".esch2 原理图源文件路径")
    ap.add_argument("--md", help="输出 Markdown 报告路径")
    ap.add_argument("--csv", help="输出 CSV 清单路径")
    args = ap.parse_args()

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
