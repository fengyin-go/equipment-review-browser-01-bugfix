"""症候字典领域服务。

管理诊断用症候字典，定义每种症候的关联部件、严重程度和监测参数。
提供症候与监测指标的交叉映射，用于故障推理的数据预处理。
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class SymptomDictService(BaseModuleService):
    MODULE = "symptom_dict"
    ENTITY = "症候字典"
    LIST_FIELDS = ["症候名称", "关联部件", "严重程度", "监测指标", "正常范围", "预警阈值", "采集频率"]
    REQUIRED_FIELDS = ["症候名称", "关联部件", "严重程度"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"发布症候": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def get_symptoms_by_component(self, component: str) -> list[dict[str, Any]]:
        """查询特定部件的相关症候"""
        rows = store.rows(self.MODULE)
        return [r for r in rows if component in str(r.get("关联部件", ""))]

    def get_high_severity_symptoms(self) -> list[dict[str, Any]]:
        """获取所有高严重程度症候"""
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("严重程度") in ("高", "严重")]

    def get_active_symptom_names(self) -> list[str]:
        """获取所有已确认的症候名称列表"""
        rows = store.rows(self.MODULE)
        return [r.get("症候名称", "") for r in rows
                if r.get("status") == "已确认" and r.get("症候名称")]

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["symptom_count"] = len(self.get_active_symptom_names())
        base["high_severity"] = len(self.get_high_severity_symptoms())
        return base