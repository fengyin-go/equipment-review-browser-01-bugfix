"""规则版本领域服务。管理诊断规则的版本演化和变更历史，追踪规则新增/修改/废弃。"""
from __future__ import annotations
from typing import Any
from app.services.base import BaseModuleService

class RuleVer4Service(BaseModuleService):
    MODULE = "rule_ver4"
    ENTITY = "规则版本"
    LIST_FIELDS = ["版本编号", "生效日期", "变更说明", "新增规则", "修改规则", "审核人员", "备注"]
    REQUIRED_FIELDS = ["版本编号", "生效日期", "变更说明"]
    STATUS_ORDER = ["草稿", "待审核", "已生效", "已废止"]
    ACTION_RULES = {"发布版本": "已生效", "提交审核": "待审核", "废止版本": "已废止"}
    NEGATIVE_ACTIONS = ["废止版本"]

    def get_current_version(self) -> dict[str, Any] | None:
        from app.store import store
        rows = sorted(store.rows(self.MODULE), key=lambda r: str(r.get("生效日期", "")), reverse=True)
        for r in rows:
            if r.get("status") == "已生效":
                return r
        return None