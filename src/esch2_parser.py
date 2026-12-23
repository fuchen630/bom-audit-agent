"""嘉立创EDA 专业版 .esch2 原理图源文件解析器。

.esch2 是"只追加日志"格式：每行一条记录 `外层||内层|`，
同一 id 可能出现多行，需按最终一致性判优（ticket 大者胜，空内层视为删除）。

本模块把原理图解析成结构化元件清单，作为 BOM 可采购性审查的数据源。
不依赖 CLI / 编辑器，直接读磁盘明文文件，稳定可靠（兜底方案）。

关联链：
  COMPONENT(实例, id)
    -> ATTR(parentId=实例id, key="Device") = DEVICE uuid
    -> DOCHEAD(docType=DEVICE, uuid=DEVICE uuid, ticket=T)
    -> 同 ticket 段的 META(ticket=T, attributes={Supplier Part, ...})
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any


@dataclass
class Component:
    """一个原理图元件实例及其解析出的采购属性。"""
    primitive_id: str
    designator: str = ""
    part_id: str = ""
    device_uuid: str = ""
    symbol_uuid: str = ""
    # 来自 DEVICE 的 META.attributes
    supplier_part: str = ""       # 立创编号，如 C504549
    supplier: str = ""            # 供应商，如 LCSC
    lcsc_part_name: str = ""
    manufacturer_part: str = ""
    supplier_footprint: str = ""
    jlcpcb_part_class: str = ""
    description: str = ""
    datasheet: str = ""
    # 来自 META 的 title
    device_title: str = ""
    source: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _parse_line(line: str) -> dict[str, Any] | None:
    """解析单行 `outer||inner|`，返回合并后的 dict；空内层返回 None（删除标记）。"""
    if "||" not in line:
        return None
    outer_raw, inner_raw = line.split("||", 1)
    try:
        outer = json.loads(outer_raw)
    except json.JSONDecodeError:
        return None
    inner_raw = inner_raw.rstrip("\n").rstrip("\r")
    if inner_raw.endswith("|"):
        inner_raw = inner_raw[:-1]
    inner: dict[str, Any] = {}
    if inner_raw.strip():
        try:
            inner = json.loads(inner_raw)
        except json.JSONDecodeError:
            return None
    rec = {"_type": outer.get("type"), "_ticket": outer.get("ticket", 0), "_id": outer.get("id")}
    rec.update(inner)
    rec["_deleted"] = not bool(inner_raw.strip())
    return rec


def _final_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """最终一致性判优：按 (type, id) 分组，取 ticket 最大者；若删除则丢弃。

    注意：META 行的 id 恒为 "META"，需用 ticket 区分不同文档段，
    因此 META 单独按 ticket 处理，不参与此处的合并。
    """
    best: dict[tuple[str, str], dict[str, Any]] = {}
    for r in records:
        if r["_type"] == "META":
            continue
        key = (r["_type"] or "", r["_id"] or "")
        prev = best.get(key)
        if prev is None or r["_ticket"] >= prev["_ticket"]:
            best[key] = r
    return [r for r in best.values() if not r.get("_deleted")]


def parse_esch2(path: str | Path) -> list[Component]:
    """解析 .esch2 文件，返回元件清单。"""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    raw = [r for line in lines if (r := _parse_line(line)) is not None]

    # 1. 收集 DOCHEAD 段：docType=DEVICE 的 (uuid -> ticket)
    device_tickets: dict[str, int] = {}
    for r in raw:
        if r["_type"] == "DOCHEAD" and r.get("docType") == "DEVICE":
            uuid = r.get("uuid")
            if uuid:
                device_tickets[uuid] = r["_ticket"]

    # 2. 收集所有 META 行（按 ticket 索引），提取 attributes
    meta_by_ticket: dict[int, dict[str, Any]] = {}
    for r in raw:
        if r["_type"] == "META" and not r.get("_deleted"):
            meta_by_ticket[r["_ticket"]] = r

    # 3. DEVICE uuid -> 该 DEVICE 的 META attributes
    device_attrs: dict[str, dict[str, Any]] = {}
    for dev_uuid, ticket in device_tickets.items():
        m = meta_by_ticket.get(ticket)
        if m:
            device_attrs[dev_uuid] = {
                "attributes": m.get("attributes", {}),
                "title": m.get("title", ""),
                "source": m.get("source", ""),
            }

    # 4. 最终化的记录
    finals = _final_records(raw)

    # 5. ATTR 按 parentId 归组
    attrs_by_parent: dict[str, dict[str, str]] = {}
    for r in finals:
        if r["_type"] == "ATTR":
            parent = r.get("parentId")
            key = r.get("key")
            if parent and key:
                attrs_by_parent.setdefault(parent, {})[key] = r.get("value") or ""

    # 6. 组装 COMPONENT
    components: list[Component] = []
    for r in finals:
        if r["_type"] != "COMPONENT":
            continue
        cid = r["_id"] or ""
        cattr = attrs_by_parent.get(cid, {})
        dev_uuid = cattr.get("Device", "")
        dm = device_attrs.get(dev_uuid, {})
        da = dm.get("attributes", {})

        comp = Component(
            primitive_id=cid,
            designator=cattr.get("Designator", ""),
            part_id=r.get("partId", "") or "",
            device_uuid=dev_uuid,
            symbol_uuid=cattr.get("Symbol", ""),
            supplier_part=da.get("Supplier Part", "") or cattr.get("Supplier Part", ""),
            supplier=da.get("Supplier", "") or cattr.get("Supplier", ""),
            lcsc_part_name=da.get("LCSC Part Name", ""),
            manufacturer_part=da.get("Manufacturer Part", "") or cattr.get("Manufacturer Part", ""),
            supplier_footprint=da.get("Supplier Footprint", "") or cattr.get("Supplier Footprint", ""),
            jlcpcb_part_class=da.get("JLCPCB Part Class", ""),
            description=da.get("Description", "") or cattr.get("Description", ""),
            datasheet=da.get("Datasheet", ""),
            device_title=dm.get("title", ""),
            source=dm.get("source", ""),
        )
        components.append(comp)

    return components


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("用法: python esch2_parser.py <file.esch2>")
        sys.exit(1)
    comps = parse_esch2(sys.argv[1])
    print(f"共解析 {len(comps)} 个元件：")
    for c in comps:
        print(f"  {c.designator or '(无位号)':<8} 立创编号={c.supplier_part or '(空)':<14} "
              f"封装={c.supplier_footprint or '(空)'} 名称={c.device_title}")
