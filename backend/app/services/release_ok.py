"""版本发布领域服务。管理系统版本的发布、审核和回退，追踪AI诊断系统的版本演变。"""
from __future__ import annotations
from typing import Any
from app.services.base import BaseModuleService

class ReleaseOkService(BaseModuleService):
    MODULE = "release_ok"
    ENTITY = "版本发布"
    LIST_FIELDS = ["发布说明", "版本类型", "审核人员", "回退版本", "发布范围", "发布时间", "验证状态"]
    REQUIRED_FIELDS = ["发布说明", "审核人员", "回退版本"]
    STATUS_ORDER = ["草稿", "待审核", "已发布", "已回退"]
    ACTION_RULES = {"确认发布": "已发布", "提交审核": "待审核", "回退版本": "已回退"}
    NEGATIVE_ACTIONS = ["回退版本"]

    def get_latest_release(self) -> dict[str, Any] | None:
        from app.store import store
        rows = sorted(store.rows(self.MODULE), key=lambda r: str(r.get("发布时间", "")), reverse=True)
        for r in rows:
            if r.get("status") == "已发布":
                return r
        return None