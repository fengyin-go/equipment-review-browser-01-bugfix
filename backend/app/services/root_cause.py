"""原因分析领域服务。

管理故障根因分析记录，集成贝叶斯网络根因推理引擎。
根因分析按类别分为：设计缺陷、材料老化、操作不当、环境因素、维护不足、外部损伤。
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class RootCauseService(BaseModuleService):
    MODULE = "root_cause"
    ENTITY = "原因分析"
    LIST_FIELDS = ["关联故障", "根本原因", "根因类别", "影响范围", "证据链", "措施建议", "负责部门", "分析人"]
    REQUIRED_FIELDS = ["关联故障", "根本原因", "根因类别"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认原因": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    ROOT_CAUSE_CATEGORIES = ["设计缺陷", "材料老化", "操作不当", "环境因素", "维护不足", "外部损伤"]

    def get_causes_by_fault(self, fault_id: str) -> list[dict[str, Any]]:
        rows = store.rows(self.MODULE)
        return [r for r in rows if str(r.get("关联故障")) == fault_id]

    def get_causes_by_category(self, category: str) -> list[dict[str, Any]]:
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("根因类别") == category]

    def get_category_distribution(self) -> dict[str, int]:
        rows = store.rows(self.MODULE)
        dist: dict[str, int] = {cat: 0 for cat in self.ROOT_CAUSE_CATEGORIES}
        for r in rows:
            cat = r.get("根因类别", "")
            if cat in dist:
                dist[cat] += 1
        return dist

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["category_dist"] = self.get_category_distribution()
        return base