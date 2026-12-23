"""测试案例 2：缺料号、缺封装工程 —— 验证核心检查能准确定位。

自包含样例：3 个元件，U1 正常、R1 缺立创编号、C1 缺封装。
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from esch2_parser import parse_esch2  # noqa: E402
from checker import check  # noqa: E402

SAMPLE = "\n".join([
    '{"type":"DOCHEAD","ticket":331}||{"docType":"DEVICE","uuid":"dev-u1"}|',
    '{"type":"META","ticket":331,"id":"META"}||{"title":"NE555","attributes":{"Supplier Part":"C504549","Supplier":"LCSC","Supplier Footprint":"SOP-8-4.0mm","LCSC Part Name":"NE555"}}|',
    '{"type":"DOCHEAD","ticket":341}||{"docType":"DEVICE","uuid":"dev-r1"}|',
    '{"type":"META","ticket":341,"id":"META"}||{"title":"RES","attributes":{"Supplier Part":"","Supplier":"","Supplier Footprint":"R_0603","LCSC Part Name":"10k"}}|',
    '{"type":"DOCHEAD","ticket":351}||{"docType":"DEVICE","uuid":"dev-c1"}|',
    '{"type":"META","ticket":351,"id":"META"}||{"title":"CAP","attributes":{"Supplier Part":"C14663","Supplier":"LCSC","Supplier Footprint":"","LCSC Part Name":"100nF"}}|',
    '{"type":"COMPONENT","ticket":332,"id":"c-u1"}||{"partId":"NE555.1"}|',
    '{"type":"ATTR","ticket":332,"id":"au1"}||{"parentId":"c-u1","key":"Device","value":"dev-u1"}|',
    '{"type":"ATTR","ticket":332,"id":"au2"}||{"parentId":"c-u1","key":"Designator","value":"U1"}|',
    '{"type":"COMPONENT","ticket":342,"id":"c-r1"}||{"partId":"RES.1"}|',
    '{"type":"ATTR","ticket":342,"id":"ar1"}||{"parentId":"c-r1","key":"Device","value":"dev-r1"}|',
    '{"type":"ATTR","ticket":342,"id":"ar2"}||{"parentId":"c-r1","key":"Designator","value":"R1"}|',
    '{"type":"COMPONENT","ticket":352,"id":"c-c1"}||{"partId":"CAP.1"}|',
    '{"type":"ATTR","ticket":352,"id":"ac1"}||{"parentId":"c-c1","key":"Device","value":"dev-c1"}|',
    '{"type":"ATTR","ticket":352,"id":"ac2"}||{"parentId":"c-c1","key":"Designator","value":"C1"}|',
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

    kinds = {(i.kind, i.designator) for i in result.issues}
    assert ("missing_supplier_part", "R1") in kinds, "应检出 R1 缺立创编号"
    assert ("missing_footprint", "C1") in kinds, "应检出 C1 缺封装"
    assert ("missing_supplier_part", "U1") not in kinds, "U1 不应误报"
    assert ("missing_footprint", "U1") not in kinds, "U1 不应误报"
    print("✅ 测试案例 2 通过")
    return True


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
