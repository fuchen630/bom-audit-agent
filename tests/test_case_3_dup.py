"""测试案例 3：同值多料号 + 非 LCSC 供应商 —— 验证进阶检查。

自包含样例：两个 100nF 电容用了不同立创编号，一个器件来自非 LCSC 供应商。
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from esch2_parser import parse_esch2  # noqa: E402
from checker import check  # noqa: E402

SAMPLE = "\n".join([
    '{"type":"DOCHEAD","ticket":331}||{"docType":"DEVICE","uuid":"dev-c1"}|',
    '{"type":"META","ticket":331,"id":"META"}||{"title":"100nF","attributes":{"Supplier Part":"C14663","Supplier":"LCSC","Supplier Footprint":"0603","LCSC Part Name":"100nF"}}|',
    '{"type":"DOCHEAD","ticket":341}||{"docType":"DEVICE","uuid":"dev-c2"}|',
    '{"type":"META","ticket":341,"id":"META"}||{"title":"100nF","attributes":{"Supplier Part":"C1525","Supplier":"LCSC","Supplier Footprint":"0603","LCSC Part Name":"100nF"}}|',
    '{"type":"DOCHEAD","ticket":351}||{"docType":"DEVICE","uuid":"dev-u1"}|',
    '{"type":"META","ticket":351,"id":"META"}||{"title":"MCU","attributes":{"Supplier Part":"X123","Supplier":"OTHER","Supplier Footprint":"QFN32","LCSC Part Name":"MCU"}}|',
    '{"type":"COMPONENT","ticket":332,"id":"c1"}||{"partId":"p1"}|',
    '{"type":"ATTR","ticket":332,"id":"a1"}||{"parentId":"c1","key":"Device","value":"dev-c1"}|',
    '{"type":"ATTR","ticket":332,"id":"a2"}||{"parentId":"c1","key":"Designator","value":"C1"}|',
    '{"type":"COMPONENT","ticket":342,"id":"c2"}||{"partId":"p2"}|',
    '{"type":"ATTR","ticket":342,"id":"a3"}||{"parentId":"c2","key":"Device","value":"dev-c2"}|',
    '{"type":"ATTR","ticket":342,"id":"a4"}||{"parentId":"c2","key":"Designator","value":"C2"}|',
    '{"type":"COMPONENT","ticket":352,"id":"c3"}||{"partId":"p3"}|',
    '{"type":"ATTR","ticket":352,"id":"a5"}||{"parentId":"c3","key":"Device","value":"dev-u1"}|',
    '{"type":"ATTR","ticket":352,"id":"a6"}||{"parentId":"c3","key":"Designator","value":"U1"}|',
])


def run() -> bool:
    with tempfile.NamedTemporaryFile("w", suffix=".esch2", encoding="utf-8", delete=False) as f:
        f.write(SAMPLE)
        tmp = f.name
    result = check(parse_esch2(tmp))
    Path(tmp).unlink()

    print("统计:", result.stats)
    for i in result.issues:
        print(f"  [{i.severity}] {i.kind}: {i.message}")

    kinds = {i.kind for i in result.issues}
    assert "same_value_multi_part" in kinds, "应检出同值多料号"
    assert "non_lcsc_supplier" in kinds, "应检出非 LCSC 供应商"
    print("✅ 测试案例 3 通过")
    return True


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
