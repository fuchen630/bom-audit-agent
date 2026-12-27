"""多模型兼容性批量验证（赛事加分项：同一作品版本+同一组测试样例验证多家厂商）。

用法:
  python tests/verify_models.py

读取项目级密钥文件，对候选模型逐一跑同一组最小测试样例，输出 JSON 结果到
tests/_model_matrix.json（仅本地，含每家厂商是否通过、模型名、实际输出）。
不打印密钥内容。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from ai_advisor import AIAdvisor  # noqa: E402

# 每家厂商一个代表模型（TokenHub 聚合多家，同一密钥可测）
CANDIDATES = [
    ("腾讯混元", "hy4-flash"),
    ("腾讯混元", "hy4"),
    ("DeepSeek", "deepseek-v4.1-flash-1214"),
    ("智谱 GLM", "glm-5.4"),
    ("Kimi", "kimi-k3.1-pro"),
    ("MiniMax", "minimax-m4"),
    ("阶跃星辰", "step-5"),
]

SYSTEM = "你是硬件BOM审查助手，用一句话回答，不要编造料号。"
USER = "一句话说明什么是立创编号（Supplier Part）？"


def main() -> int:
    base = AIAdvisor()
    if not base.available:
        print("未检测到有效密钥")
        return 1

    results = []
    for vendor, model in CANDIDATES:
        adv = AIAdvisor(base_url=base.base_url, api_key=base.api_key, model=model, timeout=30)
        try:
            ans = adv._chat(SYSTEM, USER)
            ok = bool(ans) and ("立创" in ans or "C" in ans or "商城" in ans or "编号" in ans or "编码" in ans)
            results.append({"vendor": vendor, "model": model, "ok": ok, "answer": ans[:200]})
            print(f"[{'PASS' if ok else 'WARN'}] {vendor} / {model}: {ans[:90]}")
        except Exception as e:
            results.append({"vendor": vendor, "model": model, "ok": False, "error": str(e)[:200]})
            print(f"[FAIL] {vendor} / {model}: {str(e)[:120]}")

    out = Path(__file__).resolve().parent / "_model_matrix.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    passed = sorted({r["vendor"] for r in results if r["ok"]})
    print(f"\n通过厂商({len(passed)}): {', '.join(passed)}")
    print("结果已写入", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
