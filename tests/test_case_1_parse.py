"""测试案例 1：解析真实 .esch2 工程，验证元件清单与采购属性读取正确。

用法: python tests/test_case_1_parse.py [esch2路径]
不传路径时，使用内置的最小样例数据（自包含，便于评委复现）。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from esch2_parser import parse_esch2  # noqa: E402

# 最小样例：模拟从真实工程提取的关键行（含最终一致性：同 id 多行取 ticket 大者）
SAMPLE_ESCH2 = "\n".join([
    '{"type":"DOCHEAD","ticket":331}||{"docType":"DEVICE","uuid":"9399ce44a65684b6"}|',
    '{"type":"META","ticket":331,"id":"META"}||{"title":"NE555","source":"bb2944d3|0819f05c","attributes":{"Supplier Part":"C504549","Supplier":"LCSC","Supplier Footprint":"SOP-8-4.0mm","LCSC Part Name":"NE555","Manufacturer Part":"NE555"}}|',
    '{"type":"COMPONENT","ticket":332,"id":"cdb2fb6714afd9f9"}||{"partId":"NE555.1"}|',
    '{"type":"ATTR","ticket":332,"id":"a1"}||{"parentId":"cdb2fb6714afd9f9","key":"Device","value":"9399ce44a65684b6"}|',
    '{"type":"ATTR","ticket":332,"id":"a2"}||{"parentId":"cdb2fb6714afd9f9","key":"Designator","value":"U1"}|',
    # 一条旧 Designator 行（ticket 更小，应被判优丢弃）
    '{"type":"ATTR","ticket":100,"id":"a2"}||{"parentId":"cdb2fb6714afd9f9","key":"Designator","value":"U?"}|',
    # 一条独立 id 的删除标记行（空内层，验证删除逻辑，不影响 a2）
    '{"type":"ATTR","ticket":333,"id":"a3"}||{"parentId":"cdb2fb6714afd9f9","key":"Description","value":"old"}|',
    '{"type":"ATTR","ticket":334,"id":"a3"}||',
])


def run(esch2_path: str | None = None) -> bool:
    if esch2_path:
        comps = parse_esch2(esch2_path)
    else:
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".esch2", encoding="utf-8", delete=False) as f:
            f.write(SAMPLE_ESCH2)
            tmp = f.name
        comps = parse_esch2(tmp)
        Path(tmp).unlink()

    print(f"解析出 {len(comps)} 个元件")
    for c in comps:
        print(f"  {c.designator or '(无位号)':<8} {c.supplier_part or '(空)':<14} {c.supplier_footprint or '(空)'}")

    if esch2_path:
        # 真实工程：断言含已知元件 U1=NE555 且立创编号正确
        u1 = [c for c in comps if c.designator == "U1"]
        assert u1 and u1[0].supplier_part == "C504549", "真实工程 U1 应解析出 C504549"
        assert u1[0].supplier_footprint == "SOP-8-4.0mm"
    else:
        assert len(comps) == 1, f"期望 1 个元件，实际 {len(comps)}"
        c = comps[0]
        assert c.designator == "U1", f"期望位号 U1，实际 {c.designator}"
        assert c.supplier_part == "C504549", f"期望 C504549，实际 {c.supplier_part}"
        assert c.supplier_footprint == "SOP-8-4.0mm"
    print("✅ 测试案例 1 通过")
    return True


if __name__ == "__main__":
    ok = run(sys.argv[1] if len(sys.argv) > 1 else None)
    sys.exit(0 if ok else 1)
