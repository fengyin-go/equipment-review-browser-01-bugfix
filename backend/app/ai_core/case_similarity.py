"""历史案例相似度维修方案匹配。

基于余弦相似度的维修方案推荐引擎：
1. 将当前故障描述向量化（症候、设备型号、部件、运行参数 → 特征向量）
2. 与历史已修复案例库做余弦相似度计算
3. 按相似度排序返回Top-K维修方案推荐
4. 输出每个推荐方案的相似度、匹配理由和效果评价

数据产物：
- 相似案例排名列表
- 推荐维修方案（含步骤和备件清单）
- 匹配理由解释
"""

from __future__ import annotations

from dataclasses import dataclass, field
from math import sqrt
from typing import Any


@dataclass
class HistoricalCase:
    """历史维修案例"""
    case_id: int
    diagnosis: str
    fault_code: str
    device_model: str
    component: str
    symptoms: list[str]
    repair_steps: list[str]
    spare_parts: list[str]
    repair_hours: float
    success: bool
    notes: str
    feature_vector: list[float] = field(default_factory=list)


@dataclass
class CaseMatch:
    """案例匹配结果"""
    case: HistoricalCase
    similarity: float
    match_reasons: list[str]
    recommended: bool


@dataclass
class RepairRecommendation:
    """维修方案推荐"""
    match_results: list[CaseMatch]
    top_recommendation: HistoricalCase | None
    confidence: float
    aggregated_steps: list[str]
    aggregated_parts: list[str]
    estimated_hours: float
    summary: str


# 特征定义
FEATURE_DIMENSIONS = [
    "故障大类",      # 0: 机械=1.0, 电气=2.0
    "部件类型",      # 1: 轴承=1,齿轮=2,传动轴=3,电机=4,变频器=5,电源=6,控制器=7
    "振动等级",      # 2: 归一化 0-1
    "温度等级",      # 3: 归一化 0-1
    "噪音等级",      # 4: 归一化 0-1
    "电流等级",      # 5: 归一化 0-1
    "运行时长等级",  # 6: 归一化 0-1
    "环境等级",      # 7: 室内=0.3,室外=0.7,严酷=1.0
]

COMPONENT_ENCODING = {"轴承": 1, "齿轮": 2, "传动轴": 3, "电机": 4,
                      "变频器": 5, "电源": 6, "控制器": 7, "水泵": 8, "风机": 9}

CATEGORY_ENCODING = {"机械故障": 1.0, "电气故障": 2.0, "液压故障": 1.5}

# ── 历史案例库 ────────────────────────────────────────────────────

HISTORICAL_CASES: list[HistoricalCase] = [
    HistoricalCase(case_id=1, diagnosis="轴承严重磨损", fault_code="ME-001",
                   device_model="CNC-VM850", component="轴承",
                   symptoms=["异常振动", "温度过高", "异常噪音"],
                   repair_steps=["拆卸轴承端盖", "检查轴承游隙", "更换6208深沟球轴承",
                                 "重新加注润滑脂", "安装后空载试运行"],
                   spare_parts=["6208深沟球轴承", "极压锂基脂2kg"],
                   repair_hours=4.5, success=True,
                   notes="轴承外圈滚道剥落，建议每3000h检查一次",
                   feature_vector=[1.0, 1.0, 0.85, 0.72, 0.75, 0.20, 0.60, 0.30]),
    HistoricalCase(case_id=2, diagnosis="轴承润滑不足", fault_code="ME-002",
                   device_model="CNC-VM650", component="轴承",
                   symptoms=["异常噪音", "温度过高"],
                   repair_steps=["检查润滑系统管路", "疏通堵塞的油嘴",
                                 "重新加注润滑油", "检查密封件"],
                   spare_parts=["极压锂基脂1.5kg", "O型密封圈"],
                   repair_hours=2.0, success=True,
                   notes="润滑油路堵塞导致润滑不良",
                   feature_vector=[1.0, 1.0, 0.40, 0.65, 0.70, 0.10, 0.40, 0.30]),
    HistoricalCase(case_id=3, diagnosis="电机绕组短路", fault_code="EL-001",
                   device_model="INV-DR450", component="电机",
                   symptoms=["电流异常", "温度过高", "异常振动"],
                   repair_steps=["切断电源并放电", "测量绕组绝缘电阻",
                                 "拆卸电机接线盒", "更换烧毁绕组",
                                 "绝缘浸漆处理", "耐压测试"],
                   spare_parts=["11kW电机绕组", "绝缘漆2L", "接线端子"],
                   repair_hours=8.0, success=True,
                   notes="绕组相间短路，疑为过载运行导致",
                   feature_vector=[2.0, 4.0, 0.55, 0.78, 0.30, 0.85, 0.50, 0.30]),
    HistoricalCase(case_id=4, diagnosis="控制器通信故障", fault_code="EL-002",
                   device_model="PLC-S71200", component="控制器",
                   symptoms=["通信超时", "转速波动"],
                   repair_steps=["检查通信线缆连接", "测量终端电阻",
                                 "更换通信模块", "重新下载程序",
                                 "通信测试"],
                   spare_parts=["RS485通信模块", "终端电阻120Ω"],
                   repair_hours=3.0, success=True,
                   notes="通信模块EMC干扰导致间歇性断连",
                   feature_vector=[2.0, 7.0, 0.25, 0.20, 0.15, 0.35, 0.55, 0.70]),
    HistoricalCase(case_id=5, diagnosis="皮带松弛", fault_code="ME-003",
                   device_model="PUMP-CW200", component="传动轴",
                   symptoms=["异常噪音", "转速波动"],
                   repair_steps=["检查皮带张力", "调节张紧轮位置",
                                 "更换磨损皮带", "对中校准"],
                   spare_parts=["SPA2120V型带2条", "张紧轮总成"],
                   repair_hours=2.5, success=True,
                   notes="皮带使用超过2年，橡胶老化",
                   feature_vector=[1.0, 3.0, 0.30, 0.15, 0.78, 0.10, 0.65, 0.30]),
    HistoricalCase(case_id=6, diagnosis="变频器IGBT击穿", fault_code="EL-003",
                   device_model="INV-FR740", component="变频器",
                   symptoms=["电流异常", "温度过高", "异常噪音"],
                   repair_steps=["断电并测量直流母线电压", "拆卸变频器模块",
                                 "更换IGBT功率模块", "检查驱动电路",
                                 "低压测试后带载运行"],
                   spare_parts=["IGBT模块7MBR50SA120", "导热硅脂"],
                   repair_hours=6.0, success=True,
                   notes="散热不良导致IGBT过热击穿",
                   feature_vector=[2.0, 5.0, 0.35, 0.80, 0.55, 0.75, 0.40, 0.30]),
    HistoricalCase(case_id=7, diagnosis="电源模块电容老化", fault_code="EL-004",
                   device_model="PSU-DC24", component="电源",
                   symptoms=["电流异常", "温度过高"],
                   repair_steps=["断电后测量电容ESR", "更换滤波电容组",
                                 "检查整流桥", "上电测量输出电压纹波"],
                   spare_parts=["4700μF/63V电解电容×4", "整流桥KBPC3510"],
                   repair_hours=4.0, success=True,
                   notes="电解电容使用超过5年，ESR超标",
                   feature_vector=[2.0, 6.0, 0.10, 0.60, 0.15, 0.70, 0.80, 0.30]),
    HistoricalCase(case_id=8, diagnosis="齿轮齿面点蚀", fault_code="ME-004",
                   device_model="CNC-VM850", component="齿轮",
                   symptoms=["异常振动", "异常噪音"],
                   repair_steps=["拆卸齿轮箱盖", "目视检查齿面",
                                 "测量齿轮间隙", "更换磨损齿轮组",
                                 "重新调整啮合间隙"],
                   spare_parts=["斜齿轮组M3Z24", "齿轮箱密封垫"],
                   repair_hours=5.5, success=True,
                   notes="润滑不良导致齿面接触疲劳",
                   feature_vector=[1.0, 2.0, 0.80, 0.30, 0.72, 0.10, 0.55, 0.30]),
    HistoricalCase(case_id=9, diagnosis="绝缘老化漏电", fault_code="EL-005",
                   device_model="MOT-YE3", component="电机",
                   symptoms=["绝缘下降", "电流异常"],
                   repair_steps=["测量对地绝缘电阻", "拆卸电机端盖",
                                 "检查绕组绝缘层", "局部绝缘修复",
                                 "真空浸漆烘干"],
                   spare_parts=["F级绝缘漆3L", "引出线"],
                   repair_hours=7.0, success=True,
                   notes="电机运行环境湿度偏高",
                   feature_vector=[2.0, 4.0, 0.20, 0.30, 0.10, 0.55, 0.70, 0.85]),
    HistoricalCase(case_id=10, diagnosis="水泵机械密封失效", fault_code="ME-005",
                   device_model="PUMP-CW300", component="水泵",
                   symptoms=["异常振动", "异常噪音", "压力异常"],
                   repair_steps=["排空泵体介质", "拆卸泵盖和叶轮",
                                 "更换机械密封动静环", "检查轴套磨损",
                                 "回装并试压"],
                   spare_parts=["机械密封BIA-35", "轴套", "密封垫"],
                   repair_hours=5.0, success=True,
                   notes="密封面磨损导致泄漏",
                   feature_vector=[1.5, 8.0, 0.65, 0.20, 0.60, 0.15, 0.30, 0.50]),
]


def _extract_feature_vector(data: dict[str, Any]) -> list[float]:
    """从当前故障数据提取特征向量"""
    vec = [0.0] * len(FEATURE_DIMENSIONS)

    # 故障大类
    cat = data.get("fault_category") or data.get("故障大类", "机械故障")
    vec[0] = CATEGORY_ENCODING.get(cat, 1.0)

    # 部件类型
    comp = data.get("component") or data.get("部件", "")
    vec[1] = COMPONENT_ENCODING.get(comp, 5)

    # 各参数归一化
    vec[2] = min(1.0, float(data.get("vibration", 0)) / 10.0)
    vec[3] = min(1.0, float(data.get("temperature", 0)) / 85.0)
    vec[4] = min(1.0, float(data.get("noise_db", 0)) / 90.0)
    vec[5] = min(1.0, float(data.get("current_deviation", 0)) / 20.0)
    vec[6] = min(1.0, float(data.get("runtime_hours", 0)) / 10000.0)
    env = data.get("environment", "室内")
    vec[7] = 0.3 if env == "室内" else (0.7 if env == "室外" else 1.0)

    return vec


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    """计算两个向量的余弦相似度"""
    if len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = sqrt(sum(x * x for x in a))
    norm_b = sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def find_similar_cases(
    fault_data: dict[str, Any],
    top_k: int = 5,
    min_similarity: float = 0.3,
    same_fault_boost: float = 0.15,
) -> RepairRecommendation:
    """基于余弦相似度匹配历史案例并推荐维修方案。

    Args:
        fault_data: 当前故障的特征数据
        top_k: 返回的最佳匹配数
        min_similarity: 最低相似度阈值
        same_fault_boost: 同故障代码的加权提升

    Returns:
        RepairRecommendation 包含排序匹配、推荐方案和汇总
    """
    current_vector = _extract_feature_vector(fault_data)
    current_fault_code = fault_data.get("fault_code", "")

    # 计算所有历史案例的相似度
    raw_matches: list[tuple[HistoricalCase, float, list[str]]] = []
    for case in HISTORICAL_CASES:
        if not case.feature_vector:
            continue
        sim = _cosine_similarity(current_vector, case.feature_vector)

        # 同故障类型加权
        if current_fault_code and case.fault_code == current_fault_code:
            sim = min(1.0, sim + same_fault_boost)

        reasons = _build_match_reasons(case, current_vector, fault_data)
        if sim >= min_similarity:
            raw_matches.append((case, sim, reasons))

    # 按相似度排序
    raw_matches.sort(key=lambda x: x[1], reverse=True)
    top_matches = raw_matches[:top_k]

    match_results: list[CaseMatch] = [
        CaseMatch(case=item[0], similarity=round(item[1], 4),
                  match_reasons=item[2], recommended=(i == 0))
        for i, item in enumerate(top_matches)
    ]

    # 聚合推荐方案
    top_case = top_matches[0][0] if top_matches else None
    all_steps: list[str] = []
    all_parts: set[str] = set()
    total_hours: list[float] = []
    for m in match_results[:3]:
        all_steps.extend(m.case.repair_steps)
        for part in m.case.spare_parts:
            all_parts.add(part)
        total_hours.append(m.case.repair_hours)

    unique_steps = list(dict.fromkeys(all_steps))
    avg_hours = sum(total_hours) / len(total_hours) if total_hours else 0

    top_sim = top_matches[0][1] if top_matches else 0.0

    # 摘要
    if top_case:
        summary = (f"推荐方案：{top_case.diagnosis}（相似度{top_sim:.0%}），"
                   f"参考时长{top_case.repair_hours}h，"
                   f"参考{min(top_k, len(match_results))}个历史案例")
    else:
        summary = "未找到相似历史案例，请创建新维修方案"

    return RepairRecommendation(
        match_results=match_results,
        top_recommendation=top_case,
        confidence=round(top_sim, 4),
        aggregated_steps=unique_steps,
        aggregated_parts=sorted(all_parts),
        estimated_hours=round(avg_hours, 1),
        summary=summary,
    )


def _build_match_reasons(case: HistoricalCase, current_vec: list[float],
                         data: dict[str, Any]) -> list[str]:
    """生成匹配理由"""
    reasons: list[str] = []
    if case.fault_code:
        reasons.append(f"故障类型：{case.diagnosis}")
    if case.device_model:
        # 检查是否同型号
        current_model = data.get("device_model", "")
        if case.device_model == current_model:
            reasons.append("同设备型号匹配")
    symptoms = data.get("symptoms") or data.get("症候", [])
    if isinstance(symptoms, str):
        symptoms = [symptoms]
    common = set(case.symptoms) & set(symptoms)
    if common:
        reasons.append(f"共同症候：{'、'.join(common)}")
    return reasons


def get_case_library_metadata() -> dict[str, Any]:
    """返回案例库元数据"""
    return {
        "total_cases": len(HISTORICAL_CASES),
        "device_models": sorted(set(c.device_model for c in HISTORICAL_CASES)),
        "fault_codes": sorted(set(c.fault_code for c in HISTORICAL_CASES)),
        "avg_repair_hours": round(
            sum(c.repair_hours for c in HISTORICAL_CASES) / len(HISTORICAL_CASES), 1),
        "success_rate": sum(1 for c in HISTORICAL_CASES if c.success) / len(HISTORICAL_CASES),
        "feature_dimensions": FEATURE_DIMENSIONS,
    }