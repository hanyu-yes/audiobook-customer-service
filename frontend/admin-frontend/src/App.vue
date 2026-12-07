<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import AdminDashboard from './AdminDashboard.vue'
import {
  acceptHandoff,
  createRealtimeConnection,
  demoLogin,
  getHandoffMessages,
  listHandoffs,
  replyHandoff,
  resolveHandoff,
} from './api'
import { session, setSession, clearSession } from './session'

const loginLoading = ref('')
const loginError = ref('')

const handoffs = ref([])
const selectedId = ref('')
const detail = ref(null)
const replyDraft = ref('')
const sending = ref(false)
const busy = ref('')
const error = ref('')
const connected = ref(false)
const messagesEl = ref(null)

let connection = null
let pollTimer = null
let refreshTimer = null

const selected = computed(() => handoffs.value.find((item) => item.id === selectedId.value) || null)
const waitingCount = computed(() => handoffs.value.filter((item) => item.status === 'WAITING').length)
const activeCount = computed(() => handoffs.value.filter((item) => item.status === 'ACTIVE').length)

async function login(username) {
  if (loginLoading.value) return
  loginLoading.value = username
  loginError.value = ''
  try {
    const data = await demoLogin(username)
    if (data.role !== 'staff' && data.role !== 'admin') {
      throw new Error('该账号无权进入管理端')
    }
    setSession(data)
    if (data.role === 'staff') await bootstrap()
  } catch (e) {
    loginError.value = e.message
    clearSession()
  } finally {
    loginLoading.value = ''
  }
}

function logout() {
  connection?.close()
  connection = null
  if (pollTimer) clearInterval(pollTimer)
  pollTimer = null
  if (refreshTimer) clearTimeout(refreshTimer)
  refreshTimer = null
  clearSession()
  handoffs.value = []
  selectedId.value = ''
  detail.value = null
}

function statusText(status) {
  return status === 'ACTIVE' ? '服务中' : '等待接入'
}

function formatDate(value) {
  if (!value) return ''
  const parsed = new Date(String(value).replace(' ', 'T'))
  if (Number.isNaN(parsed.getTime())) return String(value)
  const pad = (n) => String(n).padStart(2, '0')
  return `${pad(parsed.getMonth() + 1)}-${pad(parsed.getDate())} ${pad(parsed.getHours())}:${pad(parsed.getMinutes())}`
}

function messageText(message) {
  const content = message?.content
  if (typeof content === 'string') return content
  return content?.text || ''
}

function scrollMessages() {
  requestAnimationFrame(() => {
    if (messagesEl.value) messagesEl.value.scrollTop = messagesEl.value.scrollHeight
  })
}

async function loadHandoffs() {
  try {
    const data = await listHandoffs(session.token)
    const list = Array.isArray(data) ? data : []
    list.sort((a, b) => {
      if (a.status !== b.status) return a.status === 'WAITING' ? -1 : 1
      return String(a.created_at).localeCompare(String(b.created_at))
    })
    handoffs.value = list
    if (selectedId.value && !list.some((item) => item.id === selectedId.value)) {
      selectedId.value = ''
      detail.value = null
    }
  } catch (e) {
    error.value = e.message
  }
}

async function loadMessages() {
  if (!selectedId.value) return
  try {
    const data = await getHandoffMessages(session.token, selectedId.value)
    detail.value = data?.messages
      ? { ...data, messages: data.messages.map((message) => ({ ...message, role: String(message.role || '').toLowerCase() })) }
      : data
    scrollMessages()
  } catch (e) {
    error.value = e.message
  }
}

async function select(item) {
  selectedId.value = item.id
  detail.value = null
  await loadMessages()
}

async function accept() {
  if (!selected.value || busy.value) return
  busy.value = 'accept'
  error.value = ''
  try {
    await acceptHandoff(session.token, selected.value.id)
    await loadHandoffs()
    await loadMessages()
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = ''
  }
}

async function resolve() {
  if (!selected.value || busy.value) return
  busy.value = 'resolve'
  error.value = ''
  try {
    await resolveHandoff(session.token, selected.value.id)
    selectedId.value = ''
    detail.value = null
    await loadHandoffs()
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = ''
  }
}

async function sendReply() {
  const text = replyDraft.value.trim()
  if (!text || sending.value || !selected.value) return
  sending.value = true
  error.value = ''
  try {
    await replyHandoff(session.token, selected.value.id, text)
    replyDraft.value = ''
    await loadMessages()
  } catch (e) {
    error.value = e.message
  } finally {
    sending.value = false
  }
}

function onReplyKeydown(event) {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    sendReply()
  }
}

function scheduleRefresh() {
  if (refreshTimer) clearTimeout(refreshTimer)
  refreshTimer = setTimeout(async () => {
    await loadHandoffs()
    if (selected.value?.status === 'ACTIVE') await loadMessages()
  }, 300)
}

async function bootstrap() {
  await loadHandoffs()
  connection = createRealtimeConnection(session.token, {
    onState: (state) => {
      connected.value = state === 'connected'
    },
    onConnected: async ({ reconnected }) => {
      if (reconnected) {
        await loadHandoffs()
        if (selected.value?.status === 'ACTIVE') await loadMessages()
      }
    },
    onEvent: () => scheduleRefresh(),
  })
  if (pollTimer) clearInterval(pollTimer)
  pollTimer = setInterval(loadHandoffs, 15000)
}

onMounted(async () => {
  if (session.token && session.user?.role === 'staff') await bootstrap()
})

onBeforeUnmount(() => {
  connection?.close()
  if (pollTimer) clearInterval(pollTimer)
  if (refreshTimer) clearTimeout(refreshTimer)
})
</script>

<template>
  <div v-if="!session.token" class="login-page">
    <div class="login-card">
      <div class="login-branding">
        <div class="brand-seal">客</div>
        <div>
          <h1>温声细语<br />接住每一次求助</h1>
          <p>工单排队、上下文回看、接入与结束<br />让每一位听友都被认真对待</p>
        </div>
        <div class="quote-line">SERVICE STUDIO · 小满听书</div>
      </div>
      <div class="login-panel">
        <h2>进入管理端</h2>
        <p class="hint">演示账号 · 客服 agent_001 / 管理员 admin_001</p>
        <button class="account-item" :disabled="!!loginLoading" @click="login('agent_001')">
          <span class="account-avatar">周</span>
          <span>
            <b>客服小周</b>
            <span>{{ loginLoading === 'agent_001' ? '正在进入工作台…' : '人工工作台 · 待处理会话与实时消息' }}</span>
          </span>
        </button>
        <button class="account-item account-gap" :disabled="!!loginLoading" @click="login('admin_001')">
          <span class="account-avatar admin-avatar">管</span>
          <span>
            <b>管理员</b>
            <span>{{ loginLoading === 'admin_001' ? '正在进入后台…' : '管理后台 · 会话指标、AI 轨迹与知识库' }}</span>
          </span>
        </button>
        <p v-if="loginError" class="notice error" style="margin-top: 18px">{{ loginError }}</p>
        <div class="login-foot">小满听书 · 管理端 · 演示环境</div>
      </div>
    </div>
  </div>

  <AdminDashboard v-else-if="session.user?.role === 'admin'" @logout="logout" />

  <div v-else class="app-shell">
    <header class="topbar">
      <div class="topbar-inner">
        <div class="brand">
          <div class="brand-seal">客</div>
          <div class="brand-text">
            <b>小满听书</b>
            <span>客服工作台 · SERVICE STUDIO</span>
          </div>
        </div>
        <div class="topbar-right">
          <span class="conn-dot" :class="{ on: connected }" :title="connected ? '实时连接正常' : '连接中'"></span>
          <div class="user-chip">
            <div class="user-avatar">周</div>
            <b>{{ session.user?.nickname || '客服' }}</b>
          </div>
          <span class="pill pill-green">STAFF</span>
          <button class="link-btn" @click="logout">退出</button>
        </div>
      </div>
    </header>

    <main class="workbench">
      <aside class="queue-panel card">
        <div class="queue-head">
          <h2>待处理会话</h2>
          <span class="count">{{ handoffs.length }}</span>
        </div>
        <p class="queue-sub">等待接入 {{ waitingCount }} · 服务中 {{ activeCount }}</p>
        <div class="queue-list">
          <button
            v-for="item in handoffs"
            :key="item.id"
            class="queue-item"
            :class="{ active: item.id === selectedId }"
            @click="select(item)"
          >
            <div class="queue-row">
              <span class="pill" :class="item.status === 'ACTIVE' ? 'pill-green' : 'pill-amber'">
                {{ statusText(item.status) }}
              </span>
              <span class="queue-time">{{ formatDate(item.created_at) }}</span>
            </div>
            <p class="queue-summary">{{ item.summary }}</p>
            <div class="queue-meta">用户 {{ item.user_id }} · {{ item.id }}</div>
          </button>

          <div v-if="!handoffs.length" class="empty-state small">
            <div class="glyph">静</div>
            <p>队列已清空<br />当前没有需要人工介入的会话</p>
          </div>
        </div>
      </aside>

      <section class="conversation card">
        <template v-if="selected">
          <div class="conv-head">
            <div>
              <h2>与用户 {{ selected.user_id }} 的会话</h2>
              <p class="conv-sub">工单 {{ selected.id }} · {{ statusText(selected.status) }}</p>
            </div>
            <div class="conv-actions">
              <button v-if="selected.status === 'WAITING'" class="btn btn-primary" :disabled="busy === 'accept'" @click="accept">
                {{ busy === 'accept' ? '接入中…' : '接入工单' }}
              </button>
              <button v-if="selected.status === 'ACTIVE'" class="btn btn-danger-ghost" :disabled="busy === 'resolve'" @click="resolve">
                {{ busy === 'resolve' ? '处理中…' : '结束服务' }}
              </button>
            </div>
          </div>

          <p v-if="error" class="notice error" style="margin: 14px 24px 0">{{ error }}</p>

          <div ref="messagesEl" class="conv-messages">
            <div v-if="!detail" class="spinner"></div>
            <template v-else>
              <div
                v-for="message in detail.messages"
                :key="message.id"
                class="conv-msg"
                :class="message.role"
              >
                <div class="conv-avatar">{{ message.role === 'user' ? '听' : message.role === 'human' ? '客' : '满' }}</div>
                <div class="conv-bubble-wrap">
                  <div class="conv-tag">
                    {{ message.role === 'user' ? '用户' : message.role === 'human' ? '客服' : 'AI 助手' }}
                    <span class="conv-time">{{ formatDate(message.created_at) }}</span>
                  </div>
                  <div class="conv-bubble">{{ messageText(message) }}</div>
                </div>
              </div>
              <div v-if="!detail.messages?.length" class="empty-state small">
                <p>暂无消息</p>
              </div>
            </template>
          </div>

          <div v-if="selected.status === 'ACTIVE'" class="conv-input">
            <textarea
              v-model="replyDraft"
              rows="1"
              placeholder="回复用户，Enter 发送，Shift+Enter 换行"
              @keydown="onReplyKeydown"
            ></textarea>
            <button class="send-btn" :disabled="!replyDraft.trim() || sending" @click="sendReply">
              {{ sending ? '发送中…' : '发送' }}
            </button>
          </div>
          <div v-else class="conv-locked">接入该工单后即可回复用户</div>
        </template>

        <div v-else class="empty-state conv-empty">
          <div class="glyph">候</div>
          <h3>选择一条会话</h3>
          <p>查看上下文并接入人工服务</p>
        </div>
      </section>
    </main>

    <footer class="footer">小满听书 · 客服工作台 · 清新淡雅</footer>
  </div>
</template>
