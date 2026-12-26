"""审查 Agent：观察→决策→行动→记忆循环 + 工具注册表 + 人机交互。

这是"AI Agent 赛道"的核心形态，区别于一次性脚本：
  - 工具注册表：能力拆成独立工具，Agent 自主选择调用哪个、什么顺序
  - 决策循环：大模型（或规则策略）决定下一步行动，可多轮
  - 人机交互：发现关键风险时主动询问用户，用户可介入
  - 记忆与决策日志：每轮结果写回上下文，保留完整决策日志作为评审证据

无 API Key 时，用确定性策略驱动同一套循环（降级模式），保证离线可跑通。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from esch2_parser import Component, parse_esch2
from checker import CheckResult, Issue, check
from ai_advisor import AIAdvisor
from reporter import to_markdown, to_csv


@dataclass
class Step:
    """一轮决策-行动记录。"""
    round: int
    observation: str
    decision: str          # 选择的工具名
    reason: str            # 决策理由
    action_result: str


@dataclass
class AgentState:
    """Agent 记忆：跨轮保持的上下文。"""
    esch2_path: str = ""
    components: list[Component] = field(default_factory=list)
    check_result: CheckResult | None = None
    explanations: list[str] = field(default_factory=list)
    alternatives: list[dict[str, Any]] = field(default_factory=list)
    user_confirmed: bool = False
    report_md: str = ""
    steps: list[Step] = field(default_factory=list)


# 工具注册表：name -> (说明, 执行函数)
# 执行函数签名: (state, advisor, interact) -> str
ToolFn = Callable[[AgentState, AIAdvisor, Callable[[str], bool]], str]
TOOLS: dict[str, tuple[str, ToolFn]] = {}


def tool(name: str, desc: str) -> Callable[[ToolFn], ToolFn]:
    """装饰器：把函数注册为一个 Agent 工具。"""
    def deco(fn: ToolFn) -> ToolFn:
        TOOLS[name] = (desc, fn)
        return fn
    return deco


# ---------- 具体工具实现 ----------

@tool("read_bom", "解析 .esch2 读取元件清单")
def _read_bom(state: AgentState, advisor: AIAdvisor, interact: Callable[[str], bool]) -> str:
    state.components = parse_esch2(state.esch2_path)
    return f"读取到 {len(state.components)} 条元件记录"


@tool("check_supplier", "检查料号完整性")
def _check_supplier(state: AgentState, advisor: AIAdvisor, interact: Callable[[str], bool]) -> str:
    r = check(state.components)
    state.check_result = r
    n = sum(1 for i in r.issues if i.kind == "missing_supplier_part")
    return f"检出 {n} 个元件缺立创编号"


@tool("check_footprint", "检查封装规范性")
def _check_footprint(state: AgentState, advisor: AIAdvisor, interact: Callable[[str], bool]) -> str:
    r = state.check_result or check(state.components)
    state.check_result = r
    n = sum(1 for i in r.issues if i.kind == "missing_footprint")
    return f"检出 {n} 个元件缺封装"


@tool("check_duplicate", "检查同值多料号与非 LCSC 供应商")
def _check_duplicate(state: AgentState, advisor: AIAdvisor, interact: Callable[[str], bool]) -> str:
    r = state.check_result or check(state.components)
    state.check_result = r
    n = sum(1 for i in r.issues if i.kind in ("same_value_multi_part", "non_lcsc_supplier"))
    return f"检出 {n} 项料号一致性/供应商风险"


@tool("explain_risk", "用大模型把风险解释成大白话")
def _explain_risk(state: AgentState, advisor: AIAdvisor, interact: Callable[[str], bool]) -> str:
    r = state.check_result
    if not r:
        return "尚无检查结果"
    state.explanations = [advisor.explain_issue(i.message) for i in r.issues] if r.issues else ["无风险需解释"]
    return f"生成 {len(state.explanations)} 条风险解释（模型：{advisor.model if advisor.available else '本地降级'}）"


@tool("find_alternative", "为缺料/异常元件给出国产替代建议")
def _find_alternative(state: AgentState, advisor: AIAdvisor, interact: Callable[[str], bool]) -> str:
    r = state.check_result
    if not r:
        return "尚无检查结果"
    targets = [c for c in r.components
               if not c.supplier_part.strip() or (c.supplier and c.supplier.upper() != "LCSC")]
    state.alternatives = [advisor.find_alternative(c.device_title or c.part_id, c.supplier_part) for c in targets]
    return f"为 {len(state.alternatives)} 个元件生成替代建议"


@tool("export_report", "导出中文审查报告")
def _export_report(state: AgentState, advisor: AIAdvisor, interact: Callable[[str], bool]) -> str:
    r = state.check_result or check(state.components)
    md = to_markdown(r, project_name=Path(state.esch2_path).parent.name)
    # 把 AI 解释与替代建议附到报告末尾
    extra = []
    real_explanations = [e for e in state.explanations if e != "无风险需解释"]
    if real_explanations:
        extra += ["", "## AI 风险解释", ""]
        extra += [f"- {e}" for e in real_explanations]
    if state.alternatives:
        extra += ["", "## 国产替代建议", ""]
        for a in state.alternatives:
            cands = "；".join(f"{c['part']} {c['name']}" for c in a.get("candidates", []))
            extra.append(f"- {a['device_name']}：{cands or a.get('note', '见说明')}")
    if extra:
        md = md.replace("\n---\n", "\n" + "\n".join(extra) + "\n\n---\n", 1)
    state.report_md = md
    return f"报告已生成（{len(md)} 字符）"


# ---------- 决策策略 ----------

# 降级模式（无 API Key）的标准工具序列
FALLBACK_PLAN = [
    "read_bom", "check_supplier", "check_footprint", "check_duplicate",
    "explain_risk", "find_alternative", "export_report",
]


class ReviewAgent:
    def __init__(self, advisor: AIAdvisor | None = None) -> None:
        self.advisor = advisor or AIAdvisor()
        self.state = AgentState()
        self.interact: Callable[[str], bool] = lambda q: True  # 默认自动确认

    def _decide_with_llm(self, state: AgentState, done: set[str]) -> tuple[str, str]:
        """让大模型从工具注册表里选下一个工具。"""
        tool_list = "\n".join(f"- {name}: {desc}" for name, (desc, _) in TOOLS.items())
        done_str = ", ".join(sorted(done)) or "无"
        system = (
            "你是 BOM 审查 Agent。只能从下列工具中选择一个作为下一步，输出 JSON："
            '{"tool": "工具名", "reason": "简短理由"}。不要输出其它内容。\n' + tool_list
        )
        user = f"已执行工具：{done_str}\n当前检查结果：{state.check_result.stats if state.check_result else '无'}\n下一步应调用哪个工具？"
        raw = self.advisor._chat(system, user)
        try:
            obj = json.loads(raw.strip().strip("```json").strip().strip("```"))
            name, reason = obj.get("tool", ""), obj.get("reason", "")
        except (json.JSONDecodeError, AttributeError):
            name, reason = "", raw[:120]
        if name not in TOOLS or name in done:
            for candidate in FALLBACK_PLAN:
                if candidate not in done:
                    return candidate, "模型选择不可用，回退到标准流程"
            return "", "全部工具已完成"
        return name, reason

    def run(self, esch2_path: str, auto_confirm: bool = False) -> AgentState:
        """运行 Agent 循环到结束。"""
        self.state = AgentState(esch2_path=esch2_path)
        state = self.state
        if not auto_confirm:
            def ask(question: str) -> bool:
                try:
                    return input(f"[Agent 提问] {question} [y/N]: ").strip().lower() in ("y", "yes", "是")
                except EOFError:
                    return False
            self.interact = ask
        else:
            self.interact = lambda q: True

        done: set[str] = set()
        rnd = 0
        max_rounds = len(TOOLS) + 3

        while rnd < max_rounds:
            rnd += 1
            # 观察
            if state.check_result:
                observation = f"已读 {state.check_result.stats['real_components']} 元件，{state.check_result.stats['issue_count']} 个问题"
            else:
                observation = "尚未读取工程"

            # 决策
            if self.advisor.available:
                decision, reason = self._decide_with_llm(state, done)
                if not decision:
                    break
            else:
                remaining = [t for t in FALLBACK_PLAN if t not in done]
                if not remaining:
                    break
                decision = remaining[0]
                reason = "本地策略：按标准审查流程依次执行"

            # 人机交互：检查完成后，询问是否深入分析
            if decision in ("explain_risk", "find_alternative") and state.check_result \
                    and state.check_result.issues and not auto_confirm \
                    and state.check_result.stats["issue_count"] > 0 and not state.user_confirmed:
                q = f"发现 {state.check_result.stats['issue_count']} 项风险，是否继续生成 AI 解释与替代建议？"
                state.user_confirmed = self.interact(q)
                if not state.user_confirmed:
                    decision, reason = "export_report", "用户选择跳过深入分析，直接导出报告"

            # 行动
            result = TOOLS[decision][1](state, self.advisor, self.interact)
            done.add(decision)
            state.steps.append(Step(round=rnd, observation=observation,
                                    decision=decision, reason=reason, action_result=result))

            if decision == "export_report":
                break

        return state

    def decision_log(self) -> str:
        """输出可读的多轮决策日志（评审证据）。"""
        lines = ["# Agent 决策日志", "", "| 轮次 | 观察 | 决策工具 | 理由 | 结果 |", "|---|---|---|---|---|"]
        for s in self.state.steps:
            lines.append(f"| {s.round} | {s.observation} | `{s.decision}` | {s.reason} | {s.action_result} |")
        lines += ["", f"模型：{self.advisor.model if self.advisor.available else '本地降级模式（无 API Key）'}"]
        return "\n".join(lines)
