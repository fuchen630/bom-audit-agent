"""模型兼容性验证脚本（赛事要求：至少验证一家厂商，附可复现运行记录）。

用法:
  python tests/verify_model.py

读取项目级密钥文件（.env / .env有密钥版 / .env有密钥版.example），
调用真实模型跑一轮对话式 Agent，输出结构化验证记录到 docs/模型验证记录.md 的实测部分。
不打印密钥内容。
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from ai_advisor import AIAdvisor  # noqa: E402
from conversational_agent import ConversationalAgent  # noqa: E402

SAMPLE = "\n".join([
    '{"type":"DOCHEAD","ticket":331}||{"docType":"DEVICE","uuid":"dev-u1"}|',
    '{"type":"META","ticket":331,"id":"META"}||{"title":"NE555","attributes":{"Supplier Part":"","Supplier":"","Supplier Footprint":"SOP-8-4.0mm","LCSC Part Name":"NE555"}}|',
    '{"type":"COMPONENT","ticket":332,"id":"c-u1"}||{"partId":"NE555.1"}|',
    '{"type":"ATTR","ticket":332,"id":"a1"}||{"parentId":"c-u1","key":"Device","value":"dev-u1"}|',
    '{"type":"ATTR","ticket":332,"id":"a2"}||{"parentId":"c-u1","key":"Designator","value":"U1"}|',
])


def main() -> int:
    advisor = AIAdvisor()
    if not advisor.available:
        print("未检测到有效密钥，请在项目根目录配置 .env（见 .env.example）")
        return 1

    with tempfile.NamedTemporaryFile("w", suffix=".esch2", encoding="utf-8", delete=False) as f:
        f.write(SAMPLE)
        tmp = f.name
    ag = ConversationalAgent(advisor)
    load_msg = ag.load(tmp)
    Path(tmp).unlink()

    # 最小连通测试
    ping = advisor._chat("你是硬件BOM审查助手，用一句话回答", "一句话说明什么是立创编号？")
    # 对话式 Agent 两轮
    a1 = ag.ask("这块板能不能直接下单？")
    a2 = ag.ask("U1 缺料，帮我找国产替代")

    print("模型:", advisor.model, "| 端点:", advisor.base_url)
    print(load_msg)
    print("\n[连通测试]", ping)
    print("\n[轮1] 这块板能不能直接下单？\n", a1)
    print("\n[轮2] U1 缺料，帮我找国产替代\n", a2)
    print("\n" + ag.decision_log())
    print("\n真实模型调用次数:", len(advisor.calls))
    return 0


if __name__ == "__main__":
    sys.exit(main())
