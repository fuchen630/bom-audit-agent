# tests — 测试案例与验证脚本

赛事要求至少 3 个可运行测试案例，本项目提供 6 个，运行 `python tests/run_all.py`。详见 `docs/测试案例说明.md`。

| 文件 | 说明 |
|---|---|
| `test_case_1_parse.py` ~ `test_case_6_teaching.py` | 6 个确定性离线测试案例 |
| `run_all.py` | 一键运行全部案例 |
| `verify_model.py` | 单模型真实调用验证（对话式 Agent 完整流程） |
| `verify_models.py` | 多厂商兼容性矩阵验证（需配置密钥） |

> `verify_*.py` 需要项目级密钥配置（见 `.env.example`）；6 个 `test_case_*` 离线确定性运行，不依赖密钥。
