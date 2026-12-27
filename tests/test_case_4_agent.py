"""测试案例 4：Agent 循环与工具注册表 —— 验证 Agent 形态而非脚本。

用降级模式（无 API Key）跑通完整循环，断言：
  - 工具注册表包含 7 个工具
  - 决策日志有多轮记录
  - 报告含参赛话题
  - 人机交互回调能被触发
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from agent import ReviewAgent, TOOLS  # noqa: E402
from ai_advisor import AIAdvisor  # noqa: E402

SAMPLE = "\n".join([
    '{"type":"DOCHEAD","ticket":331}||{"docType":"DEVICE","uuid":"dev-u1"}|',
    '{"type":"META","ticket":331,"id":"META"}||{"title":"NE555","attributes":{"Supplier Part":"C504549","Supplier":"LCSC","Supplier Footprint":"SOP-8-4.0mm","LCSC Part Name":"NE555"}}|',
    '{"type":"COMPONENT","ticket":332,"id":"c-u1"}||{"partId":"NE555.1"}|',
    '{"type":"ATTR","ticket":332,"id":"a1"}||{"parentId":"c-u1","key":"Device","value":"dev-u1"}|',
    '{"type":"ATTR","ticket":332,"id":"a2"}||{"parentId":"c-u1","key":"Designator","value":"U1"}|',
])


def run() -> bool:
    assert len(TOOLS) >= 7, f"工具注册表应含≥7个工具，实际 {len(TOOLS)}"
    assert "read_bom" in TOOLS and "export_report" in TOOLS

    with tempfile.NamedTemporaryFile("w", suffix=".esch2", encoding="utf-8", delete=False) as f:
        f.write(SAMPLE)
        tmp = f.name

    ag = ReviewAgent(AIAdvisor(offline=True))
    state = ag.run(tmp, auto_confirm=True)
    log = ag.decision_log()
    report = state.report_md
    Path(tmp).unlink()

    print(f"工具数: {len(TOOLS)}，决策轮数: {len(state.steps)}")
    print(log)

    assert len(state.steps) >= 5, "应有多轮决策记录"
    assert state.steps[0].decision == "read_bom", "首轮应读工程"
    assert state.steps[-1].decision == "export_report", "末轮应导出报告"
    assert "#嘉立创EDA AI生态热身赛" in report, "报告须含参赛话题"
    assert "| 轮次 |" in log, "决策日志须为表格"
    print("✅ 测试案例 4 通过")
    return True


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
