"""AI 设备故障诊断台核心推理引擎。

本包包含六个独立 AI 推理模块：
- diagnosis_engine: 症候-故障决策树规则引擎
- anomaly_detector: 监测数据滑动窗口异常检测
- bayesian_root_cause: 贝叶斯网络故障根因推理
- case_similarity: 历史案例相似度维修方案匹配
- spare_predictor: 备件需求时间序列预测
- diagnostic_accuracy: 诊断准确率统计与模型迭代
"""