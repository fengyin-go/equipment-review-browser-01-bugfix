"""归档管理领域服务。管理故障、诊断、维修等业务记录的定期归档和检索。"""
from __future__ import annotations
from typing import Any
from app.services.base import BaseModuleService
from app.store import store

class Archive4Service(BaseModuleService):
    MODULE = "archive4"
    ENTITY = "归档"
    LIST_FIELDS = ["归档编号", "归档日期", "归档范围", "记录数", "归档人"]
    REQUIRED_FIELDS = ["归档编号", "归档日期", "归档范围"]
    STATUS_ORDER = ["草稿", "待确认", "已归档", "已撤回"]
    ACTION_RULES = {"确认归档": "已归档", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def get_archives_by_period(self, period: str) -> list[dict[str, Any]]:
        return [r for r in store.rows(self.MODULE) if period in str(r.get("归档日期", ""))]

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["total_archived"] = sum(int(r.get("记录数", 0)) for r in store.rows(self.MODULE) if r.get("status") == "已归档")
        return base