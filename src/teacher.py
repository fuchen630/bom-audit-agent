"""教学向知识库：面向学生用户的「边查边教」采购决策顾问能力。

这是本项目区别于嘉立创官方配单工具的核心差异化：
官方工具高效处理"买什么"，本模块解释"为什么、怎么判断、该怎么选"，
把 BOM 审查变成一次可学习的过程。
"""

from __future__ import annotations

from checker import CheckResult

# 术语科普（本地确定性，不依赖模型、零 token）
GLOSSARY: dict[str, str] = {
    "立创编号": "立创编号（Supplier Part，常以 C 开头）是立创商城给每个可采购物料分配的唯一编号，用来精准下单；它和原厂型号（MPN）不是一回事，同一个原厂型号可能对应多个立创编号（不同封装/规格）。",
    "supplier part": "立创编号（Supplier Part，常以 C 开头）是立创商城给每个可采购物料分配的唯一编号，用来精准下单；它和原厂型号（MPN）不是一回事，同一个原厂型号可能对应多个立创编号（不同封装/规格）。",
    "封装": "封装（Footprint）是元器件焊盘的外形与尺寸，决定它能不能贴到 PCB 上、用哪种贴片机。选错封装会导致焊不上或短路，打样前务必核对。",
    "footprint": "封装（Footprint）是元器件焊盘的外形与尺寸，决定它能不能贴到 PCB 上、用哪种贴片机。选错封装会导致焊不上或短路，打样前务必核对。",
    "smt": "SMT（表面贴装技术）是用贴片机把元件焊到 PCB 表面。需要 SMT 的元件必须有正确的贴片封装和坐标，否则只能手工焊接。",
    "同值多料号": "同值多料号指参数相同却用了不同立创编号的元件。合并成一种料能减少采购品类、降低起订量和出错概率，是降本的常见手段。",
    "bom": "BOM（Bill of Materials，物料清单）是板子上所有元件的明细表，包含位号、型号、封装、数量和采购编号，是打样和采购的依据。",
    "lcsc": "LCSC 是立创商城（LCSC）的缩写，是嘉立创旗下的元器件现货商城，立创编号就是它的商品编号。",
    "位号": "位号（Designator）是元件在原理图/PCB 上的唯一编号，如 R1 表示第 1 个电阻、U1 表示第 1 个芯片，方便在 BOM 和板上定位元件。",
    "designator": "位号（Designator）是元件在原理图/PCB 上的唯一编号，如 R1 表示第 1 个电阻、U1 表示第 1 个芯片，方便在 BOM 和板上定位元件。",
}

# 按风险类型给学生的学习提示
RISK_TIPS: dict[str, str] = {
    "missing_supplier_part": "知识点：没有立创编号，工厂无法自动配单贴片。新手常犯的错是只填了原厂型号（如 NE555）就以为能下单，其实还要绑定立创商城的具体编号。",
    "missing_footprint": "知识点：原理图符号 ≠ 封装。符号只表达电气连接，封装才决定实物焊盘。打 SMT 前一定要给每个元件指定正确封装。",
    "non_lcsc_supplier": "知识点：非立创现货的料交期和起订量不确定，学生打样建议优先选立创现货，避免为了一颗料等两周。",
    "same_value_multi_part": "知识点：同参数合并料号能减少采购品类、降低起订量，是 BOM 优化的第一步。",
}

SYSTEM_PERSONA = (
    "你是面向学生和硬件新手的「BOM 采购决策顾问」，运行在对话式 Agent 中。"
    "要求：① 基于已知工程数据回答，绝不编造立创编号或参数；"
    "② 不只给结论，还要用大白话解释『为什么』和『怎么修』，像带新手做打样前的检查；"
    "③ 涉及采购术语时顺手科普一句；④ 简洁，控制在 150 字内。"
)


def lookup_term(question: str) -> str | None:
    """从用户问题里识别术语并给出科普；未命中返回 None。"""
    q = question.lower()
    for term, explain in GLOSSARY.items():
        if term in q:
            return explain
    return None


def study_tip(result: CheckResult | None) -> str:
    """结合工程实际风险，给一条学习提示。"""
    if not result:
        return ""
    if result.issues:
        tip = RISK_TIPS.get(result.issues[0].kind)
        if tip:
            return "\n\n💡 学习提示：" + tip
    else:
        return "\n\n💡 学习提示：这份 BOM 料号和封装齐全，是可以直接进入打样流程的良好状态。下一步可以核对数量、单价和交期。"
    return ""
