"""对话式审查 Agent：意图驱动 + 自主规划 + 决策分叉 + 多轮上下文记忆。

这是相对 agent.py（固定流水线）的 Agent 化升级，让项目真正靠拢 AI Agent 赛道：
  - 输入是「自然语言目标」而非「文件路径」，Agent 先理解意图、自主规划
  - 不同意图走不同工具组合（决策分叉），而非固定跑完全部工具
  - 多轮对话：工程上下文（元件/检查结果）常驻记忆，追问不重复读文件
  - 有 API Key 时由大模型主导规划与回答；无 Key 时降级为意图→计划映射，形态仍成立

与 DSH / WorkBuddy 等 Agent 宿主的 Skill 形态兼容（见 docs/Agent设计.md）。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from esch2_parser import parse_esch2
from checker import check, CheckResult, is_real_component
from ai_advisor import AIAdvisor
from reporter import to_markdown, to_csv
from agent import TOOLS
from teacher import GLOSSARY, SYSTEM_PERSONA, lookup_term, study_tip


# 意图 -> 工具计划（决策分叉：不同目标走不同路径，不是固定顺序）
INTENT_PLANS: dict[str, list[str]] = {
    "full_audit": ["read_bom", "check_supplier", "check_footprint", "check_duplicate",
                   "explain_risk", "find_alternative", "export_report"],
    "purchasability": ["read_bom", "check_supplier", "check_footprint", "export_report"],
    "alternatives": ["read_bom", "check_supplier", "find_alternative", "export_report"],
    "risk_explain": ["read_bom", "check_supplier", "check_footprint", "check_duplicate", "explain_risk"],
    "export": ["read_bom", "check_supplier", "check_footprint", "check_duplicate", "export_report"],
    "teach": [],  # 术语科普/选型教学：直接用本地知识库或模型回答，不调检查工具
    "chat": [],   # 纯追问：直接用记忆回答，不调工具
}

INTENT_KEYWORDS: dict[str, list[str]] = {
    "teach": ["什么是", "什么意思", "教我", "科普", "新手", "为什么需要", "怎么选", "区别", "入门", "术语"],
    "alternatives": ["替代", "国产", "换料", "断供", "停产", "找料", "替换"],
    "purchasability": ["下单", "能不能买", "能否采购", "可采购", "现货", "齐不齐", "打样"],
    "risk_explain": ["为什么", "解释", "风险", "问题", "哪里", "怎么修"],
    "export": ["导出", "报告", "清单", "csv", "bom表"],
    "full_audit": ["全面", "审查", "体检", "检查一遍", "完整", "打样", "全检"],
}


@dataclass
class Turn:
    """一轮对话记录（决策日志的一部分）。"""
    user_goal: str
    intent: str
    plan: list[str]
    answer: str


class ConversationalAgent:
    """对话式审查 Agent。"""

    def __init__(self, advisor: AIAdvisor | None = None) -> None:
        self.advisor = advisor or AIAdvisor()
        self.esch2_path: str = ""
        self.components: list[Any] = []
        self.check_result: CheckResult | None = None
        self.report_md: str = ""
        self.history: list[Turn] = []
        self._last_plan: list[str] = []

    def load(self, esch2_path: str) -> str:
        """加载工程到记忆（只解析一次，后续追问复用）。"""
        self.esch2_path = esch2_path
        self.components = parse_esch2(esch2_path)
        self.check_result = check(self.components)
        n = self.check_result.stats["real_components"]
        return f"已载入工程：{Path(esch2_path).parent.name}，{n} 个有效元件，{self.check_result.stats['issue_count']} 项风险"

    def _classify_intent(self, goal: str) -> str:
        """意图识别：有模型时让模型判别，无模型时用关键词。"""
        if self.advisor.available:
            opts = ", ".join(INTENT_PLANS.keys())
            system = (
                "你是意图分类器。把用户目标归入以下类别之一，只输出类别名：\n"
                f"{opts}\n"
                "含义：full_audit=全面审查，purchasability=能否下单，alternatives=找替代料，"
                "risk_explain=解释风险，export=导出报告，chat=基于已有结果追问"
            )
            try:
                raw = self.advisor._chat(system, goal).strip().strip("`\"' ")
                for key in INTENT_PLANS:
                    if raw.startswith(key):
                        return key
            except RuntimeError:
                pass
        # 关键词降级
        for intent, kws in INTENT_KEYWORDS.items():
            if any(k in goal for k in kws):
                return intent
        return "chat" if self.check_result else "full_audit"

    def _plan(self, intent: str, goal: str) -> list[str]:
        """自主规划：模型主导或按意图计划表分叉。"""
        base = list(INTENT_PLANS.get(intent, []))
        if self.advisor.available and base:
            system = (
                "你是任务规划器。从下列工具中选择下一步要调用的工具名，用 JSON 输出 "
                '{"tools": ["工具1", ...]}，可按需要增减或调整顺序，不要输出其它内容。\n'
                + "\n".join(f"- {n}: {d}" for n, (d, _) in TOOLS.items())
            )
            try:
                raw = self.advisor._chat(system, f"目标：{goal}\n基础计划：{base}")
                obj = json.loads(raw.strip().strip("```json").strip().strip("```"))
                tools = [t for t in obj.get("tools", []) if t in TOOLS]
                if tools:
                    return tools
            except (RuntimeError, json.JSONDecodeError, AttributeError):
                pass
        return base

    def _execute_plan(self, plan: list[str], goal: str) -> str:
        """按计划调用工具（带分叉：已有记忆则跳过重复 read_bom）。"""
        state = SimpleState(self.esch2_path, self.components, self.check_result, self.report_md)
        executed = []
        for name in plan:
            if name == "read_bom" and state.components:
                executed.append("read_bom(复用记忆)")
                continue
            TOOLS[name][1](state, self.advisor, lambda q: True)
            executed.append(name)
        self.check_result = state.check_result
        self.report_md = state.report_md
        self._last_plan = executed
        return " → ".join(executed) if executed else "直接基于记忆回答"

    def _answer(self, goal: str, intent: str, executed: str) -> str:
        """组织回答：教学向「边查边教」顾问，有模型用模型，无模型用本地知识库。"""
        r = self.check_result

        # 术语科普优先走本地知识库（零 token、稳定、可复现）
        if intent == "teach":
            term = lookup_term(goal)
            if term:
                return "📖 术语科普：" + term + study_tip(r)
            if self.advisor.available:
                try:
                    return self.advisor._chat(SYSTEM_PERSONA, f"用户问题：{goal}")
                except RuntimeError:
                    pass
            return "这个问题超出内置术语库，可以试着问我「什么是立创编号」「什么是封装」「同值多料号是什么意思」。"

        if self.advisor.available:
            context = f"元件数：{r.stats['real_components']}，风险数：{r.stats['issue_count']}\n" if r else ""
            if r and r.issues:
                context += "风险：" + "；".join(i.message for i in r.issues) + "\n"
            try:
                return self.advisor._chat(SYSTEM_PERSONA, f"{context}用户：{goal}") + study_tip(r)
            except RuntimeError:
                pass

        # 降级：按意图输出结构化中文答复
        if not r:
            return "请先加载工程（load）再提问。"
        if intent == "alternatives":
            lines = ["针对风险元件的国产替代方向："]
            for c in r.components:
                if not c.supplier_part.strip() or (c.supplier and c.supplier.upper() != "LCSC"):
                    alt = self.advisor.find_alternative(c.device_title or c.part_id, c.supplier_part)
                    cands = "；".join(f"{x['part']} {x['name']}" for x in alt["candidates"])
                    lines.append(f"- {c.designator}（{c.device_title or c.part_id}）：{cands or alt['note']}")
            return "\n".join(lines) if len(lines) > 1 else "当前没有需要替代的元件。"
        if intent == "purchasability":
            ok = r.stats["issue_count"] == 0
            ans = ("✅ 所有元件立创编号与封装齐全，可直接下单。"
                   if ok else f"⚠️ 暂不建议直接下单：{r.stats['issue_count']} 项风险，"
                   + "；".join(i.message for i in r.issues))
            return ans + study_tip(r)
        if intent == "risk_explain":
            if not r.issues:
                return "当前未检出风险。" + study_tip(r)
            return "\n".join(f"- {self.advisor.explain_issue(i.message)}" for i in r.issues) + study_tip(r)
        if intent == "export":
            return f"报告已生成（{len(self.report_md)} 字符），含参赛话题 #嘉立创EDA AI生态热身赛。"
        # full_audit / chat
        summary = [f"工程 {r.stats['real_components']} 个有效元件，{r.stats['issue_count']} 项风险。"]
        summary += [f"- [{i.severity}] {i.message}" for i in r.issues]
        if not r.issues:
            summary.append("✅ 无明显可采购性风险。")
        return "\n".join(summary) + study_tip(r)

    def ask(self, goal: str) -> str:
        """一次对话：理解意图 → 自主规划 → 调用工具 → 回答，并记入记忆。"""
        intent = self._classify_intent(goal)
        plan = self._plan(intent, goal)
        executed = self._execute_plan(plan, goal)
        answer = self._answer(goal, intent, executed)
        self.history.append(Turn(user_goal=goal, intent=intent, plan=executed, answer=answer))
        return answer

    def decision_log(self) -> str:
        lines = ["# 对话式 Agent 决策日志", "",
                 "| 轮次 | 用户目标 | 识别意图 | 工具调用（决策分叉） |", "|---|---|---|---|"]
        for idx, t in enumerate(self.history, 1):
            lines.append(f"| {idx} | {t.user_goal} | `{t.intent}` | {t.plan} |")
        lines += ["", f"模型：{self.advisor.model if self.advisor.available else '本地降级模式（无 API Key）'}"]
        return "\n".join(lines)


@dataclass
class SimpleState:
    """供工具函数使用的轻量状态容器。"""
    esch2_path: str
    components: list[Any] = field(default_factory=list)
    check_result: CheckResult | None = None
    explanations: list[str] = field(default_factory=list)
    alternatives: list[dict[str, Any]] = field(default_factory=list)
    user_confirmed: bool = True
    report_md: str = ""
    steps: list[Any] = field(default_factory=list)
