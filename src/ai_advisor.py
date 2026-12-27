"""大模型辅助模块：风险通俗解释 + 国产替代建议。

设计原则（贴合学生预算与赛事"多模型验证"加分项）：
  - 使用 OpenAI 兼容 API，可接入 DeepSeek / 通义 / Kimi 等国产模型（有免费额度）
  - 密钥只从环境变量读，绝不写入代码/仓库
  - 本地替代对照表优先（查表不花 token），大模型只做补充说明
  - 无 API Key 时优雅降级为本地规则说明，保证离线可测试、项目不卡壳
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

# 常用器件替代对照表（同参数同封装的国产/立创现货候选，查表优先，零 token）
ALTERNATIVE_TABLE: dict[str, list[dict[str, str]]] = {
    "NE555": [
        {"part": "C504549", "name": "NE555 (LCSC 现货)", "note": "立创商城贴片库常备，SOP-8"},
        {"part": "C7950", "name": "LM555CM", "note": "同功能引脚兼容，可直接替换"},
    ],
    "100nF": [
        {"part": "C14663", "name": "100nF 0603 X7R", "note": "国产 MLCC，立创现货"},
        {"part": "C1525", "name": "100nF 0805 X7R", "note": "同容值，封装按需选"},
    ],
    "10k": [
        {"part": "C25804", "name": "10kΩ 0603 1%", "note": "国产厚膜电阻，立创现货"},
        {"part": "C17414", "name": "10kΩ 0402 1%", "note": "小封装同阻值"},
    ],
}

DEFAULT_BASE_URL = "https://api.deepseek.com/v1"
DEFAULT_MODEL = "deepseek-chat"


# 按优先级查找的项目级密钥文件（均被 .gitignore 排除，除 .env.example 模板）
DOTENV_CANDIDATES = [".env", ".env有密钥版", ".env有密钥版.example"]

# 占位符特征：含这些字样说明尚未填入真实密钥，应跳过
PLACEHOLDER_MARKERS = ("你的", "xxx", "your_", "填入", "替换为", "placeholder")


def _is_placeholder(value: str) -> bool:
    v = value.strip().lower()
    return (not v) or any(m in v for m in PLACEHOLDER_MARKERS)


def load_dotenv(path: str | Path | None = None) -> dict[str, str]:
    """读取项目根目录的密钥文件（项目级隔离，不影响系统环境变量）。

    不传 path 时按 DOTENV_CANDIDATES 顺序取第一个存在的文件。
    不覆盖已存在的环境变量，仅补齐未设置的项。格式：KEY=VALUE，忽略 # 注释。
    """
    if path is None:
        root = Path(__file__).resolve().parent.parent
        path = next((root / name for name in DOTENV_CANDIDATES if (root / name).exists()), root / ".env")
    path = Path(path)
    result: dict[str, str] = {}
    if not path.exists():
        return result
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key, val = key.strip(), val.strip().strip('"').strip("'")
        if key and not _is_placeholder(val):
            result[key] = val
            if key not in os.environ:  # 环境变量优先
                os.environ[key] = val
    return result


class AIAdvisor:
    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: int = 30,
        offline: bool = False,
    ) -> None:
        if offline:
            # 显式离线：用于单元测试，不读 .env 也不读环境变量，保证确定性
            self.api_key = None
            self.base_url = (base_url or DEFAULT_BASE_URL).rstrip("/")
            self.model = model or DEFAULT_MODEL
        else:
            load_dotenv()
            self.api_key = api_key or os.environ.get("DEEPSEEK_API_KEY") or os.environ.get("LLM_API_KEY")
            self.base_url = (base_url or os.environ.get("LLM_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
            self.model = model or os.environ.get("LLM_MODEL") or DEFAULT_MODEL
        self.timeout = timeout
        self.calls: list[dict[str, Any]] = []  # 记录每次调用，作为可复现证据

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def _chat(self, system: str, user: str) -> str:
        """调用 OpenAI 兼容 chat/completions 接口。"""
        if not self.api_key:
            raise RuntimeError("未配置 API Key")
        url = f"{self.base_url}/chat/completions"
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.2,
        }
        def _post(body: dict[str, Any]) -> dict[str, Any]:
            request = urllib.request.Request(
                url, data=json.dumps(body).encode("utf-8"),
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))

        try:
            data = _post(payload)
        except urllib.error.HTTPError as e:
            err_text = e.read().decode("utf-8", "ignore")
            # 部分厂商（如 Kimi）不接受自定义 temperature，去掉后重试
            if e.code == 400 and "temperature" in err_text.lower():
                payload_no_temp = {k: v for k, v in payload.items() if k != "temperature"}
                try:
                    data = _post(payload_no_temp)
                except urllib.error.HTTPError as e2:
                    raise RuntimeError(f"模型 API HTTP {e2.code}: {e2.read().decode('utf-8', 'ignore')[:200]}") from e2
                except urllib.error.URLError as e2:
                    raise RuntimeError(f"模型 API 连接失败: {e2.reason}") from e2
            else:
                raise RuntimeError(f"模型 API HTTP {e.code}: {err_text[:200]}") from e
        except urllib.error.URLError as e:
            raise RuntimeError(f"模型 API 连接失败: {e.reason}") from e

        content = data["choices"][0]["message"]["content"]
        self.calls.append({
            "model": self.model,
            "base_url": self.base_url,
            "system": system,
            "user": user,
            "answer": content,
        })
        return content

    def explain_issue(self, issue_message: str) -> str:
        """把一条风险解释成大白话 + 修复建议。"""
        system = (
            "你是硬件采购与 BOM 审查助手。用简洁中文解释这条风险的影响，"
            "并给出 1-2 条可操作的修复建议。不要编造具体料号。控制在 80 字内。"
        )
        if self.available:
            try:
                return self._chat(system, issue_message)
            except RuntimeError as e:
                return f"（模型调用失败，降级为本地说明：{e}）" + self._local_explain(issue_message)
        return self._local_explain(issue_message)

    @staticmethod
    def _local_explain(issue_message: str) -> str:
        if "缺少立创编号" in issue_message:
            return "影响：没有立创编号无法在嘉立创一键下单或贴片。建议：在编辑器中给该器件绑定立创商城现货料号，或替换为已建档的等效器件。"
        if "缺少贴片封装" in issue_message:
            return "影响：无封装无法生成贴片坐标与钢网，无法 SMT。建议：补充正确的封装并核对焊盘尺寸。"
        if "非立创商城现货" in issue_message:
            return "影响：需单独采购，交期与起订量不确定。建议：优先选立创现货同参数器件。"
        if "多个立创编号" in issue_message:
            return "影响：同器件多种料号易造成采购混乱与成本上升。建议：统一为单一现货料号。"
        return "建议人工复核该器件的采购属性。"

    def find_alternative(self, device_name: str, supplier_part: str = "") -> dict[str, Any]:
        """国产替代建议：先查本地对照表，再由大模型补充方向。

        返回 {"source": "table"|"model"|"fallback", "candidates": [...], "note": str}
        """
        key = self._match_table(device_name)
        candidates = list(ALTERNATIVE_TABLE.get(key, [])) if key else []

        result: dict[str, Any] = {
            "device_name": device_name,
            "supplier_part": supplier_part,
            "source": "table" if candidates else "none",
            "candidates": candidates,
            "note": "",
        }

        if self.available:
            system = (
                "你是电子元器件国产替代顾问。针对给定器件，给出同参数、同或兼容封装的"
                "国产/立创现货替代方向。只给方向，不要编造精确立创编号。控制在 100 字内。"
            )
            user = f"器件：{device_name}" + (f"，当前立创编号：{supplier_part}" if supplier_part else "")
            try:
                result["note"] = self._chat(system, user)
                result["source"] = "table+model" if candidates else "model"
            except RuntimeError as e:
                result["note"] = f"（模型调用失败：{e}）"
        elif not candidates:
            result["source"] = "fallback"
            result["note"] = "未配置大模型且本地对照表未命中；建议按同参数、同封装、立创现货三条件筛选替代料。"

        return result

    @staticmethod
    def _match_table(device_name: str) -> str | None:
        if not device_name:
            return None
        name = device_name.upper()
        for key in ALTERNATIVE_TABLE:
            if key.upper() in name:
                return key
        return None
