"""预警规则领域服务。管理监测指标的多级预警规则，支持黄/橙/红三级递进预警和通知策略。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class AlertRuleService(BaseModuleService):
    MODULE = "alert_rule"
    ENTITY = "预警规则"
    LIST_FIELDS = ["规则名称", "监测指标", "黄区阈值", "橙区阈值", "红区阈值", "通知方式", "通知角色", "静默规则"]
    REQUIRED_FIELDS = ["规则名称", "监测指标"]
    STATUS_ORDER = ["草稿", "待确认", "已启用", "已停用"]
    ACTION_RULES = {"启用规则": "已启用", "提交确认": "待确认", "停用规则": "已停用"}
    NEGATIVE_ACTIONS = ["停用规则"]

    def get_active_rules(self) -> list[dict[str, Any]]:
        return [r for r in store.rows(self.MODULE) if r.get("status") == "已启用"]

    def get_rules_by_metric(self, metric: str) -> list[dict[str, Any]]:
        return [r for r in store.rows(self.MODULE) if str(r.get("监测指标")) == metric]

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["active_rules"] = len(self.get_active_rules())
        return base