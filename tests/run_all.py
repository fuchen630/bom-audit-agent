"""一键运行全部测试案例。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_case_1_parse  # noqa: E402
import test_case_2_missing  # noqa: E402
import test_case_3_dup  # noqa: E402
import test_case_4_agent  # noqa: E402
import test_case_5_conversational  # noqa: E402
import test_case_6_teaching  # noqa: E402


def main() -> int:
    cases = [
        ("案例1 正常工程解析", lambda: test_case_1_parse.run(None)),
        ("案例2 缺料缺封装", test_case_2_missing.run),
        ("案例3 同值多料号/非LCSC", test_case_3_dup.run),
        ("案例4 Agent循环与工具注册表", test_case_4_agent.run),
        ("案例5 对话式Agent意图驱动与多轮记忆", test_case_5_conversational.run),
        ("案例6 教学向术语科普与学习提示", test_case_6_teaching.run),
    ]
    print("=" * 50)
    for name, fn in cases:
        print(f"\n>>> {name}")
        try:
            ok = fn()
        except Exception as e:
            print(f"❌ {name} 异常: {e}")
            ok = False
        if not ok:
            print("\n有测试失败")
            return 1
    print("\n" + "=" * 50)
    print("✅ 全部 6 个测试案例通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
