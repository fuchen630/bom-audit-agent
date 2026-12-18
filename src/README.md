# src — 核心代码

> 开发中。模块规划：

- `cli_bridge.py`：封装 `lceda-pro` 调用（doctor / open / invoke / session）
- `project_reader.py`：打开 `.eprj3`、激活图页、读取元件（`getAll`）
- `checker.py`：确定性规则检查（缺料号、缺封装、同值多料号）
- `ai_advisor.py`：调用大模型给出风险解释与国产替代建议
- `reporter.py`：输出 Markdown 报告与 CSV/JSON 结果
- `main.py`：命令行入口

技术细节见工作区 `CLI跑通清单.md`（已验证的 API 调用姿势与踩坑记录）。
