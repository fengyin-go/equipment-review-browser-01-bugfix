"""通知模板领域服务。管理告警、备件、诊断等各场景的通知模板，支持变量替换和渲染。"""
from __future__ import annotations
from typing import Any
from app.services.base import BaseModuleService
from app.store import store

class NotifyTmpl4Service(BaseModuleService):
    MODULE = "notify_tmpl4"
    ENTITY = "通知模板"
    LIST_FIELDS = ["模板名称", "通知类型", "触发条件", "模板内容", "适用角色"]
    REQUIRED_FIELDS = ["模板名称", "通知类型", "触发条件"]
    STATUS_ORDER = ["草稿", "待确认", "已启用", "已停用"]
    ACTION_RULES = {"启用模板": "已启用", "提交确认": "待确认", "停用模板": "已停用"}
    NEGATIVE_ACTIONS = ["停用模板"]

    def get_active_templates(self) -> list[dict[str, Any]]:
        return [r for r in store.rows(self.MODULE) if r.get("status") == "已启用"]

    def render_template(self, template_id: int, variables: dict[str, str]) -> dict[str, Any]:
        entry = store.find(self.MODULE, template_id)
        if not entry:
            return {"error": "模板不存在"}
        content = str(entry.get("模板内容", ""))
        for key, val in variables.items():
            content = content.replace("{" + key + "}", str(val))
        return {"template_name": entry.get("模板名称"), "type": entry.get("通知类型"), "content": content}

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["active"] = len(self.get_active_templates())
        return base