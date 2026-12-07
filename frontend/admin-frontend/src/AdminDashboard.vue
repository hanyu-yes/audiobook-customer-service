<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import {
  adminMetrics,
  aiMetrics,
  getTraceDetail,
  listKnowledge,
  listRuns,
  uploadKnowledge,
} from './api'
import { session } from './session'

const emit = defineEmits(['logout'])

const metrics = ref(null)
const aiStats = ref(null)
const runs = ref([])
const knowledge = ref([])
const selectedTraceId = ref('')
const traceDetail = ref(null)
const loadingTrace = ref(false)
const loadingRuns = ref(true)
const loadingKnowledge = ref(true)
const uploading = ref(false)
const error = ref('')
const notice = ref('')
const expandedKb = ref('')
const fileInput = ref(null)

let refreshTimer = null

const STATE_META = {
  ANSWER: { label: '已答复', cls: 'pill-green' },
  CLARIFY: { label: '澄清', cls: 'pill-blue' },
  DECLINE: { label: '婉拒', cls: 'pill-gray' },
  REQUEST_HANDOFF: { label: '转人工', cls: 'pill-amber' },
  FAILED: { label: '失败', cls: 'pill-red' },
}

function stateMeta(state) {
  return STATE_META[state] || { label: state || '未知', cls: 'pill-gray' }
}

function formatNumber(value) {
  const number = Number(value)
  return Number.isFinite(number) ? number.toLocaleString('zh-CN') : '—'
}

function formatLatency(value) {
  const number = Number(value)
  if (!Number.isFinite(number)) return '—'
  return number >= 1000 ? `${(number / 1000).toFixed(1)} s` : `${Math.round(number)} ms`
}

function formatDate(value) {
  if (!value) return ''
  const parsed = new Date(String(value).replace(' ', 'T'))
  if (Number.isNaN(parsed.getTime())) return String(value)
  const pad = (n) => String(n).padStart(2, '0')
  return `${pad(parsed.getMonth() + 1)}-${pad(parsed.getDate())} ${pad(parsed.getHours())}:${pad(parsed.getMinutes())}`
}

function shortId(id) {
  return String(id || '').replace(/^trace_/, '').slice(0, 10)
}

function pretty(value) {
  if (typeof value === 'string') return value
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}

const serviceStats = computed(() => [
  { label: '会话总数', en: 'CONVERSATIONS', value: metrics.value?.conversations ?? '—' },
  { label: '工单总数', en: 'HANDOFFS', value: metrics.value?.handoffs ?? '—' },
  { label: '排队中', en: 'QUEUED', value: metrics.value?.queued ?? '—', warm: Number(metrics.value?.queued) > 0 },
  { label: '人工服务中', en: 'IN SERVICE', value: metrics.value?.human ?? '—', warm: Number(metrics.value?.human) > 0 },
])

const aiStatCards = computed(() => [
  { label: 'AI 运行次数', en: 'AGENT RUNS', value: formatNumber(aiStats.value?.agent_runs) },
  { label: '平均时延', en: 'AVG LATENCY', value: formatLatency(aiStats.value?.average_latency_ms) },
  { label: '输入 Tokens', en: 'INPUT TOKENS', value: formatNumber(aiStats.value?.input_tokens) },
  { label: '输出 Tokens', en: 'OUTPUT TOKENS', value: formatNumber(aiStats.value?.output_tokens) },
])

async function loadMetrics() {
  try {
    const [cs, ai] = await Promise.all([adminMetrics(session.token), aiMetrics(session.token)])
    metrics.value = cs
    aiStats.value = ai
    error.value = ''
  } catch (e) {
    error.value = e.message
  }
}

async function loadRuns() {
  loadingRuns.value = true
  try {
    runs.value = (await listRuns(session.token)) || []
  } catch (e) {
    error.value = e.message
  } finally {
    loadingRuns.value = false
  }
}

async function loadKnowledge() {
  loadingKnowledge.value = true
  try {
    knowledge.value = (await listKnowledge(session.token)) || []
  } catch (e) {
    error.value = e.message
  } finally {
    loadingKnowledge.value = false
  }
}

async function refreshAll() {
  notice.value = ''
  await Promise.all([loadMetrics(), loadRuns(), loadKnowledge()])
}

async function selectTrace(run) {
  selectedTraceId.value = run.id
  traceDetail.value = null
  loadingTrace.value = true
  try {
    traceDetail.value = await getTraceDetail(session.token, run.id)
  } catch (e) {
    error.value = e.message
  } finally {
    loadingTrace.value = false
  }
}

function triggerUpload() {
  fileInput.value?.click()
}

async function onFileChange(event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file) return
  uploading.value = true
  error.value = ''
  notice.value = ''
  try {
    const data = await uploadKnowledge(session.token, file)
    notice.value = `已上传「${data.file_name}」，写入 ${data.chunks} 条知识片段`
    await loadKnowledge()
  } catch (e) {
    error.value = e.message
  } finally {
    uploading.value = false
  }
}

function toggleKb(id) {
  expandedKb.value = expandedKb.value === id ? '' : id
}

function kbWords(content) {
  return String(content || '').replace(/\s+/g, '').length
}

onMounted(async () => {
  await refreshAll()
  refreshTimer = setInterval(() => {
    loadMetrics()
    loadRuns()
  }, 30000)
})

onBeforeUnmount(() => {
  if (refreshTimer) clearInterval(refreshTimer)
})
</script>

<template>
  <div class="app-shell">
    <header class="topbar">
      <div class="topbar-inner">
        <div class="brand">
          <div class="brand-seal">管</div>
          <div class="brand-text">
            <b>小满听书</b>
            <span>管理后台 · ADMIN CONSOLE</span>
          </div>
        </div>
        <div class="topbar-right">
          <button class="link-btn" @click="refreshAll">刷新</button>
          <div class="user-chip">
            <div class="user-avatar">管</div>
            <b>{{ session.user?.nickname || '管理员' }}</b>
          </div>
          <span class="pill pill-green">ADMIN</span>
          <button class="link-btn" @click="emit('logout')">退出</button>
        </div>
      </div>
    </header>

    <main class="dashboard">
      <p v-if="error" class="notice error dash-notice">{{ error }}</p>
      <p v-if="notice" class="notice dash-notice">{{ notice }}</p>

      <section>
        <div class="section-head">
          <h2>服务概览</h2>
          <span>customer-service · 实时统计 · 每 30 秒自动刷新</span>
        </div>
        <div class="stat-grid">
          <div v-for="card in serviceStats" :key="card.en" class="stat-card card" :class="{ warm: card.warm }">
            <span class="stat-label">{{ card.label }}</span>
            <b class="stat-value">{{ card.value }}</b>
            <span class="stat-en">{{ card.en }}</span>
          </div>
        </div>
      </section>

      <section>
        <div class="section-head">
          <h2>AI 运行</h2>
          <span>ai-service · 全部轨迹累计</span>
        </div>
        <div class="stat-grid">
          <div v-for="card in aiStatCards" :key="card.en" class="stat-card card">
            <span class="stat-label">{{ card.label }}</span>
            <b class="stat-value">{{ card.value }}</b>
            <span class="stat-en">{{ card.en }}</span>
          </div>
        </div>
      </section>

      <section class="ops-grid">
        <div class="card runs-panel">
          <div class="panel-head">
            <h2>最近运行轨迹</h2>
            <span class="pill">{{ runs.length }} / 30</span>
          </div>
          <div class="runs-list">
            <button
              v-for="run in runs"
              :key="run.id"
              class="run-item"
              :class="{ active: run.id === selectedTraceId }"
              @click="selectTrace(run)"
            >
              <div class="run-row">
                <span class="pill" :class="stateMeta(run.state).cls">{{ stateMeta(run.state).label }}</span>
                <span class="run-model">{{ run.model_name || '—' }}</span>
                <span class="run-latency">{{ formatLatency(run.latency_ms) }}</span>
              </div>
              <div class="run-meta">
                <span>{{ shortId(run.id) }}</span>
                <span>入 {{ formatNumber(run.input_tokens) }} · 出 {{ formatNumber(run.output_tokens) }}</span>
              </div>
            </button>
            <div v-if="loadingRuns && !runs.length" class="spinner"></div>
            <div v-else-if="!runs.length" class="empty-state small">
              <p>暂无运行记录</p>
            </div>
          </div>
        </div>

        <div class="card trace-panel">
          <div class="panel-head">
            <h2>轨迹详情</h2>
            <span v-if="traceDetail" class="pill" :class="stateMeta(traceDetail.run.state).cls">
              {{ stateMeta(traceDetail.run.state).label }}
            </span>
          </div>
          <div v-if="!selectedTraceId" class="empty-state small trace-empty">
            <div class="glyph">迹</div>
            <p>选择左侧一条轨迹<br />查看回复内容与工具调用</p>
          </div>
          <div v-else-if="loadingTrace" class="spinner"></div>
          <div v-else-if="traceDetail" class="trace-body">
            <div class="trace-meta">
              <span>提示词 · {{ traceDetail.run.prompt_version || '—' }}</span>
              <span>Tokens · 入 {{ formatNumber(traceDetail.run.input_tokens) }} / 出 {{ formatNumber(traceDetail.run.output_tokens) }}</span>
            </div>
            <div v-if="traceDetail.run.outcome?.text" class="trace-block">
              <h3>回复内容</h3>
              <p class="trace-text">{{ traceDetail.run.outcome.text }}</p>
            </div>
            <div class="trace-block">
              <h3>工具调用 · {{ traceDetail.tool_calls?.length || 0 }}</h3>
              <div v-for="call in traceDetail.tool_calls" :key="call.tool_call_id" class="tool-call">
                <div class="tool-row">
                  <b>{{ call.tool_name }}</b>
                  <span>{{ formatLatency(call.latency_ms) }}</span>
                </div>
                <pre>{{ pretty(call.arguments) }}</pre>
              </div>
              <p v-if="!traceDetail.tool_calls?.length" class="trace-muted">本次运行没有调用业务工具</p>
            </div>
          </div>
        </div>
      </section>

      <section class="card kb-panel">
        <div class="panel-head">
          <h2>知识库</h2>
          <div class="kb-actions">
            <span class="pill">{{ knowledge.length }} 份文档</span>
            <input ref="fileInput" type="file" accept=".pdf,.md,.txt" hidden @change="onFileChange" />
            <button class="btn btn-primary btn-sm" :disabled="uploading" @click="triggerUpload">
              {{ uploading ? '上传中…' : '上传文档' }}
            </button>
          </div>
        </div>
        <p class="kb-hint">支持 PDF / Markdown / TXT 上传，AI 政策问答会直接引用知识库内容</p>
        <div class="kb-list">
          <button v-for="item in knowledge" :key="item.id" class="kb-item" @click="toggleKb(item.id)">
            <div class="kb-row">
              <b>{{ item.file_name }}</b>
              <span class="kb-meta">{{ formatDate(item.created_at) }} · {{ kbWords(item.content) }} 字</span>
            </div>
            <pre v-if="expandedKb === item.id" class="kb-preview">{{ (item.content || '').slice(0, 500) }}{{ (item.content || '').length > 500 ? '…' : '' }}</pre>
          </button>
          <div v-if="loadingKnowledge && !knowledge.length" class="spinner"></div>
          <div v-else-if="!knowledge.length" class="empty-state small">
            <p>知识库暂无内容，上传一份规则文档试试</p>
          </div>
        </div>
      </section>
    </main>

    <footer class="footer">小满听书 · 管理后台 · 清新淡雅</footer>
  </div>
</template>

<style scoped>
.dashboard {
  flex: 1;
  width: min(1440px, 100% - 40px);
  margin: 22px auto 30px;
  display: flex;
  flex-direction: column;
  gap: 22px;
}

.dash-notice {
  margin: 0;
}

.section-head {
  display: flex;
  align-items: baseline;
  gap: 14px;
  margin: 0 4px 12px;
}

.section-head h2 {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 20px;
  font-weight: 600;
  letter-spacing: 0.12em;
}

.section-head span {
  color: var(--muted);
  font-size: 12px;
  letter-spacing: 0.06em;
}

.stat-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}

.stat-card {
  padding: 18px 22px 14px;
}

.stat-card.warm {
  border-color: rgba(197, 160, 94, 0.45);
  background: linear-gradient(160deg, #ffffff 42%, var(--accent-wash) 100%);
}

.stat-label {
  color: var(--ink-soft);
  font-size: 13px;
  letter-spacing: 0.08em;
}

.stat-value {
  display: block;
  font-family: var(--font-serif);
  font-size: 32px;
  font-weight: 600;
  line-height: 1.35;
  margin: 4px 0 2px;
  color: var(--primary-deep);
}

.stat-en {
  font-size: 10px;
  color: var(--muted);
  letter-spacing: 0.22em;
}

.ops-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr);
  gap: 18px;
  align-items: stretch;
}

.runs-panel,
.trace-panel {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  max-height: 560px;
}

.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 17px 22px 13px;
  border-bottom: 1px solid var(--line);
}

.panel-head h2 {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 18px;
  font-weight: 600;
  letter-spacing: 0.1em;
}

.runs-list {
  flex: 1;
  overflow-y: auto;
  padding: 12px;
}

.runs-list::-webkit-scrollbar,
.trace-body::-webkit-scrollbar {
  width: 6px;
}

.runs-list::-webkit-scrollbar-thumb,
.trace-body::-webkit-scrollbar-thumb {
  background: #ddd8ca;
  border-radius: 3px;
}

.run-item {
  width: 100%;
  text-align: left;
  border: 1px solid var(--line);
  background: #fdfcf9;
  border-radius: 13px;
  padding: 11px 14px;
  margin-bottom: 9px;
  transition: all 0.2s ease;
}

.run-item:hover {
  border-color: rgba(79, 125, 109, 0.4);
  transform: translateX(2px);
}

.run-item.active {
  border-color: var(--primary);
  background: var(--primary-wash);
  box-shadow: var(--shadow-soft);
}

.run-row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.run-model {
  font-size: 12px;
  color: var(--ink-soft);
  letter-spacing: 0.02em;
}

.run-latency {
  margin-left: auto;
  font-size: 12px;
  color: var(--muted);
}

.run-meta {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  margin-top: 6px;
  color: var(--muted);
  font-size: 11px;
  letter-spacing: 0.03em;
}

.pill-red {
  background: rgba(176, 91, 80, 0.1);
  color: var(--danger);
}

.pill-gray {
  background: var(--paper-deep);
  color: var(--muted);
}

.pill-blue {
  background: #e8ecf3;
  color: #5c6b85;
}

.trace-empty {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}

.trace-body {
  padding: 14px 22px 20px;
  overflow-y: auto;
}

.trace-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 18px;
  color: var(--muted);
  font-size: 12px;
  margin-bottom: 6px;
}

.trace-block h3 {
  font-family: var(--font-serif);
  font-size: 14px;
  font-weight: 600;
  letter-spacing: 0.08em;
  margin: 16px 0 8px;
  color: var(--ink);
}

.trace-text {
  margin: 0;
  background: var(--primary-wash);
  border-radius: 12px;
  padding: 12px 15px;
  font-size: 13px;
  line-height: 1.8;
  white-space: pre-wrap;
  word-break: break-word;
}

.tool-call {
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 10px 14px;
  margin-bottom: 10px;
  background: #fdfcf9;
}

.tool-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  font-size: 13px;
}

.tool-row span {
  color: var(--muted);
  font-size: 12px;
}

.tool-call pre {
  margin: 8px 0 0;
  background: var(--paper);
  border-radius: 8px;
  padding: 10px 12px;
  font-size: 11.5px;
  color: var(--ink-soft);
  overflow-x: auto;
  white-space: pre-wrap;
  word-break: break-word;
}

.trace-muted {
  color: var(--muted);
  font-size: 12.5px;
  margin: 4px 0;
}

.kb-panel {
  padding-bottom: 16px;
}

.kb-hint {
  margin: 10px 22px 0;
  color: var(--muted);
  font-size: 12px;
  letter-spacing: 0.03em;
}

.kb-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.btn-sm {
  padding: 7px 18px;
  font-size: 13px;
}

.kb-list {
  padding: 12px 14px 0;
}

.kb-item {
  width: 100%;
  text-align: left;
  border: 1px solid var(--line);
  background: #fdfcf9;
  border-radius: 13px;
  padding: 12px 16px;
  margin-bottom: 9px;
  transition: all 0.2s ease;
}

.kb-item:hover {
  border-color: rgba(79, 125, 109, 0.4);
}

.kb-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 14px;
}

.kb-row b {
  font-size: 13.5px;
  font-weight: 600;
  word-break: break-all;
}

.kb-meta {
  color: var(--muted);
  font-size: 11.5px;
  white-space: nowrap;
}

.kb-preview {
  margin: 10px 0 0;
  background: var(--paper);
  border-radius: 10px;
  padding: 12px 14px;
  font-size: 12px;
  line-height: 1.8;
  color: var(--ink-soft);
  white-space: pre-wrap;
  word-break: break-word;
}

@media (max-width: 980px) {
  .stat-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .ops-grid {
    grid-template-columns: 1fr;
  }

  .runs-panel,
  .trace-panel {
    max-height: 440px;
  }
}
</style>
