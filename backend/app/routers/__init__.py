"""业务路由汇总：通用资源路由 + AI 诊断路由。"""
from __future__ import annotations

from app.routers import resource
from app.routers import diagnosis

ROUTERS = [resource, diagnosis]