"""维修方案领域服务。

管理维修方案的制定、执行和效果评估，与历史案例相似度引擎集成实现智能推荐。
维修方案关联故障记录，包含维修步骤、备件清单和工时预估。
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class RepairPlanService(BaseModuleService):
    MODULE = "repair_plan"
    ENTITY = "维修方案"
    LIST_FIELDS = ["关联故障", "维修内容", "维修步骤", "所需备件", "预计工时", "实际工时", "维修人"]
    REQUIRED_FIELDS = ["关联故障", "维修内容", "维修步骤"]
    STATUS_ORDER = ["草稿", "待审核", "待执行", "执行中", "已执行", "已验证"]
    ACTION_RULES = {"提交审核": "待审核", "批准执行": "待执行", "开始维修": "执行中", "完成维修": "已执行", "验证通过": "已验证", "拒绝方案": "草稿"}
    NEGATIVE_ACTIONS = ["拒绝方案"]

    def get_plans_by_fault(self, fault_id: str) -> list[dict[str, Any]]:
        rows = store.rows(self.MODULE)
        return [r for r in rows if str(r.get("关联故障")) == fault_id]

    def get_pending_plans(self) -> list[dict[str, Any]]:
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("status") in ("待审核", "待执行")]

    def get_executed_plans(self) -> list[dict[str, Any]]:
        rows = store.rows(self.MODULE)
        return [r for r in rows if r.get("status") in ("已执行", "已验证")]

    def calculate_total_hours(self, period: str | None = None) -> float:
        plans = self.get_executed_plans()
        return sum(float(p.get("实际工时", 0) or 0) for p in plans)

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["pending"] = len(self.get_pending_plans())
        base["executed"] = len(self.get_executed_plans())
        base["total_repair_hours"] = round(self.calculate_total_hours(), 1)
        return base