"""访问控制领域服务。管理角色的模块访问权限和数据边界，实现基于角色的访问控制(RBAC)。"""
from __future__ import annotations
from typing import Any
from app.services.base import BaseModuleService
from app.store import store

class PermCfg4Service(BaseModuleService):
    MODULE = "perm_cfg4"
    ENTITY = "访问控制"
    LIST_FIELDS = ["角色名称", "可访问模块", "数据边界", "操作权限", "生效条件"]
    REQUIRED_FIELDS = ["角色名称", "可访问模块", "数据边界"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认配置": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def get_role_permissions(self, role_name: str) -> dict[str, Any] | None:
        for r in store.rows(self.MODULE):
            if r.get("角色名称") == role_name:
                return {"role": role_name, "modules": r.get("可访问模块", "").split(","),
                        "boundary": r.get("数据边界"), "operations": r.get("操作权限", "").split(",")}
        return None

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["roles"] = list(set(r.get("角色名称") for r in store.rows(self.MODULE) if r.get("角色名称")))
        return base