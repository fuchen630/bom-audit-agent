"""测试案例 5：对话式 Agent —— 验证意图驱动、决策分叉与多轮上下文记忆。

断言：
  - 不同意图走不同工具计划（决策分叉，非固定顺序）
  - 多轮对话共享已加载工程记忆（read_bom 复用记忆）
  - 决策日志逐轮记录目标/意图/工具调用
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from conversational_agent import ConversationalAgent  # noqa: E402
from ai_advisor import AIAdvisor  # noqa: E402

SAMPLE = "\n".join([
    '{"type":"DOCHEAD","ticket":331}||{"docType":"DEVICE","uuid":"dev-u1"}|',
    '{"type":"META","ticket":331,"id":"META"}||{"title":"NE555","attributes":{"Supplier Part":"","Supplier":"","Supplier Footprint":"SOP-8-4.0mm","LCSC Part Name":"NE555"}}|',
    '{"type":"COMPONENT","ticket":332,"id":"c-u1"}||{"partId":"NE555.1"}|',
    '{"type":"ATTR","ticket":332,"id":"a1"}||{"parentId":"c-u1","key":"Device","value":"dev-u1"}|',
    '{"type":"ATTR","ticket":332,"id":"a2"}||{"parentId":"c-u1","key":"Designator","value":"U1"}|',
])


def run() -> bool:
    with tempfile.NamedTemporaryFile("w", suffix=".esch2", encoding="utf-8", delete=False) as f:
        f.write(SAMPLE)
        tmp = f.name
    ag = ConversationalAgent(AIAdvisor(offline=True))
    load_msg = ag.load(tmp)
    Path(tmp).unlink()

    a1 = ag.ask("这块板能不能直接下单？")
    a2 = ag.ask("U1 缺料，帮我找国产替代")
    a3 = ag.ask("导出报告")
    log = ag.decision_log()

    print(load_msg)
    print("轮1（能否下单）:", a1)
    print("轮2（找替代）:", a2[:120], "...")
    print("轮3（导出）:", a3)
    print(log)

    assert len(ag.history) == 3
    assert ag.history[0].intent == "purchasability", f"轮1意图应为purchasability，实际{ag.history[0].intent}"
    assert ag.history[1].intent == "alternatives", f"轮2意图应为alternatives，实际{ag.history[1].intent}"
    assert ag.history[2].intent == "export", f"轮3意图应为export，实际{ag.history[2].intent}"
    # 决策分叉：不同意图的工具计划不同
    assert ag.history[0].plan != ag.history[2].plan, "不同意图应产生不同工具计划"
    # 多轮记忆复用：后续轮次不应重复 read_bom
    assert all("复用记忆" in t.plan or "read_bom" not in t.plan for t in ag.history[1:]), "后续轮次应复用记忆"
    assert "C7950" in a2 or "C504549" in a2, "替代建议应命中本地对照表"
    assert "| 轮次 |" in log
    print("✅ 测试案例 5 通过")
    return True


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
