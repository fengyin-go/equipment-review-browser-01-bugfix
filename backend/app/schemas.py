"""通用接口契约；模块字段由领域服务持有，不再为每个模块复制一份模型类。"""
from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PageResult(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int = 1
    size: int = 20


class ActionResult(BaseModel):
    ok: bool
    message: str
    entry: dict[str, Any] | None = None


class EntryPayload(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)
    remark: str | None = None


class ActionPayload(BaseModel):
    action: str
    remark: str | None = None


# ── AI 诊断相关模型 ─────────────────────────────────────────────

class SymptomDiagnosisPayload(BaseModel):
    """症候诊断请求"""
    fault_category: str = Field(description="故障大类：机械故障/电气故障")
    component: str = Field(description="具体部件")
    vibration: float | None = Field(default=None, description="振动幅度(mm/s)")
    temperature: float | None = Field(default=None, description="温度(℃)")
    runtime_hours: float | None = Field(default=None, description="运行时长(h)")
    noise_db: float | None = Field(default=None, description="噪音等级(dB)")
    sub_system: str | None = Field(default=None, description="电气子系统")
    current_deviation: float | None = Field(default=None, description="电流偏差(%)")
    comm_errors: int | None = Field(default=None, description="通信错误次数")
    speed_rpm: float | None = Field(default=None, description="转速偏差")
    pressure_mpa: float | None = Field(default=None, description="压力(MPa)")
    oil_particles: int | None = Field(default=None, description="油液颗粒数")
    insulation_mohm: float | None = Field(default=None, description="绝缘电阻(MΩ)")
    device_model: str | None = Field(default=None, description="设备型号")
    environment: str | None = Field(default=None, description="运行环境")
    symptoms: list[str] | None = Field(default=None, description="已知症候列表")


class AnomalyDetectionPayload(BaseModel):
    """异常检测请求"""
    device_id: str = Field(description="设备编号")
    metric: str = Field(description="监测指标")
    values: list[float] = Field(description="时间序列数据值")
    timestamps: list[str] | None = Field(default=None, description="对应时间戳")
    window_size: int = Field(default=10, description="滑动窗口大小")
    threshold_multiplier: float = Field(default=2.0, description="阈值倍数(sigma)")


class RootCausePayload(BaseModel):
    """根因推理请求"""
    symptoms: list[str] = Field(description="观察到的症候列表")
    fault_category: str | None = Field(default=None, description="故障大类")


class CaseMatchPayload(BaseModel):
    """案例相似度匹配请求"""
    fault_category: str = Field(description="故障大类")
    component: str | None = Field(default=None, description="具体部件")
    vibration: float | None = 0.0
    temperature: float | None = 0.0
    noise_db: float | None = 0.0
    current_deviation: float | None = 0.0
    runtime_hours: float | None = 0.0
    environment: str | None = "室内"
    device_model: str | None = None
    symptoms: list[str] | None = Field(default=None, description="症候列表")
    fault_code: str | None = Field(default=None, description="故障编码(用于加权)")


class SparePredictPayload(BaseModel):
    """备件预测请求"""
    part_id: str | None = Field(default=None, description="备件编号，为空则预测全部")


class AccuracyReportPayload(BaseModel):
    """准确率报告请求"""
    reviewed_only: bool = Field(default=True, description="仅统计已复核记录")
    model_version: str | None = Field(default=None, description="模型版本，为空则统计当前版本")