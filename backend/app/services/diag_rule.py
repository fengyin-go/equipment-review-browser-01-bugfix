"""诊断规则领域服务。

管理诊断规则的完整生命周期，提供规则验证、冲突检测和与症候推理引擎的集成。
诊断规则是从症候到故障结论的映射，支持优先级排序和条件组合逻辑。
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class DiagRuleService(BaseModuleService):
    MODULE = "diag_rule"
    ENTITY = "诊断规则"
    LIST_FIELDS = ["规则名称", "适用设备", "触发条件", "故障结论", "置信度", "规则类型", "优先级"]
    REQUIRED_FIELDS = ["规则名称", "适用设备", "触发条件", "故障结论"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"发布规则": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def validate_rule_consistency(self, rule_id: int) -> dict[str, Any]:
        """验证规则的内部一致性：条件和结论是否存在冲突"""
        with store.edit(self.MODULE):
            entry = store.find(self.MODULE, rule_id)
            if not entry:
                return {"valid": False, "reason": "规则不存在"}
            issues: list[str] = []
            cond = str(entry.get("触发条件", ""))
            conclusion = str(entry.get("故障结论", ""))
            if not cond.strip() or not conclusion.strip():
                issues.append("触发条件或故障结论为空")
            if "AND" not in cond and "OR" not in cond and len(cond.split("、")) < 2:
                issues.append("触发条件应为多个症候的组合条件，建议使用AND/OR逻辑")
            cat = str(entry.get("规则类型", ""))
            if cat == "机械故障" and any(kw in conclusion for kw in ["短路", "通信", "电容"]):
                issues.append(f"类型「{cat}」与结论「{conclusion}」可能不匹配")
            if cat == "电气故障" and any(kw in conclusion for kw in ["轴承", "齿轮", "皮带"]):
                issues.append(f"类型「{cat}」与结论「{conclusion}」可能不匹配")
            return {
                "valid": len(issues) == 0,
                "issues": issues,
                "rule_name": entry.get("规则名称"),
                "condition": cond,
                "conclusion": conclusion,
            }

    def get_active_rules(self) -> list[dict[str, Any]]:
        """返回所有已确认生效的诊断规则"""
        rows = store.rows(self.MODULE)
        return sorted(
            [r for r in rows if r.get("status") == "已确认"],
            key=lambda r: int(r.get("优先级", 99)),
        )

    def match_rules_by_symptom(self, symptom: str) -> list[dict[str, Any]]:
        """根据症候名称匹配相关诊断规则"""
        rows = store.rows(self.MODULE)
        matched = []
        for r in rows:
            cond = str(r.get("触发条件", ""))
            if symptom in cond:
                matched.append({
                    "rule_name": r.get("规则名称"),
                    "condition": cond,
                    "conclusion": r.get("故障结论"),
                    "confidence": r.get("置信度"),
                    "rule_type": r.get("规则类型"),
                })
        return matched

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        active = sum(1 for r in store.rows(self.MODULE) if r.get("status") == "已确认")
        base["active_rules"] = active
        base["rule_types"] = list(set(
            r.get("规则类型") for r in store.rows(self.MODULE) if r.get("规则类型")
        ))
        return base