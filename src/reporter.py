"""审查报告输出：Markdown 中文报告 + CSV 清单。"""

from __future__ import annotations

import csv
from pathlib import Path

from checker import CheckResult


def to_markdown(result: CheckResult, project_name: str = "未命名工程") -> str:
    s = result.stats
    lines = [
        f"# BOM 可采购性审查报告 — {project_name}",
        "",
        "## 统计概览",
        "",
        "| 指标 | 数值 |",
        "|---|---|",
        f"| 原始元件记录 | {s['raw_components']} |",
        f"| 有效元件 | {s['real_components']} |",
        f"| 有立创编号 | {s['with_supplier_part']} |",
        f"| 有封装 | {s['with_footprint']} |",
        f"| 发现问题 | {s['issue_count']} |",
        "",
        "## 审查结论",
        "",
        "✅ 所有元件具备立创编号与封装，可直接采购。" if s["issue_count"] == 0
        else f"⚠️ 发现 {s['issue_count']} 项可采购性风险，详见下方清单。",
        "",
        "## 元件清单",
        "",
        "| 位号 | 立创编号 | 封装 | 器件名称 |",
        "|---|---|---|---|",
    ]
    for c in result.components:
        lines.append(f"| {c.designator} | {c.supplier_part or '—'} | "
                     f"{c.supplier_footprint or '—'} | {c.device_title or c.lcsc_part_name or '—'} |")
    lines += ["", "## 风险清单", ""]
    if not result.issues:
        lines.append("无")
    else:
        for i in result.issues:
            lines.append(f"- **[{i.severity}]** {i.message}")
    lines += ["", "---", "", "#嘉立创EDA AI生态热身赛"]
    return "\n".join(lines)


def to_csv(result: CheckResult, path: str | Path) -> None:
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["位号", "立创编号", "供应商", "封装", "器件名称", "制造商料号", "说明"])
        for c in result.components:
            w.writerow([c.designator, c.supplier_part, c.supplier, c.supplier_footprint,
                        c.device_title or c.lcsc_part_name, c.manufacturer_part, c.description])
