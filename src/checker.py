"""BOM 可采购性规则检查（确定性，本地代码，100% 准确）。

检查项：
  - 料号缺失（无 Supplier Part / 立创编号）
  - 封装缺失（无 Supplier Footprint）
  - 非 LCSC 供应商 / 数据来源可疑
  - 同值多料号（相同器件名称却用不同立创编号）
  - 图框占位符过滤（无位号的标题块等非真实元件）
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from esch2_parser import Component


@dataclass
class Issue:
    kind: str          # 问题类型
    severity: str      # high / medium / low
    designator: str    # 位号
    message: str       # 中文说明
    detail: dict[str, Any] = field(default_factory=dict)


@dataclass
class CheckResult:
    components: list[Component]
    issues: list[Issue]
    stats: dict[str, int]

    def to_dict(self) -> dict[str, Any]:
        return {
            "stats": self.stats,
            "issues": [{"kind": i.kind, "severity": i.severity,
                        "designator": i.designator, "message": i.message}
                       for i in self.issues],
            "components": [c.to_dict() for c in self.components],
        }


def is_real_component(c: Component) -> bool:
    """过滤图框/标题块等非真实元件：真实元件应有位号（如 U1/R1/C1）。"""
    return bool(c.designator and c.designator.strip() and c.designator.strip() != "U?")


def check(components: list[Component]) -> CheckResult:
    """执行全部确定性检查。"""
    real = [c for c in components if is_real_component(c)]
    issues: list[Issue] = []

    # 1. 料号缺失
    no_part = [c for c in real if not c.supplier_part.strip()]
    for c in no_part:
        issues.append(Issue(
            kind="missing_supplier_part", severity="high",
            designator=c.designator,
            message=f"{c.designator} 缺少立创编号（Supplier Part），无法直接下单采购",
        ))

    # 2. 封装缺失
    no_fp = [c for c in real if not c.supplier_footprint.strip()]
    for c in no_fp:
        issues.append(Issue(
            kind="missing_footprint", severity="medium",
            designator=c.designator,
            message=f"{c.designator} 缺少贴片封装信息（Supplier Footprint），需确认能否贴装",
        ))

    # 3. 供应商异常（非 LCSC 或空）
    bad_supplier = [c for c in real if c.supplier_part.strip() and c.supplier.strip().upper() != "LCSC"]
    for c in bad_supplier:
        issues.append(Issue(
            kind="non_lcsc_supplier", severity="low",
            designator=c.designator,
            message=f"{c.designator} 供应商为 {c.supplier or '(空)'}，非立创商城现货，交期与采购需额外确认",
        ))

    # 4. 同值多料号：相同器件名称/型号却对应不同立创编号
    by_name: dict[str, set[str]] = {}
    for c in real:
        key = (c.lcsc_part_name or c.device_title or c.manufacturer_part).strip()
        if key and c.supplier_part.strip():
            by_name.setdefault(key, set()).add(c.supplier_part.strip())
    for name, parts in by_name.items():
        if len(parts) > 1:
            issues.append(Issue(
                kind="same_value_multi_part", severity="low",
                designator="",
                message=f"器件「{name}」使用了多个立创编号：{', '.join(sorted(parts))}，可考虑合并降本",
                detail={"name": name, "parts": sorted(parts)},
            ))

    stats = {
        "raw_components": len(components),
        "real_components": len(real),
        "with_supplier_part": len(real) - len(no_part),
        "with_footprint": len(real) - len(no_fp),
        "issue_count": len(issues),
    }
    return CheckResult(components=real, issues=issues, stats=stats)


if __name__ == "__main__":
    import sys
    from esch2_parser import parse_esch2
    if len(sys.argv) < 2:
        print("用法: python checker.py <file.esch2>")
        sys.exit(1)
    r = check(parse_esch2(sys.argv[1]))
    print("统计:", r.stats)
    print("问题:")
    for i in r.issues:
        print(f"  [{i.severity}] {i.kind}: {i.message}")
