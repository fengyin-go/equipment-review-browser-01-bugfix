"""操作日志领域服务。记录所有用户在系统中的操作行为，支持按用户/模块/时间检索审计。"""
from __future__ import annotations
from typing import Any
from app.services.base import BaseModuleService
from app.store import store

class DdOpLogService(BaseModuleService):
    MODULE = "dd_op_log"
    ENTITY = "操作日志"
    LIST_FIELDS = ["操作用户", "操作模块", "操作类型", "操作对象", "操作时间", "IP地址", "操作结果"]
    REQUIRED_FIELDS = ["操作用户", "操作模块", "操作时间"]
    STATUS_ORDER = ["草稿", "已记录", "已归档"]
    ACTION_RULES = {"记录日志": "已记录", "归档日志": "已归档", "撤回记录": "草稿"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def get_audit_trail(self, user: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        rows = store.rows(self.MODULE)
        if user:
            rows = [r for r in rows if r.get("操作用户") == user]
        return sorted(rows, key=lambda r: str(r.get("操作时间", "")), reverse=True)[:limit]

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        rows = store.rows(self.MODULE)
        base["unique_users"] = len(set(r.get("操作用户") for r in rows if r.get("操作用户")))
        return base