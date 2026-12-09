<template>
  <section class="diag-panel" data-testid="diagnosis-panel">
    <h3>故障诊断台</h3>
    <div class="diag-controls">
      <label class="diag-field">
        <span>选择故障</span>
        <select v-model="selectedFault" data-testid="diag-fault-select" @change="onSelectFault">
          <option value="">请选择故障编号</option>
          <option v-for="fault in faults" :key="String(fault.id)" :value="String(fault['故障编号'])">
            {{ fault['故障编号'] }}
          </option>
        </select>
      </label>
      <button
        class="btn primary"
        data-testid="diag-run"
        type="button"
        :disabled="!selectedFault || running.has(selectedFault)"
        @click="runDiagnosis"
      >
        {{ running.has(selectedFault) ? '诊断中…' : '执行诊断' }}
      </button>
      <button
        class="btn"
        data-testid="diag-confirm"
        type="button"
        :disabled="!panel || !panel.entryId || panel.status === '已确认'"
        @click="confirmDiagnosis"
      >
        确认诊断
      </button>
    </div>
    <div v-if="panel" class="diag-result" data-testid="diag-panel">
      <p><strong>当前故障：</strong><span data-testid="diag-panel-fault">{{ panel.fault }}</span></p>
      <p><strong>诊断状态：</strong><span data-testid="diag-panel-status">{{ panel.status }}</span></p>
      <p><strong>诊断结论：</strong><span data-testid="diag-panel-conclusion">{{ panel.conclusion || '—' }}</span></p>
      <p><strong>候选方案：</strong></p>
      <ul data-testid="diag-panel-candidates">
        <li v-for="candidate in panel.candidates" :key="candidate">{{ candidate }}</li>
        <li v-if="!panel.candidates.length">暂无候选方案</li>
      </ul>
    </div>
    <p v-if="panelError" class="error-text" data-testid="diag-panel-error">{{ panelError }}</p>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { createEntry, listEntries, runAction } from '@/api/backend-service'
import type { EntryRow } from '@/data/types'

type PanelState = {
  fault: string
  entryId: number | null
  status: string
  conclusion: string
  candidates: string[]
}

const emit = defineEmits<{ (e: 'changed'): void }>()

const faults = ref<EntryRow[]>([])
const selectedFault = ref('')
const panel = ref<PanelState | null>(null)
const panelError = ref('')
// 每个故障各自跟踪在途请求：并发诊断不同故障互不阻塞
const running = ref<Set<string>>(new Set())
// 单调递增序号：切换故障或重新发起都会让在途的旧答复失效，
// 晚到的答复不允许改写当前已选故障的面板。
let requestSeq = 0

function isCurrent(seq: number, fault: string): boolean {
  return seq === requestSeq && selectedFault.value === fault
}

function toPanel(fault: string, entry: EntryRow | null): PanelState {
  if (!entry) {
    return { fault, entryId: null, status: '未诊断', conclusion: '', candidates: [] }
  }
  const candidates = String(entry['候选方案'] ?? '')
    .split(/[；;]/)
    .map((item) => item.trim())
    .filter((item) => item && item !== '无')
  return {
    fault,
    entryId: Number(entry.id),
    status: String(entry.status ?? ''),
    conclusion: String(entry['诊断结论'] ?? ''),
    candidates,
  }
}

async function loadFaults() {
  const result = await listEntries('fault_log')
  faults.value = result.items
}

async function onSelectFault() {
  const fault = selectedFault.value
  const seq = ++requestSeq
  panelError.value = ''
  panel.value = fault ? { fault, entryId: null, status: '查询中…', conclusion: '', candidates: [] } : null
  if (!fault) return
  try {
    const existing = await listEntries('diag_log', { 关联故障编号: fault })
    if (!isCurrent(seq, fault)) return
    const entry = existing.items.find((row) => String(row['关联故障编号']) === fault) ?? null
    panel.value = toPanel(fault, entry)
  } catch (error) {
    if (isCurrent(seq, fault)) {
      panelError.value = error instanceof Error ? error.message : '诊断记录读取失败'
    }
  }
}

async function ensureEntry(fault: string): Promise<EntryRow> {
  // 相同原请求只记一次：先按关联故障编号复用已有诊断记录
  const existing = await listEntries('diag_log', { 关联故障编号: fault })
  const found = existing.items.find((row) => String(row['关联故障编号']) === fault)
  if (found) return found
  const created = await createEntry('diag_log', {
    诊断编号: `DG-${fault}`,
    关联故障编号: fault,
    诊断结论: '待诊断',
  })
  if (!created.ok || !created.entry) throw new Error(created.message || '诊断记录登记失败')
  return created.entry
}

async function runDiagnosis() {
  const fault = selectedFault.value
  if (!fault || running.value.has(fault)) return
  const seq = ++requestSeq
  panelError.value = ''
  running.value = new Set(running.value).add(fault)
  try {
    const entry = await ensureEntry(fault)
    if (!isCurrent(seq, fault)) return
    const result = await runAction('diag_log', Number(entry.id), '执行诊断')
    if (!result.ok) throw new Error(result.message)
    if (!isCurrent(seq, fault) || !result.entry) return
    panel.value = toPanel(fault, result.entry)
    emit('changed')
  } catch (error) {
    if (isCurrent(seq, fault)) {
      panelError.value = error instanceof Error ? error.message : '执行诊断失败'
    }
  } finally {
    const next = new Set(running.value)
    next.delete(fault)
    running.value = next
  }
}

async function confirmDiagnosis() {
  const fault = selectedFault.value
  const current = panel.value
  if (!fault || !current || current.entryId === null) return
  const seq = ++requestSeq
  panelError.value = ''
  try {
    const result = await runAction('diag_log', current.entryId, '确认诊断')
    if (!result.ok) throw new Error(result.message)
    if (!isCurrent(seq, fault) || !result.entry) return
    panel.value = toPanel(fault, result.entry)
    emit('changed')
  } catch (error) {
    if (isCurrent(seq, fault)) {
      panelError.value = error instanceof Error ? error.message : '确认诊断失败'
    }
  }
}

onMounted(() => {
  loadFaults().catch((error: unknown) => {
    panelError.value = error instanceof Error ? error.message : '故障列表读取失败'
  })
})
</script>

<style scoped>
.diag-panel {
  border: 1px solid var(--line, #d4dcd8);
  border-radius: 10px;
  padding: 14px 16px;
  margin-bottom: 16px;
  background: #f7faf9;
}
.diag-panel h3 {
  margin: 0 0 10px;
  font-size: 15px;
}
.diag-controls {
  display: flex;
  align-items: flex-end;
  gap: 10px;
  flex-wrap: wrap;
}
.diag-field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 13px;
}
.diag-field select {
  min-width: 220px;
  padding: 6px 8px;
}
.diag-result {
  margin-top: 12px;
  font-size: 13px;
}
.diag-result p {
  margin: 4px 0;
}
.diag-result ul {
  margin: 4px 0 0;
  padding-left: 18px;
}
</style>
