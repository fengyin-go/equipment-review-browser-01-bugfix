/** 工作台的记录、分页结果与操作回执。 */

export type EntryRow = {
  id: number
  status: string
  pending: boolean
  abnormal: boolean
  [field: string]: string | number | boolean
}

export type ModuleMeta = {
  key: string
  name: string
  entity: string
  desc: string
  fields: string[]
  statuses: string[]
  actions: string[]
  actionTargets: Record<string, string>
  hold?: { action: string; source: string; match_field: string; source_status: string; message: string } | null
  metrics: string[]
}

export type PageResult = {
  items: EntryRow[]
  total: number
  page: number
  size: number
}

export type ActionResult = {
  ok: boolean
  message: string
  entry?: EntryRow
}

export type OverviewResult = {
  cards: { label: string; value: number }[]
  modules: { name: string; created: number; pending: number; abnormal: number }[]
}

/** AI诊断结果 */
export type DiagnosisResult = {
  diagnosis: string
  fault_code: string
  confidence: number
  decision_path: string[]
  rule_matches: { symptom: string; field: string; value: number; threshold: number }[]
  alternative_diagnoses: { diagnosis: string; fault_code: string; score: number }[]
  requires_manual_review: boolean
  review_reason: string | null
}

/** 异常检测结果 */
export type AnomalyResult = {
  metric: string
  device_id: string
  total_points: number
  anomaly_points: { index: number; timestamp: string; value: number; deviation_sigma: number }[]
  anomaly_count: number
  anomaly_rate: number
  trend_score: number
  summary: string
}

/** 根因推理结果 */
export type RootCauseResult = {
  primary_cause: { name: string; code: string; probability: number } | null
  all_causes: { name: string; code: string; posterior: number }[]
  explanation: string
}

/** 案例匹配结果 */
export type CaseMatchResult = {
  matches: { diagnosis: string; similarity: number; repair_steps: string[]; spare_parts: string[]; repair_hours: number }[]
  aggregated_steps: string[]
  aggregated_parts: string[]
  estimated_hours: number
  summary: string
}

/** 备件预测结果 */
export type SparePrediction = {
  part_id: string
  part_name: string
  current_stock: number
  predicted_demand: number
  safety_stock: number
  stock_status: string
  trend: string
  days_until_empty: number
}

/** 准确率报告 */
export type AccuracyReport = {
  total_diagnoses: number
  correct_diagnoses: number
  overall_accuracy: number
  trend: string
  recommendations: string[]
}