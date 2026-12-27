"""测试案例 6：教学向差异化 —— 验证术语科普与学习提示。

离线确定性运行，不依赖模型密钥。
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from conversational_agent import ConversationalAgent  # noqa: E402
from ai_advisor import AIAdvisor  # noqa: E402
from teacher import GLOSSARY  # noqa: E402

SAMPLE = "\n".join([
    '{"type":"DOCHEAD","ticket":331}||{"docType":"DEVICE","uuid":"dev-u1"}|',
    '{"type":"META","ticket":331,"id":"META"}||{"title":"NE555","attributes":{"Supplier Part":"","Supplier":"","Supplier Footprint":"SOP-8-4.0mm","LCSC Part Name":"NE555"}}|',
    '{"type":"COMPONENT","ticket":332,"id":"c-u1"}||{"partId":"NE555.1"}|',
    '{"type":"ATTR","ticket":332,"id":"a1"}||{"parentId":"c-u1","key":"Device","value":"dev-u1"}|',
    '{"type":"ATTR","ticket":332,"id":"a2"}||{"parentId":"c-u1","key":"Designator","value":"U1"}|',
])


def run() -> bool:
    assert len(GLOSSARY) >= 8, "术语库应覆盖常见采购术语"
    with tempfile.NamedTemporaryFile("w", suffix=".esch2", encoding="utf-8", delete=False) as f:
        f.write(SAMPLE)
        tmp = f.name
    ag = ConversationalAgent(AIAdvisor(offline=True))
    ag.load(tmp)
    Path(tmp).unlink()

    a1 = ag.ask("什么是立创编号？")
    a2 = ag.ask("这块板能不能直接下单？")
    log = ag.decision_log()

    print("术语科普:", a1[:100], "...")
    print("风险+学习提示:", a2[:120], "...")

    assert ag.history[0].intent == "teach", "术语问题应识别为 teach"
    assert "术语科普" in a1 and "C 开头" in a1, "应给出术语科普"
    assert "学习提示" in a1 and "学习提示" in a2, "应附带学习提示"
    assert "`teach`" in log
    print("✅ 测试案例 6 通过")
    return True


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
